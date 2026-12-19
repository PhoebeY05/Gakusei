"""Category endpoints (read-only list for now)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.category import Category
from app.schemas import CategoryOut

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
def list_categories(
    include_archived: bool = False,
    session: Session = Depends(get_session),
) -> list[Category]:
    stmt = select(Category).order_by(Category.sort_order, Category.name)
    if not include_archived:
        stmt = stmt.where(Category.is_archived.is_(False))
    return list(session.scalars(stmt).all())
