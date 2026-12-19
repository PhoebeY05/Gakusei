"""Country assignment tests: timestamps, date-only, border days, overrides."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.location.service import (
    REVIEW_AMBIGUOUS_COUNTRY,
    apply_assignment,
    assign_country,
    reassign_all,
)
from app.models.account import Account
from app.models.base import TimePrecision, TransactionKind
from app.models.location_period import LocationPeriod
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id

DUBLIN = ZoneInfo("Europe/Dublin")
PARIS = ZoneInfo("Europe/Paris")
UTC = ZoneInfo("UTC")


def _add_paris_trip(
    session: Session,
    start_local: datetime,
    end_local: datetime,
    tz: ZoneInfo = PARIS,
    country: str = "FR",
    name: str = "Paris",
) -> LocationPeriod:
    trip = LocationPeriod(
        profile_id=active_profile_id(session),
        name=name,
        country=country,
        city="Paris",
        timezone=str(tz),
        start_utc=start_local.astimezone(UTC),
        end_utc=end_local.astimezone(UTC),
        is_base=False,
    )
    session.add(trip)
    session.commit()
    return trip


def _cash_eur(session: Session) -> Account:
    return session.scalar(select(Account).where(Account.name == "Cash (EUR)"))


def _mk_tx(
    session: Session,
    *,
    occurred_on: date,
    at_utc: datetime | None = None,
    precision: TimePrecision = TimePrecision.date,
    country_override: str | None = None,
) -> Transaction:
    tx = Transaction(
        profile_id=active_profile_id(session),
        account_id=_cash_eur(session).id,
        kind=TransactionKind.expense,
        amount_minor=500,
        currency="EUR",
        occurred_on=occurred_on,
        occurred_at_utc=at_utc,
        source_timezone="Europe/Paris" if at_utc else None,
        time_precision=precision,
        country=country_override,
        country_is_override=country_override is not None,
        is_manual=True,
        review_reasons=[],
    )
    session.add(tx)
    session.commit()
    return tx


def test_base_only_assigns_home_country(db_session) -> None:
    # Only the seeded Dublin base exists.
    tx = _mk_tx(db_session, occurred_on=date(2027, 1, 20))
    a = assign_country(db_session, tx)
    assert a.country == "IE"
    assert a.ambiguous is False


def test_precise_instant_inside_trip_is_trip_country(db_session) -> None:
    _add_paris_trip(
        db_session,
        datetime(2027, 2, 14, 10, 0, tzinfo=PARIS),
        datetime(2027, 2, 16, 20, 0, tzinfo=PARIS),
    )
    # 15 Feb 12:00 Paris -> inside the trip.
    instant = datetime(2027, 2, 15, 12, 0, tzinfo=PARIS).astimezone(UTC)
    tx = _mk_tx(
        db_session,
        occurred_on=date(2027, 2, 15),
        at_utc=instant,
        precision=TimePrecision.datetime,
    )
    a = assign_country(db_session, tx)
    assert a.country == "FR"
    assert a.ambiguous is False


def test_precise_instant_after_trip_end_is_base(db_session) -> None:
    _add_paris_trip(
        db_session,
        datetime(2027, 2, 14, 10, 0, tzinfo=PARIS),
        datetime(2027, 2, 16, 20, 0, tzinfo=PARIS),
    )
    # 16 Feb 21:00 Paris -> after the trip ended -> back on base (IE).
    instant = datetime(2027, 2, 16, 21, 0, tzinfo=PARIS).astimezone(UTC)
    tx = _mk_tx(
        db_session,
        occurred_on=date(2027, 2, 16),
        at_utc=instant,
        precision=TimePrecision.datetime,
    )
    a = assign_country(db_session, tx)
    assert a.country == "IE"


def test_date_only_fully_inside_trip_unambiguous(db_session) -> None:
    _add_paris_trip(
        db_session,
        datetime(2027, 2, 14, 10, 0, tzinfo=PARIS),
        datetime(2027, 2, 16, 20, 0, tzinfo=PARIS),
    )
    # 15 Feb is entirely within the trip.
    tx = _mk_tx(db_session, occurred_on=date(2027, 2, 15))
    a = assign_country(db_session, tx)
    assert a.country == "FR"
    assert a.ambiguous is False


def test_date_only_departure_day_is_ambiguous(db_session) -> None:
    # Trip starts mid-day 14 Feb; that calendar day spans IE then FR.
    _add_paris_trip(
        db_session,
        datetime(2027, 2, 14, 10, 0, tzinfo=PARIS),
        datetime(2027, 2, 16, 20, 0, tzinfo=PARIS),
    )
    tx = _mk_tx(db_session, occurred_on=date(2027, 2, 14))
    a = assign_country(db_session, tx)
    assert a.ambiguous is True
    assert set(a.day_countries) == {"IE", "FR"}
    # Departure (first) country is used.
    assert a.country == "IE"


def test_date_only_return_day_is_ambiguous(db_session) -> None:
    _add_paris_trip(
        db_session,
        datetime(2027, 2, 14, 10, 0, tzinfo=PARIS),
        datetime(2027, 2, 16, 20, 0, tzinfo=PARIS),
    )
    # 16 Feb spans FR (until 20:00) then IE.
    tx = _mk_tx(db_session, occurred_on=date(2027, 2, 16))
    a = assign_country(db_session, tx)
    assert a.ambiguous is True
    assert set(a.day_countries) == {"IE", "FR"}


def test_apply_sets_review_reason_when_ambiguous(db_session) -> None:
    _add_paris_trip(
        db_session,
        datetime(2027, 2, 14, 10, 0, tzinfo=PARIS),
        datetime(2027, 2, 16, 20, 0, tzinfo=PARIS),
    )
    tx = _mk_tx(db_session, occurred_on=date(2027, 2, 14))
    apply_assignment(tx, assign_country(db_session, tx))
    assert REVIEW_AMBIGUOUS_COUNTRY in tx.review_reasons


def test_override_survives_reassignment(db_session) -> None:
    _add_paris_trip(
        db_session,
        datetime(2027, 2, 14, 10, 0, tzinfo=PARIS),
        datetime(2027, 2, 16, 20, 0, tzinfo=PARIS),
    )
    # User pins this 15 Feb expense to Spain despite the Paris trip.
    tx = _mk_tx(db_session, occurred_on=date(2027, 2, 15), country_override="ES")
    reassign_all(db_session)
    db_session.refresh(tx)
    assert tx.country == "ES"
    assert tx.country_is_override is True


def test_dst_boundary_still_single_country(db_session) -> None:
    # Late March DST change in Europe; a date-only day fully inside the Dublin
    # base must not be flagged ambiguous by the DST transition itself.
    tx = _mk_tx(db_session, occurred_on=date(2027, 3, 28))
    a = assign_country(db_session, tx)
    assert a.country == "IE"
    assert a.ambiguous is False
