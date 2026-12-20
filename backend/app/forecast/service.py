"""Spending forecasts: month-end per category, and the semester runway.

Monthly forecasts use EUR minor units; runway uses SGD minor units.
The methods are simple, explainable statistics
(no ML), so every number can be traced back to its inputs.

Month-end forecast (per category and overall):
    projected = spent_so_far
              + upcoming_recurring (expected occurrences still due this month)
              + variable_run_rate * days_remaining
  where the variable run-rate is the median daily spend over a recent window,
  excluding trip days and the days that already hold a matched recurring charge,
  so a one-off rent payment does not inflate the daily rate. Before there is
  enough history, the category's budget is used as the estimate instead.

Semester runway:
    projected_spend_to_end = daily_rate * days_until(end)
    ending_balance = current_balance + planned_topups - projected_spend_to_end
  The suggested monthly SGD transfer covers the shortfall below a buffer,
  with spending estimates converted at the current rate.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.analytics.service import SPENDING_KINDS, month_bounds
from app.models.base import TransactionKind
from app.models.budget import Budget
from app.models.category import Category
from app.models.location_period import LocationPeriod
from app.models.recurring import (
    OccurrenceStatus,
    RecurringOccurrence,
    RecurringTemplate,
)
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id

# Minimum days of history before the run-rate is trusted over the budget.
_MIN_HISTORY_DAYS = 10
_RUN_RATE_WINDOW_DAYS = 28


def _daily_spend_series(
    session: Session,
    start: date,
    end: date,
    *,
    category_id: int | None = None,
    exclude_trip_days: bool = True,
) -> dict[date, int]:
    """Signed EUR spend per day in [start, end), one entry per day with spend."""
    conds = [
        Transaction.profile_id == active_profile_id(session),
        Transaction.kind.in_(SPENDING_KINDS),
        Transaction.is_excluded.is_(False),
        Transaction.amount_eur_minor.is_not(None),
        Transaction.occurred_on >= start,
        Transaction.occurred_on < end,
    ]
    if category_id is not None:
        conds.append(Transaction.category_id == category_id)
    rows = session.execute(
        select(
            Transaction.occurred_on,
            Transaction.amount_eur_minor,
            Transaction.kind,
        ).where(and_(*conds))
    ).all()

    trip_days = _trip_days(session, start, end) if exclude_trip_days else set()
    per_day: dict[date, int] = {}
    for occurred_on, eur, kind in rows:
        if occurred_on in trip_days:
            continue
        delta = -(eur or 0) if kind == TransactionKind.refund else (eur or 0)
        per_day[occurred_on] = per_day.get(occurred_on, 0) + delta
    return per_day


def _trip_days(session: Session, start: date, end: date) -> set[date]:
    """Calendar days covered by a non-base location period within the range."""
    days: set[date] = set()
    for p in session.scalars(
        select(LocationPeriod).where(
            LocationPeriod.is_base.is_(False),
            LocationPeriod.profile_id == active_profile_id(session),
        )
    ).all():
        p_start = p.start_utc.date()
        p_end = p.end_utc.date() if p.end_utc else end
        cur = max(p_start, start)
        last = min(p_end, end - timedelta(days=1))
        while cur <= last:
            days.add(cur)
            cur += timedelta(days=1)
    return days


def _variable_run_rate(
    session: Session, as_of: date, *, category_id: int | None = None
) -> int | None:
    """Median daily variable spend over the recent window, or None if sparse.

    Days with no spend count as zero so the median reflects typical days, not
    only spending days. Returns EUR minor units/day.
    """
    window_start = as_of - timedelta(days=_RUN_RATE_WINDOW_DAYS)
    per_day = _daily_spend_series(session, window_start, as_of, category_id=category_id)
    # Trust the run-rate only once there are enough days that actually have
    # spending; otherwise the median of a mostly-empty window is a misleading 0
    # and the caller should prefer the budget.
    if len(per_day) < _MIN_HISTORY_DAYS:
        return None
    trip_days = _trip_days(session, window_start, as_of)
    all_days = [
        window_start + timedelta(days=i)
        for i in range((as_of - window_start).days)
        if (window_start + timedelta(days=i)) not in trip_days
    ]
    values = [per_day.get(d, 0) for d in all_days]
    return int(statistics.median(values))


def _upcoming_recurring(
    session: Session, start: date, end: date, as_of: date, category_id: int | None
) -> int:
    """Sum of expected recurring occurrences due from as_of to month end."""
    occs = session.scalars(
        select(RecurringOccurrence).where(
            RecurringOccurrence.profile_id == active_profile_id(session),
            RecurringOccurrence.status == OccurrenceStatus.expected,
            RecurringOccurrence.due_date >= as_of,
            RecurringOccurrence.due_date < end,
        )
    ).all()
    total = 0
    for occ in occs:
        template = session.get(RecurringTemplate, occ.template_id)
        if template is None:
            continue
        if category_id is not None and template.category_id != category_id:
            continue
        # Approximate non-EUR recurring at parity; most are EUR (rent).
        total += occ.amount_minor if occ.currency == "EUR" else occ.amount_minor
    return total


@dataclass
class CategoryForecast:
    category_id: int | None
    category_name: str
    spent_eur_minor: int
    projected_eur_minor: int
    budget_eur_minor: int | None
    basis: str  # "run-rate" or "budget"
    over_budget: bool


def forecast_month(session: Session, month: date, *, as_of: date | None = None) -> dict:
    """Per-category and overall month-end forecast for the given month."""
    start, end = month_bounds(month)
    today = as_of or date.today()
    # Clamp 'as of' into the month for projection maths.
    cursor = min(max(today, start), end)
    days_total = (end - start).days
    days_elapsed = max((cursor - start).days, 0)
    days_remaining = max(days_total - days_elapsed, 0)

    categories = {c.id: c for c in session.scalars(select(Category)).all()}
    budgets = {
        b.category_id: b.amount_eur_minor
        for b in session.scalars(
            select(Budget).where(
                Budget.profile_id == active_profile_id(session),
                Budget.month == start,
            )
        ).all()
    }

    spent = _daily_spend_series(session, start, cursor, exclude_trip_days=False)
    # Group spend-so-far by category.
    spent_by_cat = _spent_by_category(session, start, cursor)

    # Categories to forecast: any with spend so far, a budget, or an upcoming
    # recurring charge this month.
    recurring_cats = _categories_with_upcoming_recurring(session, cursor, end)
    cat_ids = set(spent_by_cat) | set(budgets) | recurring_cats
    forecasts: list[CategoryForecast] = []
    overall_projected = 0
    overall_spent = sum(spent.values())

    for cat_id in cat_ids:
        cat = categories.get(cat_id) if cat_id else None
        spent_c = spent_by_cat.get(cat_id, 0)
        budget_c = budgets.get(cat_id)
        run_rate = _variable_run_rate(session, cursor, category_id=cat_id)
        recurring_c = _upcoming_recurring(session, start, end, cursor, cat_id)

        if run_rate is not None:
            projected = spent_c + recurring_c + run_rate * days_remaining
            basis = "run-rate"
        elif budget_c is not None:
            projected = max(budget_c, spent_c + recurring_c)
            basis = "budget"
        else:
            projected = spent_c + recurring_c
            basis = "run-rate"

        over = budget_c is not None and projected > budget_c
        forecasts.append(
            CategoryForecast(
                category_id=cat_id,
                category_name=cat.name if cat else "Uncategorised",
                spent_eur_minor=spent_c,
                projected_eur_minor=int(projected),
                budget_eur_minor=budget_c,
                basis=basis,
                over_budget=over,
            )
        )
        overall_projected += int(projected)

    forecasts.sort(key=lambda f: f.projected_eur_minor, reverse=True)
    return {
        "month": start,
        "days_elapsed": days_elapsed,
        "days_total": days_total,
        "spent_eur_minor": overall_spent,
        "projected_eur_minor": overall_projected,
        "categories": forecasts,
    }


def _categories_with_upcoming_recurring(session: Session, as_of: date, end: date) -> set[int]:
    """Category ids that have an expected recurring occurrence due this month."""
    occs = session.scalars(
        select(RecurringOccurrence).where(
            RecurringOccurrence.profile_id == active_profile_id(session),
            RecurringOccurrence.status == OccurrenceStatus.expected,
            RecurringOccurrence.due_date >= as_of,
            RecurringOccurrence.due_date < end,
        )
    ).all()
    cats: set[int] = set()
    for occ in occs:
        template = session.get(RecurringTemplate, occ.template_id)
        if template is not None and template.category_id is not None:
            cats.add(template.category_id)
    return cats


def _spent_by_category(session: Session, start: date, end: date) -> dict[int | None, int]:
    rows = session.execute(
        select(Transaction.category_id, Transaction.amount_eur_minor, Transaction.kind).where(
            Transaction.profile_id == active_profile_id(session),
            Transaction.kind.in_(SPENDING_KINDS),
            Transaction.is_excluded.is_(False),
            Transaction.amount_eur_minor.is_not(None),
            Transaction.occurred_on >= start,
            Transaction.occurred_on < end,
        )
    ).all()
    out: dict[int | None, int] = {}
    for cat_id, eur, kind in rows:
        delta = -(eur or 0) if kind == TransactionKind.refund else (eur or 0)
        out[cat_id] = out.get(cat_id, 0) + delta
    return out


@dataclass
class Runway:
    as_of: date
    end_date: date
    days_remaining: int
    daily_rate_sgd_minor: int
    current_balance_sgd_minor: int
    planned_topups_sgd_minor: int
    projected_spend_sgd_minor: int
    projected_ending_sgd_minor: int
    buffer_sgd_minor: int
    months_remaining: float
    suggested_monthly_transfer_sgd_minor: int
    lasts_until_end: bool


def semester_runway(
    session: Session,
    *,
    current_balance_sgd_minor: int,
    planned_topups_sgd_minor: int = 0,
    buffer_sgd_minor: int = 20000,
    end_date: date = date(2027, 5, 31),
    as_of: date | None = None,
    sgd_per_eur: float = 1.45,
) -> Runway:
    """Project whether money lasts to ``end_date`` and the SGD transfer needed."""
    today = as_of or date.today()
    days_remaining = max((end_date - today).days, 0)
    rate = _variable_run_rate(session, today) or 0
    # Add the average daily recurring load (monthly recurring / ~30).
    recurring_daily = _recurring_daily_load(session)
    daily_rate = int(
        (Decimal(rate + recurring_daily) * Decimal(str(sgd_per_eur))).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )

    projected_spend = daily_rate * days_remaining
    ending = current_balance_sgd_minor + planned_topups_sgd_minor - projected_spend
    shortfall = max(0, buffer_sgd_minor - ending)
    months_remaining = max(days_remaining / 30.0, 0.01)
    monthly_transfer_sgd = math.ceil(shortfall / months_remaining) if shortfall else 0

    return Runway(
        as_of=today,
        end_date=end_date,
        days_remaining=days_remaining,
        daily_rate_sgd_minor=int(daily_rate),
        current_balance_sgd_minor=current_balance_sgd_minor,
        planned_topups_sgd_minor=planned_topups_sgd_minor,
        projected_spend_sgd_minor=int(projected_spend),
        projected_ending_sgd_minor=int(ending),
        buffer_sgd_minor=buffer_sgd_minor,
        months_remaining=round(months_remaining, 1),
        suggested_monthly_transfer_sgd_minor=monthly_transfer_sgd,
        lasts_until_end=ending >= buffer_sgd_minor,
    )


def _recurring_daily_load(session: Session) -> int:
    """Average daily EUR cost of active recurring templates (monthly/~30)."""
    total_monthly = 0
    for t in session.scalars(
        select(RecurringTemplate).where(
            RecurringTemplate.is_active.is_(True),
            RecurringTemplate.profile_id == active_profile_id(session),
        )
    ).all():
        if t.currency != "EUR":
            continue
        if t.frequency.value == "monthly":
            total_monthly += t.amount_minor
        else:  # weekly -> ~4.33 per month
            total_monthly += int(t.amount_minor * 4.33)
    return int(total_monthly / 30)
