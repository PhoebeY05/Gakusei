"""API tests for trips (location periods) and country reassignment."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account


def _cash_eur_id(session: Session) -> int:
    return session.scalar(select(Account).where(Account.name == "Cash (EUR)")).id


def test_base_period_seeded(client: TestClient) -> None:
    periods = client.get("/locations").json()
    base = [p for p in periods if p["is_base"]]
    assert len(base) == 1
    assert base[0]["country"] == "IE"


def test_create_trip_and_reassign_tags_country(
    client: TestClient, db_session: Session
) -> None:
    # A date-only expense fully inside the trip gets the trip country.
    tx = client.post(
        "/transactions",
        json={
            "account_id": _cash_eur_id(db_session),
            "kind": "expense",
            "amount_minor": 500,
            "currency": "EUR",
            "occurred_on": "2027-02-15",
        },
    ).json()
    assert tx["country"] == "IE"  # base, before the trip exists

    resp = client.post(
        "/locations",
        json={
            "name": "Paris weekend",
            "country": "FR",
            "city": "Paris",
            "timezone": "Europe/Paris",
            "start_utc": "2027-02-14T09:00:00+00:00",
            "end_utc": "2027-02-16T19:00:00+00:00",
        },
    )
    assert resp.status_code == 201, resp.text

    # Reassignment ran on trip creation; the earlier expense is now FR.
    updated = client.get(f"/transactions/{tx['id']}").json()
    assert updated["country"] == "FR"


def test_overlapping_trip_rejected(client: TestClient) -> None:
    base_trip = {
        "name": "Trip A",
        "country": "FR",
        "timezone": "Europe/Paris",
        "start_utc": "2027-03-01T00:00:00+00:00",
        "end_utc": "2027-03-05T00:00:00+00:00",
    }
    assert client.post("/locations", json=base_trip).status_code == 201

    overlapping = {
        "name": "Trip B",
        "country": "ES",
        "timezone": "Europe/Madrid",
        "start_utc": "2027-03-04T00:00:00+00:00",
        "end_utc": "2027-03-08T00:00:00+00:00",
    }
    resp = client.post("/locations", json=overlapping)
    assert resp.status_code == 422
    assert "overlaps" in resp.json()["detail"].lower()


def test_base_cannot_be_deleted(client: TestClient) -> None:
    periods = client.get("/locations").json()
    base_id = next(p["id"] for p in periods if p["is_base"])
    resp = client.delete(f"/locations/{base_id}")
    assert resp.status_code == 422


def test_delete_trip_reverts_country(client: TestClient, db_session: Session) -> None:
    trip = client.post(
        "/locations",
        json={
            "name": "Lisbon",
            "country": "PT",
            "timezone": "Europe/Lisbon",
            "start_utc": "2027-04-10T00:00:00+00:00",
            "end_utc": "2027-04-14T00:00:00+00:00",
        },
    ).json()
    tx = client.post(
        "/transactions",
        json={
            "account_id": _cash_eur_id(db_session),
            "kind": "expense",
            "amount_minor": 500,
            "currency": "EUR",
            "occurred_on": "2027-04-12",
        },
    ).json()
    assert tx["country"] == "PT"

    assert client.delete(f"/locations/{trip['id']}").status_code == 204
    reverted = client.get(f"/transactions/{tx['id']}").json()
    assert reverted["country"] == "IE"
