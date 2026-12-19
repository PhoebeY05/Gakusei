"""Import endpoints: upload a statement/cash file and list import history."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.importing.registry import default_parsers
from app.importing.service import ImportService
from app.models.import_file import ImportFile
from app.profiles.service import active_profile_id
from app.schemas import ImportFileOut, ImportResultOut

router = APIRouter(prefix="/imports", tags=["imports"])


@router.post("", response_model=ImportResultOut)
async def upload_file(
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> ImportResultOut:
    data = await file.read()
    service = ImportService(session, default_parsers())
    result = service.import_bytes(file.filename or "upload", data)
    return ImportResultOut(**result.__dict__)


@router.get("", response_model=list[ImportFileOut])
def list_imports(session: Session = Depends(get_session)) -> list[ImportFile]:
    return list(
        session.scalars(
            select(ImportFile)
            .where(ImportFile.profile_id == active_profile_id(session))
            .order_by(ImportFile.created_at.desc())
        ).all()
    )
