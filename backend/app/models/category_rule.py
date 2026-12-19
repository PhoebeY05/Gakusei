"""Category rules: map merchant text to a category automatically.

A rule matches a normalised merchant string by one of three strategies and, on
the first match (highest priority wins), assigns its category. Rules are created
by seeding and by the user confirming a correction in the review inbox.
"""

from __future__ import annotations

import enum

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import TimestampMixin


class MatchType(enum.StrEnum):
    contains = "contains"  # normalised merchant contains the pattern
    exact = "exact"  # normalised merchant equals the pattern
    regex = "regex"  # pattern is a regular expression


class CategoryRule(TimestampMixin, Base):
    __tablename__ = "category_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    # The text to match against (already normalised for contains/exact).
    pattern: Mapped[str] = mapped_column(String(200), nullable=False)
    match_type: Mapped[MatchType] = mapped_column(
        Enum(MatchType, native_enum=False, length=20),
        default=MatchType.contains,
        nullable=False,
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"), nullable=False
    )
    # Higher runs first. Seeded rules use 100; user rules default higher (200)
    # so a learned correction beats a generic seed.
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    # True for rules the user created by confirming a correction.
    is_user: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
