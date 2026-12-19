"""Journey-report endpoints: typed preview + binary zip/pdf downloads."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.db import get_session
from app.report import render
from app.report import service as report_svc
from app.report.service import ReportData
from app.schemas import ReportPreviewOut, ReportRequest, ReportScope

router = APIRouter(prefix="/report", tags=["report"])


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "report"


def _filename(data: ReportData, request: ReportRequest, suffix: str) -> str:
    if request.scope == "single_trip" and data.trip_cards:
        label = data.trip_cards[0].name
    else:
        label = data.home_country
    slug = _slugify(label)
    return f"journey-report-{slug}-{data.generated_on.isoformat()}.{suffix}"


@router.get("/preview", response_model=ReportPreviewOut)
def preview(
    scope: ReportScope = "trip",
    start: date | None = None,
    end: date | None = None,
    trip_id: int | None = None,
    session: Session = Depends(get_session),
) -> ReportPreviewOut:
    request = ReportRequest(scope=scope, start=start, end=end, trip_id=trip_id)
    data = report_svc.assemble(session, request, generated_at=datetime.now(UTC))
    return render.build_preview(data)


@router.post("/zip")
def download_zip(
    request: ReportRequest, session: Session = Depends(get_session)
) -> Response:
    data = report_svc.assemble(session, request, generated_at=datetime.now(UTC))
    pdf_bytes = render.build_pdf(data)
    csv_bytes = render.build_csv(session, data.start, data.end)
    json_bytes = render.build_json(data)
    zip_bytes = render.build_zip(pdf_bytes, csv_bytes, json_bytes)
    filename = _filename(data, request, "zip")
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/pdf")
def download_pdf(
    request: ReportRequest, session: Session = Depends(get_session)
) -> Response:
    data = report_svc.assemble(session, request, generated_at=datetime.now(UTC))
    pdf_bytes = render.build_pdf(data)
    filename = _filename(data, request, "pdf")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
