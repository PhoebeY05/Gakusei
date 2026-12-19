"""Deterministic rendering of a journey report to PDF / CSV / JSON / ZIP.

The PDF is self-contained: bundled Vera TrueType fonts are embedded, charts are
reportlab VECTOR Drawings (no raster backend, no rlPyCairo), and nothing reaches
the network at render time. Output is deterministic for fixed data: the visible
"generated on" text comes from ``data.generated_on`` and the PDF metadata uses a
fixed title/author rather than a wall-clock timestamp.
"""

from __future__ import annotations

import csv
import io
import os
import zipfile
from datetime import date

import reportlab
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.category import Category
from app.models.transaction import Transaction
from app.profiles.service import active_profile_id
from app.report.service import ReportData
from app.schemas import (
    BaseVsTrips,
    BiggestExpense,
    BudgetVsActualRow,
    CashVsCard,
    CategorySpendOut,
    CountrySpend,
    DataCoverageOut,
    DaySpend,
    MerchantSpend,
    MonthSpend,
    MonthTotal,
    ReportBudgetVsActualOut,
    ReportHighlightsOut,
    ReportPreviewOut,
    ReportProfileOut,
    ReportTotalsOut,
    ReportTripCardOut,
    SavingsGoalOut,
    TripSummary,
)

_FONTS_DIR = os.path.join(os.path.dirname(reportlab.__file__), "fonts")
_BODY_FONT = "Vera"
_BOLD_FONT = "VeraBd"
_ITALIC_FONT = "VeraIt"
_FONTS_REGISTERED = False


def _register_fonts() -> None:
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    pdfmetrics.registerFont(TTFont(_BODY_FONT, os.path.join(_FONTS_DIR, "Vera.ttf")))
    pdfmetrics.registerFont(TTFont(_BOLD_FONT, os.path.join(_FONTS_DIR, "VeraBd.ttf")))
    pdfmetrics.registerFont(TTFont(_ITALIC_FONT, os.path.join(_FONTS_DIR, "VeraIt.ttf")))
    _FONTS_REGISTERED = True


def _eur(minor: int) -> str:
    sign = "-" if minor < 0 else ""
    return f"{sign}€{abs(minor) / 100:,.2f}"


def _dual(eur_minor: int, sgd_minor: int) -> str:
    return f"{_eur(eur_minor)} / S${sgd_minor / 100:,.2f}" if sgd_minor else _eur(eur_minor)


# --- Typed preview assembly (shared by JSON + the API) ---


def build_preview(data: ReportData) -> ReportPreviewOut:
    profile = ReportProfileOut(
        home_country=data.home_country,
        trip_start=data.start,
        trip_end=data.end,
        primary_currency=data.primary_currency,
        secondary_currency=data.secondary_currency,
        generated_on=data.generated_on,
    )
    totals = ReportTotalsOut(
        total=MonthTotal(**data.total),
        by_category=[CategorySpendOut(**c.__dict__) for c in data.by_category],
        base_vs_trips=BaseVsTrips(**data.base_vs_trips),
        by_country=[CountrySpend(**c) for c in data.by_country],
        cash_vs_card=CashVsCard(**data.cash_vs_card),
        income_eur_minor=data.income_eur_minor,
        income_sgd_minor=data.income_sgd_minor,
        transfers_excluded_eur_minor=data.transfers_excluded_eur_minor,
        emergency=SavingsGoalOut(
            id=data.emergency_id,
            name=data.emergency_name,
            category_id=data.emergency_category_id,
            target_eur_minor=data.emergency_target_eur_minor,
            contributed_eur_minor=data.emergency_contributed_eur_minor,
        ),
    )
    trip_cards = [
        ReportTripCardOut(
            name=c.name,
            country=c.country,
            city=c.city,
            start=c.start,
            end=c.end,
            days=c.days,
            total_eur_minor=c.total_eur_minor,
            total_sgd_minor=c.total_sgd_minor,
            lines=[CategorySpendOut(**line.__dict__) for line in c.lines],
        )
        for c in data.trip_cards
    ]
    highlights = ReportHighlightsOut(
        monthly_spend=[MonthSpend(**m) for m in data.monthly_spend],
        biggest_expenses=[BiggestExpense(**b) for b in data.biggest_expenses],
        top_merchants=[MerchantSpend(**m) for m in data.top_merchants],
        busiest_days=[DaySpend(**d) for d in data.busiest_days],
        most_expensive_trip=(
            TripSummary(**data.most_expensive_trip)
            if data.most_expensive_trip
            else None
        ),
        least_expensive_trip=(
            TripSummary(**data.least_expensive_trip)
            if data.least_expensive_trip
            else None
        ),
    )
    budget_vs_actual = ReportBudgetVsActualOut(
        rows=[BudgetVsActualRow(**r) for r in data.budget_vs_actual]
    )
    coverage = DataCoverageOut(
        date_span_start=data.date_span_start,
        date_span_end=data.date_span_end,
        transaction_count=data.transaction_count,
        unreviewed_count=data.unreviewed_count,
    )
    return ReportPreviewOut(
        profile=profile,
        totals=totals,
        trip_cards=trip_cards,
        highlights=highlights,
        budget_vs_actual=budget_vs_actual,
        coverage=coverage,
    )


# --- Vector charts (Drawings) ---


def _category_bar_chart(data: ReportData) -> Drawing:
    rows = [c for c in data.by_category if c.spent_eur_minor > 0][:8]
    drawing = Drawing(440, 180)
    chart = VerticalBarChart()
    chart.x = 30
    chart.y = 40
    chart.width = 380
    chart.height = 120
    chart.data = [[c.spent_eur_minor / 100 for c in rows]] if rows else [[0]]
    chart.categoryAxis.categoryNames = [c.category_name for c in rows] or [""]
    chart.categoryAxis.labels.fontName = _BODY_FONT
    chart.categoryAxis.labels.fontSize = 6
    chart.categoryAxis.labels.angle = 30
    chart.categoryAxis.labels.dy = -6
    chart.valueAxis.labels.fontName = _BODY_FONT
    chart.valueAxis.labels.fontSize = 6
    chart.bars[0].fillColor = colors.HexColor("#4f6bed")
    drawing.add(chart)
    return drawing


def _country_pie(data: ReportData) -> Drawing:
    rows = [c for c in data.by_country if c["spent_eur_minor"] > 0][:6]
    drawing = Drawing(440, 180)
    pie = Pie()
    pie.x = 150
    pie.y = 20
    pie.width = 140
    pie.height = 140
    pie.data = [c["spent_eur_minor"] for c in rows] if rows else [1]
    pie.labels = [c["country"] for c in rows] if rows else [""]
    pie.slices.fontName = _BODY_FONT
    pie.slices.fontSize = 7
    palette = [
        "#4f6bed",
        "#f59e0b",
        "#10b981",
        "#ef4444",
        "#8b5cf6",
        "#64748b",
    ]
    for i in range(len(pie.data)):
        pie.slices[i].fillColor = colors.HexColor(palette[i % len(palette)])
    drawing.add(pie)
    return drawing


def _monthly_line_chart(data: ReportData) -> Drawing:
    rows = data.monthly_spend
    drawing = Drawing(440, 180)
    chart = HorizontalLineChart()
    chart.x = 30
    chart.y = 30
    chart.width = 380
    chart.height = 130
    chart.data = [[m["spent_eur_minor"] / 100 for m in rows]] if rows else [[0]]
    chart.categoryAxis.categoryNames = (
        [m["month"].strftime("%Y-%m") for m in rows] if rows else [""]
    )
    chart.categoryAxis.labels.fontName = _BODY_FONT
    chart.categoryAxis.labels.fontSize = 6
    chart.valueAxis.labels.fontName = _BODY_FONT
    chart.valueAxis.labels.fontSize = 6
    chart.lines[0].strokeColor = colors.HexColor("#10b981")
    chart.lines[0].strokeWidth = 2
    drawing.add(chart)
    return drawing


# --- PDF ---


def build_pdf(data: ReportData) -> bytes:
    _register_fonts()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        title="Journey report",
        author="Budget Tracker",
        subject="Journey report",
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )

    base = getSampleStyleSheet()["Normal"]
    body = ParagraphStyle("Body", parent=base, fontName=_BODY_FONT, fontSize=9, leading=12)
    h1 = ParagraphStyle(
        "H1", parent=base, fontName=_BOLD_FONT, fontSize=18, leading=22, spaceAfter=6
    )
    h2 = ParagraphStyle(
        "H2",
        parent=base,
        fontName=_BOLD_FONT,
        fontSize=12,
        leading=16,
        spaceBefore=12,
        spaceAfter=4,
    )
    note = ParagraphStyle(
        "Note", parent=base, fontName=_ITALIC_FONT, fontSize=8, leading=11,
        textColor=colors.HexColor("#64748b"),
    )

    story: list = []

    # Profile header.
    story.append(Paragraph("Journey report", h1))
    story.append(
        Paragraph(
            f"Home base: {data.home_country} &nbsp;&bull;&nbsp; "
            f"Window: {data.start.isoformat()} to "
            f"{(data.end).isoformat()} (exclusive)",
            body,
        )
    )
    story.append(
        Paragraph(
            f"Currencies: {data.primary_currency} / {data.secondary_currency} "
            f"&nbsp;&bull;&nbsp; Generated on {data.generated_on.isoformat()}",
            note,
        )
    )

    # Totals (dual currency).
    story.append(Paragraph("Totals", h2))
    totals_rows = [
        ["Total spending", _dual(data.total["spent_eur_minor"], data.total["spent_sgd_minor"])],
        ["Income", _dual(data.income_eur_minor, data.income_sgd_minor)],
        ["Transfers (excluded)", _eur(data.transfers_excluded_eur_minor)],
        ["Base spending", _eur(data.base_vs_trips["base_eur_minor"])],
        ["Trip spending", _eur(data.base_vs_trips["trips_eur_minor"])],
        ["Cash", _eur(data.cash_vs_card["cash_eur_minor"])],
        ["Card", _eur(data.cash_vs_card["card_eur_minor"])],
        [
            "Emergency fund",
            f"{_eur(data.emergency_contributed_eur_minor)} of "
            f"{_eur(data.emergency_target_eur_minor)}",
        ],
    ]
    story.append(_kv_table(totals_rows))

    # Category chart.
    story.append(Paragraph("Spending by category", h2))
    story.append(_category_bar_chart(data))

    # Country chart.
    story.append(Paragraph("Spending by country", h2))
    story.append(_country_pie(data))

    # Per-trip cards.
    if data.trip_cards:
        story.append(Paragraph("Trips", h2))
        for card in data.trip_cards:
            story.append(
                Paragraph(
                    f"<b>{card.name}</b> ({card.country}"
                    f"{', ' + card.city if card.city else ''}) &nbsp; "
                    f"{card.start.isoformat()} to {card.end.isoformat()} "
                    f"&nbsp;&bull;&nbsp; {card.days} days",
                    body,
                )
            )
            story.append(
                Paragraph(
                    "Total: "
                    + _dual(card.total_eur_minor, card.total_sgd_minor),
                    body,
                )
            )
            story.append(Spacer(1, 4))

    # Timeline / highlights.
    story.append(Paragraph("Monthly spend", h2))
    story.append(_monthly_line_chart(data))

    story.append(Paragraph("Highlights", h2))
    if data.biggest_expenses:
        rows = [["Date", "Merchant", "Category", "Amount"]]
        for b in data.biggest_expenses:
            rows.append(
                [
                    b["occurred_on"].isoformat(),
                    b["merchant"] or "-",
                    b["category_name"],
                    _eur(b["amount_eur_minor"]),
                ]
            )
        story.append(_grid_table(rows))
    if data.most_expensive_trip:
        story.append(
            Paragraph(
                f"Most expensive trip: {data.most_expensive_trip['name']} "
                f"({_eur(data.most_expensive_trip['total_eur_minor'])})",
                body,
            )
        )
    if data.least_expensive_trip:
        story.append(
            Paragraph(
                f"Least expensive trip: {data.least_expensive_trip['name']} "
                f"({_eur(data.least_expensive_trip['total_eur_minor'])})",
                body,
            )
        )

    # Budget vs actual.
    if data.budget_vs_actual:
        story.append(Paragraph("Budget vs actual", h2))
        rows = [["Month", "Category", "Budget", "Spent"]]
        for r in data.budget_vs_actual:
            rows.append(
                [
                    r["month"].strftime("%Y-%m"),
                    r["category_name"],
                    _eur(r["budget_eur_minor"]),
                    _eur(r["spent_eur_minor"]),
                ]
            )
        story.append(_grid_table(rows))

    # Data coverage note.
    story.append(Paragraph("Data coverage", h2))
    span = (
        f"{data.date_span_start.isoformat()} to {data.date_span_end.isoformat()}"
        if data.date_span_start and data.date_span_end
        else "no transactions"
    )
    story.append(
        Paragraph(
            f"{data.transaction_count} transactions in window; "
            f"{data.unreviewed_count} unreviewed. Full data span: {span}.",
            note,
        )
    )

    doc.build(story)
    return buf.getvalue()


def _kv_table(rows: list[list[str]]) -> Table:
    table = Table(rows, colWidths=[70 * mm, 90 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), _BODY_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), _BOLD_FONT),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _grid_table(rows: list[list[str]]) -> Table:
    table = Table(rows, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), _BODY_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("FONTNAME", (0, 0), (-1, 0), _BOLD_FONT),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


# --- CSV / JSON / ZIP ---


def build_csv(session: Session, start: date, end: date) -> bytes:
    """Raw transactions in [start, end) as CSV bytes (stdlib csv)."""
    categories = {c.id: c.name for c in session.scalars(select(Category)).all()}
    accounts = {a.id: a.name for a in session.scalars(select(Account)).all()}
    rows = session.scalars(
        select(Transaction)
        .where(
            Transaction.profile_id == active_profile_id(session),
            Transaction.occurred_on >= start,
            Transaction.occurred_on < end,
        )
        .order_by(Transaction.occurred_on, Transaction.id)
    ).all()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        [
            "id",
            "occurred_on",
            "kind",
            "account",
            "category",
            "merchant",
            "country",
            "amount_minor",
            "currency",
            "amount_eur_minor",
            "amount_sgd_minor",
            "is_excluded",
            "is_reviewed",
        ]
    )
    for tx in rows:
        writer.writerow(
            [
                tx.id,
                tx.occurred_on.isoformat(),
                tx.kind.value,
                accounts.get(tx.account_id, ""),
                categories.get(tx.category_id, "") if tx.category_id else "",
                tx.merchant or "",
                tx.country or "",
                tx.amount_minor,
                tx.currency,
                tx.amount_eur_minor if tx.amount_eur_minor is not None else "",
                tx.amount_sgd_minor if tx.amount_sgd_minor is not None else "",
                int(tx.is_excluded),
                int(tx.is_reviewed),
            ]
        )
    return out.getvalue().encode("utf-8")


def build_json(data: ReportData) -> bytes:
    return build_preview(data).model_dump_json(indent=2).encode("utf-8")


def build_zip(pdf_bytes: bytes, csv_bytes: bytes, json_bytes: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("report.pdf", pdf_bytes)
        zf.writestr("transactions.csv", csv_bytes)
        zf.writestr("report.json", json_bytes)
    return buf.getvalue()
