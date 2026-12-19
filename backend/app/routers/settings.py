"""Settings endpoint: surface the current configuration to the UI.

Read-only for now (values come from environment/defaults). Editable settings
land in a later task; exposing them here lets the Settings page show the watched
folder and reporting setup.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.config import get_settings

router = APIRouter(prefix="/settings", tags=["settings"])


class SettingsOut(BaseModel):
    inbox_dir: str
    home_country: str
    home_timezone: str
    primary_currency: str
    secondary_currency: str


@router.get("", response_model=SettingsOut)
def read_settings() -> SettingsOut:
    s = get_settings()
    return SettingsOut(
        inbox_dir=str(s.inbox_dir),
        home_country=s.home_country,
        home_timezone=s.home_timezone,
        primary_currency=s.primary_currency,
        secondary_currency=s.secondary_currency,
    )
