"""Shared column helpers and enums for ORM models."""

from __future__ import annotations

import enum
from datetime import UTC, datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


class TimestampMixin:
    """created_at / updated_at columns, stored as timezone-aware UTC."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class AccountKind(enum.StrEnum):
    """What sort of account a row represents."""

    bank = "bank"  # OCBC, Revolut, YouTrip wallets
    cash = "cash"  # physical cash wallets


class TransactionKind(enum.StrEnum):
    """The economic nature of a transaction.

    Only ``expense`` and ``refund`` count towards spending analytics.
    """

    expense = "expense"
    income = "income"
    transfer = "transfer"
    refund = "refund"
    savings = "savings"


class TimePrecision(enum.StrEnum):
    """Whether a transaction has a known time or only a calendar date."""

    datetime = "datetime"  # a precise instant with a source timezone
    date = "date"  # date only (many bank PDFs omit the time)


class RateSource(enum.StrEnum):
    """Where a stored FX rate came from (fills in during Task 3)."""

    statement = "statement"  # rate the bank actually applied
    ecb = "ecb"  # ECB daily reference via Frankfurter
    cached = "cached"  # latest cached rate used as a fallback
    manual = "manual"  # user-entered
    identity = "identity"  # same-currency, rate = 1


class CategoryGroup(enum.StrEnum):
    """High-level grouping used for seeding and system behaviour."""

    spending = "spending"  # counts as spending
    income = "income"
    transfer = "transfer"
    savings = "savings"
    system = "system"  # uncategorised / internal
