"""Journey-report tests: reconciliation, read-only safety, PDF/CSV/JSON/ZIP."""

from __future__ import annotations

import io
import zipfile
from datetime import UTC, date, datetime

from sqlalchemy import func, select

from app.analytics import service as analytics
from app.models.account import Account
from app.models.base import AccountKind, TransactionKind
from app.models.category import Category
from app.models.location_period import LocationPeriod
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id
from app.report import render
from app.report import service as report_svc
from app.schemas import ReportRequest

GEN_AT = datetime(2027, 6, 1, 12, 0, tzinfo=UTC)


def _cat(session, slug) -> Category:
    return session.scalar(select(Category).where(Category.slug == slug))


def _acc(session, name) -> Account:
    return session.scalar(select(Account).where(Account.name == name))


def _tx(
    session,
    *,
    kind,
    eur,
    on=date(2027, 2, 10),
    category=None,
    country="IE",
    account=None,
    excluded=False,
    merchant="X",
    sgd=None,
):
    acc = account or _acc(session, "Cash (EUR)")
    tx = Transaction(
        profile_id=active_profile_id(session),
        account_id=acc.id,
        kind=kind,
        amount_minor=abs(eur),
        currency="EUR",
        amount_eur_minor=abs(eur),
        amount_sgd_minor=sgd if sgd is not None else abs(eur) * 2,
        occurred_on=on,
        category_id=category.id if category else None,
        country=country,
        merchant=merchant,
        is_excluded=excluded,
        is_manual=True,
        review_reasons=[],
    )
    session.add(tx)
    session.flush()
    return tx


def _trip(session, *, name, country, start, end, city=None) -> LocationPeriod:
    period = LocationPeriod(
        profile_id=active_profile_id(session),
        name=name,
        country=country,
        city=city,
        timezone="Europe/Paris",
        start_utc=datetime(start.year, start.month, start.day, tzinfo=UTC),
        end_utc=datetime(end.year, end.month, end.day, tzinfo=UTC),
        is_base=False,
    )
    session.add(period)
    session.flush()
    return period


def test_totals_reconcile_with_analytics(db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=4500, category=food, on=date(2027, 2, 10))
    _tx(db_session, kind=TransactionKind.refund, eur=500, category=food, on=date(2027, 2, 11))
    _tx(db_session, kind=TransactionKind.transfer, eur=9000, on=date(2027, 2, 12))
    _tx(db_session, kind=TransactionKind.income, eur=200000, on=date(2027, 2, 12))
    _tx(db_session, kind=TransactionKind.savings, eur=1000, on=date(2027, 2, 12))

    request = ReportRequest(scope="trip")
    data = report_svc.assemble(db_session, request, generated_at=GEN_AT)

    expected = analytics.month_total(db_session, data.start, data.end)
    assert data.total["spent_eur_minor"] == expected["spent_eur_minor"]
    # 4500 expense - 500 refund; transfer/income/savings excluded.
    assert data.total["spent_eur_minor"] == 4000
    assert data.income_eur_minor == 200000
    assert data.transfers_excluded_eur_minor == 9000


def test_empty_range_returns_zeroed(db_session) -> None:
    request = ReportRequest(scope="range", start=date(2027, 1, 1), end=date(2027, 1, 8))
    data = report_svc.assemble(db_session, request, generated_at=GEN_AT)
    assert data.total["spent_eur_minor"] == 0
    assert data.by_category == []
    assert data.transaction_count == 0
    preview = render.build_preview(data)
    assert preview.totals.total.spent_eur_minor == 0


def test_single_trip_scope_restricts_window(db_session) -> None:
    food = _cat(db_session, "food")
    trip = _trip(
        db_session,
        name="Paris weekend",
        country="FR",
        start=date(2027, 3, 1),
        end=date(2027, 3, 4),
        city="Paris",
    )
    # In-trip spend.
    _tx(db_session, kind=TransactionKind.expense, eur=6000, category=food,
        country="FR", on=date(2027, 3, 2))
    # Out-of-trip spend.
    _tx(db_session, kind=TransactionKind.expense, eur=9999, category=food,
        country="IE", on=date(2027, 2, 2))

    request = ReportRequest(scope="single_trip", trip_id=trip.id)
    data = report_svc.assemble(db_session, request, generated_at=GEN_AT)
    assert data.start == date(2027, 3, 1)
    assert data.end == date(2027, 3, 5)  # end-inclusive 3-4 + 1 day
    assert data.total["spent_eur_minor"] == 6000
    assert len(data.trip_cards) == 1
    assert data.trip_cards[0].total_eur_minor == 6000


def test_build_pdf_is_valid_with_sections(db_session) -> None:
    food = _cat(db_session, "food")
    _trip(db_session, name="Paris", country="FR", start=date(2027, 2, 5), end=date(2027, 2, 8))
    _tx(db_session, kind=TransactionKind.expense, eur=4500, category=food,
        country="FR", on=date(2027, 2, 6))
    data = report_svc.assemble(db_session, ReportRequest(scope="trip"), generated_at=GEN_AT)
    pdf = render.build_pdf(data)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_charts_are_drawings(db_session) -> None:
    from reportlab.graphics.shapes import Drawing

    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=4500, category=food, country="FR")
    data = report_svc.assemble(db_session, ReportRequest(scope="trip"), generated_at=GEN_AT)
    assert isinstance(render._category_bar_chart(data), Drawing)
    assert isinstance(render._country_pie(data), Drawing)
    assert isinstance(render._monthly_line_chart(data), Drawing)


def test_build_zip_contents(db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=4500, category=food)
    data = report_svc.assemble(db_session, ReportRequest(scope="trip"), generated_at=GEN_AT)
    pdf = render.build_pdf(data)
    csv_bytes = render.build_csv(db_session, data.start, data.end)
    json_bytes = render.build_json(data)
    zip_bytes = render.build_zip(pdf, csv_bytes, json_bytes)

    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        assert sorted(zf.namelist()) == ["report.json", "report.pdf", "transactions.csv"]
        inner_pdf = zf.read("report.pdf")
        assert inner_pdf.startswith(b"%PDF")
        assert len(inner_pdf) > 1000
        assert b"id,occurred_on" in zf.read("transactions.csv")


def test_zip_endpoint(client, db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=4500, category=food)
    resp = client.post("/report/zip", json={"scope": "trip"})
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/zip"
    assert resp.headers["content-disposition"].startswith("attachment; filename=")
    assert "journey-report-" in resp.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        assert sorted(zf.namelist()) == ["report.json", "report.pdf", "transactions.csv"]


def test_pdf_endpoint(client, db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=4500, category=food)
    resp = client.post("/report/pdf", json={"scope": "trip"})
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")


def test_preview_endpoint(client, db_session) -> None:
    food = _cat(db_session, "food")
    _tx(db_session, kind=TransactionKind.expense, eur=4500, category=food)
    resp = client.get("/report/preview?scope=trip")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["totals"]["total"]["spent_eur_minor"] == 4500
    assert "profile" in body and "coverage" in body


def test_report_does_not_mutate_data(db_session) -> None:
    food = _cat(db_session, "food")
    _trip(db_session, name="Paris", country="FR", start=date(2027, 2, 5), end=date(2027, 2, 8))
    _tx(db_session, kind=TransactionKind.expense, eur=4500, category=food, country="FR")
    _tx(db_session, kind=TransactionKind.income, eur=200000, on=date(2027, 2, 1))
    db_session.commit()

    def _snapshot() -> tuple[int, int, int]:
        tx_count = db_session.scalar(select(func.count(Transaction.id)))
        tx_checksum = db_session.scalar(select(func.sum(Transaction.amount_eur_minor)))
        trip_count = db_session.scalar(select(func.count(LocationPeriod.id)))
        return int(tx_count or 0), int(tx_checksum or 0), int(trip_count or 0)

    before = _snapshot()
    data = report_svc.assemble(db_session, ReportRequest(scope="trip"), generated_at=GEN_AT)
    render.build_pdf(data)
    render.build_csv(db_session, data.start, data.end)
    render.build_json(data)
    db_session.expire_all()
    after = _snapshot()
    assert before == after


def test_cash_vs_card_and_country(db_session) -> None:
    food = _cat(db_session, "food")
    bank = Account(name="OCBC", kind=AccountKind.bank, bank="OCBC", currency="EUR")
    db_session.add(bank)
    db_session.flush()
    _tx(db_session, kind=TransactionKind.expense, eur=1000, category=food, country="IE")
    _tx(db_session, kind=TransactionKind.expense, eur=3000, category=food,
        account=bank, country="FR")
    data = report_svc.assemble(db_session, ReportRequest(scope="trip"), generated_at=GEN_AT)
    assert data.cash_vs_card["cash_eur_minor"] == 1000
    assert data.cash_vs_card["card_eur_minor"] == 3000
    assert data.base_vs_trips["base_eur_minor"] == 1000
    assert data.base_vs_trips["trips_eur_minor"] == 3000
