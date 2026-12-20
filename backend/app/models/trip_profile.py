"""Trip profile model: an isolated per-trip data scope.

A profile groups a trip's own transactions, locations, imports, budgets,
savings goals, and recurring templates so the user can keep multiple exchange
semesters (or a long trip) side by side without their data mixing. Exactly one
profile is active at a time (``is_active``); the active profile is the scope
every per-profile query filters by.

The per-profile editable settings (name, inbox dir, home base, reporting
currencies) live as columns here so switching profiles switches those too.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import Boolean, CheckConstraint, Date, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import TimestampMixin


class TripProfile(TimestampMixin, Base):
    __tablename__ = "trip_profiles"
    __table_args__ = (
        CheckConstraint(
            "(start_date IS NULL AND end_date IS NULL) OR "
            "(start_date IS NOT NULL AND end_date IS NOT NULL AND end_date >= start_date)",
            name="ck_profile_dates",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    inbox_dir: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    home_country: Mapped[str] = mapped_column(String(2), nullable=False)
    home_timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    primary_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    secondary_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
