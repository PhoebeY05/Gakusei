"""Cached foreign-exchange rates.

One row per (base, quote, date). Rates come from the ECB daily reference via
Frankfurter and are cached locally so the app works offline. All rates are
stored relative to a base currency; the service normalises lookups through EUR.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import Date, Enum, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import RateSource, TimestampMixin


class FxRate(TimestampMixin, Base):
    __tablename__ = "fx_rates"
    __table_args__ = (
        UniqueConstraint("rate_date", "base", "quote", name="uq_fx_rate_identity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # The date the rate applies to (the ECB reference date actually used).
    rate_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    base: Mapped[str] = mapped_column(String(3), nullable=False)
    quote: Mapped[str] = mapped_column(String(3), nullable=False)
    # Units of `quote` per one unit of `base`. High precision as a string-backed
    # decimal so no float drift creeps into stored rates.
    rate: Mapped[str] = mapped_column(Numeric(20, 10), nullable=False)
    source: Mapped[RateSource] = mapped_column(
        Enum(RateSource, native_enum=False, length=20), nullable=False
    )
    # The date requested, when it differs from rate_date (e.g. a weekend request
    # resolved to the previous business day).
    requested_date: Mapped[date | None] = mapped_column(Date, nullable=True)
