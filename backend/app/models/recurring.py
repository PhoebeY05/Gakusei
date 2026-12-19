"""Recurring expense templates and the occurrences they generate.

A template (e.g. "Rent, EUR 850, 1st of each month, Jan-May") generates one
``RecurringOccurrence`` per due date. When an imported or manual transaction
matches an occurrence, the two are linked so the cost is not counted twice. If
nothing matches within the grace window, the occurrence surfaces in the review
inbox to confirm as paid (e.g. cash) or mark missed.
"""

from __future__ import annotations

import enum
from datetime import date

from sqlalchemy import (
    Boolean,
    Date,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import TimestampMixin


class Frequency(enum.StrEnum):
    monthly = "monthly"
    weekly = "weekly"


class OccurrenceStatus(enum.StrEnum):
    expected = "expected"  # due date set, nothing matched yet
    matched = "matched"  # linked to a real transaction
    paid = "paid"  # user confirmed paid (e.g. cash, no import)
    missed = "missed"  # user marked not paid
    skipped = "skipped"  # user chose to skip this occurrence


class RecurringTemplate(TimestampMixin, Base):
    __tablename__ = "recurring_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("trip_profiles.id"), index=True, nullable=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    amount_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True
    )

    frequency: Mapped[Frequency] = mapped_column(
        Enum(Frequency, native_enum=False, length=10), nullable=False
    )
    # For monthly: day-of-month (1-31). For weekly: day-of-week (0=Mon..6=Sun).
    day_of_period: Mapped[int] = mapped_column(Integer, nullable=False)

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Matching tolerances.
    amount_tolerance_minor: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    grace_days: Mapped[int] = mapped_column(Integer, default=5, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class RecurringOccurrence(TimestampMixin, Base):
    __tablename__ = "recurring_occurrences"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("trip_profiles.id"), index=True, nullable=True
    )
    template_id: Mapped[int] = mapped_column(
        ForeignKey("recurring_templates.id", ondelete="CASCADE"), nullable=False
    )
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)

    status: Mapped[OccurrenceStatus] = mapped_column(
        Enum(OccurrenceStatus, native_enum=False, length=10),
        default=OccurrenceStatus.expected,
        nullable=False,
    )
    # The transaction that satisfied this occurrence, when matched/paid.
    transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True
    )
