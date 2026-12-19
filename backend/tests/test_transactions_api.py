"""API tests for transaction CRUD, seeding, and validation."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.category import Category


def _cash_eur_id(session: Session) -> int:
    acc = session.scalar(
        select(Account).where(Account.name == "Cash (EUR)")
    )
    assert acc is not None
    return acc.id


def _food_id(session: Session) -> int:
    cat = session.scalar(select(Category).where(Category.slug == "food"))
    assert cat is not None
    return cat.id


def test_seeded_categories_and_cash_accounts(client: TestClient) -> None:
    cats = client.get("/categories").json()
    slugs = {c["slug"] for c in cats}
    assert {"accommodation", "academic", "food", "transport", "social", "emergency"} <= slugs
    assert {"income", "transfer", "uncategorised"} <= slugs
    # Emergency fund is savings, not spending.
    emergency = next(c for c in cats if c["slug"] == "emergency")
    assert emergency["group"] == "savings"

    accounts = client.get("/accounts").json()
    names = {a["name"] for a in accounts}
    assert {"Cash (EUR)", "Cash (SGD)"} <= names


def test_create_cash_expense(client: TestClient, db_session: Session) -> None:
    payload = {
        "account_id": _cash_eur_id(db_session),
        "category_id": _food_id(db_session),
        "kind": "expense",
        "amount_minor": 450,
        "currency": "EUR",
        "occurred_on": "2027-01-15",
        "merchant": "Coffee cart",
    }
    resp = client.post("/transactions", json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["amount_minor"] == 450
    assert body["currency"] == "EUR"
    assert body["is_manual"] is True
    assert body["review_reasons"] == []

    listing = client.get("/transactions").json()
    assert listing["total"] == 1
    assert listing["items"][0]["merchant"] == "Coffee cart"


def test_create_rejects_unknown_currency(client: TestClient, db_session: Session) -> None:
    payload = {
        "account_id": _cash_eur_id(db_session),
        "kind": "expense",
        "amount_minor": 100,
        "currency": "JPY",
        "occurred_on": "2027-01-15",
    }
    resp = client.post("/transactions", json=payload)
    assert resp.status_code == 422


def test_create_rejects_missing_account(client: TestClient) -> None:
    payload = {
        "account_id": 99999,
        "kind": "expense",
        "amount_minor": 100,
        "currency": "EUR",
        "occurred_on": "2027-01-15",
    }
    resp = client.post("/transactions", json=payload)
    assert resp.status_code == 422


def test_datetime_precision_requires_tz(client: TestClient, db_session: Session) -> None:
    payload = {
        "account_id": _cash_eur_id(db_session),
        "kind": "expense",
        "amount_minor": 100,
        "currency": "EUR",
        "occurred_on": "2027-01-15",
        "time_precision": "datetime",
        # Missing occurred_at_utc and source_timezone.
    }
    resp = client.post("/transactions", json=payload)
    assert resp.status_code == 422


def test_update_category_inline(client: TestClient, db_session: Session) -> None:
    created = client.post(
        "/transactions",
        json={
            "account_id": _cash_eur_id(db_session),
            "kind": "expense",
            "amount_minor": 999,
            "currency": "EUR",
            "occurred_on": "2027-02-01",
        },
    ).json()
    food = _food_id(db_session)
    resp = client.patch(f"/transactions/{created['id']}", json={"category_id": food})
    assert resp.status_code == 200
    assert resp.json()["category_id"] == food


def test_edit_country_marks_override(client: TestClient, db_session: Session) -> None:
    created = client.post(
        "/transactions",
        json={
            "account_id": _cash_eur_id(db_session),
            "kind": "expense",
            "amount_minor": 500,
            "currency": "EUR",
            "occurred_on": "2027-02-14",
        },
    ).json()
    assert created["country_is_override"] is False
    resp = client.patch(f"/transactions/{created['id']}", json={"country": "FR"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["country"] == "FR"
    assert body["country_is_override"] is True


def test_delete_transaction(client: TestClient, db_session: Session) -> None:
    created = client.post(
        "/transactions",
        json={
            "account_id": _cash_eur_id(db_session),
            "kind": "expense",
            "amount_minor": 100,
            "currency": "EUR",
            "occurred_on": "2027-02-01",
        },
    ).json()
    assert client.delete(f"/transactions/{created['id']}").status_code == 204
    assert client.get(f"/transactions/{created['id']}").status_code == 404
