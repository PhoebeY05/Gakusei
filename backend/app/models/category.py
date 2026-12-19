"""Category model: the labels spending is grouped under."""

from __future__ import annotations

from sqlalchemy import Boolean, Enum, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.base import CategoryGroup, TimestampMixin


class Category(TimestampMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("name", name="uq_category_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    group: Mapped[CategoryGroup] = mapped_column(
        Enum(CategoryGroup, native_enum=False, length=20), nullable=False
    )
    # Token name from DESIGN.md, e.g. "cat-food". Drives badge/chart colour.
    color_token: Mapped[str] = mapped_column(String(40), nullable=False)
    # Stable key for seeded categories so rules/tests can reference them.
    slug: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    # System categories (Income, Transfer, Uncategorised) cannot be deleted.
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
