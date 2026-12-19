"""Import pipeline tests: dedupe, reconciliation gating, enrichment."""

from __future__ import annotations

from sqlalchemy import func, select

from app.importing.registry import default_parsers
from app.importing.service import ImportService
from app.models.import_file import ImportStatus
from app.models.transaction import Transaction
from tests.fixtures.youtrip_pdf import FixtureTxn, build_youtrip_pdf, single_txn_pdf


def _service(session):
    return ImportService(session, default_parsers())


def test_import_creates_account_and_transactions(db_session) -> None:
    result = _service(db_session).import_bytes("YouTrip_SGD.pdf", single_txn_pdf())
    assert result.status == ImportStatus.imported
    assert result.rows_imported == 1

    txs = list(db_session.scalars(select(Transaction)).all())
    assert len(txs) == 1
    tx = txs[0]
    assert tx.amount_minor == 943
    assert tx.currency == "SGD"
    assert tx.statement_country == "SG"
    assert tx.is_manual is False
    assert tx.import_file_id is not None
    # SGD reporting value kept exact; EUR may be None offline (no cached rate).
    assert tx.amount_sgd_minor == 943


def test_same_file_is_duplicate(db_session) -> None:
    svc = _service(db_session)
    data = single_txn_pdf()
    first = svc.import_bytes("YouTrip_SGD.pdf", data)
    assert first.status == ImportStatus.imported

    second = svc.import_bytes("YouTrip_SGD.pdf", data)
    assert second.status == ImportStatus.duplicate
    # No second transaction created.
    count = db_session.scalar(select(func.count()).select_from(Transaction))
    assert count == 1


def test_reimport_rebuilt_file_dedupes_rows(db_session) -> None:
    # A different file (different bytes) with the same transaction must not
    # create a duplicate transaction, thanks to row-level dedupe.
    svc = _service(db_session)
    svc.import_bytes("YouTrip_SGD.pdf", single_txn_pdf())
    # Rebuild an equivalent statement with an extra blank period note -> new bytes.
    rebuilt = build_youtrip_pdf(
        period="2 Oct 2026 to 31 Oct 2026 ",  # trailing space changes bytes
        txns=[
            FixtureTxn(
                "18 Oct 2026",
                "SHOPEE SG MP,1",
                "FUSIONOPOLI,SINGAPOR",
                "10:11 AM",
                money_out="9.43",
                money_in=None,
                balance="32.51",
            )
        ],
    )
    result = svc.import_bytes("YouTrip_SGD_v2.pdf", rebuilt)
    assert result.status == ImportStatus.imported
    assert result.rows_duplicate == 1
    assert result.rows_imported == 0
    count = db_session.scalar(select(func.count()).select_from(Transaction))
    assert count == 1


def test_reconciliation_failure_imports_nothing(db_session) -> None:
    bad = build_youtrip_pdf(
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
    result = _service(db_session).import_bytes("YouTrip_SGD.pdf", bad)
    assert result.status == ImportStatus.failed
    assert "reconcil" in (result.message or "").lower()
    count = db_session.scalar(select(func.count()).select_from(Transaction))
    assert count == 0


def test_unrecognised_file_fails_cleanly(db_session) -> None:
    result = _service(db_session).import_bytes("mystery.txt", b"hello world")
    assert result.status == ImportStatus.failed
    assert "no parser" in (result.message or "").lower()


def test_imported_transaction_gets_country_from_trip(db_session) -> None:
    # A trip over 18 Oct 2026 should tag the imported row's country.
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from app.models.location_period import LocationPeriod
    from app.profiles.service import active_profile_id

    sg = ZoneInfo("Asia/Singapore")
    db_session.add(
        LocationPeriod(
            profile_id=active_profile_id(db_session),
            name="Singapore visit",
            country="SG",
            timezone="Asia/Singapore",
            start_utc=datetime(2026, 10, 1, tzinfo=sg).astimezone(ZoneInfo("UTC")),
            end_utc=datetime(2026, 10, 31, tzinfo=sg).astimezone(ZoneInfo("UTC")),
            is_base=False,
        )
    )
    db_session.commit()

    _service(db_session).import_bytes("YouTrip_SGD.pdf", single_txn_pdf())
    tx = db_session.scalar(select(Transaction))
    assert tx.country == "SG"
