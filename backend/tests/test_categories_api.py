"""API tests for shared editable categories and category rules."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category


def test_category_create_update_reorder_and_delete(client) -> None:
    created = client.post(
        "/categories",
        json={
            "name": "Travel gear",
            "group": "spending",
            "color_token": "cat-travel",
            "sort_order": 110,
        },
    )
    assert created.status_code == 201
    category = created.json()
    assert category["slug"] == "travel-gear"

    updated = client.patch(
        f"/categories/{category['id']}",
        json={"name": "Trip gear", "color_token": "cat-academic", "sort_order": 35},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Trip gear"
    assert updated.json()["color_token"] == "cat-academic"
    assert updated.json()["sort_order"] == 35
    assert updated.json()["slug"] == "travel-gear"

    deleted = client.delete(f"/categories/{category['id']}")
    assert deleted.status_code == 204
    assert all(
        row["id"] != category["id"] for row in client.get("/categories").json()
    )


def test_rule_create_update_list_and_delete(client) -> None:
    category = next(
        row for row in client.get("/categories").json() if row["slug"] == "food"
    )
    created = client.post(
        "/categories/rules",
        json={
            "pattern": "local market",
            "match_type": "contains",
            "category_id": category["id"],
            "priority": 220,
        },
    )
    assert created.status_code == 201
    rule = created.json()
    assert rule["is_user"] is True
    assert rule["match_type"] == "contains"

    listed = client.get("/categories/rules")
    assert listed.status_code == 200
    assert any(item["id"] == rule["id"] for item in listed.json())

    updated = client.patch(
        f"/categories/rules/{rule['id']}",
        json={"pattern": "local market shop", "match_type": "exact", "enabled": False},
    )
    assert updated.status_code == 200
    assert updated.json()["pattern"] == "local market shop"
    assert updated.json()["match_type"] == "exact"
    assert updated.json()["enabled"] is False

    deleted = client.delete(f"/categories/rules/{rule['id']}")
    assert deleted.status_code == 204
    assert all(item["id"] != rule["id"] for item in client.get("/categories/rules").json())


def test_categories_reject_duplicate_and_invalid_rule_inputs(client) -> None:
    duplicate = client.post(
        "/categories",
        json={"name": "Food & groceries", "color_token": "cat-food"},
    )
    assert duplicate.status_code == 409

    invalid_regex = client.post(
        "/categories/rules",
        json={
            "pattern": "[",
            "match_type": "regex",
            "category_id": 1,
        },
    )
    assert invalid_regex.status_code == 422


def test_system_and_emergency_categories_cannot_be_deleted(
    client, db_session: Session
) -> None:
    for slug in ("income", "transfer", "uncategorised", "emergency"):
        category = db_session.scalar(
            select(Category).where(Category.slug == slug)
        )
        response = client.delete(f"/categories/{category.id}")
        assert response.status_code == 409
