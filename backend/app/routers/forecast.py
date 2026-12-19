"""Forecast and runway endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.forecast import service as forecast
from app.fx.service import FxService, RateUnavailableError
from app.schemas import (
    CategoryForecastOut,
    ForecastOut,
    RunwayOut,
    RunwayRequest,
)

router = APIRouter(tags=["forecast"])


@router.get("/forecast", response_model=ForecastOut)
def month_forecast(
    month: date | None = None, session: Session = Depends(get_session)
) -> ForecastOut:
    target = (month or date.today()).replace(day=1)
    result = forecast.forecast_month(session, target)
    return ForecastOut(
        month=result["month"],
        days_elapsed=result["days_elapsed"],
        days_total=result["days_total"],
        spent_eur_minor=result["spent_eur_minor"],
        projected_eur_minor=result["projected_eur_minor"],
        categories=[CategoryForecastOut(**c.__dict__) for c in result["categories"]],
    )


@router.post("/runway", response_model=RunwayOut)
def runway(
    payload: RunwayRequest, session: Session = Depends(get_session)
) -> RunwayOut:
    # Current EUR->SGD rate for the suggested transfer; fall back to a sane
    # default offline.
    sgd_per_eur = 1.45
    try:
        resolved = FxService(session).resolve_rate(
            "EUR", "SGD", date.today(), allow_network=False
        )
        sgd_per_eur = float(resolved.rate)
    except RateUnavailableError:
        pass

    r = forecast.semester_runway(
        session,
        current_balance_eur_minor=payload.current_balance_eur_minor,
        planned_topups_eur_minor=payload.planned_topups_eur_minor,
        buffer_eur_minor=payload.buffer_eur_minor,
        end_date=payload.end_date,
        sgd_per_eur=sgd_per_eur,
    )
    return RunwayOut(**r.__dict__)
