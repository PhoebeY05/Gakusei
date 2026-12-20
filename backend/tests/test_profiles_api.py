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


def test_profile_dates_create_edit_clear_and_isolate(client) -> None:
    active = client.get("/profiles/active").json()
    assert active["start_date"] is None
    created = client.post("/profiles", json={
        "name": "Winter exchange", "start_date": "2027-12-20", "end_date": "2028-02-29",
    })
    assert created.status_code == 201
    profile = created.json()
    assert profile["start_date"] == "2027-12-20"
    assert profile["end_date"] == "2028-02-29"
    assert client.get("/profiles/active").json()["start_date"] is None
    url = f"/profiles/{profile['id']}"
    assert client.patch(url, json={"end_date": "2028-03-02"}).json()["end_date"] == "2028-03-02"
    assert client.post(f"{url}/activate").status_code == 200
    assert client.get("/profiles/active").json()["start_date"] == "2027-12-20"
    cleared = client.patch(url, json={"start_date": None, "end_date": None})
    assert cleared.status_code == 200
    assert cleared.json()["start_date"] is None
    assert cleared.json()["end_date"] is None


def test_invalid_profile_ranges_are_rejected_without_partial_changes(client) -> None:
    for dates in [
        {"start_date": "2027-01-01"},
        {"end_date": "2027-01-01"},
        {"start_date": "2027-02-01", "end_date": "2027-01-01"},
        {"start_date": "2027-02-29", "end_date": "2027-03-01"},
    ]:
        assert client.post("/profiles", json={"name": "Invalid", **dates}).status_code == 422
    profile = client.get("/profiles/active").json()
    url = f"/profiles/{profile['id']}"
    assert client.patch(url, json={
        "start_date": "2027-01-01", "end_date": "2027-05-31",
    }).status_code == 200
    for patch in [{"start_date": "2027-06-01"}, {"end_date": None}]:
        result = client.patch(url, json={"name": "Should not persist", **patch})
        assert result.status_code == 422
    unchanged = client.get("/profiles/active").json()
    assert unchanged["name"] == profile["name"]
    assert unchanged["start_date"] == "2027-01-01"
    assert unchanged["end_date"] == "2027-05-31"
