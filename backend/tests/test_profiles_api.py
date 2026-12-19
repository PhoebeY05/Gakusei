"""API tests for trip-profile management and active settings."""

from __future__ import annotations


def test_profile_list_create_activate_and_settings(client) -> None:
    original = client.get("/profiles/active")
    assert original.status_code == 200
    first_id = original.json()["id"]

    created = client.post(
        "/profiles",
        json={
            "name": "Lisbon 2028",
            "inbox_dir": "/tmp/lisbon",
            "home_country": "PT",
            "home_timezone": "Europe/Lisbon",
            "primary_currency": "EUR",
            "secondary_currency": "USD",
        },
    )
    assert created.status_code == 201
    second = created.json()
    assert second["is_active"] is False
    assert second["created_at"]
    assert second["updated_at"]

    listed = client.get("/profiles")
    assert listed.status_code == 200
    assert {row["id"] for row in listed.json()} == {first_id, second["id"]}

    settings = client.get("/settings")
    assert settings.status_code == 200
    assert set(settings.json()) == {
        "inbox_dir",
        "home_country",
        "home_timezone",
        "primary_currency",
        "secondary_currency",
    }

    activated = client.post(f"/profiles/{second['id']}/activate")
    assert activated.status_code == 200
    assert activated.json()["is_active"] is True
    active = client.get("/profiles/active").json()
    assert active["id"] == second["id"]
    assert active["is_active"] is True
    assert client.get("/settings").json()["home_country"] == "PT"


def test_edit_active_profile_persists_settings(client) -> None:
    profile = client.get("/profiles/active").json()
    response = client.patch(
        f"/profiles/{profile['id']}",
        json={
            "name": "Revised trip",
            "home_country": "ES",
            "home_timezone": "Europe/Madrid",
            "primary_currency": "EUR",
            "secondary_currency": "GBP",
        },
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Revised trip"
    assert client.get("/settings").json()["home_country"] == "ES"
    assert client.get("/settings").json()["secondary_currency"] == "GBP"


def test_profile_endpoints_return_not_found_for_missing_id(client) -> None:
    assert client.patch("/profiles/99999", json={"name": "Missing"}).status_code == 404
    assert client.post("/profiles/99999/activate").status_code == 404


def test_active_inbox_changes_restart_watcher(client, monkeypatch) -> None:
    from app.routers import profiles as profiles_router

    calls = []
    monkeypatch.setattr(profiles_router, "restart_watcher", lambda: calls.append(True))
    active = client.get("/profiles/active").json()

    changed = client.patch(
        f"/profiles/{active['id']}", json={"inbox_dir": "/tmp/new-inbox"}
    )
    assert changed.status_code == 200
    assert calls == [True]

    created = client.post("/profiles", json={"name": "Other profile"})
    assert created.status_code == 201
    activated = client.post(f"/profiles/{created.json()['id']}/activate")
    assert activated.status_code == 200
    assert calls == [True, True]


def test_profile_payload_validation(client) -> None:
    invalid = client.post("/profiles", json={"name": "", "home_country": "Ireland"})
    assert invalid.status_code == 422
