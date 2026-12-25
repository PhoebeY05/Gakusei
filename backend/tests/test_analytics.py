"""Analytics aggregation tests: counting rules, budgets, emergency fund."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select

from app.analytics import budgets as budget_svc
from app.analytics import service as analytics
from app.models.account import Account
from app.models.base import AccountKind, TransactionKind
from app.models.category import Category
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id


def _cat(session, slug) -> Category:
    return session.scalar(select(Category).where(Category.slug == slug))


def _acc(session, name) -> Account:
    return session.scalar(select(Account).where(Account.name == name))


def _tx(
    session,
    *,
    kind,
    eur,
    on=date(2027, 2, 10),
    category=None,
    country="IE",
    account=None,
    excluded=False,
    merchant="X",
    sgd=None,
):
    acc = account or _acc(session, "Cash (EUR)")
    tx = Transaction(
        profile_id=active_profile_id(session),
        account_id=acc.id,
        kind=kind,
        amount_minor=abs(eur),
        currency="EUR",
        amount_eur_minor=abs(eur),
        amount_sgd_minor=sgd if sgd is not None else abs(eur) * 2,
        occurred_on=on,
        category_id=category.id if category else None,
        country=country,
        merchant=merchant,
        is_excluded=excluded,
        is_manual=True,
        review_reasons=[],
    )
    session.add(tx)
    session.flush()
    return tx


FEB_START = date(2027, 2, 1)
FEB_END = date(2027, 3, 1)


def test_only_expenses_and_refunds_count(db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=1000, category=food)
    _tx(db_session, kind=TransactionKind.refund, eur=300, category=food)
    _tx(db_session, kind=TransactionKind.transfer, eur=5000, category=None)
    _tx(db_session, kind=TransactionKind.income, eur=200000, category=None)
    _tx(db_session, kind=TransactionKind.savings, eur=1000, category=None)

    total = analytics.month_total(db_session, FEB_START, FEB_END)
    # 1000 expense - 300 refund = 700; transfer/income/savings excluded.
    assert total["spent_eur_minor"] == 700


def test_excluded_transactions_ignored(db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=1000, category=food)
    _tx(db_session, kind=TransactionKind.expense, eur=5000, category=food, excluded=True)
    total = analytics.month_total(db_session, FEB_START, FEB_END)
    assert total["spent_eur_minor"] == 1000


def test_spending_by_category_with_budget(db_session) -> None:
    food = _cat(db_session, "food")
    social = _cat(db_session, "social")
    _tx(db_session, kind=TransactionKind.expense, eur=4500, category=food)
    _tx(db_session, kind=TransactionKind.expense, eur=2000, category=social)
    budget_svc.set_budget(db_session, food.id, FEB_START, 10000)

    rows = analytics.spending_by_category(db_session, FEB_START, FEB_END)
    by_slug = {r.category_name: r for r in rows}
    assert by_slug["Food & groceries"].spent_eur_minor == 4500
    assert by_slug["Food & groceries"].budget_eur_minor == 10000
    assert by_slug["Social life"].spent_eur_minor == 2000
    assert by_slug["Social life"].budget_eur_minor is None


def test_base_vs_trips_split(db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=3000, category=food, country="IE")
    _tx(db_session, kind=TransactionKind.expense, eur=2000, category=food, country="FR")
    _tx(db_session, kind=TransactionKind.expense, eur=1000, category=food, country="GB")
    split = analytics.base_vs_trips(db_session, FEB_START, FEB_END)
    assert split["base_eur_minor"] == 3000  # IE is home
    assert split["trips_eur_minor"] == 3000  # FR + GB


def test_spending_by_country(db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=2000, category=food, country="FR")
    _tx(db_session, kind=TransactionKind.expense, eur=5000, category=food, country="IE")
    rows = analytics.spending_by_country(db_session, FEB_START, FEB_END)
    assert rows[0]["country"] == "IE"  # sorted desc
    assert rows[0]["spent_eur_minor"] == 5000


def test_cash_vs_card(db_session) -> None:
    food = _cat(db_session, "food")
    bank = Account(name="OCBC", kind=AccountKind.bank, bank="OCBC", currency="EUR")
    db_session.add(bank)
    db_session.flush()
    _tx(db_session, kind=TransactionKind.expense, eur=1000, category=food)  # cash
    _tx(db_session, kind=TransactionKind.expense, eur=3000, category=food, account=bank)
    split = analytics.cash_vs_card(db_session, FEB_START, FEB_END)
    assert split["cash_eur_minor"] == 1000
    assert split["card_eur_minor"] == 3000


def test_top_merchants(db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=5000, category=food, merchant="Tesco")
    _tx(db_session, kind=TransactionKind.expense, eur=1000, category=food, merchant="Lidl")
    top = analytics.top_merchants(db_session, FEB_START, FEB_END)
    assert top[0]["merchant"] == "Tesco"


# --- budgets & goal ---


def test_copy_last_month(db_session) -> None:
    food = _cat(db_session, "food")
    budget_svc.set_budget(db_session, food.id, date(2027, 1, 1), 10000)
    copied = budget_svc.copy_last_month(db_session, date(2027, 2, 1))
    assert copied == 1
    from app.models.budget import Budget

    feb = db_session.scalar(select(Budget).where(Budget.month == date(2027, 2, 1)))
    assert feb.amount_eur_minor == 10000


def test_emergency_goal_contribute(db_session) -> None:
    goal = budget_svc.get_or_create_emergency_goal(db_session)
    budget_svc.set_target(db_session, goal, 50000)
    budget_svc.contribute(db_session, goal, 1000)
    budget_svc.contribute(db_session, goal, 1500)
    refreshed = budget_svc.get_or_create_emergency_goal(db_session)
    assert refreshed.target_eur_minor == 50000
    assert refreshed.contributed_eur_minor == 2500


# --- API ---


def test_dashboard_endpoint(client, db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=4500, category=food)
    resp = client.get("/dashboard?month=2027-02-01")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"]["spent_eur_minor"] == 4500
    assert any(c["category_name"] == "Food & groceries" for c in body["by_category"])
    assert "emergency" in body


def test_preparation_dashboard_consolidates_months_and_excludes_trip_dates(client, db_session):
    from app.profiles.service import get_active_profile

    profile = get_active_profile(db_session)
    profile.start_date = date(2027, 2, 10)
    profile.end_date = date(2027, 3, 5)
    food = _cat(db_session, "food")
    for on, amount in [(date(2026, 12, 1), 100), (date(2027, 1, 15), 200),
                       (date(2027, 2, 9), 300), (date(2027, 2, 10), 400)]:
        _tx(db_session, kind=TransactionKind.expense, eur=amount, on=on, category=food)
    _tx(db_session, kind=TransactionKind.refund, eur=50, on=date(2027, 1, 20))
    _tx(db_session, kind=TransactionKind.expense, eur=999, on=date(2027, 1, 20),
        excluded=True)
    budget_svc.set_budget(db_session, food.id, date(2027, 2, 1), 10000)

    response = client.get("/dashboard?pre_trip=true")
    assert response.status_code == 200
    data = response.json()
    assert data["preparation"]["expense_count"] == 3
    assert data["preparation"]["refunds_eur_minor"] == 50
    assert data["preparation"]["first_activity"] == "2026-12-01"
    assert data["preparation"]["last_activity"] == "2027-02-09"
    assert data["preparation"]["monthly_spending"] == [
        {"month": "2026-12", "spent_eur_minor": 100},
        {"month": "2027-01", "spent_eur_minor": 150},
        {"month": "2027-02", "spent_eur_minor": 300},
    ]
    assert [e["amount_eur_minor"] for e in data["preparation"]["largest_expenses"]] == [
        300, 200, 100,
    ]
    assert data["total"]["spent_eur_minor"] == 550
    assert sum(c["spent_eur_minor"] for c in data["by_category"]) == 550
    assert all(c["budget_eur_minor"] is None for c in data["by_category"])
    assert sum(w["spent_eur_minor"] for w in data["weekly_trend"]) == 550
    assert sum(c["spent_eur_minor"] for c in data["by_country"]) == 550
    assert data["cash_vs_card"]["cash_eur_minor"] == 550
    assert client.get("/dashboard?month=2027-02-01").json()["total"]["spent_eur_minor"] == 400


def test_preparation_starts_after_previous_trip_and_keeps_profiles_isolated(client, db_session):
    from app.profiles.service import create_profile, get_active_profile

    profile = get_active_profile(db_session)
    profile.start_date = date(2027, 2, 10)
    profile.end_date = date(2027, 3, 5)
    previous = create_profile(db_session, {
        "name": "Previous", "start_date": date(2026, 12, 1), "end_date": date(2027, 1, 15),
    })
    for on in [date(2027, 1, 15), date(2027, 1, 16), date(2027, 2, 9), date(2027, 2, 10)]:
        _tx(db_session, kind=TransactionKind.expense, eur=100, on=on)
    other = _tx(db_session, kind=TransactionKind.expense, eur=999, on=date(2027, 1, 20))
    other.profile_id = previous.id
    db_session.commit()
    assert client.get("/dashboard?pre_trip=true").json()["total"]["spent_eur_minor"] == 200
    previous.end_date = date(2027, 2, 9)
    db_session.commit()
    assert client.get("/dashboard?pre_trip=true").json()["total"]["spent_eur_minor"] == 0
    previous.end_date = date(2027, 2, 15)
    db_session.commit()
    assert client.get("/dashboard?pre_trip=true").json()["total"]["spent_eur_minor"] == 0


def test_preparation_requires_trip_dates(client, db_session):
    from app.profiles.service import get_active_profile

    profile = get_active_profile(db_session)
    profile.start_date = profile.end_date = None
    db_session.commit()
    assert client.get("/dashboard?pre_trip=true").status_code == 422


def test_preparation_insights_handles_gaps_refund_only_months_and_empty_period(db_session):
    assert analytics.preparation_insights(db_session, date(2025, 1, 1), date(2027, 1, 1)) == {
        "first_activity": None, "last_activity": None, "expense_count": 0,
        "refunds_eur_minor": 0, "monthly_spending": [], "largest_expenses": [],
    }
    for amount in range(100, 800, 100):
        _tx(db_session, kind=TransactionKind.expense, eur=amount, on=date(2025, 1, 1))
    _tx(db_session, kind=TransactionKind.refund, eur=300, on=date(2026, 12, 1))
    data = analytics.preparation_insights(db_session, date(2025, 1, 1), date(2027, 1, 1))
    assert data["monthly_spending"] == [
        {"month": "2025-01", "spent_eur_minor": 2800},
        {"month": "2026-12", "spent_eur_minor": -300},
    ]
    assert len(data["largest_expenses"]) == 5
    assert data["largest_expenses"][0]["amount_eur_minor"] == 700
