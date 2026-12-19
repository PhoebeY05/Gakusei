"""Trip recommendation blend tests (deterministic: fixed data + explicit as_of)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.models.account import Account
from app.models.base import TransactionKind
from app.models.category import Category
from app.models.location_period import LocationPeriod
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id
from app.recommend import service as recommend

UTC = ZoneInfo("UTC")


def _cat(session, slug) -> Category:
    return session.scalar(select(Category).where(Category.slug == slug))


def _acc(session) -> Account:
    return session.scalar(select(Account).where(Account.name == "Cash (EUR)"))


def _trip_period(session, *, start: date, end: date) -> LocationPeriod:
    p = LocationPeriod(
        profile_id=active_profile_id(session),
        name="Past trip",
        country="FR",
        city="Paris",
        timezone="Europe/Paris",
        start_utc=datetime(start.year, start.month, start.day, tzinfo=UTC),
        end_utc=datetime(end.year, end.month, end.day, tzinfo=UTC),
        is_base=False,
    )
    session.add(p)
    session.flush()
    return p


def _spend(session, *, eur, on, category) -> None:
    session.add(
        Transaction(
            profile_id=active_profile_id(session),
            account_id=_acc(session).id,
            kind=TransactionKind.expense,
            amount_minor=eur,
            currency="EUR",
            amount_eur_minor=eur,
            amount_sgd_minor=eur * 2,
            occurred_on=on,
            category_id=category.id,
            country="FR",
            is_manual=True,
            review_reasons=[],
        )
    )
    session.flush()


def test_no_history_is_pure_baseline(db_session) -> None:
    result = recommend.recommend_trip(
        db_session, country="PT", city="Lisbon", trip_days=3
    )
    assert result.history_days == 0
    assert result.weight == 0.0
    assert result.index_source == "eurostat"
    assert all(line.source == "baseline" for line in result.lines)
    assert result.total_eur_minor > 0


def test_history_raises_weight_and_moves_toward_history(db_session) -> None:
    food = _cat(db_session, "food")
    # A 10-day past trip with heavy daily food spend (EUR 80/day).
    start = date(2027, 2, 1)
    _trip_period(db_session, start=start, end=start + timedelta(days=10))
    for i in range(10):
        _spend(db_session, eur=8000, on=start + timedelta(days=i), category=food)

    baseline = recommend.recommend_trip(
        db_session, country="PT", city="Lisbon", trip_days=1
    )
    # history_days = 10 -> weight = 10/17 ~= 0.588
    assert baseline.history_days == 10
    assert baseline.weight > 0.5

    food_line = next(line for line in baseline.lines if line.category_name.startswith("Food"))
    assert food_line.source == "history+baseline"
    # Pure PT/Lisbon baseline for food: 2500 * 0.90 * 1.00 = 2250 minor/day.
    # History median is 8000/day, so the blend sits well above the baseline.
    assert food_line.per_day_eur_minor > 2250


def test_index_source_per_destination(db_session) -> None:
    london = recommend.recommend_trip(
        db_session, country="GB", city="London", trip_days=3
    )
    lisbon = recommend.recommend_trip(
        db_session, country="PT", city="Lisbon", trip_days=3
    )
    assert london.index_source == "worldbank"
    assert lisbon.index_source == "eurostat"


def test_total_equals_sum_of_lines(db_session) -> None:
    result = recommend.recommend_trip(
        db_session, country="GB", city="London", trip_days=3
    )
    assert result.total_eur_minor == sum(
        line.recommended_eur_minor for line in result.lines
    )
    assert result.total_eur_minor > 0
