"""Cached cost-of-living / price-level indices per country and category.

One row per (country, category_slug, year, source). A null ``category_slug``
means an overall index for the country (e.g. the World Bank price-level ratio
used as the UK Eurostat-gap fallback); a non-null slug carries a per-category
Eurostat price-level index (EU=100). Values are stored as string-backed
decimals like ``FxRate.rate`` so no float drift creeps into stored indices.

The bundled snapshot in ``app/recommend/cost_index_snapshot.json`` seeds these
rows on startup so the app works fully offline; an optional live refresh can
update them later. The resolution chain lives in ``app/recommend/cost_index.py``.
"""

from __future__ import annotations

from sqlalchemy import Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import TimestampMixin


class CostIndex(TimestampMixin, Base):
    __tablename__ = "cost_indices"
    __table_args__ = (
        UniqueConstraint(
            "country",
            "category_slug",
            "year",
            "source",
            name="uq_cost_index_identity",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    country: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    # Null = overall / World Bank index; otherwise a spending-category slug.
    category_slug: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Price-level index (EU=100 for Eurostat). High precision as a string-backed
    # decimal, mirroring FxRate.rate.
    index_value: Mapped[str] = mapped_column(Numeric(10, 4), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
