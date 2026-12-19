"""Categorisation engine tests: normalisation, rules, priority, learning."""

from __future__ import annotations

from sqlalchemy import select

from app.categorize.service import (
    REVIEW_UNCATEGORISED,
    categorize_transaction,
    learn_rule,
    match_category,
    normalize,
)
from app.models.account import Account
from app.models.base import TransactionKind
from app.models.category import Category
from app.models.category_rule import CategoryRule, MatchType
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id


def _cat(session, slug: str) -> Category:
    return session.scalar(select(Category).where(Category.slug == slug))


def _cash_eur(session) -> Account:
    return session.scalar(select(Account).where(Account.name == "Cash (EUR)"))


def _mk_tx(session, merchant, category_id=None):
    tx = Transaction(
        profile_id=active_profile_id(session),
        account_id=_cash_eur(session).id,
        kind=TransactionKind.expense,
        amount_minor=500,
        currency="EUR",
        occurred_on=__import__("datetime").date(2027, 1, 20),
        merchant=merchant,
        category_id=category_id,
        is_manual=True,
        review_reasons=[],
    )
    session.add(tx)
    session.flush()
    return tx


def test_normalize() -> None:
    assert normalize("TESCO  Dublin #123!") == "tesco dublin 123"
    assert normalize(None) == ""
    assert normalize("  ") == ""


def test_seeded_rules_match_common_merchants(db_session) -> None:
    assert match_category(db_session, "TESCO STORES 1234", None) == _cat(
        db_session, "food"
    ).id
    assert match_category(db_session, "Dublin Bus", None) == _cat(
        db_session, "transport"
    ).id
    assert match_category(db_session, "Totally Unknown Merchant", None) is None


def test_categorize_sets_category_or_flags_review(db_session) -> None:
    tx = _mk_tx(db_session, "LIDL IRELAND")
    categorize_transaction(db_session, tx)
    assert tx.category_id == _cat(db_session, "food").id
    assert REVIEW_UNCATEGORISED not in tx.review_reasons

    tx2 = _mk_tx(db_session, "Mystery Cafe XYZ")
    categorize_transaction(db_session, tx2)
    assert tx2.category_id is None
    assert REVIEW_UNCATEGORISED in tx2.review_reasons


def test_user_rule_beats_seed_by_priority(db_session) -> None:
    # Seed maps "amazon" -> academic. A user rule maps it to social (priority 200).
    social = _cat(db_session, "social").id
    db_session.add(
        CategoryRule(
            pattern="amazon",
            match_type=MatchType.contains,
            category_id=social,
            priority=200,
            is_user=True,
        )
    )
    db_session.flush()
    assert match_category(db_session, "AMAZON EU SARL", None) == social


def test_learn_rule_applies_to_similar(db_session) -> None:
    social = _cat(db_session, "social").id
    # Two uncategorised, unreviewed transactions from the same merchant.
    a = _mk_tx(db_session, "THE LONG HALL")
    b = _mk_tx(db_session, "THE LONG HALL")
    categorize_transaction(db_session, a)
    categorize_transaction(db_session, b)
    assert a.category_id is None and b.category_id is None

    learn_rule(db_session, merchant="THE LONG HALL", category_id=social)
    db_session.refresh(a)
    db_session.refresh(b)
    assert a.category_id == social
    assert b.category_id == social
    assert REVIEW_UNCATEGORISED not in a.review_reasons


def test_learn_rule_dedupes_pattern(db_session) -> None:
    social = _cat(db_session, "social").id
    food = _cat(db_session, "food").id
    r1 = learn_rule(db_session, merchant="Some Bar", category_id=social)
    r2 = learn_rule(db_session, merchant="SOME BAR", category_id=food)
    # Same normalised pattern -> updated in place, not duplicated.
    assert r1.id == r2.id
    assert r2.category_id == food
