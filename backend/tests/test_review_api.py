"""Review inbox API tests."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.category import Category


def _cash_eur_id(session: Session) -> int:
    return session.scalar(select(Account).where(Account.name == "Cash (EUR)")).id


def _cat_id(session: Session, slug: str) -> int:
    return session.scalar(select(Category).where(Category.slug == slug)).id


def _make_uncategorised(client: TestClient, session: Session, merchant: str) -> dict:
    # An expense with an unknown merchant and no category -> flagged for review.
    return client.post(
        "/transactions",
        json={
            "account_id": _cash_eur_id(session),
            "kind": "expense",
            "amount_minor": 700,
            "currency": "EUR",
            "occurred_on": "2027-01-20",
            "merchant": merchant,
        },
    ).json()


def test_uncategorised_appears_in_review(client, db_session) -> None:
    _make_uncategorised(client, db_session, "Mystery Cafe ABC")
    review = client.get("/review").json()
    assert review["total"] == 1
    assert "low_confidence_category" in review["items"][0]["review_reasons"]

    count = client.get("/review/count").json()
    assert count["count"] == 1


def test_resolve_assigns_category_and_clears_flag(client, db_session) -> None:
    tx = _make_uncategorised(client, db_session, "Mystery Cafe ABC")
    social = _cat_id(db_session, "social")
    resp = client.post(
        f"/review/{tx['id']}/resolve",
        json={"category_id": social, "mark_reviewed": True},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["category_id"] == social
    assert body["is_reviewed"] is True
    assert body["review_reasons"] == []
    # No longer in the review list.
    assert client.get("/review").json()["total"] == 0


def test_resolve_with_learn_rule_categorises_future(client, db_session) -> None:
    tx = _make_uncategorised(client, db_session, "Night Owl Bar")
    social = _cat_id(db_session, "social")
    client.post(
        f"/review/{tx['id']}/resolve",
        json={"category_id": social, "learn_rule": True, "mark_reviewed": True},
    )
    # A new transaction from the same merchant is auto-categorised now.
    nxt = _make_uncategorised(client, db_session, "NIGHT OWL BAR")
    assert nxt["category_id"] == social
    assert "low_confidence_category" not in nxt["review_reasons"]


def test_resolve_country_clears_mismatch(client, db_session) -> None:
    # Create a tx then force a country review flag via the model path.
    from app.models.transaction import Transaction
    from app.profiles.service import active_profile_id

    tx = Transaction(
        profile_id=active_profile_id(db_session),
        account_id=_cash_eur_id(db_session),
        kind="expense",
        amount_minor=500,
        currency="EUR",
        occurred_on=__import__("datetime").date(2027, 2, 14),
        merchant="Taxi",
        country="IE",
        statement_country="FR",
        review_reasons=["statement_country_mismatch"],
        is_manual=False,
    )
    db_session.add(tx)
    db_session.commit()

    resp = client.post(
        f"/review/{tx.id}/resolve",
        json={"country": "FR", "mark_reviewed": True},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["country"] == "FR"
    assert body["country_is_override"] is True
    assert "statement_country_mismatch" not in body["review_reasons"]


def test_dismiss_accepts_as_is(client, db_session) -> None:
    tx = _make_uncategorised(client, db_session, "Weird One-off")
    resp = client.post(f"/review/{tx['id']}/dismiss")
    assert resp.status_code == 200
    assert resp.json()["review_reasons"] == []
    assert client.get("/review").json()["total"] == 0
