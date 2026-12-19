"""Business rules for shared categories and category rules."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.category_rule import CategoryRule, MatchType

SYSTEM_SLUGS = {"income", "transfer", "uncategorised"}


class CategoryError(Exception):
    """Raised when a category or rule operation is invalid."""


class CategoryNotFoundError(CategoryError):
    """Raised when a requested category or rule does not exist."""


class CategoryValidationError(CategoryError):
    """Raised when category or rule input is invalid."""


def _slug_for(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise CategoryValidationError("Category name must contain letters or numbers")
    return slug[:40].rstrip("-")


def _ensure_category(session: Session, category_id: int) -> Category:
    category = session.get(Category, category_id)
    if category is None:
        raise CategoryNotFoundError(f"Category {category_id} does not exist")
    return category


def create_category(session: Session, data: dict[str, Any]) -> Category:
    name = data["name"].strip()
    slug = _slug_for(name)
    if session.scalar(select(Category.id).where(Category.name == name)) is not None:
        raise CategoryError(f"Category {name!r} already exists")
    if session.scalar(select(Category.id).where(Category.slug == slug)) is not None:
        raise CategoryError(f"Category slug {slug!r} already exists")
    category = Category(
        name=name,
        slug=slug,
        group=data["group"],
        color_token=data["color_token"],
        sort_order=data["sort_order"],
        is_system=False,
    )
    session.add(category)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise CategoryError("Category name or slug already exists") from exc
    session.refresh(category)
    return category


def update_category(
    session: Session, category_id: int, data: dict[str, Any]
) -> Category:
    category = _ensure_category(session, category_id)
    fields = {key: value for key, value in data.items() if value is not None}
    if "name" in fields:
        fields["name"] = fields["name"].strip()
        duplicate = session.scalar(
            select(Category.id).where(
                Category.name == fields["name"], Category.id != category_id
            )
        )
        if duplicate is not None:
            raise CategoryError(f"Category {fields['name']!r} already exists")
    for field in ("name", "color_token", "sort_order"):
        if field in fields:
            setattr(category, field, fields[field])
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise CategoryError("Category name already exists") from exc
    session.refresh(category)
    return category


def delete_category(session: Session, category_id: int) -> None:
    category = _ensure_category(session, category_id)
    if category.is_system or category.slug in SYSTEM_SLUGS:
        raise CategoryError("System categories cannot be deleted")
    if category.slug == "emergency":
        raise CategoryError("The Emergency savings category cannot be deleted")
    session.delete(category)
    session.commit()


def list_rules(session: Session) -> list[CategoryRule]:
    return list(
        session.scalars(
            select(CategoryRule).order_by(
                CategoryRule.priority.desc(), CategoryRule.id
            )
        ).all()
    )


def _validate_rule(session: Session, data: dict[str, Any]) -> None:
    category_id = data.get("category_id")
    if category_id is not None:
        _ensure_category(session, category_id)
    pattern = data.get("pattern")
    match_type = data.get("match_type")
    if pattern is not None and (match_type == MatchType.regex or match_type == "regex"):
        try:
            re.compile(pattern)
        except re.error as exc:
            raise CategoryValidationError(f"Invalid regular expression: {exc}") from exc


def create_rule(session: Session, data: dict[str, Any]) -> CategoryRule:
    values = dict(data)
    values["pattern"] = values["pattern"].strip()
    _validate_rule(session, values)
    rule = CategoryRule(
        pattern=values["pattern"],
        match_type=values["match_type"],
        category_id=values["category_id"],
        priority=values["priority"],
        is_user=True,
        enabled=values["enabled"],
    )
    session.add(rule)
    session.commit()
    session.refresh(rule)
    return rule


def update_rule(
    session: Session, rule_id: int, data: dict[str, Any]
) -> CategoryRule:
    rule = session.get(CategoryRule, rule_id)
    if rule is None:
        raise CategoryNotFoundError(f"Category rule {rule_id} does not exist")
    fields = {key: value for key, value in data.items() if value is not None}
    if "pattern" in fields:
        fields["pattern"] = fields["pattern"].strip()
    validation = {
        "category_id": fields.get("category_id", rule.category_id),
        "match_type": fields.get("match_type", rule.match_type),
        "pattern": fields.get("pattern", rule.pattern),
    }
    _validate_rule(session, validation)
    for field in ("pattern", "match_type", "category_id", "priority", "enabled"):
        if field in fields:
            setattr(rule, field, fields[field])
    session.commit()
    session.refresh(rule)
    return rule


def delete_rule(session: Session, rule_id: int) -> None:
    rule = session.get(CategoryRule, rule_id)
    if rule is None:
        raise CategoryNotFoundError(f"Category rule {rule_id} does not exist")
    session.delete(rule)
    session.commit()
