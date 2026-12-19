"""Journey-report assembly: read-only aggregates reusing analytics helpers.

Everything here reads existing tables and NEVER writes or commits. Totals are
built by calling the same ``app.analytics.service`` helpers the dashboard uses,
so a report reconciles with the live dashboard for the same window. Money is
integer minor units (EUR primary, SGD alongside); refunds net against expenses
via the shared signed-EUR/SGD pattern.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from app.analytics import service as analytics
from app.analytics.service import _spending_filter, month_bounds
from app.config import get_settings
from app.models.base import TransactionKind
from app.models.budget import Budget, SavingsGoal
from app.models.category import Category
from app.models.location_period import LocationPeriod
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id, get_active_profile
from app.schemas import ReportRequest


@dataclass
class TripCardData:
    name: str
    country: str
    city: str | None
    start: date
    end: date
    days: int
    total_eur_minor: int
    total_sgd_minor: int
    lines: list[analytics.CategorySpend]


@dataclass
class ReportData:
    # Window (end exclusive) and the resolved single-trip id when applicable.
    start: date
    end: date
    trip_id: int | None
    generated_on: date
    # Profile
    home_country: str
    primary_currency: str
    secondary_currency: str
    # Totals
    total: dict
    by_category: list[analytics.CategorySpend]
    base_vs_trips: dict
    by_country: list[dict]
    cash_vs_card: dict
    income_eur_minor: int
    income_sgd_minor: int
    transfers_excluded_eur_minor: int
    emergency_name: str
    emergency_category_id: int | None
    emergency_target_eur_minor: int
    emergency_contributed_eur_minor: int
    emergency_id: int
    # Trip cards
    trip_cards: list[TripCardData]
    # Highlights
    monthly_spend: list[dict]
    biggest_expenses: list[dict]
    top_merchants: list[dict]
    busiest_days: list[dict]
    most_expensive_trip: dict | None
    least_expensive_trip: dict | None
    # Budget vs actual
    budget_vs_actual: list[dict]
    # Coverage
    date_span_start: date | None
    date_span_end: date | None
    transaction_count: int
    unreviewed_count: int
    # Convenience: the non-base trips overlapping the window.
    trips: list[LocationPeriod] = field(default_factory=list)


def _tx_date_bounds(session: Session) -> tuple[date | None, date | None]:
    row = session.execute(
        select(func.min(Transaction.occurred_on), func.max(Transaction.occurred_on))
        .where(Transaction.profile_id == active_profile_id(session))
    ).one()
    return row[0], row[1]


def _trip_window(period: LocationPeriod, max_occurred: date | None) -> tuple[date, date]:
    start = period.start_utc.date()
    if period.end_utc is not None:
        end_inclusive = period.end_utc.date()
    elif max_occurred is not None:
        end_inclusive = max_occurred
    else:
        end_inclusive = start
    return start, end_inclusive + timedelta(days=1)


def resolve_window(
    session: Session, request: ReportRequest
) -> tuple[date, date, int | None]:
    """Resolve (start, end-exclusive, trip_id|None) for the requested scope."""
    if request.scope == "single_trip":
        period = session.get(LocationPeriod, request.trip_id) if request.trip_id else None
        if period is None:
            period = session.scalar(
                select(LocationPeriod).where(
                    LocationPeriod.is_base.is_(False),
                    LocationPeriod.profile_id == active_profile_id(session),
                )
            )
        if period is None:
            today = date.today()
            return today, today, None
        _, max_occurred = _tx_date_bounds(session)
        start, end = _trip_window(period, max_occurred)
        return start, end, period.id
    if request.scope == "range":
        start = request.start or date.today()
        end = request.end or (start + timedelta(days=1))
        return start, end, None
    # whole-trip: span of all transactions, end exclusive.
    min_d, max_d = _tx_date_bounds(session)
    if min_d is None or max_d is None:
        today = date.today()
        return today, today, None
    return min_d, max_d + timedelta(days=1), None


def _income_filter(session: Session):
    return and_(
        Transaction.profile_id == active_profile_id(session),
        Transaction.kind == TransactionKind.income,
        Transaction.is_excluded.is_(False),
        Transaction.amount_eur_minor.is_not(None),
    )


def _income_sums(session: Session, start: date, end: date) -> tuple[int, int]:
    row = session.execute(
        select(
            func.sum(Transaction.amount_eur_minor),
            func.sum(Transaction.amount_sgd_minor),
        )
        .where(_income_filter(session))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
    ).one()
    return int(row[0] or 0), int(row[1] or 0)


def _transfers_excluded_eur(session: Session, start: date, end: date) -> int:
    row = session.execute(
        select(func.sum(Transaction.amount_eur_minor))
        .where(
            Transaction.profile_id == active_profile_id(session),
            Transaction.kind == TransactionKind.transfer,
            Transaction.amount_eur_minor.is_not(None),
        )
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
    ).one()
    return int(row[0] or 0)


def _biggest_expenses(session: Session, start: date, end: date, limit: int = 5) -> list[dict]:
    rows = session.execute(
        select(
            Transaction.occurred_on,
            Transaction.merchant,
            Transaction.category_id,
            Transaction.amount_eur_minor,
            Transaction.amount_sgd_minor,
        )
        .where(Transaction.profile_id == active_profile_id(session))
        .where(Transaction.kind == TransactionKind.expense)
        .where(Transaction.is_excluded.is_(False))
        .where(Transaction.amount_eur_minor.is_not(None))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
        .order_by(Transaction.amount_eur_minor.desc())
        .limit(limit)
    ).all()
    categories = {c.id: c for c in session.scalars(select(Category)).all()}
    out: list[dict] = []
    for occurred_on, merchant, category_id, eur, sgd in rows:
        cat = categories.get(category_id) if category_id else None
        out.append(
            {
                "occurred_on": occurred_on,
                "merchant": merchant,
                "category_name": cat.name if cat else "Uncategorised",
                "amount_eur_minor": int(eur or 0),
                "amount_sgd_minor": int(sgd or 0),
            }
        )
    return out


def _busiest_days(session: Session, start: date, end: date, limit: int = 5) -> list[dict]:
    signed = func.sum(
        case(
            (Transaction.kind == TransactionKind.refund, -Transaction.amount_eur_minor),
            else_=Transaction.amount_eur_minor,
        )
    )
    rows = session.execute(
        select(Transaction.occurred_on, signed.label("eur"))
        .where(_spending_filter(session))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
        .group_by(Transaction.occurred_on)
        .order_by(signed.desc())
        .limit(limit)
    ).all()
    return [
        {"day": occurred_on, "spent_eur_minor": int(eur or 0)}
        for occurred_on, eur in rows
    ]


def _months_in_window(start: date, end: date) -> list[date]:
    """First-of-month dates whose month overlaps [start, end)."""
    months: list[date] = []
    cur = start.replace(day=1)
    last = (end - timedelta(days=1)).replace(day=1) if end > start else start.replace(day=1)
    while cur <= last:
        months.append(cur)
        _, cur = month_bounds(cur)
    return months


def _trip_card(session: Session, period: LocationPeriod) -> TripCardData:
    _, max_occurred = _tx_date_bounds(session)
    start, end = _trip_window(period, max_occurred)
    total = analytics.month_total(session, start, end)
    lines = analytics.spending_by_category(session, start, end)
    return TripCardData(
        name=period.name,
        country=period.country,
        city=period.city,
        start=start,
        end=end - timedelta(days=1),
        days=(end - start).days,
        total_eur_minor=total["spent_eur_minor"],
        total_sgd_minor=total["spent_sgd_minor"],
        lines=lines,
    )


def assemble(
    session: Session, request: ReportRequest, *, generated_at: datetime | None = None
) -> ReportData:
    """Build the full read-only ReportData for the requested scope."""
    generated_at = generated_at or datetime.now(UTC)
    settings = get_settings()
    profile = get_active_profile(session)
    home_country = profile.home_country if profile else settings.home_country
    primary_currency = profile.primary_currency if profile else settings.primary_currency
    secondary_currency = (
        profile.secondary_currency if profile else settings.secondary_currency
    )
    start, end, trip_id = resolve_window(session, request)

    total = analytics.month_total(session, start, end)
    by_category = analytics.spending_by_category(session, start, end)
    base_vs = analytics.base_vs_trips(session, start, end)
    by_country = analytics.spending_by_country(session, start, end)
    cash_card = analytics.cash_vs_card(session, start, end)
    top_merch = analytics.top_merchants(session, start, end)

    income_eur, income_sgd = _income_sums(session, start, end)
    transfers_excluded = _transfers_excluded_eur(session, start, end)
    # Read-only: fetch the emergency goal if present; never create it here.
    goal = session.scalar(
        select(SavingsGoal).where(
            SavingsGoal.profile_id == active_profile_id(session),
            SavingsGoal.name == "Emergency fund",
        )
    )
    emergency_cat = session.scalar(
        select(Category).where(Category.slug == "emergency")
    )

    # Monthly spend + budget-vs-actual across the window's months.
    monthly_spend: list[dict] = []
    budget_vs_actual: list[dict] = []
    for m_start in _months_in_window(start, end):
        m_s, m_e = month_bounds(m_start)
        # Clamp to the report window so partial months count only in-window spend.
        w_s = max(m_s, start)
        w_e = min(m_e, end)
        m_total = analytics.month_total(session, w_s, w_e)
        monthly_spend.append(
            {"month": m_start, "spent_eur_minor": m_total["spent_eur_minor"]}
        )
        spend_rows = {
            r.category_id: r for r in analytics.spending_by_category(session, w_s, w_e)
        }
        categories = {c.id: c for c in session.scalars(select(Category)).all()}
        for b in session.scalars(
            select(Budget).where(
                Budget.profile_id == active_profile_id(session),
                Budget.month == m_start,
            )
        ).all():
            spend = spend_rows.get(b.category_id)
            cat = categories.get(b.category_id)
            budget_vs_actual.append(
                {
                    "month": m_start,
                    "category_id": b.category_id,
                    "category_name": cat.name if cat else "Uncategorised",
                    "budget_eur_minor": b.amount_eur_minor,
                    "spent_eur_minor": spend.spent_eur_minor if spend else 0,
                }
            )

    # Per-trip cards for every non-base trip overlapping the window.
    trips = [
        p
        for p in session.scalars(
            select(LocationPeriod)
            .where(
                LocationPeriod.is_base.is_(False),
                LocationPeriod.profile_id == active_profile_id(session),
            )
            .order_by(LocationPeriod.start_utc)
        ).all()
        if p.start_utc.date() < end
    ]
    if trip_id is not None:
        trips = [p for p in trips if p.id == trip_id]
    trip_cards = [_trip_card(session, p) for p in trips]

    most_expensive_trip = None
    least_expensive_trip = None
    if trip_cards:
        most = max(trip_cards, key=lambda c: c.total_eur_minor)
        least = min(trip_cards, key=lambda c: c.total_eur_minor)
        most_expensive_trip = {"name": most.name, "total_eur_minor": most.total_eur_minor}
        least_expensive_trip = {
            "name": least.name,
            "total_eur_minor": least.total_eur_minor,
        }

    biggest = _biggest_expenses(session, start, end)
    busiest = _busiest_days(session, start, end)

    count = session.scalar(
        select(func.count(Transaction.id)).where(
            Transaction.profile_id == active_profile_id(session),
            Transaction.occurred_on >= start,
            Transaction.occurred_on < end,
        )
    )
    unreviewed = session.scalar(
        select(func.count(Transaction.id))
        .where(Transaction.profile_id == active_profile_id(session))
        .where(Transaction.is_reviewed.is_(False))
        .where(Transaction.occurred_on >= start, Transaction.occurred_on < end)
    )
    span_start, span_end = _tx_date_bounds(session)

    return ReportData(
        start=start,
        end=end,
        trip_id=trip_id,
        generated_on=generated_at.date(),
        home_country=home_country,
        primary_currency=primary_currency,
        secondary_currency=secondary_currency,
        total=total,
        by_category=by_category,
        base_vs_trips=base_vs,
        by_country=by_country,
        cash_vs_card=cash_card,
        income_eur_minor=income_eur,
        income_sgd_minor=income_sgd,
        transfers_excluded_eur_minor=transfers_excluded,
        emergency_name=goal.name if goal else "Emergency fund",
        emergency_category_id=(
            goal.category_id if goal else (emergency_cat.id if emergency_cat else None)
        ),
        emergency_target_eur_minor=goal.target_eur_minor if goal else 0,
        emergency_contributed_eur_minor=goal.contributed_eur_minor if goal else 0,
        emergency_id=goal.id if goal else 0,
        trip_cards=trip_cards,
        monthly_spend=monthly_spend,
        biggest_expenses=biggest,
        top_merchants=top_merch,
        busiest_days=busiest,
        most_expensive_trip=most_expensive_trip,
        least_expensive_trip=least_expensive_trip,
        budget_vs_actual=budget_vs_actual,
        date_span_start=span_start,
        date_span_end=span_end,
        transaction_count=int(count or 0),
        unreviewed_count=int(unreviewed or 0),
        trips=trips,
    )
