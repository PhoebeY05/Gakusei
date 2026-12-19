"""Build synthetic Revolut-style statement PDFs for committed tests.

Covers the account-statement format (separate Money out / Money in columns, a
running balance, To:/From: sub-lines, a Reverted section that must be ignored)
and a minimal consolidated 'Custom Statement' with a per-currency section.
Column x-positions mirror the real statement so the coordinate parser exercises
the same geometry.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

PAGE_W, PAGE_H = A4

X_DATE = 43
X_DESC = 125
X_OUT_R = 378
X_IN_R = 455
X_BAL_R = 556


@dataclass
class RevTxn:
    date_str: str  # "6 Apr 2024"
    desc: str
    out: str | None  # "7.99"
    inn: str | None  # "200.00"
    balance: str  # "-7.55"
    sub: list[str] = field(default_factory=list)  # To:/From: lines


def _sym(currency: str) -> str:
    return {"SGD": "S$", "EUR": "\u20ac", "GBP": "\u00a3"}.get(currency, "S$")


def build_account_statement(
    *,
    currency: str = "GBP",
    opening: str = "0.44",
    out_total: str,
    in_total: str,
    closing: str,
    txns: list[RevTxn],
    reverted: list[RevTxn] | None = None,
) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    sym = _sym(currency)

    def text(x: float, top: float, s: str, *, right: bool = False) -> None:
        y = PAGE_H - top
        c.setFont("Helvetica", 9)
        if right:
            c.drawRightString(x, y, s)
        else:
            c.drawString(x, y, s)

    text(X_DATE, 60, currency)
    text(X_DATE, 72, "Statement")
    text(X_DATE, 100, "Revolut Bank UAB")

    # Balance summary.
    text(X_DATE, 150, "Balance summary")
    text(X_DATE, 170, "Total")
    text(260, 170, f"{sym}{opening}")
    text(X_OUT_R, 170, f"{sym}{out_total}", right=True)
    text(X_IN_R, 170, f"{sym}{in_total}", right=True)
    text(X_BAL_R, 170, f"{sym}{closing}", right=True)

    # Transactions table.
    top = 210
    text(X_DATE, top, "Account transactions from 1 April 2024 to 30 April 2024")
    top += 20
    text(X_DATE, top, "Date")
    text(X_DESC, top, "Description")
    text(X_OUT_R - 30, top, "Money out")
    text(X_IN_R - 25, top, "Money in")
    text(X_BAL_R - 25, top, "Balance")
    top += 18

    def render(rows: list[RevTxn], start_top: float) -> float:
        t = start_top
        for tx in rows:
            text(X_DATE, t, tx.date_str)
            text(X_DESC, t, tx.desc)
            if tx.out:
                text(X_OUT_R, t, f"{sym}{tx.out}", right=True)
            if tx.inn:
                text(X_IN_R, t, f"{sym}{tx.inn}", right=True)
            bal = tx.balance
            bal_str = (
                f"-{sym}{bal[1:]}" if bal.startswith("-") else f"{sym}{bal}"
            )
            text(X_BAL_R, t, bal_str, right=True)
            for s in tx.sub:
                t += 11
                text(X_DESC, t, s)
            t += 18
        return t

    top = render(txns, top)

    if reverted:
        top += 20
        text(X_DATE, top, "Reverted from 1 April 2024 to 30 April 2024")
        top += 16
        text(X_DATE, top, "Start date")
        text(X_DESC, top, "Description")
        top += 18
        render(reverted, top)

    c.showPage()
    c.save()
    return buf.getvalue()


def build_consolidated(*, currency: str = "SGD", txns: list[RevTxn]) -> bytes:
    """Minimal consolidated 'Custom Statement' single-currency section."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    sym = _sym(currency)

    def text(x: float, top: float, s: str) -> None:
        c.setFont("Helvetica", 9)
        c.drawString(x, PAGE_H - top, s)

    text(X_DATE, 60, "Custom Statement")
    text(X_DATE, 72, "Revolut Technologies Singapore Pte. Ltd.")
    text(X_DATE, 120, f"Personal Account ({currency})")
    text(X_DATE, 140, "Transaction statement")
    text(X_DATE, 160, "Date Description Category Money in Balance Tax Other Fees")
    top = 180
    for tx in txns:
        signed = f"{sym}{tx.inn}" if tx.inn else f"-{sym}{tx.out}"
        text(
            X_DATE,
            top,
            f"{tx.date_str} {tx.desc} Top up {signed} {sym}{tx.balance} "
            f"{sym}0.00 {sym}0.00 {sym}0.00",
        )
        top += 18
    text(X_DATE, top, f"Total {sym}0.00 {sym}0.00 {sym}0.00 {sym}0.00")
    c.showPage()
    c.save()
    return buf.getvalue()


def account_statement_simple() -> bytes:
    """Mixed in/out, reconciles 0.44 -> 100.45.

    0.44 - 7.99 = -7.55 ... no, keep it simple and consistent:
    0.44 + 200.00 (in) = 200.44
         - 100.00 (out) = 100.44
         + 0.01 (in) = 100.45
    """
    return build_account_statement(
        opening="0.44",
        out_total="100.00",
        in_total="200.01",
        closing="100.45",
        txns=[
            RevTxn("7 Apr 2024", "Payment from Surafel", None, "200.00", "200.44",
                   sub=["From: SURAFEL, 50743188"]),
            RevTxn("9 Apr 2024", "Close Brothers", "100.00", None, "100.44",
                   sub=["To: Www.cbpf.co, Card: 416549******0337"]),
            RevTxn("10 Apr 2024", "Interest", None, "0.01", "100.45"),
        ],
        reverted=[
            RevTxn("22 Apr 2024", "Clegg Gifford", "711.87", None, "0.00",
                   sub=["To: C G Insurance, London"]),
        ],
    )


def account_statement_eur() -> bytes:
    """EUR pocket with a card expense carrying a (FR) country hint.

    0.00 + 50.00 (in) = 50.00
         - 12.50 (out) = 37.50
    """
    return build_account_statement(
        currency="EUR",
        opening="0.00",
        out_total="12.50",
        in_total="50.00",
        closing="37.50",
        txns=[
            RevTxn("2 Feb 2027", "Top-up", None, "50.00", "50.00",
                   sub=["From: *0211"]),
            RevTxn("3 Feb 2027", "Cafe de Flore", "12.50", None, "37.50",
                   sub=["To: Cafe de Flore, Paris (FR) Card: 416549******0337"]),
        ],
    )


def consolidated_matching_topup() -> bytes:
    """Consolidated file containing the same SGD top-up as the account one."""
    return build_consolidated(
        currency="SGD",
        txns=[RevTxn("19 Dec 2026", "Apple Pay top-up by *0211", None, "20.00", "20.00")],
    )


def account_matching_topup() -> bytes:
    """Account-statement file with the same SGD top-up (for cross-format dedupe)."""
    return build_account_statement(
        currency="SGD",
        opening="0.00",
        out_total="0.00",
        in_total="20.00",
        closing="20.00",
        txns=[
            RevTxn("19 Dec 2026", "Apple Pay top-up by *0211", None, "20.00", "20.00",
                   sub=["From: *0211"]),
        ],
    )
