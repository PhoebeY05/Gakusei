"""Revolut parser tests: account & consolidated PDF, CSV, cross-format dedupe."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.importing.parsers.revolut import (
    RevolutAccountStatementParser,
    RevolutConsolidatedParser,
    RevolutCsvParser,
)
from app.importing.registry import default_parsers
from app.importing.service import ImportService
from app.models.transaction import Transaction
from tests.fixtures.revolut_pdf import (
    account_matching_topup,
    account_statement_eur,
    account_statement_simple,
    consolidated_matching_topup,
)

SAMPLES = Path(__file__).resolve().parent.parent.parent / "samples"


def _reconciles(st) -> bool:
    return (st.opening_balance_minor or 0) + sum(
        r.amount_minor for r in st.rows
    ) == st.closing_balance_minor


def test_account_statement_direction_and_reconcile() -> None:
    p = RevolutAccountStatementParser()
    data = account_statement_simple()
    assert p.detect("revolut.pdf", data) is True
    st = p.parse("revolut.pdf", data)
    assert st.account_currency == "GBP"
    # Reverted section row (Clegg Gifford) is excluded.
    assert len(st.rows) == 3
    assert st.rows[0].amount_minor == 20000  # money in
    assert st.rows[1].amount_minor == -10000  # money out
    assert _reconciles(st)
    p.reconcile(st)


def test_account_statement_eur_country_hint() -> None:
    p = RevolutAccountStatementParser()
    st = p.parse("revolut.pdf", account_statement_eur())
    assert st.account_currency == "EUR"
    cafe = [r for r in st.rows if "Cafe" in (r.merchant or "")][0]
    assert cafe.amount_minor == -1250
    assert cafe.statement_country == "FR"
    assert _reconciles(st)


def test_consolidated_parses_topup() -> None:
    p = RevolutConsolidatedParser()
    data = consolidated_matching_topup()
    assert p.detect("consolidated.pdf", data) is True
    st = p.parse("consolidated.pdf", data)
    assert st.account_currency == "SGD"
    assert len(st.rows) == 1
    assert st.rows[0].amount_minor == 2000  # top-up money in


def test_cross_format_dedupe(db_session) -> None:
    # The same SGD top-up in both the account and consolidated formats must
    # import once, not twice.
    svc = ImportService(db_session, default_parsers())
    r1 = svc.import_bytes("revolut_account.pdf", account_matching_topup())
    assert r1.rows_imported == 1
    r2 = svc.import_bytes("revolut_consolidated.pdf", consolidated_matching_topup())
    assert r2.rows_imported == 0
    assert r2.rows_duplicate == 1
    total = db_session.scalar(select(func.count()).select_from(Transaction))
    assert total == 1


def test_csv_detect_and_parse() -> None:
    p = RevolutCsvParser()
    csv_bytes = (
        b"Type,Product,Started Date,Completed Date,Description,Amount,Fee,"
        b"Currency,State,Balance\n"
        b"CARD_PAYMENT,Current,2027-02-03 10:00:00,2027-02-03 12:00:00,"
        b"Cafe de Flore,-12.50,0.00,EUR,COMPLETED,37.50\n"
        b"TOPUP,Current,2027-02-02 09:00:00,2027-02-02 09:00:00,"
        b"Apple Pay top-up,50.00,0.00,EUR,COMPLETED,50.00\n"
        b"CARD_PAYMENT,Current,2027-02-04 09:00:00,2027-02-04 09:00:00,"
        b"Pending thing,-5.00,0.00,EUR,PENDING,32.50\n"
    )
    assert p.detect("revolut.csv", csv_bytes) is True
    st = p.parse("revolut.csv", csv_bytes)
    # Pending row is skipped.
    assert len(st.rows) == 2
    cafe = [r for r in st.rows if "Cafe" in (r.description or "")][0]
    assert cafe.amount_minor == -1250
    assert cafe.occurred_on == date(2027, 2, 3)
    assert st.account_currency == "EUR"


def test_csv_rejects_wrong_header() -> None:
    p = RevolutCsvParser()
    assert p.detect("other.csv", b"foo,bar,baz\n1,2,3\n") is False


@pytest.mark.skipif(
    not (SAMPLES / "revolut.pdf").exists(),
    reason="real Revolut sample not present (gitignored)",
)
def test_real_revolut_sample_reconciles() -> None:
    p = RevolutAccountStatementParser()
    data = (SAMPLES / "revolut.pdf").read_bytes()
    assert p.detect("revolut.pdf", data) is True
    st = p.parse("revolut.pdf", data)
    assert len(st.rows) == 36
    assert _reconciles(st)
    p.reconcile(st)
