"""Parser interface and the raw-row shape every parser emits.

A parser's job is narrow: turn one file's bytes into a list of ``ParsedRow`` plus
statement metadata, and say whether it recognises a file. It does NOT touch the
database, assign categories/countries, convert currency, or dedupe — the import
service (app.importing.service) does all of that uniformly for every parser.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from app.models.base import TransactionKind


@dataclass
class ParsedRow:
    """One transaction extracted from a statement/file, pre-normalisation."""

    # Original amount in minor units, signed: negative = money out (expense),
    # positive = money in (income/refund). The service maps sign + hints to a
    # TransactionKind.
    amount_minor: int
    currency: str
    occurred_on: date

    description: str | None = None
    merchant: str | None = None

    # Optional precise instant + its timezone, when the statement gives a time.
    occurred_at_utc: datetime | None = None
    source_timezone: str | None = None

    posted_on: date | None = None
    statement_country: str | None = None

    # The bank's own applied rate to EUR, when the statement shows one.
    statement_rate_to_eur: Decimal | None = None

    # An FX/processing fee (minor units, same currency) folded into this row,
    # e.g. OCBC's "CCY CONVERSION FEE" attached to its purchase.
    fee_minor: int | None = None

    # Parser's suggestion; the service may override (e.g. transfer detection).
    kind_hint: TransactionKind | None = None

    # A category name/slug/substring the user named explicitly (cash files).
    # The service resolves it to a real Category before falling back to rules.
    category_hint_text: str | None = None

    # Routes this row to a specific account by name, overriding the statement's
    # account. Used by the cash-text parser so a single file can mix currencies
    # (an SGD line lands in "Cash (SGD)", a EUR line in "Cash (EUR)").
    account_name_override: str | None = None

    # A stable within-file key used for transaction-level dedupe. The service
    # combines it with the account to form the global dedupe key.
    dedupe_hint: str | None = None

    # Non-fatal notes for this row, surfaced on the Imports page.
    warnings: list[str] = field(default_factory=list)


@dataclass
class ParsedStatement:
    """The result of parsing one file."""

    # Parser-declared account identity so the service can find/create it.
    bank: str
    account_currency: str
    account_name: str

    rows: list[ParsedRow]

    # Reconciliation inputs (minor units), when the statement provides them.
    opening_balance_minor: int | None = None
    closing_balance_minor: int | None = None

    # Statement period, for diagnostics.
    period_start: date | None = None
    period_end: date | None = None

    warnings: list[str] = field(default_factory=list)


class ParseError(Exception):
    """Raised when a file claimed by a parser cannot be parsed."""


class ReconciliationError(Exception):
    """Raised when parsed rows do not reconcile with statement balances."""


class StatementParser(ABC):
    """Base class for all file parsers."""

    #: Stable identifier stored on ImportFile.source and Transaction provenance.
    source_id: str

    @abstractmethod
    def detect(self, filename: str, data: bytes) -> bool:
        """Return True if this parser recognises the file."""

    @abstractmethod
    def parse(self, filename: str, data: bytes) -> ParsedStatement:
        """Parse the file into a statement. Raise ParseError on failure."""

    def reconcile(self, statement: ParsedStatement) -> None:
        """Verify parsed rows against statement balances.

        Default: if both opening and closing balances are present, the sum of
        row amounts must move opening to closing (within 0). Parsers with no
        balances can leave this as a no-op. Raise ReconciliationError on
        mismatch.
        """
        opening = statement.opening_balance_minor
        closing = statement.closing_balance_minor
        if opening is None or closing is None:
            return
        delta = sum(r.amount_minor for r in statement.rows)
        if opening + delta != closing:
            raise ReconciliationError(
                f"Rows sum to {delta}; expected {closing - opening} "
                f"(opening {opening} -> closing {closing})"
            )
