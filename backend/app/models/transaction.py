"""Transaction model: the central record of money movement.

Design points carried from docs/PLAN.md:
- Money is integer minor units + ISO currency, never floats.
- EUR and SGD values are cached per row with the rate + source, so historical
  reports never shift when rates change (filled in by the FX service, Task 3).
- Time is either a precise UTC instant with a source timezone, or a date only,
  flagged by ``time_precision``.
- ``review_reasons`` is a JSON list; a non-empty list sends the row to the
  review inbox (Task 6).
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import (
    RateSource,
    TimePrecision,
    TimestampMixin,
    TransactionKind,
)
from app.types import JSONList


class Transaction(TimestampMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_tx_occurred_on", "occurred_on"),
        Index("ix_tx_account", "account_id"),
        Index("ix_tx_category", "category_id"),
        Index("ix_tx_kind", "kind"),
        Index("ix_tx_transfer_group", "transfer_group_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    # --- Profile scope (Task: trip profiles) ---
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("trip_profiles.id"), index=True, nullable=True
    )

    # --- Relationships ---
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=False
    )
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )

    kind: Mapped[TransactionKind] = mapped_column(
        Enum(TransactionKind, native_enum=False, length=20), nullable=False
    )

    # --- Original money (as it appears on the statement / entry) ---
    amount_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)

    # --- Cached reporting values (minor units of each reporting currency) ---
    # Nullable until the FX service backfills them (Task 3).
    amount_eur_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    amount_sgd_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Rate actually used to derive the EUR value, and where it came from.
    fx_rate_to_eur: Mapped[str | None] = mapped_column(String(32), nullable=True)
    fx_rate_source: Mapped[RateSource | None] = mapped_column(
        Enum(RateSource, native_enum=False, length=20), nullable=True
    )

    # --- When it happened ---
    # The calendar date it occurred on, in the source timezone. Always present,
    # and used for day-level grouping and country assignment.
    occurred_on: Mapped[date] = mapped_column(Date, nullable=False)
    # Precise instant in UTC, present only when time_precision == datetime.
    occurred_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source_timezone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    time_precision: Mapped[TimePrecision] = mapped_column(
        Enum(TimePrecision, native_enum=False, length=20),
        default=TimePrecision.date,
        nullable=False,
    )
    # Date the bank posted it, when it differs from occurred_on.
    posted_on: Mapped[date | None] = mapped_column(Date, nullable=True)

    # --- Description ---
    merchant: Mapped[str | None] = mapped_column(String(200), nullable=True)
    raw_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # --- Location (Task 4) ---
    country: Mapped[str | None] = mapped_column(String(2), nullable=True)
    # Country read from the statement, kept as a cross-check.
    statement_country: Mapped[str | None] = mapped_column(String(2), nullable=True)
    country_is_override: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    # --- Grouping / linkage ---
    # Shared id across the two sides of an own-account transfer (Task 9).
    transfer_group_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # For transfers, which way the money moved: "out" or "in". Null for non-
    # transfers. amount_minor stays unsigned; this carries the direction.
    transfer_direction: Mapped[str | None] = mapped_column(String(3), nullable=True)
    # Import provenance (Task 5). Null for manual entries.
    import_file_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Stable key for deduplicating imported rows (Task 5).
    dedupe_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_manual: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # --- Review (Task 6) ---
    review_reasons: Mapped[list[str]] = mapped_column(
        JSONList, default=list, nullable=False
    )
    is_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Excluded from analytics by the user (e.g. a mistaken row).
    is_excluded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    @property
    def needs_review(self) -> bool:
        return bool(self.review_reasons) and not self.is_reviewed
