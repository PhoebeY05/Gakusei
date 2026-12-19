"""Transfer detection: classification, ATM-to-cash, cross-account matching."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select

from app.importing.registry import default_parsers
from app.importing.service import ImportService
from app.models.account import Account
from app.models.base import AccountKind, TransactionKind
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id
from app.transfers.service import (
    REVIEW_UNMATCHED_TRANSFER,
    book_atm_cash,
    classify_kind,
    match_transfers,
)


def _cash_eur(session) -> Account:
    return session.scalar(select(Account).where(Account.name == "Cash (EUR)"))


def _mk(
    session,
    *,
    merchant,
    amount,
    direction=None,
    kind=TransactionKind.expense,
    currency="EUR",
    account_id=None,
    on=date(2027, 1, 10),
):
    tx = Transaction(
        profile_id=active_profile_id(session),
        account_id=account_id or _cash_eur(session).id,
        kind=kind,
        amount_minor=abs(amount),
        currency=currency,
        amount_eur_minor=abs(amount) if currency == "EUR" else None,
        occurred_on=on,
        merchant=merchant,
        raw_description=merchant,
        transfer_direction=direction,
        is_manual=False,
        review_reasons=[],
    )
    session.add(tx)
    session.flush()
    return tx


def test_classify_topup_and_atm(db_session) -> None:
    youtrip = _mk(db_session, merchant="COLL YOU TECHNOLOGI 2026", amount=-2000)
    assert classify_kind(youtrip) == TransactionKind.transfer

    grabpay = _mk(db_session, merchant="GRABPAY TOPUP XYZ", amount=-4600)
    assert classify_kind(grabpay) == TransactionKind.transfer

    atm = _mk(db_session, merchant="CASH WITHDRAWAL ATM", amount=-10000)
    assert classify_kind(atm) == TransactionKind.transfer

    revolut = _mk(db_session, merchant="Apple Pay top-up by *0211", amount=-2000)
    assert classify_kind(revolut) == TransactionKind.transfer

    normal = _mk(db_session, merchant="TESCO STORES", amount=-500)
    assert classify_kind(normal) is None


def test_atm_books_cash_deposit(db_session) -> None:
    # An ATM withdrawal from a bank account creates a matching cash deposit.
    bank = Account(
        name="OCBC FRANK ACCOUNT", kind=AccountKind.bank, bank="OCBC", currency="EUR"
    )
    db_session.add(bank)
    db_session.flush()
    atm = _mk(
        db_session,
        merchant="CASH WITHDRAWAL ATM",
        amount=-10000,
        kind=TransactionKind.transfer,
        account_id=bank.id,
    )
    deposit = book_atm_cash(db_session, atm)
    assert deposit is not None
    assert deposit.account_id == _cash_eur(db_session).id
    assert deposit.amount_minor == 10000
    assert deposit.transfer_direction == "in"
    assert atm.transfer_direction == "out"
    assert atm.transfer_group_id == deposit.transfer_group_id


def test_match_links_two_legs_same_currency(db_session) -> None:
    ocbc = Account(
        name="OCBC FRANK ACCOUNT", kind=AccountKind.bank, bank="OCBC", currency="EUR"
    )
    yt = Account(name="YouTrip (EUR)", kind=AccountKind.bank, bank="YouTrip", currency="EUR")
    db_session.add_all([ocbc, yt])
    db_session.flush()

    out = _mk(
        db_session,
        merchant="COLL YOU TECHNOLOGI",
        amount=-2000,
        direction="out",
        kind=TransactionKind.transfer,
        account_id=ocbc.id,
        on=date(2027, 1, 10),
    )
    inc = _mk(
        db_session,
        merchant="Top-up",
        amount=2000,
        direction="in",
        kind=TransactionKind.transfer,
        account_id=yt.id,
        on=date(2027, 1, 11),
    )
    linked = match_transfers(db_session)
    assert linked == 1
    db_session.refresh(out)
    db_session.refresh(inc)
    assert out.transfer_group_id is not None
    assert out.transfer_group_id == inc.transfer_group_id
    assert REVIEW_UNMATCHED_TRANSFER not in out.review_reasons


def test_match_links_cross_currency_within_tolerance(db_session) -> None:
    ocbc = Account(
        name="OCBC FRANK ACCOUNT", kind=AccountKind.bank, bank="OCBC", currency="SGD"
    )
    yt = Account(name="YouTrip (EUR)", kind=AccountKind.bank, bank="YouTrip", currency="EUR")
    db_session.add_all([ocbc, yt])
    db_session.flush()

    # 29.00 SGD out (~20.00 EUR) and 20.00 EUR in -> match via EUR values.
    out = Transaction(
        profile_id=active_profile_id(db_session),
        account_id=ocbc.id,
        kind=TransactionKind.transfer,
        amount_minor=2900,
        currency="SGD",
        amount_eur_minor=2000,
        occurred_on=date(2027, 1, 10),
        merchant="COLL YOU TECHNOLOGI",
        transfer_direction="out",
        is_manual=False,
        review_reasons=[],
    )
    inc = Transaction(
        profile_id=active_profile_id(db_session),
        account_id=yt.id,
        kind=TransactionKind.transfer,
        amount_minor=2000,
        currency="EUR",
        amount_eur_minor=2000,
        occurred_on=date(2027, 1, 11),
        merchant="Top-up",
        transfer_direction="in",
        is_manual=False,
        review_reasons=[],
    )
    db_session.add_all([out, inc])
    db_session.flush()
    assert match_transfers(db_session) == 1


def test_unmatched_leg_is_flagged(db_session) -> None:
    ocbc = Account(
        name="OCBC FRANK ACCOUNT", kind=AccountKind.bank, bank="OCBC", currency="EUR"
    )
    db_session.add(ocbc)
    db_session.flush()
    _mk(
        db_session,
        merchant="COLL YOU TECHNOLOGI",
        amount=-2000,
        direction="out",
        kind=TransactionKind.transfer,
        account_id=ocbc.id,
    )
    assert match_transfers(db_session) == 0
    leg = db_session.scalar(
        select(Transaction).where(Transaction.kind == TransactionKind.transfer)
    )
    assert REVIEW_UNMATCHED_TRANSFER in leg.review_reasons


def test_ocbc_import_detects_youtrip_topup_as_transfer(db_session) -> None:
    # Real OCBC August statement has "COLL YOU TECHNOLOGI" top-ups.
    from pathlib import Path

    import pytest

    sample = (
        Path(__file__).resolve().parent.parent.parent
        / "samples"
        / "OCBC FRANK ACCOUNT-1001-Aug-26.pdf"
    )
    if not sample.exists():
        pytest.skip("real sample not present")

    ImportService(db_session, default_parsers()).import_bytes(
        "OCBC FRANK ACCOUNT-1001-Aug-26.pdf", sample.read_bytes()
    )
    transfers = db_session.scalars(
        select(Transaction).where(Transaction.kind == TransactionKind.transfer)
    ).all()
    assert len(transfers) >= 1
    assert any("YOU TECHNOLOGI" in (t.raw_description or "").upper() for t in transfers)
