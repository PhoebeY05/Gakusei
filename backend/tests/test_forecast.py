"""Forecast and runway tests (deterministic: fixed data + explicit as_of)."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from app.analytics import budgets as budget_svc
from app.forecast import service as forecast
from app.models.account import Account
from app.models.base import TransactionKind
from app.models.category import Category
from app.models.recurring import Frequency, RecurringTemplate
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id
from app.recurring.service import generate_occurrences


def _cat(session, slug) -> Category:
    return session.scalar(select(Category).where(Category.slug == slug))


def _acc(session) -> Account:
    return session.scalar(select(Account).where(Account.name == "Cash (EUR)"))


def _spend(session, *, eur, on, category=None):
    tx = Transaction(
        profile_id=active_profile_id(session),
        account_id=_acc(session).id,
        kind=TransactionKind.expense,
        amount_minor=eur,
        currency="EUR",
        amount_eur_minor=eur,
        amount_sgd_minor=eur * 2,
        occurred_on=on,
        category_id=category.id if category else None,
        country="IE",
        is_manual=True,
        review_reasons=[],
    )
    session.add(tx)
    session.flush()
    return tx


def test_early_month_uses_budget_when_no_history(db_session) -> None:
    food = _cat(db_session, "food")
    budget_svc.set_budget(db_session, food.id, date(2027, 2, 1), 20000)
    # One small spend, far less than 10 days of history.
    _spend(db_session, eur=1000, on=date(2027, 2, 2), category=food)

    result = forecast.forecast_month(
        db_session, date(2027, 2, 1), as_of=date(2027, 2, 3)
    )
    food_fc = next(c for c in result["categories"] if c.category_name == "Food & groceries")
    assert food_fc.basis == "budget"
    # Projection at least the budget (not a wild extrapolation from 1 day).
    assert food_fc.projected_eur_minor >= 20000


def test_run_rate_projection_with_history(db_session) -> None:
    food = _cat(db_session, "food")
    # 20 days of steady 1000 (EUR 10) daily food spend in January.
    for i in range(20):
        _spend(db_session, eur=1000, on=date(2027, 1, 5) + timedelta(days=i), category=food)
    # February: 10 days in at the same rate.
    for i in range(10):
        _spend(db_session, eur=1000, on=date(2027, 2, 1) + timedelta(days=i), category=food)

    result = forecast.forecast_month(
        db_session, date(2027, 2, 1), as_of=date(2027, 2, 11)
    )
    food_fc = next(c for c in result["categories"] if c.category_name == "Food & groceries")
    assert food_fc.basis == "run-rate"
    # ~10 days spent (10000) + ~17 remaining days * ~1000 median -> well above spent.
    assert food_fc.projected_eur_minor > food_fc.spent_eur_minor
    # Roughly a full month at 1000/day ~= 28000; allow a wide band.
    assert 24000 <= food_fc.projected_eur_minor <= 32000


def test_over_budget_flagged(db_session) -> None:
    social = _cat(db_session, "social")
    budget_svc.set_budget(db_session, social.id, date(2027, 2, 1), 10000)
    # Heavy early spend that projects well over the 100 EUR budget.
    for i in range(12):
        _spend(db_session, eur=2000, on=date(2027, 2, 1) + timedelta(days=i), category=social)
    result = forecast.forecast_month(
        db_session, date(2027, 2, 1), as_of=date(2027, 2, 13)
    )
    social_fc = next(c for c in result["categories"] if c.category_name == "Social life")
    assert social_fc.over_budget is True
    assert social_fc.projected_eur_minor > 10000


def test_upcoming_recurring_included(db_session) -> None:
    acc = _acc(db_session)
    t = RecurringTemplate(
        profile_id=active_profile_id(db_session),
        name="Rent",
        amount_minor=85000,
        currency="EUR",
        category_id=_cat(db_session, "accommodation").id,
        account_id=acc.id,
        frequency=Frequency.monthly,
        day_of_period=25,
        start_date=date(2027, 2, 1),
        end_date=date(2027, 2, 28),
    )
    db_session.add(t)
    db_session.flush()
    generate_occurrences(db_session, t)
    # As of the 10th, rent on the 25th is still upcoming and should be added.
    result = forecast.forecast_month(
        db_session, date(2027, 2, 1), as_of=date(2027, 2, 10)
    )
    acc_fc = next(c for c in result["categories"] if c.category_name == "Accommodation")
    assert acc_fc.projected_eur_minor >= 85000


# --- Runway ---


def test_runway_lasts_when_balance_ample(db_session) -> None:
    r = forecast.semester_runway(
        db_session,
        current_balance_sgd_minor=500000,  # EUR 5000
        buffer_sgd_minor=20000,
        end_date=date(2027, 5, 31),
        as_of=date(2027, 4, 1),
        sgd_per_eur=1.45,
    )
    assert r.lasts_until_end is True
    assert r.suggested_monthly_transfer_sgd_minor == 0


def test_runway_suggests_transfer_when_short(db_session) -> None:
    food = _cat(db_session, "food")
    # Build a run-rate: 20 days at EUR 50/day in March.
    for i in range(20):
        _spend(db_session, eur=5000, on=date(2027, 3, 1) + timedelta(days=i), category=food)
    r = forecast.semester_runway(
        db_session,
        current_balance_sgd_minor=10000,  # EUR 100, not enough
        buffer_sgd_minor=20000,
        end_date=date(2027, 5, 31),
        as_of=date(2027, 3, 25),
        sgd_per_eur=1.45,
    )
    assert r.lasts_until_end is False
    assert r.suggested_monthly_transfer_sgd_minor > 0


def test_runway_api(client, db_session) -> None:
    resp = client.post(
        "/runway",
        json={
            "current_balance_sgd_minor": 300000,
            "planned_topups_sgd_minor": 0,
            "buffer_sgd_minor": 20000,
            "end_date": "2027-05-31",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "suggested_monthly_transfer_sgd_minor" in body
    assert "lasts_until_end" in body


def test_forecast_api(client, db_session) -> None:
    resp = client.get("/forecast?month=2027-02-01")
    assert resp.status_code == 200
    assert "categories" in resp.json()


def test_runway_converts_spending_once_and_keeps_sgd_inputs(db_session, monkeypatch):
    monkeypatch.setattr(forecast, "_variable_run_rate", lambda *_: 1000)
    monkeypatch.setattr(forecast, "_recurring_daily_load", lambda *_: 100)
    result = forecast.semester_runway(
        db_session, current_balance_sgd_minor=20000,
        planned_topups_sgd_minor=5000, buffer_sgd_minor=10000,
        as_of=date(2027, 1, 1), end_date=date(2027, 1, 31), sgd_per_eur=1.5,
    )
    assert result.daily_rate_sgd_minor == 1650
    assert result.projected_spend_sgd_minor == 49500
    assert result.projected_ending_sgd_minor == -24500
    assert result.suggested_monthly_transfer_sgd_minor == 34500
    assert result.current_balance_sgd_minor == 20000
    assert result.lasts_until_end is False
