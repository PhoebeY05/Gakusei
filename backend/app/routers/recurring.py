"""Recurring expense endpoints: templates, occurrences, confirm/miss."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.recurring import (
    Frequency,
    OccurrenceStatus,
    RecurringOccurrence,
    RecurringTemplate,
)
from app.profiles.service import active_profile_id
from app.recurring.service import (
    confirm_paid,
    generate_occurrences,
    mark_missed,
    match_all,
)
from app.schemas import (
    RecurringOccurrenceOut,
    RecurringTemplateCreate,
    RecurringTemplateOut,
    RecurringTemplateWithOccurrences,
)

router = APIRouter(prefix="/recurring", tags=["recurring"])


def _occ_out(session: Session, template_id: int) -> list[RecurringOccurrenceOut]:
    occs = session.scalars(
        select(RecurringOccurrence)
        .where(
            RecurringOccurrence.template_id == template_id,
            RecurringOccurrence.profile_id == active_profile_id(session),
        )
        .order_by(RecurringOccurrence.due_date)
    ).all()
    return [RecurringOccurrenceOut.model_validate(o) for o in occs]


@router.get("", response_model=list[RecurringTemplateWithOccurrences])
def list_templates(
    session: Session = Depends(get_session),
) -> list[RecurringTemplateWithOccurrences]:
    templates = session.scalars(
        select(RecurringTemplate)
        .where(RecurringTemplate.profile_id == active_profile_id(session))
        .order_by(RecurringTemplate.name)
    ).all()
    out = []
    for t in templates:
        base = RecurringTemplateOut.model_validate(t).model_dump()
        out.append(
            RecurringTemplateWithOccurrences(
                **base, occurrences=_occ_out(session, t.id)
            )
        )
    return out


@router.post(
    "", response_model=RecurringTemplateWithOccurrences, status_code=status.HTTP_201_CREATED
)
def create_template(
    payload: RecurringTemplateCreate, session: Session = Depends(get_session)
) -> RecurringTemplateWithOccurrences:
    if payload.end_date and payload.end_date < payload.start_date:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "End date is before start date"
        )
    template = RecurringTemplate(
        profile_id=active_profile_id(session),
        name=payload.name,
        amount_minor=payload.amount_minor,
        currency=payload.currency.upper(),
        category_id=payload.category_id,
        account_id=payload.account_id,
        frequency=Frequency(payload.frequency),
        day_of_period=payload.day_of_period,
        start_date=payload.start_date,
        end_date=payload.end_date,
        amount_tolerance_minor=payload.amount_tolerance_minor,
        grace_days=payload.grace_days,
        note=payload.note,
    )
    session.add(template)
    session.flush()
    generate_occurrences(session, template)
    session.commit()
    match_all(session)
    base = RecurringTemplateOut.model_validate(template).model_dump()
    return RecurringTemplateWithOccurrences(
        **base, occurrences=_occ_out(session, template.id)
    )


@router.put("/{template_id}", response_model=RecurringTemplateWithOccurrences)
def update_template(
    template_id: int,
    payload: RecurringTemplateCreate,
    session: Session = Depends(get_session),
) -> RecurringTemplateWithOccurrences:
    template = session.get(RecurringTemplate, template_id)
    if template is None or template.profile_id != active_profile_id(session):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found")
    if payload.end_date and payload.end_date < payload.start_date:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "End date is before start date"
        )
    valid_day = (
        1 <= payload.day_of_period <= 31
        if payload.frequency == "monthly"
        else 0 <= payload.day_of_period <= 6
    )
    if not valid_day:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Invalid day for this frequency"
        )
    for key, value in payload.model_dump().items():
        setattr(template, key, value)
    template.currency = payload.currency.upper()
    template.frequency = Frequency(payload.frequency)
    # Rebuild only pending payments. Settled history and transaction links stay intact.
    pending = session.scalars(
        select(RecurringOccurrence).where(
            RecurringOccurrence.template_id == template.id,
            RecurringOccurrence.status == OccurrenceStatus.expected,
        )
    ).all()
    for occurrence in pending:
        session.delete(occurrence)
    session.flush()
    generate_occurrences(session, template)
    session.commit()
    match_all(session)
    base = RecurringTemplateOut.model_validate(template).model_dump()
    return RecurringTemplateWithOccurrences(
        **base, occurrences=_occ_out(session, template.id)
    )


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(
    template_id: int, session: Session = Depends(get_session)
) -> None:
    template = session.get(RecurringTemplate, template_id)
    if template is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found")
    session.delete(template)
    session.commit()


def _get_occ(session: Session, occ_id: int) -> RecurringOccurrence:
    occ = session.get(RecurringOccurrence, occ_id)
    if occ is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Occurrence not found")
    return occ


@router.post("/occurrences/{occ_id}/paid", response_model=RecurringOccurrenceOut)
def occurrence_paid(
    occ_id: int, session: Session = Depends(get_session)
) -> RecurringOccurrence:
    occ = _get_occ(session, occ_id)
    confirm_paid(session, occ)
    return occ


@router.post("/occurrences/{occ_id}/missed", response_model=RecurringOccurrenceOut)
def occurrence_missed(
    occ_id: int, session: Session = Depends(get_session)
) -> RecurringOccurrence:
    occ = _get_occ(session, occ_id)
    mark_missed(session, occ)
    return occ
