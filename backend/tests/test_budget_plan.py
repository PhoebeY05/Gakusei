from datetime import UTC, date, datetime

from sqlalchemy import select

from app.analytics.budget_plan import plan_month
from app.models.category import Category
from app.models.location_period import LocationPeriod
from app.models.recurring import Frequency, RecurringTemplate
from app.recommend.service import recommend_trip


def test_no_history_uses_country_baseline(db_session, profile):
    plan = plan_month(db_session, date(2027, 1, 1), as_of=date(2026, 12, 20))
    baseline = recommend_trip(db_session, country=plan["country"], city=plan["city"], trip_days=31)
    assert sum(r["prediction"] for r in plan["rows"]) == baseline.total_eur_minor
    assert plan["base_days"] == 31
    assert any(r["prediction"] > 0 for r in plan["rows"])


def test_recurring_replaces_category_estimate_and_trips_are_additive(db_session, profile):
    cat = db_session.scalar(select(Category).where(Category.slug == "accommodation"))
    db_session.add(
        RecurringTemplate(
            profile_id=profile,
            name="Rent",
            amount_minor=80000,
            currency="EUR",
            category_id=cat.id,
            frequency=Frequency.monthly,
            day_of_period=1,
            start_date=date(2026, 1, 1),
            is_active=True,
        )
    )
    db_session.add(
        LocationPeriod(
            profile_id=profile,
            name="Paris",
            country="FR",
            city="Paris",
            timezone="Europe/Paris",
            start_utc=datetime(2027, 1, 10, tzinfo=UTC),
            end_utc=datetime(2027, 1, 15, tzinfo=UTC),
            is_base=False,
        )
    )
    db_session.flush()
    plan = plan_month(db_session, date(2027, 1, 1), as_of=date(2026, 12, 20))
    row = next(r for r in plan["rows"] if r["id"] == cat.id)
    assert row["recurring"] == 80000
    assert row["base"] == 0
    assert row["trips"] > 0
    assert row["prediction"] == 80000 + row["trips"]
    assert plan["base_days"] == 26
    assert plan["trip_days"] == 5
    assert sum(r["trips"] for r in plan["rows"]) == plan["trips"][0]["amount"]


def test_weekly_recurring_and_month_boundary(db_session, profile):
    cat = db_session.scalar(select(Category).where(Category.slug == "transport"))
    db_session.add(
        RecurringTemplate(
            profile_id=profile,
            name="Pass",
            amount_minor=2000,
            currency="EUR",
            category_id=cat.id,
            frequency=Frequency.weekly,
            day_of_period=0,
            start_date=date(2027, 1, 1),
            end_date=date(2027, 1, 20),
            is_active=True,
        )
    )
    db_session.add(
        LocationPeriod(
            profile_id=profile,
            name="Cross-month",
            country="FR",
            city="Paris",
            timezone="UTC",
            start_utc=datetime(2026, 12, 28, tzinfo=UTC),
            end_utc=datetime(2027, 1, 3, tzinfo=UTC),
            is_base=False,
        )
    )
    db_session.flush()
    plan = plan_month(db_session, date(2027, 1, 1), as_of=date(2026, 12, 20))
    assert next(r for r in plan["rows"] if r["id"] == cat.id)["recurring"] == 6000
    assert plan["trip_days"] == 2


def test_plan_endpoint(client):
    response = client.get("/budgets/plan?month=2027-01-01")
    assert response.status_code == 200
    assert response.json()["rows"]
