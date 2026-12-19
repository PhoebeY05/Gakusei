"""Monthly per-category budgets and savings goals (e.g. the emergency fund).

Budgets are set in EUR (the primary reporting currency) per category per month.
A savings goal (emergency fund) tracks contributions toward a target; it is a
goal, not a spending category, so it never inflates spending analytics.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import TimestampMixin


class Budget(TimestampMixin, Base):
    __tablename__ = "budgets"
    __table_args__ = (
        UniqueConstraint(
            "profile_id", "category_id", "month", name="uq_budget_profile_category_month"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("trip_profiles.id"), index=True, nullable=True
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"), nullable=False
    )
    # First day of the budgeted month (e.g. 2027-02-01 for February).
    month: Mapped[date] = mapped_column(Date, nullable=False)
    # Budgeted amount in EUR minor units.
    amount_eur_minor: Mapped[int] = mapped_column(Integer, nullable=False)


class SavingsGoal(TimestampMixin, Base):
    __tablename__ = "savings_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("trip_profiles.id"), index=True, nullable=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Optional category this goal is backed by (the seeded Emergency fund).
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    target_eur_minor: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Running contributions total in EUR minor units (manual allocations plus
    # savings-kind transactions).
    contributed_eur_minor: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
