"""Location period (trip) service: validation, CRUD, and reassignment trigger.

Trips may not overlap one another (you can't be in two places at once). A trip
overlapping the base period is fine and expected — the base is the fallback the
trip overrides. After any change, transaction countries are recomputed.
"""

from __future__ import annotations

from datetime import UTC

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.location.service import reassign_all
from app.models.location_period import LocationPeriod
from app.profiles.service import active_profile_id
from app.schemas import LocationPeriodCreate, LocationPeriodUpdate


class ValidationError(Exception):
    """Raised on an invalid period. Maps to HTTP 422."""


def _to_utc(dt):  # noqa: ANN001, ANN201
    """Require tz-aware input and return it as UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        raise ValidationError("Datetimes must be timezone-aware")
    return dt.astimezone(UTC)


def _db_utc(dt):  # noqa: ANN001, ANN201
    """Coerce a possibly-naive DB datetime (SQLite drops tzinfo) to UTC-aware."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _overlaps(
    a_start, a_end, b_start, b_end  # noqa: ANN001
) -> bool:
    """Half-open interval overlap; None end means open-ended (+inf)."""
    a_end_eff = a_end
    b_end_eff = b_end
    if a_end_eff is not None and a_end_eff <= b_start:
        return False
    if b_end_eff is not None and b_end_eff <= a_start:
        return False
    return True


def _check_trip_overlaps(
    session: Session, start, end, exclude_id: int | None  # noqa: ANN001
) -> None:
    trips = session.scalars(
        select(LocationPeriod).where(
            LocationPeriod.is_base.is_(False),
            LocationPeriod.profile_id == active_profile_id(session),
        )
    ).all()
    for other in trips:
        if exclude_id is not None and other.id == exclude_id:
            continue
        if _overlaps(start, end, _db_utc(other.start_utc), _db_utc(other.end_utc)):
            raise ValidationError(
                f"Trip overlaps '{other.name}' "
                f"({other.start_utc.date()}–"
                f"{other.end_utc.date() if other.end_utc else 'open'})"
            )


def create_trip(session: Session, payload: LocationPeriodCreate) -> LocationPeriod:
    start = _to_utc(payload.start_utc)
    end = _to_utc(payload.end_utc)
    if end is not None and end <= start:
        raise ValidationError("End must be after start")
    _check_trip_overlaps(session, start, end, exclude_id=None)

    trip = LocationPeriod(
        profile_id=active_profile_id(session),
        name=payload.name,
        country=payload.country.upper(),
        city=payload.city,
        timezone=payload.timezone,
        start_utc=start,
        end_utc=end,
        is_base=False,
        note=payload.note,
    )
    session.add(trip)
    session.commit()
    session.refresh(trip)
    reassign_all(session)
    return trip


def update_period(
    session: Session, period: LocationPeriod, payload: LocationPeriodUpdate
) -> LocationPeriod:
    data = payload.model_dump(exclude_unset=True)

    new_start = _to_utc(data["start_utc"]) if "start_utc" in data else period.start_utc
    new_end = (
        _to_utc(data["end_utc"]) if "end_utc" in data else period.end_utc
    )
    if new_end is not None and new_end <= new_start:
        raise ValidationError("End must be after start")
    if not period.is_base:
        _check_trip_overlaps(session, new_start, new_end, exclude_id=period.id)

    for field in ("name", "city", "timezone", "note"):
        if field in data:
            setattr(period, field, data[field])
    if "country" in data and data["country"] is not None:
        period.country = data["country"].upper()
    period.start_utc = new_start
    period.end_utc = new_end

    session.commit()
    session.refresh(period)
    reassign_all(session)
    return period


def delete_period(session: Session, period: LocationPeriod) -> None:
    if period.is_base:
        raise ValidationError("The base period cannot be deleted")
    session.delete(period)
    session.commit()
    reassign_all(session)
