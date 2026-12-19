"""FX endpoints: backfill cached values and look up a rate."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_session
from app.fx.enrich import backfill_missing
from app.fx.service import FxService, RateUnavailableError

router = APIRouter(prefix="/fx", tags=["fx"])


class BackfillResult(BaseModel):
    updated: int


class RateOut(BaseModel):
    base: str
    quote: str
    rate: str
    rate_date: date
    source: str


@router.post("/backfill", response_model=BackfillResult)
def backfill(session: Session = Depends(get_session)) -> BackfillResult:
    """Fill reporting values for any transactions still missing them."""
    count = backfill_missing(session)
    return BackfillResult(updated=count)


@router.get("/rate", response_model=RateOut)
def get_rate(
    base: str,
    quote: str,
    on: date,
    session: Session = Depends(get_session),
) -> RateOut:
    fx = FxService(session)
    try:
        resolved = fx.resolve_rate(base.upper(), quote.upper(), on)
    except RateUnavailableError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return RateOut(
        base=resolved.base,
        quote=resolved.quote,
        rate=str(resolved.rate),
        rate_date=resolved.rate_date,
        source=resolved.source.value,
    )
