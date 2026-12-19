"""Location period (trips) endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.location.service import reassign_all
from app.models.location_period import LocationPeriod
from app.profiles.service import active_profile_id
from app.schemas import (
    LocationPeriodCreate,
    LocationPeriodOut,
    LocationPeriodUpdate,
)
from app.services import locations as svc

router = APIRouter(prefix="/locations", tags=["locations"])


def _get_or_404(session: Session, period_id: int) -> LocationPeriod:
    period = session.get(LocationPeriod, period_id)
    if period is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Location period not found")
    return period


@router.get("", response_model=list[LocationPeriodOut])
def list_periods(session: Session = Depends(get_session)) -> list[LocationPeriod]:
    return list(
        session.scalars(
            select(LocationPeriod)
            .where(LocationPeriod.profile_id == active_profile_id(session))
            .order_by(LocationPeriod.start_utc)
        ).all()
    )


@router.post("", response_model=LocationPeriodOut, status_code=status.HTTP_201_CREATED)
def create_trip(
    payload: LocationPeriodCreate, session: Session = Depends(get_session)
) -> LocationPeriod:
    try:
        return svc.create_trip(session, payload)
    except svc.ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.patch("/{period_id}", response_model=LocationPeriodOut)
def update_period(
    period_id: int,
    payload: LocationPeriodUpdate,
    session: Session = Depends(get_session),
) -> LocationPeriod:
    period = _get_or_404(session, period_id)
    try:
        return svc.update_period(session, period, payload)
    except svc.ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.delete("/{period_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_period(
    period_id: int, session: Session = Depends(get_session)
) -> None:
    period = _get_or_404(session, period_id)
    try:
        svc.delete_period(session, period)
    except svc.ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.post("/reassign", status_code=status.HTTP_200_OK)
def reassign(session: Session = Depends(get_session)) -> dict[str, int]:
    return {"reassigned": reassign_all(session)}
