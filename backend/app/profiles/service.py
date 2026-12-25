"""Trip-profile resolver and CRUD.

Exactly one ``TripProfile`` row is active at a time. ``active_profile_id`` is the
single authoritative resolver used by every per-profile service and by the
background watcher (which runs with no request context), so no per-profile code
has to thread a profile id through its call signature: it reads the active
profile from the session.

Per-profile reads filter by ``profile_id == active_profile_id(session)`` and
creates stamp that same id. Switching the active profile therefore switches the
whole data scope the rest of the app sees.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.trip_profile import TripProfile


class ProfileError(Exception):
    """Raised on an invalid profile operation (missing profile, no active)."""


def get_active_profile(session: Session) -> TripProfile | None:
    """Return the single active profile, or None if none is active yet."""
    return session.scalar(
        select(TripProfile).where(TripProfile.is_active.is_(True))
    )


def active_profile_id(session: Session) -> int:
    """Return the id of the active profile.

    This is the authoritative scope resolver. A fresh DB always has a seeded,
    activated profile (see app.seed.seed_all), so a missing active profile is a
    programming error rather than an expected state.
    """
    profile = get_active_profile(session)
    if profile is None:
        raise ProfileError("No active trip profile")
    return profile.id


def list_profiles(session: Session) -> list[TripProfile]:
    return list(
        session.scalars(select(TripProfile).order_by(TripProfile.id)).all()
    )


def get_profile(session: Session, profile_id: int) -> TripProfile | None:
    return session.get(TripProfile, profile_id)


def _defaults() -> dict[str, Any]:
    settings = get_settings()
    return {
        "inbox_dir": str(settings.inbox_dir),
        "home_country": settings.home_country,
        "home_timezone": settings.home_timezone,
        "primary_currency": settings.primary_currency,
        "secondary_currency": settings.secondary_currency,
    }


def create_profile(
    session: Session, data: dict[str, Any], *, activate: bool = False
) -> TripProfile:
    """Create a profile, falling back to env defaults for unset fields.

    ``data`` must include ``name``; the home base and currencies default to the
    configured settings when omitted. When ``activate`` is true the new profile
    becomes the active one.
    """
    fields = _defaults()
    fields.update({k: v for k, v in data.items() if v is not None})
    _validate_dates(fields.get("start_date"), fields.get("end_date"))
    fields["name"] = str(fields.get("name", "")).strip()
    if not fields["name"]:
        raise ProfileError("A profile needs a name")
    if fields.get("inbox_dir") is not None:
        inbox_dir = str(fields["inbox_dir"]).strip()
        if not inbox_dir:
            raise ProfileError("Watched folder cannot be blank")
        fields["inbox_dir"] = inbox_dir
    profile = TripProfile(
        name=fields["name"],
        start_date=fields.get("start_date"),
        end_date=fields.get("end_date"),
        inbox_dir=fields.get("inbox_dir"),
        home_country=fields["home_country"],
        home_timezone=fields["home_timezone"],
        primary_currency=fields["primary_currency"],
        secondary_currency=fields["secondary_currency"],
        is_active=False,
    )
    session.add(profile)
    session.flush()
    if activate:
        set_active(session, profile.id)
    session.commit()
    session.refresh(profile)
    return profile


_EDITABLE_FIELDS = (
    "name",
    "start_date",
    "end_date",
    "inbox_dir",
    "home_country",
    "home_timezone",
    "primary_currency",
    "secondary_currency",
)


def _validate_dates(start: Any, end: Any) -> None:
    if (start is None) != (end is None):
        raise ProfileError("Choose both a start and end date, or leave both empty")
    if start is not None and end < start:
        raise ProfileError("End date must be on or after start date")


def update_profile(
    session: Session, profile_id: int, data: dict[str, Any]
) -> TripProfile:
    profile = session.get(TripProfile, profile_id)
    if profile is None:
        raise ProfileError(f"Profile {profile_id} does not exist")
    _validate_dates(
        data.get("start_date", profile.start_date),
        data.get("end_date", profile.end_date),
    )
    for field in _EDITABLE_FIELDS:
        if field in data:
            value = data[field]
            if field in ("inbox_dir", "start_date", "end_date") and value is None:
                setattr(profile, field, None)
            elif value is not None:
                value = value.strip() if field == "name" else value
                if field == "name" and not value:
                    raise ProfileError("A profile needs a name")
                if field == "inbox_dir" and not value.strip():
                    raise ProfileError("Watched folder cannot be blank")
                setattr(profile, field, value)
    session.commit()
    session.refresh(profile)
    return profile


def set_active(session: Session, profile_id: int) -> TripProfile:
    """Make ``profile_id`` the only active profile."""
    profile = session.get(TripProfile, profile_id)
    if profile is None:
        raise ProfileError(f"Profile {profile_id} does not exist")
    for other in session.scalars(
        select(TripProfile).where(TripProfile.is_active.is_(True))
    ).all():
        if other.id != profile_id:
            other.is_active = False
    profile.is_active = True
    session.commit()
    session.refresh(profile)
    return profile


def preparation_bounds(session: Session) -> tuple[date, date]:
    """Active profile's preparation interval, excluding all preceding trip dates."""
    profile = get_active_profile(session)
    if profile is None or profile.start_date is None:
        raise ProfileError("Set trip dates to view preparation expenses")
    previous_ends = session.scalars(
        select(TripProfile.end_date).where(
            TripProfile.id != profile.id,
            TripProfile.start_date <= profile.start_date,
            TripProfile.end_date.is_not(None),
        )
    ).all()
    previous_end = max(previous_ends, default=None)
    # Overlapping or adjacent trips have an empty preparation interval.
    if previous_end is None:
        start = date.min
    elif previous_end >= profile.start_date:
        start = profile.start_date
    else:
        start = previous_end + timedelta(days=1)
    return start, profile.start_date
