"""Trip-profile isolation tests.

Prove that:
- profiles can be created and switched, with exactly one active;
- per-profile data created under profile A is invisible under profile B;
- the same statement imports independently into two profiles (per-profile
  sha256 file-dedupe and per-profile transaction dedupe_key);
- fx_rates and cost_indices stay SHARED across profiles (no profile_id);
- analytics, forecast, runway and report all scope to the active profile.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select

from app.analytics import service as analytics
from app.forecast import service as forecast
from app.importing.registry import default_parsers
from app.importing.service import ImportService
from app.models.account import Account
from app.models.base import TransactionKind
from app.models.category import Category
from app.models.cost_index import CostIndex
from app.models.fx_rate import FxRate
from app.models.import_file import ImportStatus
from app.models.transaction import Transaction
from app.profiles import service as profiles
from app.report import service as report_svc
from app.schemas import ReportRequest
from tests.fixtures.youtrip_pdf import single_txn_pdf

FEB_START = date(2027, 2, 1)
FEB_END = date(2027, 3, 1)


def _cash_eur(session) -> Account:
    return session.scalar(select(Account).where(Account.name == "Cash (EUR)"))


def _cat(session, slug) -> Category:
    return session.scalar(select(Category).where(Category.slug == slug))


def _add_expense(session, *, eur, on=date(2027, 2, 10)) -> Transaction:
    tx = Transaction(
        profile_id=profiles.active_profile_id(session),
        account_id=_cash_eur(session).id,
        kind=TransactionKind.expense,
        amount_minor=eur,
        currency="EUR",
        amount_eur_minor=eur,
        amount_sgd_minor=eur * 2,
        occurred_on=on,
        category_id=_cat(session, "food").id,
        country="IE",
        is_manual=True,
        review_reasons=[],
    )
    session.add(tx)
    session.flush()
    return tx


# --- Create / switch ---


def test_fresh_db_has_one_active_profile(db_session) -> None:
    all_profiles = profiles.list_profiles(db_session)
    assert len(all_profiles) == 1
    assert all_profiles[0].is_active is True
    assert profiles.active_profile_id(db_session) == all_profiles[0].id


def test_create_and_switch_keeps_single_active(db_session) -> None:
    first = profiles.get_active_profile(db_session)
    second = profiles.create_profile(db_session, {"name": "Lisbon 2028"})
    # Creating without activate leaves the first active.
    assert profiles.active_profile_id(db_session) == first.id
    assert second.is_active is False

    profiles.set_active(db_session, second.id)
    assert profiles.active_profile_id(db_session) == second.id
    active = [p for p in profiles.list_profiles(db_session) if p.is_active]
    assert len(active) == 1
    assert active[0].id == second.id


def test_create_profile_uses_env_defaults(db_session) -> None:
    p = profiles.create_profile(db_session, {"name": "Defaults"})
    assert p.home_country == "IE"
    assert p.primary_currency == "EUR"
    assert p.secondary_currency == "SGD"


# --- Data isolation ---


def test_transactions_are_invisible_across_profiles(db_session) -> None:
    _add_expense(db_session, eur=5000)
    assert analytics.month_total(db_session, FEB_START, FEB_END)["spent_eur_minor"] == 5000

    other = profiles.create_profile(db_session, {"name": "Other"})
    profiles.set_active(db_session, other.id)
    # Profile B sees none of A's spending.
    assert analytics.month_total(db_session, FEB_START, FEB_END)["spent_eur_minor"] == 0

    # Spending created under B does not leak back to A.
    _add_expense(db_session, eur=1200)
    assert analytics.month_total(db_session, FEB_START, FEB_END)["spent_eur_minor"] == 1200
    first = profiles.list_profiles(db_session)[0]
    profiles.set_active(db_session, first.id)
    assert analytics.month_total(db_session, FEB_START, FEB_END)["spent_eur_minor"] == 5000


def test_budgets_and_goals_are_per_profile(db_session) -> None:
    from app.analytics import budgets as budget_svc

    food = _cat(db_session, "food")
    budget_svc.set_budget(db_session, food.id, FEB_START, 20000)
    goal_a = budget_svc.get_or_create_emergency_goal(db_session)
    budget_svc.set_target(db_session, goal_a, 100000)

    other = profiles.create_profile(db_session, {"name": "Other"})
    profiles.set_active(db_session, other.id)
    # A fresh profile has no budget and a fresh (zero-target) emergency goal.
    rows = analytics.spending_by_category(db_session, FEB_START, FEB_END)
    assert all(r.budget_eur_minor is None for r in rows)
    goal_b = budget_svc.get_or_create_emergency_goal(db_session)
    assert goal_b.id != goal_a.id
    assert goal_b.target_eur_minor == 0


# --- Independent per-profile import of the same statement ---


def test_same_statement_imports_independently_per_profile(db_session) -> None:
    data = single_txn_pdf()
    svc = ImportService(db_session, default_parsers())

    first = svc.import_bytes("YouTrip_SGD.pdf", data)
    assert first.status == ImportStatus.imported
    assert first.rows_imported == 1
    # Re-importing into the SAME profile is a duplicate (per-profile sha256).
    again = svc.import_bytes("YouTrip_SGD.pdf", data)
    assert again.status == ImportStatus.duplicate

    other = profiles.create_profile(db_session, {"name": "Other"})
    profiles.set_active(db_session, other.id)
    # The identical bytes import fresh into profile B (not a duplicate).
    in_b = ImportService(db_session, default_parsers()).import_bytes(
        "YouTrip_SGD.pdf", data
    )
    assert in_b.status == ImportStatus.imported
    assert in_b.rows_imported == 1

    # Each profile sees exactly one imported transaction.
    b_id = profiles.active_profile_id(db_session)
    a_id = profiles.list_profiles(db_session)[0].id
    count_b = db_session.scalar(
        select(func.count(Transaction.id)).where(Transaction.profile_id == b_id)
    )
    count_a = db_session.scalar(
        select(func.count(Transaction.id)).where(Transaction.profile_id == a_id)
    )
    assert count_a == 1
    assert count_b == 1


# --- fx_rates and cost_indices stay shared ---


def test_fx_rates_and_cost_indices_are_shared(db_session) -> None:
    # The seeded cost-index snapshot exists and is visible regardless of profile.
    before = db_session.scalar(select(func.count(CostIndex.id)))
    assert before > 0

    other = profiles.create_profile(db_session, {"name": "Other"})
    profiles.set_active(db_session, other.id)
    after = db_session.scalar(select(func.count(CostIndex.id)))
    assert after == before  # no re-seeding, shared rows

    # fx_rates / cost_indices carry no profile_id column at all.
    assert not hasattr(FxRate, "profile_id")
    assert not hasattr(CostIndex, "profile_id")


# --- Analytics / forecast / runway / report scope to the active profile ---


def test_forecast_and_runway_scope_to_active_profile(db_session) -> None:
    for day in range(1, 21):
        _add_expense(db_session, eur=1000, on=date(2027, 2, day))
    result = forecast.forecast_month(db_session, FEB_START, as_of=date(2027, 2, 20))
    # Spend-so-far counts [start, cursor); day 20 (the cursor) is not yet in.
    assert result["spent_eur_minor"] == 19000
    runway_a = forecast.semester_runway(
        db_session,
        current_balance_eur_minor=500000,
        as_of=date(2027, 2, 20),
        end_date=date(2027, 5, 31),
    )

    other = profiles.create_profile(db_session, {"name": "Other"})
    profiles.set_active(db_session, other.id)
    empty = forecast.forecast_month(db_session, FEB_START, as_of=date(2027, 2, 20))
    assert empty["spent_eur_minor"] == 0
    runway_b = forecast.semester_runway(
        db_session,
        current_balance_eur_minor=500000,
        as_of=date(2027, 2, 20),
        end_date=date(2027, 5, 31),
    )
    # With no spending history, B's projected spend is zero (A's is not).
    assert runway_b.projected_spend_eur_minor == 0
    assert runway_a.projected_spend_eur_minor > 0


def test_report_scopes_to_active_profile(db_session) -> None:
    _add_expense(db_session, eur=4500)
    data_a = report_svc.assemble(db_session, ReportRequest(scope="trip"))
    assert data_a.total["spent_eur_minor"] == 4500
    assert data_a.transaction_count == 1

    other = profiles.create_profile(db_session, {"name": "Other"})
    profiles.set_active(db_session, other.id)
    data_b = report_svc.assemble(db_session, ReportRequest(scope="trip"))
    assert data_b.total["spent_eur_minor"] == 0
    assert data_b.transaction_count == 0
