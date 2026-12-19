"""Import pipeline: file -> parser -> transactions, with dedupe and enrichment.

Stages (see docs/PLAN.md):
  1. SHA-256 file dedupe (skip files already imported).
  2. Detect which parser recognises the file.
  3. Parse to a ParsedStatement; reconcile against statement balances.
  4. Find/create the account.
  5. For each row: transaction-level dedupe, build the Transaction, FX-enrich,
     assign country.
  6. Atomic commit; record an ImportFile summary row.

A reconciliation failure fails the whole file (nothing is imported) so wrong
numbers never enter the ledger. A single malformed row is skipped and reported,
not fatal.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.categorize.service import categorize_transaction, resolve_category_hint
from app.config import get_settings
from app.fx.enrich import enrich_transaction
from app.importing.base import (
    ParsedRow,
    ParsedStatement,
    ParseError,
    ReconciliationError,
    StatementParser,
)
from app.location.service import apply_assignment, assign_country
from app.models.account import Account
from app.models.base import AccountKind, TimePrecision, TransactionKind
from app.models.import_file import ImportFile, ImportStatus
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id
from app.recurring.service import match_all as recurring_match_all
from app.transfers.service import book_atm_cash, classify_kind, is_atm_withdrawal, match_transfers


@dataclass
class ImportResult:
    status: ImportStatus
    source: str | None
    rows_total: int
    rows_imported: int
    rows_duplicate: int
    rows_skipped: int
    message: str | None
    warnings: list[str]
    import_file_id: int | None


class ImportService:
    def __init__(self, session: Session, parsers: list[StatementParser]):
        self.session = session
        self.parsers = parsers

    def import_bytes(self, filename: str, data: bytes) -> ImportResult:
        sha = hashlib.sha256(data).hexdigest()
        profile_id = active_profile_id(self.session)

        existing = self.session.scalar(
            select(ImportFile).where(
                ImportFile.profile_id == profile_id,
                ImportFile.sha256 == sha,
            )
        )
        if existing is not None:
            return ImportResult(
                status=ImportStatus.duplicate,
                source=existing.source,
                rows_total=existing.rows_total,
                rows_imported=0,
                rows_duplicate=existing.rows_imported,
                rows_skipped=0,
                message="File already imported",
                warnings=[],
                import_file_id=existing.id,
            )

        parser = self._detect(filename, data)
        record = ImportFile(profile_id=profile_id, filename=filename, sha256=sha)
        self.session.add(record)

        if parser is None:
            record.status = ImportStatus.failed
            record.message = "No parser recognised this file"
            self.session.commit()
            return self._result(record)

        record.source = parser.source_id

        try:
            statement = parser.parse(filename, data)
            parser.reconcile(statement)
        except ReconciliationError as exc:
            record.status = ImportStatus.failed
            record.message = f"Reconciliation failed: {exc}"
            self.session.commit()
            return self._result(record)
        except ParseError as exc:
            record.status = ImportStatus.failed
            record.message = f"Parse failed: {exc}"
            self.session.commit()
            return self._result(record)

        default_account = self._ensure_account(statement)
        self.session.flush()

        imported = duplicate = skipped = 0
        warnings = list(statement.warnings)

        for row in statement.rows:
            try:
                account = self._account_for_row(statement, default_account, row)
                outcome = self._import_row(account, parser.source_id, record, row)
            except Exception as exc:  # noqa: BLE001 - one bad row must not fail the file
                skipped += 1
                warnings.append(f"Skipped a row: {exc}")
                continue
            if outcome == "duplicate":
                duplicate += 1
            else:
                imported += 1
            warnings.extend(row.warnings)

        record.rows_total = len(statement.rows)
        record.rows_imported = imported
        record.rows_duplicate = duplicate
        record.rows_skipped = skipped
        record.warnings = warnings
        record.imported_at = datetime.now(UTC)
        record.status = (
            ImportStatus.partial if skipped else ImportStatus.imported
        )
        self.session.commit()
        # Link transfer legs across all accounts now that this file's rows exist
        # (the other leg may have been imported from an earlier file).
        match_transfers(self.session)
        # Match recurring occurrences (e.g. rent) against the new transactions.
        recurring_match_all(self.session)
        return self._result(record)

    # --- Stages ---

    def _detect(self, filename: str, data: bytes) -> StatementParser | None:
        for parser in self.parsers:
            try:
                if parser.detect(filename, data):
                    return parser
            except Exception:  # noqa: BLE001 - a picky parser must not block others
                continue
        return None

    def _ensure_account(self, statement: ParsedStatement) -> Account:
        account = self.session.scalar(
            select(Account).where(
                Account.bank == statement.bank,
                Account.currency == statement.account_currency,
                Account.name == statement.account_name,
            )
        )
        if account is None:
            account = Account(
                name=statement.account_name,
                kind=AccountKind.bank,
                bank=statement.bank,
                currency=statement.account_currency,
            )
            self.session.add(account)
            self.session.flush()
        return account

    def _account_for_row(
        self, statement: ParsedStatement, default_account: Account, row: ParsedRow
    ) -> Account:
        """Resolve a per-row account override (e.g. cash wallet by currency)."""
        if not row.account_name_override:
            return default_account
        existing = self.session.scalar(
            select(Account).where(Account.name == row.account_name_override)
        )
        if existing is not None:
            return existing
        account = Account(
            name=row.account_name_override,
            kind=AccountKind.cash if statement.bank == "Cash" else AccountKind.bank,
            bank=statement.bank,
            currency=row.currency,
        )
        self.session.add(account)
        self.session.flush()
        return account

    def _dedupe_key(self, account: Account, source: str, row: ParsedRow) -> str:
        # Keyed on account + row hint, NOT the parser source, so the same
        # transaction dedupes across a bank's formats (e.g. a Revolut txn that
        # appears in both the account statement and the consolidated export, or
        # in both CSV and PDF). A parser's dedupe_hint is expected to be stable
        # across that bank's formats; the fallback embeds the source for parsers
        # without a hint so unrelated banks never collide.
        if row.dedupe_hint:
            return f"{account.id}|{row.dedupe_hint}"
        return (
            f"{account.id}|{source}|{row.occurred_on.isoformat()}|"
            f"{row.amount_minor}|{(row.description or '')[:40]}"
        )

    def _import_row(
        self,
        account: Account,
        source: str,
        record: ImportFile,
        row: ParsedRow,
    ) -> str:
        profile_id = active_profile_id(self.session)
        dedupe_key = self._dedupe_key(account, source, row)
        existing = self.session.scalar(
            select(Transaction).where(
                Transaction.profile_id == profile_id,
                Transaction.dedupe_key == dedupe_key,
            )
        )
        if existing is not None:
            return "duplicate"

        kind = self._infer_kind(row)
        tx = Transaction(
            profile_id=profile_id,
            account_id=account.id,
            kind=kind,
            amount_minor=abs(row.amount_minor),
            currency=row.currency,
            occurred_on=row.occurred_on,
            occurred_at_utc=row.occurred_at_utc,
            source_timezone=row.source_timezone,
            time_precision=(
                TimePrecision.datetime
                if row.occurred_at_utc is not None
                else TimePrecision.date
            ),
            posted_on=row.posted_on,
            merchant=row.merchant,
            raw_description=row.description,
            statement_country=row.statement_country,
            dedupe_key=dedupe_key,
            import_file_id=record.id,
            is_manual=False,
            review_reasons=[],
        )
        self.session.add(tx)
        self.session.flush()

        enrich_transaction(
            self.session,
            tx,
            statement_rate_to_eur=row.statement_rate_to_eur,
            allow_network=get_settings().fx_allow_network,
        )
        apply_assignment(tx, assign_country(self.session, tx))

        # Detect own-account movements (top-ups, exchanges, ATM) and keep them
        # out of spending. Direction comes from the parsed row's sign.
        transfer_kind = classify_kind(tx)
        if transfer_kind is not None:
            tx.kind = transfer_kind
            tx.transfer_direction = "out" if row.amount_minor < 0 else "in"
            if is_atm_withdrawal(tx):
                book_atm_cash(self.session, tx)
            return "imported"

        # A user-named category (cash files) wins; otherwise fall back to rules.
        if tx.kind in (TransactionKind.expense, TransactionKind.refund):
            hinted = resolve_category_hint(self.session, row.category_hint_text)
            if hinted is not None:
                tx.category_id = hinted
            else:
                categorize_transaction(self.session, tx)
        return "imported"

    def _infer_kind(self, row: ParsedRow) -> TransactionKind:
        if row.kind_hint is not None:
            return row.kind_hint
        # Positive = money in -> income; negative = money out -> expense.
        return (
            TransactionKind.income
            if row.amount_minor > 0
            else TransactionKind.expense
        )

    def _result(self, record: ImportFile) -> ImportResult:
        return ImportResult(
            status=record.status,
            source=record.source,
            rows_total=record.rows_total,
            rows_imported=record.rows_imported,
            rows_duplicate=record.rows_duplicate,
            rows_skipped=record.rows_skipped,
            message=record.message,
            warnings=record.warnings,
            import_file_id=record.id,
        )
