"""Trip budget recommendations: blend a destination baseline with user history.

The recommendation is deliberately simple and explainable (no ML):

    baseline_per_day = EU=100 category daily baseline (EUR)
                       * (country_index / 100)
                       * city_multiplier
    history_per_day   = median of the user's past-trip per-category daily EUR
                        spend (non-base LocationPeriod days, SPENDING_KINDS,
                        cached amount_eur_minor)
    w                 = history_days / (history_days + 7)
    blended           = w * history_per_day + (1 - w) * baseline_per_day
    recommended       = round(blended * trip_days)

All figures are integer EUR minor units. ``source`` is ``history+baseline`` when
``w > 0`` (there is past-trip history) else ``baseline``. Given fixed data and a
fixed ``as_of`` the result is deterministic.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.analytics.service import SPENDING_KINDS
from app.models.base import TransactionKind
from app.models.category import Category
from app.models.location_period import LocationPeriod
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id
from app.recommend.cost_index import CATEGORY_SLUGS, CostIndexService

# Blend prior: the baseline weighs as 7 days of history.
_BLEND_PRIOR_DAYS = 7


@dataclass
class RecommendLine:
    category_id: int | None
    category_name: str
    color_token: str
    per_day_eur_minor: int
    recommended_eur_minor: int
    source: str


@dataclass
class TripRecommendation:
    total_eur_minor: int
    trip_days: int
    country: str
    city: str
    index_source: str
    history_days: int
    weight: float
    lines: list[RecommendLine]


def _trip_days(session: Session) -> set[date]:
    """Calendar days covered by a non-base location period (past trips)."""
    days: set[date] = set()
    for p in session.scalars(
        select(LocationPeriod).where(
            LocationPeriod.is_base.is_(False),
            LocationPeriod.profile_id == active_profile_id(session),
        )
    ).all():
        start = p.start_utc.date()
        end = p.end_utc.date() if p.end_utc else start
        cur = start
        while cur < end:
            days.add(cur)
            cur += timedelta(days=1)
    return days


def _history_daily_by_category(
    session: Session, trip_days: set[date]
) -> dict[int, list[int]]:
    """Per-category signed-EUR daily totals across the user's past-trip days.

    Returns ``{category_id: [daily_total, ...]}`` with one entry per trip day
    that had any spend in that category. Used to take the median per category.
    """
    if not trip_days:
        return {}
    rows = session.execute(
        select(
            Transaction.category_id,
            Transaction.occurred_on,
            Transaction.amount_eur_minor,
            Transaction.kind,
        ).where(
            and_(
                Transaction.profile_id == active_profile_id(session),
                Transaction.kind.in_(SPENDING_KINDS),
                Transaction.is_excluded.is_(False),
                Transaction.amount_eur_minor.is_not(None),
                Transaction.category_id.is_not(None),
            )
        )
    ).all()

    per_cat_day: dict[int, dict[date, int]] = {}
    for category_id, occurred_on, eur, kind in rows:
        if occurred_on not in trip_days:
            continue
        delta = -(eur or 0) if kind == TransactionKind.refund else (eur or 0)
        day_map = per_cat_day.setdefault(category_id, {})
        day_map[occurred_on] = day_map.get(occurred_on, 0) + delta

    return {cat: list(day_map.values()) for cat, day_map in per_cat_day.items()}


def _round_minor(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def recommend_trip(
    session: Session,
    *,
    country: str,
    city: str,
    trip_days: int,
    as_of: date | None = None,
) -> TripRecommendation:
    """Recommend a per-category budget for a trip to ``city`` for ``trip_days``."""
    svc = CostIndexService(session)
    index_source = svc.index_source(country)
    multiplier = svc.city_multiplier(city)

    past_trip_days = _trip_days(session)
    history_days = len(past_trip_days)
    history_by_cat = _history_daily_by_category(session, past_trip_days)

    weight = history_days / (history_days + _BLEND_PRIOR_DAYS)

    baseline_per_day = svc.baseline_per_day()

    # Map slug -> Category row for stable ids/names/colours.
    categories = {
        c.slug: c for c in session.scalars(select(Category)).all()
    }

    lines: list[RecommendLine] = []
    total = 0
    for slug in CATEGORY_SLUGS:
        base_day = baseline_per_day.get(slug)
        if base_day is None:
            continue
        resolved = svc.country_index(country, slug)
        baseline = (
            Decimal(base_day)
            * (resolved.index_value / Decimal(100))
            * multiplier
        )

        cat = categories.get(slug)
        history_values = history_by_cat.get(cat.id) if cat else None
        if history_values:
            history_day = Decimal(int(statistics.median(history_values)))
            blended = (
                Decimal(str(weight)) * history_day
                + (Decimal(1) - Decimal(str(weight))) * baseline
            )
            source = "history+baseline" if weight > 0 else "baseline"
        else:
            blended = baseline
            source = "baseline"

        per_day_minor = _round_minor(blended)
        recommended = _round_minor(blended * trip_days)
        total += recommended
        lines.append(
            RecommendLine(
                category_id=cat.id if cat else None,
                category_name=cat.name if cat else slug.title(),
                color_token=cat.color_token if cat else "cat-uncategorised",
                per_day_eur_minor=per_day_minor,
                recommended_eur_minor=recommended,
                source=source,
            )
        )

    return TripRecommendation(
        total_eur_minor=total,
        trip_days=trip_days,
        country=country,
        city=city,
        index_source=index_source,
        history_days=history_days,
        weight=round(weight, 4),
        lines=lines,
    )
