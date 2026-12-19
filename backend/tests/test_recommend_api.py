"""Trip recommendation API tests."""

from __future__ import annotations


def test_destinations_returns_city_list(client) -> None:
    resp = client.get("/recommend/destinations")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    cities = {d["city"] for d in body}
    assert {"London", "Lisbon"} <= cities
    london = next(d for d in body if d["city"] == "London")
    assert london["country"] == "GB"
    assert london["label"] == "London (GB)"


def test_trip_london_three_nights(client) -> None:
    resp = client.post(
        "/recommend/trip",
        json={"country": "GB", "city": "London", "trip_days": 3},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["index_source"] == "worldbank"
    assert body["trip_days"] == 3
    assert body["total_eur_minor"] > 0
    assert body["total_eur_minor"] == sum(
        line["recommended_eur_minor"] for line in body["lines"]
    )


def test_trip_lisbon_three_nights(client) -> None:
    resp = client.post(
        "/recommend/trip",
        json={"country": "PT", "city": "Lisbon", "trip_days": 3},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["index_source"] == "eurostat"
    assert body["total_eur_minor"] > 0
    assert body["total_eur_minor"] == sum(
        line["recommended_eur_minor"] for line in body["lines"]
    )
