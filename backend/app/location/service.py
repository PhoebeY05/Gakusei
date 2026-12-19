"""Country assignment from location periods.

Rules (see docs/PLAN.md):
- A transaction with a precise instant (time_precision == datetime) gets the
  country of the trip period covering that instant, else the base period, else
  the configured home country.
- A date-only transaction looks at every period that overlaps that calendar day
  (in the period's own timezone). If they all agree on a country, it is used
  with no review. If the day spans two countries (a travel day), the departure
  country is used and the row is flagged ``ambiguous_country`` for review.
- A country read from the statement is kept separately. If it disagrees with the
  assigned country, the row is flagged ``statement_country_mismatch``.
- A user override (country_is_override) is never changed by reassignment.

Trips take precedence over the base when both cover the same instant.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.location_period import LocationPeriod
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id, get_active_profile

REVIEW_AMBIGUOUS_COUNTRY = "ambiguous_country"
REVIEW_STATEMENT_MISMATCH = "statement_country_mismatch"


@dataclass(frozen=True)
class CountryAssignment:
    country: str | None
    ambiguous: bool  # day spanned >1 country (date-only case)
    # Countries the day touched, in chronological order (date-only case).
    day_countries: tuple[str, ...] = ()


def _as_utc(dt: datetime | None) -> datetime | None:
    """Coerce a possibly-naive DB datetime to UTC-aware.

    SQLite does not persist tzinfo, so stored UTC instants come back naive. We
    treat a naive value as already being UTC.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _covers_instant(period: LocationPeriod, instant: datetime) -> bool:
    start = _as_utc(period.start_utc)
    end = _as_utc(period.end_utc)
    if instant < start:
        return False
    if end is not None and instant >= end:
        return False
    return True


def _home_country(session: Session) -> str:
    profile = get_active_profile(session)
    return profile.home_country if profile else get_settings().home_country


def _home_timezone(session: Session) -> str:
    profile = get_active_profile(session)
    return profile.home_timezone if profile else get_settings().home_timezone


def _periods(session: Session) -> list[LocationPeriod]:
    return list(
        session.scalars(
            select(LocationPeriod).where(
                LocationPeriod.profile_id == active_profile_id(session)
            )
        ).all()
    )


def _country_at_instant(
    periods: list[LocationPeriod], instant: datetime, home_country: str
) -> str:
    # Trips (non-base) win over the base period when both cover the instant.
    covering = [p for p in periods if _covers_instant(p, instant)]
    trips = [p for p in covering if not p.is_base]
    if trips:
        # Most recently started trip wins if several overlap.
        return max(trips, key=lambda p: _as_utc(p.start_utc)).country
    base = [p for p in covering if p.is_base]
    if base:
        return max(base, key=lambda p: _as_utc(p.start_utc)).country
    return home_country


def assign_country(
    session: Session, tx: Transaction, *, home_country: str | None = None
) -> CountryAssignment:
    """Compute the country for a transaction from current location periods."""
    home = home_country or _home_country(session)
    periods = _periods(session)

    if tx.time_precision.value == "datetime" and tx.occurred_at_utc is not None:
        instant = tx.occurred_at_utc
        if instant.tzinfo is None:
            instant = instant.replace(tzinfo=UTC)
        country = _country_at_instant(periods, instant, home)
        return CountryAssignment(country=country, ambiguous=False)

    # Date-only: sample the country across the calendar day. Evaluate at the
    # start and end of the day in each relevant timezone; collect distinct
    # countries in chronological order. We sample every period's timezone plus
    # the home timezone so a border crossing at any wall-clock boundary shows up.
    day = tx.occurred_on
    samples = _day_samples(periods, day, home, _home_timezone(session))
    ordered: list[str] = []
    for _instant, country in samples:
        if not ordered or ordered[-1] != country:
            ordered.append(country)
    distinct = list(dict.fromkeys(ordered))

    if len(distinct) <= 1:
        return CountryAssignment(
            country=distinct[0] if distinct else home,
            ambiguous=False,
            day_countries=tuple(distinct),
        )

    # Day spans more than one country: use the departure (first) country and
    # mark ambiguous so the user confirms in the review inbox.
    return CountryAssignment(
        country=ordered[0],
        ambiguous=True,
        day_countries=tuple(distinct),
    )


def _day_samples(
    periods: list[LocationPeriod], day: date, home: str, home_timezone: str
) -> list[tuple[datetime, str]]:
    """Country at a sequence of instants across the calendar day.

    Samples the day boundaries and each period transition that falls inside the
    day, so a crossing is detected regardless of when in the day it happens.
    """
    zones = {p.timezone for p in periods} | {home_timezone}

    instants: set[datetime] = set()
    for tzname in zones:
        tz = ZoneInfo(tzname)
        start_local = datetime.combine(day, time.min, tzinfo=tz)
        end_local = datetime.combine(day, time.max, tzinfo=tz)
        instants.add(start_local.astimezone(UTC))
        instants.add(end_local.astimezone(UTC))

    # Add period edges that land within the day's widest UTC span.
    lo = min(instants)
    hi = max(instants)
    for p in periods:
        for edge in (_as_utc(p.start_utc), _as_utc(p.end_utc)):
            if edge is not None and lo <= edge <= hi:
                # Sample just after a transition so the new country registers.
                instants.add(edge)
                instants.add(edge + timedelta(seconds=1))

    ordered_instants = sorted(instants)
    return [(i, _country_at_instant(periods, i, home)) for i in ordered_instants]


def apply_assignment(tx: Transaction, assignment: CountryAssignment) -> None:
    """Write an assignment onto a transaction, managing review reasons.

    Respects a user override: if country_is_override is set, the country is left
    alone, but statement-mismatch review is still evaluated against it.
    """
    reasons = [
        r
        for r in tx.review_reasons
        if r not in (REVIEW_AMBIGUOUS_COUNTRY, REVIEW_STATEMENT_MISMATCH)
    ]

    if not tx.country_is_override:
        tx.country = assignment.country
        if assignment.ambiguous:
            reasons.append(REVIEW_AMBIGUOUS_COUNTRY)

    if (
        tx.statement_country
        and tx.country
        and tx.statement_country != tx.country
    ):
        reasons.append(REVIEW_STATEMENT_MISMATCH)

    tx.review_reasons = reasons


def reassign_all(session: Session) -> int:
    """Recompute country for transactions after a location change.

    Non-override rows get a fresh assignment. Override rows keep their fixed
    country but have statement-mismatch review re-evaluated against it. Returns
    the number of non-override rows reassigned.
    """
    rows = list(
        session.scalars(
            select(Transaction).where(
                Transaction.profile_id == active_profile_id(session)
            )
        ).all()
    )
    changed = 0
    for tx in rows:
        if tx.country_is_override:
            apply_assignment(tx, CountryAssignment(country=tx.country, ambiguous=False))
            continue
        apply_assignment(tx, assign_country(session, tx))
        changed += 1
    session.commit()
    return changed
