"""Expose the editable settings of the active trip profile."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_session
from app.profiles.service import get_active_profile
from app.schemas import SettingsOut

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
def read_settings(session: Session = Depends(get_session)) -> SettingsOut:
    profile = get_active_profile(session)
    if profile is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "No active trip profile"
        )
    return SettingsOut.model_validate(profile)
