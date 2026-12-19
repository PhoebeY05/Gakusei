"""OCBC parser tests against synthetic fixtures (and real samples if present)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from app.importing.parsers.ocbc import OcbcParser
from tests.fixtures.ocbc_pdf import (
    fx_fee_statement,
    page_break_fee_statement,
    simple_statement,
    year_rollover_statement,
)

SAMPLES = Path(__file__).resolve().parent.parent.parent / "samples"


def _reconciles(parser: OcbcParser, st) -> bool:
    s = sum(r.amount_minor for r in st.rows)
    return (st.opening_balance_minor or 0) + s == st.closing_balance_minor


def test_detect() -> None:
    p = OcbcParser()
    assert p.detect("OCBC FRANK ACCOUNT-1001-Jul-26.pdf", b"%PDF-1.4") is True
    assert p.detect("random.pdf", b"not pdf") is False


def test_simple_statement_parses_and_reconciles() -> None:
    p = OcbcParser()
    st = p.parse("OCBC.pdf", simple_statement())
    assert st.account_currency == "SGD"
    assert st.opening_balance_minor == 299141
    assert st.closing_balance_minor == 307637
    assert len(st.rows) == 3
    p.reconcile(st)

    # Direction from balance delta: first two are expenses, third is income.
    assert st.rows[0].amount_minor == -256
    assert st.rows[1].amount_minor == -190
    assert st.rows[2].amount_minor == 8942
    # Card date (25/06/26) becomes occurred_on; posting date kept separately.
    assert st.rows[0].occurred_on == date(2026, 6, 25)
    assert st.rows[0].posted_on == date(2026, 7, 1)
    assert "CHAGEE" in (st.rows[0].merchant or "")


def test_fx_fee_folded_into_purchase() -> None:
    p = OcbcParser()
    st = p.parse("OCBC.pdf", fx_fee_statement())
    # The fee row is removed; the purchase carries purchase + fee.
    assert len(st.rows) == 1
    row = st.rows[0]
    assert row.fee_minor == 11
    assert row.amount_minor == -409  # -(3.98 + 0.11)
    assert "APPLE" in (row.merchant or "")
    p.reconcile(st)


def test_fx_fee_across_page_break() -> None:
    p = OcbcParser()
    st = p.parse("OCBC.pdf", page_break_fee_statement())
    # Filler purchase + the fee-bearing purchase = 2 rows.
    assert len(st.rows) == 2
    apple = [r for r in st.rows if "APPLE" in (r.merchant or "")][0]
    assert apple.fee_minor == 11
    assert apple.amount_minor == -409
    p.reconcile(st)


def test_year_rollover_interest_row() -> None:
    p = OcbcParser()
    st = p.parse("OCBC.pdf", year_rollover_statement())
    assert len(st.rows) == 1
    row = st.rows[0]
    assert row.amount_minor == 235  # deposit
    # 01 JAN in a December statement resolves to the next year.
    assert row.occurred_on == date(2027, 1, 1)
    p.reconcile(st)


def test_import_pipeline_creates_ocbc_account(db_session) -> None:
    from sqlalchemy import select

    from app.importing.registry import default_parsers
    from app.importing.service import ImportService
    from app.models.account import Account
    from app.models.import_file import ImportStatus
    from app.models.transaction import Transaction

    result = ImportService(db_session, default_parsers()).import_bytes(
        "OCBC FRANK ACCOUNT-1001-Jul-26.pdf", fx_fee_statement()
    )
    assert result.status == ImportStatus.imported
    account = db_session.scalar(
        select(Account).where(Account.name == "OCBC FRANK ACCOUNT")
    )
    assert account is not None
    assert account.currency == "SGD"
    tx = db_session.scalar(select(Transaction))
    # Purchase + folded FX fee, stored as a positive SGD expense amount.
    assert tx.amount_minor == 409
    assert tx.currency == "SGD"


@pytest.mark.skipif(
    not (SAMPLES / "OCBC FRANK ACCOUNT-1001-Jul-26.pdf").exists(),
    reason="real sample not present (gitignored)",
)
def test_real_july_sample_reconciles_exactly() -> None:
    p = OcbcParser()
    data = (SAMPLES / "OCBC FRANK ACCOUNT-1001-Jul-26.pdf").read_bytes()
    st = p.parse("OCBC FRANK ACCOUNT-1001-Jul-26.pdf", data)
    assert st.opening_balance_minor == 299141
    assert st.closing_balance_minor == 440454  # 4,404.54
    assert _reconciles(p, st)
    p.reconcile(st)
    # Two Apple.com FX-fee purchases in July.
    assert len([r for r in st.rows if r.fee_minor]) == 2


@pytest.mark.skipif(
    not (SAMPLES / "OCBC FRANK ACCOUNT-1001-Aug-26.pdf").exists(),
    reason="real sample not present (gitignored)",
)
def test_real_august_sample_reconciles_exactly() -> None:
    p = OcbcParser()
    data = (SAMPLES / "OCBC FRANK ACCOUNT-1001-Aug-26.pdf").read_bytes()
    st = p.parse("OCBC FRANK ACCOUNT-1001-Aug-26.pdf", data)
    assert st.opening_balance_minor == 440454
    assert st.closing_balance_minor == 265444  # 2,654.44
    assert _reconciles(p, st)
    p.reconcile(st)
