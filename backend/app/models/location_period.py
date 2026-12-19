"""Location periods: where the user is over time.

A period is a half-open interval [start, end) in a single timezone, tagging a
country. The Dublin base is one long period; each trip is a shorter period that
overrides the base for its span. Country assignment (app.location.service) reads
these to tag transactions.

Intervals are stored as timezone-aware UTC instants plus the source timezone, so
a period can start/end at a wall-clock time in its own zone (e.g. a flight
landing at 20:00 local) while comparisons happen in UTC.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import TimestampMixin


class LocationPeriod(TimestampMixin, Base):
    __tablename__ = "location_periods"
    __table_args__ = (
        Index("ix_location_start", "start_utc"),
        Index("ix_location_end", "end_utc"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("trip_profiles.id"), index=True, nullable=True
    )
    # Short label, e.g. "Dublin base" or "Paris weekend".
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    country: Mapped[str] = mapped_column(String(2), nullable=False)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)

    # Half-open interval [start_utc, end_utc). end_utc NULL = open-ended.
    start_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # The base period is the fallback; trips override it where they overlap.
    is_base: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
