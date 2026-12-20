"""Trip-profile listing, editing, and activation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_session
from app.profiles import service
from app.schemas import ProfileCreate, ProfileOut, ProfileUpdate
from app.startup import restart_watcher

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("", response_model=list[ProfileOut])
def list_profiles(session: Session = Depends(get_session)) -> list[ProfileOut]:
    return [ProfileOut.model_validate(profile) for profile in service.list_profiles(session)]


@router.get("/active", response_model=ProfileOut)
def get_active_profile(session: Session = Depends(get_session)) -> ProfileOut:
    profile = service.get_active_profile(session)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active trip profile")
    return ProfileOut.model_validate(profile)


@router.post("", response_model=ProfileOut, status_code=status.HTTP_201_CREATED)
def create_profile(
    payload: ProfileCreate, session: Session = Depends(get_session)
) -> ProfileOut:
    try:
        profile = service.create_profile(
            session, payload.model_dump(exclude_unset=True)
        )
    except service.ProfileError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return ProfileOut.model_validate(profile)


@router.patch("/{profile_id}", response_model=ProfileOut)
def update_profile(
    profile_id: int,
    payload: ProfileUpdate,
    session: Session = Depends(get_session),
) -> ProfileOut:
    current = service.get_profile(session, profile_id)
    if current is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"Profile {profile_id} does not exist"
        )
    previous_inbox = current.inbox_dir
    try:
        profile = service.update_profile(
            session, profile_id, payload.model_dump(exclude_unset=True)
        )
    except service.ProfileError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    if profile.is_active and profile.inbox_dir != previous_inbox:
        restart_watcher()
    return ProfileOut.model_validate(profile)


@router.post("/{profile_id}/activate", response_model=ProfileOut)
def activate_profile(
    profile_id: int, session: Session = Depends(get_session)
) -> ProfileOut:
    current = service.get_active_profile(session)
    try:
        profile = service.set_active(session, profile_id)
    except service.ProfileError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    if current is None or current.id != profile.id:
        restart_watcher()
    return ProfileOut.model_validate(profile)
