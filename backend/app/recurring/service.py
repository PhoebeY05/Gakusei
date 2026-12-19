"""Recurring expense logic: generate occurrences, match them, flag overdue.

- ``generate_occurrences`` materialises one occurrence per due date in the
  template's date range (idempotent: existing due dates are kept).
- ``match_occurrence`` / ``match_all`` link an occurrence to a real transaction
  (imported or manual) within the amount tolerance and grace window, marking it
  matched and tagging the transaction so it is not double-counted.
- ``flag_overdue`` surfaces occurrences whose grace window has passed with no
  match, adding the ``unmatched_recurring`` review reason path (handled via a
  dedicated review feed, since an occurrence is not a Transaction).
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import TransactionKind
from app.models.recurring import (
    Frequency,
    OccurrenceStatus,
    RecurringOccurrence,
    RecurringTemplate,
)
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id

REVIEW_UNMATCHED_RECURRING = "unmatched_recurring"


@dataclass(frozen=True)
class _DueDate:
    due: date


def _monthly_due_dates(template: RecurringTemplate, until: date) -> list[date]:
    dates: list[date] = []
    year, month = template.start_date.year, template.start_date.month
    end = template.end_date or until
    while date(year, month, 1) <= end:
        # Clamp the day to the month's length (e.g. day 31 -> 30/28).
        dom = min(template.day_of_period, calendar.monthrange(year, month)[1])
        due = date(year, month, dom)
        if template.start_date <= due <= end:
            dates.append(due)
        month += 1
        if month > 12:
            month, year = 1, year + 1
    return dates


def _weekly_due_dates(template: RecurringTemplate, until: date) -> list[date]:
    end = template.end_date or until
    # First occurrence on/after start_date with the right weekday.
    delta = (template.day_of_period - template.start_date.weekday()) % 7
    cur = template.start_date + timedelta(days=delta)
    dates: list[date] = []
    while cur <= end:
        dates.append(cur)
        cur += timedelta(days=7)
    return dates


def generate_occurrences(
    session: Session, template: RecurringTemplate, *, until: date | None = None
) -> list[RecurringOccurrence]:
    """Create any missing occurrences for the template. Idempotent."""
    horizon = until or (template.end_date or date.today())
    if template.frequency == Frequency.monthly:
        due_dates = _monthly_due_dates(template, horizon)
    else:
        due_dates = _weekly_due_dates(template, horizon)

    existing = {
        o.due_date
        for o in session.scalars(
            select(RecurringOccurrence).where(
                RecurringOccurrence.template_id == template.id
            )
        ).all()
    }
    created: list[RecurringOccurrence] = []
    for due in due_dates:
        if due in existing:
            continue
        occ = RecurringOccurrence(
            profile_id=template.profile_id,
            template_id=template.id,
            due_date=due,
            amount_minor=template.amount_minor,
            currency=template.currency,
            status=OccurrenceStatus.expected,
        )
        session.add(occ)
        created.append(occ)
    session.flush()
    return created


def _candidate_transactions(
    session: Session, template: RecurringTemplate, occ: RecurringOccurrence
) -> list[Transaction]:
    lo = occ.due_date - timedelta(days=template.grace_days)
    hi = occ.due_date + timedelta(days=template.grace_days)
    stmt = select(Transaction).where(
        Transaction.profile_id == active_profile_id(session),
        Transaction.occurred_on >= lo,
        Transaction.occurred_on <= hi,
        Transaction.currency == occ.currency,
        Transaction.kind.in_([TransactionKind.expense, TransactionKind.refund]),
    )
    if template.account_id is not None:
        stmt = stmt.where(Transaction.account_id == template.account_id)
    return list(session.scalars(stmt).all())


def match_all(session: Session) -> int:
    """Link expected occurrences to matching transactions. Returns match count.

    A transaction already linked to another occurrence is not reused.
    """
    linked = 0
    profile_id = active_profile_id(session)
    used_tx = {
        o.transaction_id
        for o in session.scalars(
            select(RecurringOccurrence).where(
                RecurringOccurrence.profile_id == profile_id,
                RecurringOccurrence.transaction_id.is_not(None),
            )
        ).all()
    }
    occurrences = session.scalars(
        select(RecurringOccurrence).where(
            RecurringOccurrence.profile_id == profile_id,
            RecurringOccurrence.status == OccurrenceStatus.expected,
        )
    ).all()
    for occ in occurrences:
        template = session.get(RecurringTemplate, occ.template_id)
        if template is None:
            continue
        best: Transaction | None = None
        best_gap = None
        for tx in _candidate_transactions(session, template, occ):
            if tx.id in used_tx:
                continue
            if abs(tx.amount_minor - occ.amount_minor) > template.amount_tolerance_minor:
                continue
            gap = abs((tx.occurred_on - occ.due_date).days)
            if best is None or gap < best_gap:
                best, best_gap = tx, gap
        if best is not None:
            occ.status = OccurrenceStatus.matched
            occ.transaction_id = best.id
            used_tx.add(best.id)
            linked += 1
    session.commit()
    return linked


def flag_overdue(session: Session, *, as_of: date | None = None) -> list[RecurringOccurrence]:
    """Return expected occurrences whose grace window has passed unmatched."""
    today = as_of or date.today()
    overdue: list[RecurringOccurrence] = []
    for occ in session.scalars(
        select(RecurringOccurrence).where(
            RecurringOccurrence.profile_id == active_profile_id(session),
            RecurringOccurrence.status == OccurrenceStatus.expected,
        )
    ).all():
        template = session.get(RecurringTemplate, occ.template_id)
        grace = template.grace_days if template else 5
        if occ.due_date + timedelta(days=grace) < today:
            overdue.append(occ)
    return overdue


def confirm_paid(session: Session, occ: RecurringOccurrence) -> None:
    occ.status = OccurrenceStatus.paid
    session.commit()


def mark_missed(session: Session, occ: RecurringOccurrence) -> None:
    occ.status = OccurrenceStatus.missed
    session.commit()
