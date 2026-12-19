"""Trip recommendation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.recommend import service as recommend
from app.recommend.cost_index import CostIndexService
from app.schemas import (
    DestinationOut,
    RecommendLineOut,
    RefreshResultOut,
    TripRecommendOut,
    TripRecommendRequest,
)

router = APIRouter(prefix="/recommend", tags=["recommend"])


@router.post("/trip", response_model=TripRecommendOut)
def recommend_trip(
    payload: TripRecommendRequest, session: Session = Depends(get_session)
) -> TripRecommendOut:
    result = recommend.recommend_trip(
        session,
        country=payload.country,
        city=payload.city,
        trip_days=payload.trip_days,
    )
    data = dict(result.__dict__)
    data["lines"] = [RecommendLineOut(**line.__dict__) for line in result.lines]
    return TripRecommendOut(**data)


@router.get("/destinations", response_model=list[DestinationOut])
def destinations(session: Session = Depends(get_session)) -> list[DestinationOut]:
    svc = CostIndexService(session)
    return [
        DestinationOut(city=city, country=country, label=f"{city} ({country})")
        for city, country, _multiplier in svc.destinations()
    ]


@router.post("/refresh", response_model=RefreshResultOut)
def refresh(session: Session = Depends(get_session)) -> RefreshResultOut:
    allow = get_settings().recommend_allow_network
    added = CostIndexService(session).refresh(allow_network=allow)
    session.commit()
    return RefreshResultOut(added=added)
