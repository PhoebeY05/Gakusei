"""Cash-text parser and its pipeline integration."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select

from app.importing.parsers.cash_text import CashTextParser
from app.importing.registry import default_parsers
from app.importing.service import ImportService
from app.models.account import Account
from app.models.category import Category
from app.models.import_file import ImportStatus
from app.models.transaction import Transaction


def test_detect_cash_files() -> None:
    p = CashTextParser()
    assert p.detect("cash.txt", b"") is True
    assert p.detect("october.cash.txt", b"") is True
    assert p.detect("statement.pdf", b"%PDF") is False


def test_parses_core_fields() -> None:
    p = CashTextParser()
    content = b"""# my cash
4.50 | food | morning coffee
30 EUR | social | pub with flatmates | 2027-02-15 | IE
18.90 sgd | food | hawker lunch | 2026-12-20 | SG
7 | | sandwich
"""
    st = p.parse("cash.txt", content)
    assert len(st.rows) == 4

    coffee = st.rows[0]
    assert coffee.amount_minor == -450
    assert coffee.currency == "EUR"
    assert coffee.occurred_on == date.today()  # default date
    assert coffee.category_hint_text == "food"

    pub = st.rows[1]
    assert pub.amount_minor == -3000
    assert pub.occurred_on == date(2027, 2, 15)
    assert pub.statement_country == "IE"

    lunch = st.rows[2]
    assert lunch.currency == "SGD"
    assert lunch.amount_minor == -1890
    assert lunch.statement_country == "SG"
    assert lunch.account_name_override == "Cash (SGD)"

    sandwich = st.rows[3]
    assert sandwich.amount_minor == -700
    assert sandwich.category_hint_text is None  # blank category


def test_malformed_line_is_skipped_not_fatal() -> None:
    p = CashTextParser()
    content = b"""4.50 | food | coffee
not-a-number | food | bad line
9.00 | transport | bus
"""
    st = p.parse("cash.txt", content)
    assert len(st.rows) == 2  # the bad line is dropped
    assert any("could not read amount" in w.lower() for w in st.warnings)


def test_pipeline_routes_currency_and_category(db_session) -> None:
    content = b"""4.50 | food | morning coffee
18.90 sgd | transport | night bus | 2027-01-10 | SG
"""
    result = ImportService(db_session, default_parsers()).import_bytes(
        "cash.txt", content
    )
    assert result.status == ImportStatus.imported
    assert result.rows_imported == 2

    txs = list(db_session.scalars(select(Transaction)).all())
    by_merchant = {t.merchant: t for t in txs}

    coffee = by_merchant["morning coffee"]
    assert coffee.currency == "EUR"
    food = db_session.scalar(select(Category).where(Category.slug == "food"))
    assert coffee.category_id == food.id

    bus = by_merchant["night bus"]
    assert bus.currency == "SGD"
    sgd_account = db_session.get(Account, bus.account_id)
    assert sgd_account.name == "Cash (SGD)"
    transport = db_session.scalar(
        select(Category).where(Category.slug == "transport")
    )
    assert bus.category_id == transport.id


def test_reimport_appended_file_adds_only_new_lines(db_session) -> None:
    svc = ImportService(db_session, default_parsers())
    svc.import_bytes("cash.txt", b"4.50 | food | coffee\n")
    # Append a line (new bytes -> new file hash), re-import.
    result = svc.import_bytes(
        "cash.txt", b"4.50 | food | coffee\n9.00 | transport | bus\n"
    )
    assert result.rows_imported == 1
    assert result.rows_duplicate == 1
    count = len(list(db_session.scalars(select(Transaction)).all()))
    assert count == 2
