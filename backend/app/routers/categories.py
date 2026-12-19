"""Shared category and category-rule endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.categories import service
from app.db import get_session
from app.models.category import Category
from app.models.category_rule import CategoryRule
from app.schemas import (
    CategoryCreate,
    CategoryOut,
    CategoryRuleCreate,
    CategoryRuleOut,
    CategoryRuleUpdate,
    CategoryUpdate,
)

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


def _category_error(exc: service.CategoryError) -> HTTPException:
    if isinstance(exc, service.CategoryNotFoundError):
        status_code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, service.CategoryValidationError):
        status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    else:
        status_code = status.HTTP_409_CONFLICT
    return HTTPException(status_code, str(exc))


@router.get("/rules", response_model=list[CategoryRuleOut])
def list_rules(session: Session = Depends(get_session)) -> list[CategoryRule]:
    return service.list_rules(session)


@router.post(
    "/rules", response_model=CategoryRuleOut, status_code=status.HTTP_201_CREATED
)
def create_rule(
    payload: CategoryRuleCreate, session: Session = Depends(get_session)
) -> CategoryRule:
    try:
        return service.create_rule(session, payload.model_dump())
    except service.CategoryError as exc:
        raise _category_error(exc) from exc


@router.patch("/rules/{rule_id}", response_model=CategoryRuleOut)
def update_rule(
    rule_id: int,
    payload: CategoryRuleUpdate,
    session: Session = Depends(get_session),
) -> CategoryRule:
    try:
        return service.update_rule(
            session, rule_id, payload.model_dump(exclude_unset=True)
        )
    except service.CategoryError as exc:
        raise _category_error(exc) from exc


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, session: Session = Depends(get_session)) -> None:
    try:
        service.delete_rule(session, rule_id)
    except service.CategoryError as exc:
        raise _category_error(exc) from exc


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate, session: Session = Depends(get_session)
) -> Category:
    try:
        return service.create_category(session, payload.model_dump())
    except service.CategoryError as exc:
        raise _category_error(exc) from exc


@router.patch("/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    session: Session = Depends(get_session),
) -> Category:
    try:
        return service.update_category(
            session, category_id, payload.model_dump(exclude_unset=True)
        )
    except service.CategoryError as exc:
        raise _category_error(exc) from exc


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, session: Session = Depends(get_session)) -> None:
    try:
        service.delete_category(session, category_id)
    except service.CategoryError as exc:
        raise _category_error(exc) from exc
