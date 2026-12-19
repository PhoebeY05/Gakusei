"""Folder watcher tests: importing, filing away, catch-up, placeholders.

These drive the InboxImporter directly (no observer thread) against a temp
folder and a real DB session, keeping them deterministic.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select

from app.importing.service import ImportResult  # noqa: F401
from app.models.import_file import ImportStatus
from app.models.transaction import Transaction
from app.watcher.folder import InboxImporter
from tests.fixtures.youtrip_pdf import single_txn_pdf


@pytest.fixture
def inbox(tmp_path: Path, db_session, monkeypatch) -> Path:
    # Point session_scope at the test DB so the importer writes where we read.
    import app.watcher.folder as folder_mod

    class _Scope:
        def __enter__(self):
            return db_session

        def __exit__(self, *a):
            db_session.commit()
            return False

    monkeypatch.setattr(folder_mod, "session_scope", lambda: _Scope())
    return tmp_path


def test_imports_and_moves_to_processed(inbox, db_session) -> None:
    importer = InboxImporter(inbox, settle_seconds=0.02, settle_polls=2)
    importer.ensure_dirs()
    f = inbox / "YouTrip_SGD.pdf"
    f.write_bytes(single_txn_pdf())

    result = importer.process_file(f)
    assert result is not None
    assert result.status == ImportStatus.imported
    assert not f.exists()  # moved out of the inbox
    assert (inbox / "processed" / "YouTrip_SGD.pdf").exists()

    txs = list(db_session.scalars(select(Transaction)).all())
    assert len(txs) == 1


def test_cash_file_imported(inbox, db_session) -> None:
    importer = InboxImporter(inbox, settle_seconds=0.02, settle_polls=2)
    importer.ensure_dirs()
    f = inbox / "cash.txt"
    f.write_text("4.50 | food | coffee\n", encoding="utf-8")

    result = importer.process_file(f)
    assert result is not None
    assert result.rows_imported == 1
    assert (inbox / "processed" / "cash.txt").exists()


def test_failed_file_goes_to_failed_with_reason(inbox) -> None:
    importer = InboxImporter(inbox, settle_seconds=0.02, settle_polls=2)
    importer.ensure_dirs()
    # A .txt that isn't cash.txt and parses to nothing importable -> no parser.
    f = inbox / "mystery.csv"
    f.write_bytes(b"garbage,data\n1,2\n")

    result = importer.process_file(f)
    assert result is not None
    assert result.status == ImportStatus.failed
    assert (inbox / "failed" / "mystery.csv").exists()
    reason = inbox / "failed" / "mystery.csv.reason.txt"
    assert reason.exists()
    assert "no parser" in reason.read_text().lower()


def test_icloud_placeholder_is_skipped(inbox) -> None:
    importer = InboxImporter(inbox, settle_seconds=0.02, settle_polls=2)
    importer.ensure_dirs()
    placeholder = inbox / ".YouTrip_SGD.pdf.icloud"
    placeholder.write_bytes(b"")  # not-yet-downloaded stub
    assert importer.process_file(placeholder) is None
    # Not moved anywhere.
    assert placeholder.exists()


def test_empty_file_is_skipped(inbox) -> None:
    importer = InboxImporter(inbox, settle_seconds=0.02, settle_polls=2)
    importer.ensure_dirs()
    f = inbox / "half.pdf"
    f.write_bytes(b"")  # zero-byte -> never stable
    assert importer.process_file(f) is None


def test_scan_existing_catches_up(inbox, db_session) -> None:
    importer = InboxImporter(inbox, settle_seconds=0.02, settle_polls=2)
    importer.ensure_dirs()
    (inbox / "YouTrip_SGD.pdf").write_bytes(single_txn_pdf())
    (inbox / "cash.txt").write_text("4.50 | food | coffee\n", encoding="utf-8")

    results = importer.scan_existing()
    assert len(results) == 2
    assert (inbox / "processed" / "YouTrip_SGD.pdf").exists()
    assert (inbox / "processed" / "cash.txt").exists()
