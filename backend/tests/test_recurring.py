"""Recurring expense tests: generation, matching, grace, API."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select

from app.models.account import Account
from app.models.base import TransactionKind
from app.models.recurring import (
    Frequency,
    OccurrenceStatus,
    RecurringOccurrence,
    RecurringTemplate,
)
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id
from app.recurring.service import (
    flag_overdue,
    generate_occurrences,
    match_all,
)


def _rent_template(session, **kw) -> RecurringTemplate:
    defaults = dict(
        profile_id=active_profile_id(session),
        name="Rent",
        amount_minor=85000,
        currency="EUR",
        frequency=Frequency.monthly,
        day_of_period=1,
        start_date=date(2027, 1, 1),
        end_date=date(2027, 5, 31),
        amount_tolerance_minor=0,
        grace_days=5,
    )
    defaults.update(kw)
    t = RecurringTemplate(**defaults)
    session.add(t)
    session.flush()
    return t


def test_monthly_generation_over_semester(db_session) -> None:
    t = _rent_template(db_session)
    occ = generate_occurrences(db_session, t)
    dues = sorted(o.due_date for o in occ)
    assert dues == [
        date(2027, 1, 1),
        date(2027, 2, 1),
        date(2027, 3, 1),
        date(2027, 4, 1),
        date(2027, 5, 1),
    ]


def test_generation_is_idempotent(db_session) -> None:
    t = _rent_template(db_session)
    generate_occurrences(db_session, t)
    second = generate_occurrences(db_session, t)
    assert second == []  # nothing new on a repeat
    total = db_session.scalars(
        select(RecurringOccurrence).where(RecurringOccurrence.template_id == t.id)
    ).all()
    assert len(total) == 5


def test_day_of_month_clamped(db_session) -> None:
    # Day 31 clamps to the last day of shorter months.
    t = _rent_template(
        db_session, day_of_period=31, start_date=date(2027, 1, 31)
    )
    occ = generate_occurrences(db_session, t)
    dues = sorted(o.due_date for o in occ)
    assert date(2027, 2, 28) in dues  # Feb clamped
    assert date(2027, 1, 31) in dues


def test_weekly_generation(db_session) -> None:
    t = _rent_template(
        db_session,
        frequency=Frequency.weekly,
        day_of_period=0,  # Monday
        start_date=date(2027, 1, 4),  # a Monday
        end_date=date(2027, 1, 25),
    )
    occ = generate_occurrences(db_session, t)
    dues = sorted(o.due_date for o in occ)
    assert dues == [
        date(2027, 1, 4),
        date(2027, 1, 11),
        date(2027, 1, 18),
        date(2027, 1, 25),
    ]


def _expense(session, *, amount, on, currency="EUR", merchant="Rent"):
    acc = session.scalar(select(Account).where(Account.name == "Cash (EUR)"))
    tx = Transaction(
        profile_id=active_profile_id(session),
        account_id=acc.id,
        kind=TransactionKind.expense,
        amount_minor=amount,
        currency=currency,
        occurred_on=on,
        merchant=merchant,
        is_manual=True,
        review_reasons=[],
    )
    session.add(tx)
    session.flush()
    return tx


def test_matching_within_window_and_tolerance(db_session) -> None:
    t = _rent_template(db_session, amount_tolerance_minor=100)
    generate_occurrences(db_session, t)
    # Rent paid on the 3rd (within grace), 1 EUR under the amount (within tol).
    tx = _expense(db_session, amount=84900, on=date(2027, 1, 3))
    assert match_all(db_session) == 1
    occ = db_session.scalar(
        select(RecurringOccurrence).where(
            RecurringOccurrence.due_date == date(2027, 1, 1)
        )
    )
    assert occ.status == OccurrenceStatus.matched
    assert occ.transaction_id == tx.id


def test_amount_outside_tolerance_not_matched(db_session) -> None:
    t = _rent_template(db_session, amount_tolerance_minor=100)
    generate_occurrences(db_session, t)
    _expense(db_session, amount=80000, on=date(2027, 1, 1))  # 50 EUR under
    assert match_all(db_session) == 0


def test_outside_grace_window_not_matched(db_session) -> None:
    t = _rent_template(db_session, grace_days=3)
    generate_occurrences(db_session, t)
    _expense(db_session, amount=85000, on=date(2027, 1, 10))  # 9 days late
    assert match_all(db_session) == 0


def test_one_transaction_matches_one_occurrence(db_session) -> None:
    t = _rent_template(db_session)
    generate_occurrences(db_session, t)
    _expense(db_session, amount=85000, on=date(2027, 1, 1))
    assert match_all(db_session) == 1
    # Re-running does not double-match the same transaction.
    assert match_all(db_session) == 0
    matched = db_session.scalars(
        select(RecurringOccurrence).where(
            RecurringOccurrence.status == OccurrenceStatus.matched
        )
    ).all()
    assert len(matched) == 1


def test_flag_overdue(db_session) -> None:
    t = _rent_template(db_session, grace_days=5)
    generate_occurrences(db_session, t)
    # As of 20 Jan, the 1 Jan occurrence (grace to 6 Jan) is overdue; later ones
    # are not.
    overdue = flag_overdue(db_session, as_of=date(2027, 1, 20))
    assert [o.due_date for o in overdue] == [date(2027, 1, 1)]


# --- API ---


def test_create_template_generates_and_lists(client, db_session) -> None:
    resp = client.post(
        "/recurring",
        json={
            "name": "Rent",
            "amount_minor": 85000,
            "currency": "EUR",
            "frequency": "monthly",
            "day_of_period": 1,
            "start_date": "2027-01-01",
            "end_date": "2027-05-31",
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert len(body["occurrences"]) == 5
    assert all(o["status"] == "expected" for o in body["occurrences"])

    listing = client.get("/recurring").json()
    assert len(listing) == 1
    assert listing[0]["name"] == "Rent"


def test_imported_rent_matches_occurrence(client, db_session) -> None:
    client.post(
        "/recurring",
        json={
            "name": "Rent",
            "amount_minor": 85000,
            "currency": "EUR",
            "frequency": "monthly",
            "day_of_period": 1,
            "start_date": "2027-01-01",
            "end_date": "2027-05-31",
            "grace_days": 5,
        },
    )
    acc = db_session.scalar(select(Account).where(Account.name == "Cash (EUR)"))
    # Manually record the January rent payment; it should match occurrence 1.
    client.post(
        "/transactions",
        json={
            "account_id": acc.id,
            "kind": "expense",
            "amount_minor": 85000,
            "currency": "EUR",
            "occurred_on": "2027-01-02",
            "merchant": "Landlord",
        },
    )
    listing = client.get("/recurring").json()
    jan = next(
        o for o in listing[0]["occurrences"] if o["due_date"] == "2027-01-01"
    )
    assert jan["status"] == "matched"
    assert jan["transaction_id"] is not None


def test_confirm_paid_and_missed(client) -> None:
    body = client.post(
        "/recurring",
        json={
            "name": "Rent",
            "amount_minor": 85000,
            "currency": "EUR",
            "frequency": "monthly",
            "day_of_period": 1,
            "start_date": "2027-01-01",
            "end_date": "2027-02-28",
        },
    ).json()
    occs = body["occurrences"]
    paid = client.post(f"/recurring/occurrences/{occs[0]['id']}/paid").json()
    assert paid["status"] == "paid"
    missed = client.post(f"/recurring/occurrences/{occs[1]['id']}/missed").json()
    assert missed["status"] == "missed"


def test_edit_rebuilds_pending_and_preserves_history(client, db_session):
    template = _rent_template(db_session)
    occurrences = generate_occurrences(db_session, template)
    occurrences[0].status = OccurrenceStatus.paid
    historical_id = occurrences[0].id
    db_session.commit()
    response = client.put(f"/recurring/{template.id}", json={
        "name": "Updated rent", "amount_minor": 90000, "currency": "EUR",
        "frequency": "monthly", "day_of_period": 15,
        "start_date": "2027-02-01", "end_date": "2027-03-31",
    })
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["name"] == "Updated rent"
    history = next(o for o in data["occurrences"] if o["status"] == "paid")
    assert history["id"] == historical_id
    assert history["amount_minor"] == 85000
    pending = [o for o in data["occurrences"] if o["status"] == "expected"]
    assert [o["due_date"] for o in pending] == ["2027-02-15", "2027-03-15"]
    assert all(o["amount_minor"] == 90000 for o in pending)


def test_edit_rejects_invalid_schedule(client, db_session):
    template = _rent_template(db_session)
    db_session.commit()
    body = {
        "name": "Rent", "amount_minor": 90000, "currency": "EUR",
        "frequency": "weekly", "day_of_period": 31,
        "start_date": "2027-02-01", "end_date": "2027-03-31",
    }
    assert client.put(f"/recurring/{template.id}", json=body).status_code == 422
    body.update(day_of_period=1, end_date="2027-01-01")
    assert client.put(f"/recurring/{template.id}", json=body).status_code == 422
    db_session.refresh(template)
    assert template.amount_minor == 85000
