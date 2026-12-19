"""Rule-based categorisation and the learning path.

- ``normalize`` reduces merchant/description text to a stable lowercase token
  string so rules match regardless of case, punctuation and extra whitespace.
- ``categorize_transaction`` applies enabled rules in priority order; the first
  match assigns its category. No match leaves the category unset and adds the
  ``uncategorised`` review reason so the row surfaces in the inbox.
- ``learn_rule`` creates a user rule from a correction and optionally applies it
  to other matching, not-yet-reviewed transactions.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.category_rule import CategoryRule, MatchType
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id

REVIEW_UNCATEGORISED = "low_confidence_category"

_WS = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9 ]+")


def normalize(text: str | None) -> str:
    """Lowercase, strip punctuation, collapse whitespace."""
    if not text:
        return ""
    t = text.lower()
    t = _NON_ALNUM.sub(" ", t)
    return _WS.sub(" ", t).strip()


def _matches(rule: CategoryRule, normalised: str, raw: str) -> bool:
    if rule.match_type == MatchType.exact:
        return normalised == normalize(rule.pattern)
    if rule.match_type == MatchType.contains:
        return normalize(rule.pattern) in normalised
    if rule.match_type == MatchType.regex:
        try:
            return re.search(rule.pattern, raw, re.IGNORECASE) is not None
        except re.error:
            return False
    return False


def _ordered_rules(session: Session) -> list[CategoryRule]:
    return list(
        session.scalars(
            select(CategoryRule)
            .where(CategoryRule.enabled.is_(True))
            .order_by(CategoryRule.priority.desc(), CategoryRule.id)
        ).all()
    )


def resolve_category_hint(session: Session, hint: str | None) -> int | None:
    """Loosely resolve a user-named category (cash files) to a category id.

    Matches by slug, exact name, or normalised substring in either direction so
    "food", "Food & groceries" and "groceries" all land on the food category.
    """
    if not hint:
        return None
    normalised = normalize(hint)
    if not normalised:
        return None
    categories = list(session.scalars(select(Category)).all())
    # Exact slug first.
    for c in categories:
        if c.slug == normalised.replace(" ", ""):
            return c.id
    # Then name/substring match.
    for c in categories:
        name_norm = normalize(c.name)
        if (
            name_norm == normalised
            or normalised in name_norm
            or name_norm in normalised
        ):
            return c.id
    return None


def match_category(
    session: Session, merchant: str | None, raw_description: str | None
) -> int | None:
    """Return the category id for the first matching rule, or None."""
    text = merchant or raw_description or ""
    normalised = normalize(text)
    if not normalised:
        return None
    for rule in _ordered_rules(session):
        if _matches(rule, normalised, text):
            return rule.category_id
    return None


def categorize_transaction(session: Session, tx: Transaction) -> None:
    """Assign a category from rules; flag for review if none matches.

    Does not override a category already set (e.g. a manual choice). Only
    transactions that count as spending are auto-categorised; income/transfer/
    savings keep their own handling.
    """
    if tx.category_id is not None:
        return

    category_id = match_category(session, tx.merchant, tx.raw_description)
    reasons = [r for r in tx.review_reasons if r != REVIEW_UNCATEGORISED]
    if category_id is not None:
        tx.category_id = category_id
    else:
        reasons.append(REVIEW_UNCATEGORISED)
    tx.review_reasons = reasons


def learn_rule(
    session: Session,
    *,
    merchant: str,
    category_id: int,
    apply_to_similar: bool = True,
) -> CategoryRule:
    """Create a user 'contains' rule from a correction and optionally backfill.

    The pattern is the normalised merchant. Applying to similar updates other
    not-yet-reviewed, uncategorised transactions whose merchant matches.
    """
    if session.get(Category, category_id) is None:
        raise ValueError(f"Category {category_id} does not exist")

    pattern = normalize(merchant)
    if not pattern:
        raise ValueError("Cannot learn a rule from an empty merchant")

    existing = session.scalar(
        select(CategoryRule).where(
            CategoryRule.pattern == pattern,
            CategoryRule.match_type == MatchType.contains,
        )
    )
    if existing is not None:
        existing.category_id = category_id
        existing.enabled = True
        rule = existing
    else:
        rule = CategoryRule(
            pattern=pattern,
            match_type=MatchType.contains,
            category_id=category_id,
            priority=200,
            is_user=True,
        )
        session.add(rule)
    session.flush()

    if apply_to_similar:
        candidates = session.scalars(
            select(Transaction).where(
                Transaction.profile_id == active_profile_id(session),
                Transaction.is_reviewed.is_(False),
                Transaction.category_id.is_(None),
            )
        ).all()
        for other in candidates:
            if _matches(rule, normalize(other.merchant or ""), other.merchant or ""):
                other.category_id = category_id
                other.review_reasons = [
                    r for r in other.review_reasons if r != REVIEW_UNCATEGORISED
                ]

    session.commit()
    return rule
