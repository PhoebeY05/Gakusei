"""YouTrip parser tests against synthetic fixtures (and real samples if present)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.importing.base import ReconciliationError
from app.importing.parsers.youtrip import YouTripParser
from tests.fixtures.youtrip_pdf import (
    FixtureTxn,
    build_youtrip_pdf,
    multi_txn_pdf,
    single_txn_pdf,
)

SAMPLES = Path(__file__).resolve().parent.parent.parent / "samples"


def test_detect_by_filename() -> None:
    p = YouTripParser()
    assert p.detect("YouTrip_SGD-Statement.pdf", b"%PDF-1.4 ...") is True
    assert p.detect("random.txt", b"not a pdf") is False


def test_single_transaction_parses_and_reconciles() -> None:
    p = YouTripParser()
    data = single_txn_pdf()
    assert p.detect("YouTrip_SGD.pdf", data) is True
    st = p.parse("YouTrip_SGD.pdf", data)

    assert st.account_currency == "SGD"
    assert st.opening_balance_minor == 4194
    assert st.closing_balance_minor == 3251
    assert len(st.rows) == 1

    row = st.rows[0]
    assert row.amount_minor == -943  # money out -> negative
    assert row.currency == "SGD"
    assert row.occurred_on.isoformat() == "2026-10-18"
    assert row.statement_country == "SG"
    assert row.occurred_at_utc is not None  # 10:11 SGT captured
    assert "SHOPEE" in (row.merchant or "")

    p.reconcile(st)  # must not raise


def test_multi_transaction_reconciles_with_topup() -> None:
    p = YouTripParser()
    data = multi_txn_pdf()
    st = p.parse("YouTrip_SGD.pdf", data)
    assert len(st.rows) == 3
    # Two out, one in; signs correct.
    outs = [r for r in st.rows if r.amount_minor < 0]
    ins = [r for r in st.rows if r.amount_minor > 0]
    assert len(outs) == 2 and len(ins) == 1
    # One row is tagged France via the truncated "FRANC" country.
    assert any(r.statement_country == "FR" for r in st.rows)
    p.reconcile(st)


def test_reconciliation_failure_is_detected() -> None:
    p = YouTripParser()
    # Closing balance that does not match the single -9.43 outflow.
    data = build_youtrip_pdf(
        opening="41.94",
        closing="99.99",
        txns=[
            FixtureTxn(
                "18 Oct 2026",
                "SHOP,1",
                "CITY,SINGAPOR",
                "10:11 AM",
                money_out="9.43",
                money_in=None,
                balance="32.51",
            )
        ],
    )
    st = p.parse("YouTrip_SGD.pdf", data)
    with pytest.raises(ReconciliationError):
        p.reconcile(st)


@pytest.mark.skipif(
    not (SAMPLES / "YouTrip_SGD-Statement_2-Oct-2026_to_31-Oct-2026.pdf").exists(),
    reason="real sample not present (gitignored)",
)
def test_real_sample_reconciles() -> None:
    p = YouTripParser()
    data = (
        SAMPLES / "YouTrip_SGD-Statement_2-Oct-2026_to_31-Oct-2026.pdf"
    ).read_bytes()
    st = p.parse("YouTrip_SGD-Statement.pdf", data)
    assert st.opening_balance_minor == 4194
    assert st.closing_balance_minor == 3251
    assert len(st.rows) == 1
    assert st.rows[0].amount_minor == -943
    assert st.rows[0].statement_country == "SG"
    p.reconcile(st)
