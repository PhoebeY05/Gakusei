"""Next-month plans combining base-country costs, commitments and scheduled trips."""

from collections import Counter, defaultdict
from datetime import UTC, date, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.analytics.service import SPENDING_KINDS, month_bounds
from app.fx.service import FxService
from app.models.base import TransactionKind
from app.models.category import Category
from app.models.location_period import LocationPeriod
from app.models.recurring import Frequency, OccurrenceStatus, RecurringOccurrence, RecurringTemplate
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id, get_active_profile
from app.recommend.cost_index import CostIndexService
from app.recommend.service import _round_minor, recommend_trip
from app.recurring.service import _monthly_due_dates, _weekly_due_dates


def plan_month(session, month: date, *, as_of: date | None = None):
    today = as_of or date.today()
    start, end = month_bounds(month)
    pid = active_profile_id(session)
    profile = get_active_profile(session)
    categories = session.scalars(select(Category).where(Category.is_archived.is_(False))).all()
    uncategorised = next((c.id for c in categories if c.slug == "uncategorised"), None)
    periods = session.scalars(select(LocationPeriod).where(LocationPeriod.profile_id == pid)).all()

    def covers(period, day):
        zone = ZoneInfo(period.timezone)

        def local(value):
            return (
                value.replace(tzinfo=UTC).astimezone(zone)
                if value.tzinfo is None
                else value.astimezone(zone)
            )

        first = local(period.start_utc).date()
        last = local(period.end_utc).date() if period.end_utc else None
        return first <= day and (last is None or day < last)

    def trip_on(day):
        choices = [p for p in periods if not p.is_base and covers(p, day)]
        return max(choices, key=lambda p: (p.start_utc, p.id)) if choices else None

    days = [start + timedelta(days=i) for i in range((end - start).days)]
    trip_counts = Counter(p.id for day in days if (p := trip_on(day)))
    base_days = len(days) - sum(trip_counts.values())
    # Use the same cost-index formula as trip planning, but base history only.
    index = CostIndexService(session)
    baselines = index.baseline_per_day()
    base = next(
        (
            p
            for p in sorted(periods, key=lambda p: p.start_utc, reverse=True)
            if p.is_base and covers(p, start)
        ),
        None,
    )
    country = base.country if base else profile.home_country
    city = (base.city or "") if base else ""
    history_start = today - timedelta(days=90)
    linked = set(
        session.scalars(
            select(RecurringOccurrence.transaction_id).where(
                RecurringOccurrence.profile_id == pid,
                RecurringOccurrence.transaction_id.is_not(None),
            )
        ).all()
    )
    transactions = session.scalars(
        select(Transaction).where(
            Transaction.profile_id == pid,
            Transaction.kind.in_(SPENDING_KINDS),
            Transaction.is_excluded.is_(False),
            Transaction.occurred_on >= history_start,
            Transaction.occurred_on < today,
            Transaction.amount_eur_minor.is_not(None),
        )
    ).all()
    sums = defaultdict(int)
    first_seen = {}
    for tx in transactions:
        if trip_on(tx.occurred_on) or (tx.country and tx.country != country):
            continue
        cat = tx.category_id or uncategorised
        first_seen[cat] = min(first_seen.get(cat, tx.occurred_on), tx.occurred_on)
        if tx.id not in linked:
            sums[cat] += (-1 if tx.kind == TransactionKind.refund else 1) * tx.amount_eur_minor
    recurring = defaultdict(int)
    templates = session.scalars(
        select(RecurringTemplate).where(
            RecurringTemplate.profile_id == pid, RecurringTemplate.is_active.is_(True)
        )
    ).all()
    occurrences = {
        (o.template_id, o.due_date): o
        for o in session.scalars(
            select(RecurringOccurrence).where(RecurringOccurrence.profile_id == pid)
        ).all()
    }
    fx = FxService(session)
    for template in templates:
        due_dates = (
            _monthly_due_dates if template.frequency == Frequency.monthly else _weekly_due_dates
        )(template, end - timedelta(days=1))
        for due in due_dates:
            if not start <= due < end:
                continue
            occurrence = occurrences.get((template.id, due))
            if occurrence and occurrence.status in (
                OccurrenceStatus.skipped,
                OccurrenceStatus.missed,
            ):
                continue
            amount = occurrence.amount_minor if occurrence else template.amount_minor
            currency = occurrence.currency if occurrence else template.currency
            converted, _ = fx.convert(amount, currency, "EUR", today, allow_network=False)
            recurring[template.category_id or uncategorised] += converted
    trips = []
    trip_amounts = defaultdict(int)
    for trip_id, count in trip_counts.items():
        period = next(p for p in periods if p.id == trip_id)
        recommendation = recommend_trip(
            session, country=period.country, city=period.city or "", trip_days=count, as_of=today
        )
        lines = []
        for line in recommendation.lines:
            trip_amounts[line.category_id] += line.recommended_eur_minor
            lines.append({"category_id": line.category_id, "amount": line.recommended_eur_minor})
        trips.append(
            {
                "id": trip_id,
                "name": period.name,
                "country": period.country,
                "days": count,
                "amount": recommendation.total_eur_minor,
                "lines": lines,
            }
        )
    rows = []
    for cat in categories:
        if cat.group != "spending" and cat.slug != "uncategorised":
            continue
        fixed = recurring[cat.id]
        if cat.id in first_seen:
            observed_days = sum(
                1
                for i in range((today - first_seen[cat.id]).days)
                if not trip_on(first_seen[cat.id] + timedelta(days=i))
            )
            variable = max(0, round(sums[cat.id] / max(observed_days, 1) * base_days))
            # Unmatched historical commitments must not be added a second time.
            base_amount = (
                max(0, variable - fixed)
                if not any(t.id in linked and t.category_id == cat.id for t in transactions)
                else variable
            )
            source = "history"
        elif fixed:
            base_amount = 0
            source = "recurring"
        else:
            daily = (
                Decimal(baselines.get(cat.slug, 0))
                * index.country_index(country, cat.slug, allow_network=False).index_value
                / Decimal(100)
                * index.city_multiplier(city)
            )
            base_amount = _round_minor(daily * base_days)
            source = "country baseline" if cat.slug in baselines else "manual"
        travel = trip_amounts[cat.id]
        rows.append(
            {
                "id": cat.id,
                "name": cat.name,
                "slug": cat.slug,
                "color_token": cat.color_token,
                "prediction": base_amount + fixed + travel,
                "base": base_amount,
                "recurring": fixed,
                "trips": travel,
                "source": source,
            }
        )
    return {
        "month": start.isoformat(),
        "country": country,
        "city": city,
        "base_days": base_days,
        "trip_days": sum(trip_counts.values()),
        "rows": rows,
        "trips": trips,
    }
