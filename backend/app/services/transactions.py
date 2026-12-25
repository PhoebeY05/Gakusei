"""Transaction service: validation and persistence rules.

Keeps the router thin. Validation that must hold for every entry path (manual
now, imports later) lives here.
"""

from __future__ import annotations

from datetime import UTC

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.categorize.service import categorize_transaction
from app.config import get_settings
from app.fx.enrich import enrich_transaction
from app.location.service import apply_assignment, assign_country
from app.models.account import Account
from app.models.base import TimePrecision, TransactionKind
from app.models.category import Category
from app.models.transaction import Transaction
from app.money import CURRENCY_EXPONENTS, MoneyError
from app.profiles.service import active_profile_id
from app.recurring.service import match_all as recurring_match_all
from app.schemas import TransactionCreate, TransactionUpdate


class ValidationError(Exception):
    """Raised when a transaction fails a business rule. Maps to HTTP 422."""


def _validate_currency(currency: str) -> None:
    if currency not in CURRENCY_EXPONENTS:
        raise ValidationError(f"Unsupported currency: {currency}")


def _require_account(session: Session, account_id: int) -> Account:
    account = session.get(Account, account_id)
    if account is None:
        raise ValidationError(f"Account {account_id} does not exist")
    return account


def _validate_category(session: Session, category_id: int | None) -> None:
    if category_id is None:
        return
    if session.get(Category, category_id) is None:
        raise ValidationError(f"Category {category_id} does not exist")


def _validate_time_fields(
    time_precision: TimePrecision,
    occurred_at_utc,  # noqa: ANN001
    source_timezone: str | None,
) -> None:
    if time_precision == TimePrecision.datetime:
        if occurred_at_utc is None or source_timezone is None:
            raise ValidationError(
                "datetime precision requires occurred_at_utc and source_timezone"
            )
        if occurred_at_utc.tzinfo is None:
            raise ValidationError("occurred_at_utc must be timezone-aware")


def create_transaction(session: Session, payload: TransactionCreate) -> Transaction:
    _validate_currency(payload.currency)
    _require_account(session, payload.account_id)
    _validate_category(session, payload.category_id)
    _validate_time_fields(
        payload.time_precision, payload.occurred_at_utc, payload.source_timezone
    )

    occurred_at = payload.occurred_at_utc
    if occurred_at is not None and occurred_at.tzinfo is not None:
        occurred_at = occurred_at.astimezone(UTC)

    tx = Transaction(
        profile_id=active_profile_id(session),
        account_id=payload.account_id,
        category_id=payload.category_id,
        kind=payload.kind,
        amount_minor=payload.amount_minor,
        currency=payload.currency,
        occurred_on=payload.occurred_on,
        occurred_at_utc=occurred_at,
        source_timezone=payload.source_timezone,
        time_precision=payload.time_precision,
        posted_on=payload.posted_on,
        merchant=payload.merchant,
        note=payload.note,
        country=payload.country,
        country_is_override=payload.country is not None,
        is_manual=True,
        review_reasons=[],
    )
    session.add(tx)
    session.flush()
    # Populate dual-currency reporting values (best-effort; offline leaves them
    # unset and they get backfilled later).
    enrich_transaction(session, tx, allow_network=get_settings().fx_allow_network)
    # Assign a country from location periods unless the user set one explicitly.
    if not tx.country_is_override:
        apply_assignment(tx, assign_country(session, tx))
    # If no category was chosen, try rules (spending only); else flag for review.
    if tx.category_id is None and tx.kind in (
        TransactionKind.expense,
        TransactionKind.refund,
    ):
        categorize_transaction(session, tx)
    session.commit()
    # A manually-entered recurring payment (e.g. cash rent) may satisfy an
    # expected occurrence.
    recurring_match_all(session)
    session.refresh(tx)
    return tx


def update_transaction(
    session: Session, tx: Transaction, payload: TransactionUpdate
) -> Transaction:
    data = payload.model_dump(exclude_unset=True)

    if "currency" in data and data["currency"] is not None:
        _validate_currency(data["currency"])
    if "account_id" in data and data["account_id"] is not None:
        _require_account(session, data["account_id"])
    if "category_id" in data:
        _validate_category(session, data["category_id"])

    # Determine effective time fields after applying the patch.
    precision = data.get("time_precision", tx.time_precision)
    occurred_at = data.get("occurred_at_utc", tx.occurred_at_utc)
    src_tz = data.get("source_timezone", tx.source_timezone)
    _validate_time_fields(precision, occurred_at, src_tz)

    if "occurred_at_utc" in data and data["occurred_at_utc"] is not None:
        at = data["occurred_at_utc"]
        if at.tzinfo is not None:
            data["occurred_at_utc"] = at.astimezone(UTC)

    # Editing the country by hand marks it as a user override (Task 4 respects this).
    if "country" in data:
        tx.country_is_override = data["country"] is not None

    try:
        for field, value in data.items():
            setattr(tx, field, value)
    except MoneyError as exc:  # pragma: no cover - defensive
        raise ValidationError(str(exc)) from exc

    # Recompute cached dual-currency values if anything affecting them changed.
    if {"amount_minor", "currency", "occurred_on"} & data.keys():
        tx.amount_eur_minor = None
        tx.amount_sgd_minor = None
        session.flush()
        enrich_transaction(
            session, tx, allow_network=get_settings().fx_allow_network
        )

    # Recompute country if the timing changed and the user hasn't fixed it.
    timing_changed = {
        "occurred_on",
        "occurred_at_utc",
        "time_precision",
    } & data.keys()
    if timing_changed and not tx.country_is_override:
        apply_assignment(tx, assign_country(session, tx))

    session.commit()
    session.refresh(tx)
    return tx


def list_transactions(
    session: Session,
    *,
    account_id: int | None = None,
    category_id: int | None = None,
    kind: str | None = None,
    needs_review: bool | None = None,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[Transaction], int]:
    stmt = select(Transaction)
    count_stmt = select(func.count()).select_from(Transaction)

    conditions = [Transaction.profile_id == active_profile_id(session)]
    if search and search.strip():
        term = search.strip()
        conditions.append(or_(
            Transaction.merchant.icontains(term, autoescape=True),
            Transaction.raw_description.icontains(term, autoescape=True),
            Transaction.note.icontains(term, autoescape=True),
        ))
    if account_id is not None:
        conditions.append(Transaction.account_id == account_id)
    if category_id is not None:
        conditions.append(Transaction.category_id == category_id)
    if kind is not None:
        conditions.append(Transaction.kind == kind)
    if needs_review is True:
        conditions.append(Transaction.is_reviewed.is_(False))
        conditions.append(func.json_array_length(Transaction.review_reasons) > 0)

    for cond in conditions:
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = session.scalar(count_stmt) or 0
    stmt = (
        stmt.order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
        .limit(limit)
        .offset(offset)
    )
    items = list(session.scalars(stmt).all())
    return items, total
