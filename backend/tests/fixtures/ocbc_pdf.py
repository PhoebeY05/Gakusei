"""Build synthetic OCBC-style statement PDFs for committed tests.

Reproduces the OCBC FRANK ACCOUNT layout closely enough to exercise the parser:
the period header, the column header row, a BALANCE B/F row, transactions with a
running balance (amounts right-aligned in the Withdrawal/Deposit/Balance
columns), multi-line descriptions with a DD/MM/YY card date, a CCY CONVERSION
FEE row followed by its purchase, a page break, an interest row dated in the
next month, and BALANCE C/F + totals. Not encrypted (the parser opens both).
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

PAGE_W, PAGE_H = A4

# Right-edge x-positions mirroring the real statement's columns.
# Spread the left columns so adjacent tokens never merge in extraction.
# (Kept right of the parser's x>=85 margin filter; the real statement uses
# similar positions but with font metrics that avoid token merges.)
X_TXN_DATE = 92
X_VAL_DATE = 132
X_DESC = 178
X_WITHDRAWAL_R = 379
X_DEPOSIT_R = 464
X_BALANCE_R = 560


@dataclass
class Txn:
    txn_date: str  # "01 JUL"
    val_date: str  # "01 JUL"
    desc_lines: list[str]  # ["DEBIT PURCHASE", "25/06/26", "xx-9609 CHAGEE", "S"]
    withdrawal: str | None  # "2.56"
    deposit: str | None
    balance: str  # running balance "2,988.85"
    extra: list[Txn] = field(default_factory=list)


def build_ocbc_pdf(
    *,
    period: str = "1 JUL 2026 TO 31 JUL 2026",
    opening: str = "2,991.41",
    closing: str,
    total_withdrawals: str,
    total_deposits: str,
    txns: list[Txn],
    page_break_after: int | None = None,
) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)

    def text(x: float, top: float, s: str, *, right: bool = False) -> None:
        y = PAGE_H - top
        c.setFont("Helvetica", 9)
        if right:
            c.drawRightString(x, y, s)
        else:
            c.drawString(x, y, s)

    def header(top: float) -> float:
        text(X_DESC, top, "STATEMENT OF ACCOUNT")
        text(430, top, "Page 1 of 1")
        text(X_DESC, top + 14, f"OCBC FRANK ACCOUNT {period}")
        text(X_DESC, top + 28, "Account No. 694097601001")
        text(X_TXN_DATE, top + 44, "Transaction")
        text(X_VAL_DATE, top + 44, "Value")
        text(X_TXN_DATE, top + 54, "Date")
        text(X_VAL_DATE, top + 54, "Date")
        text(X_DESC, top + 54, "Description")
        text(X_WITHDRAWAL_R - 40, top + 54, "Withdrawal")
        text(X_DEPOSIT_R - 30, top + 54, "Deposit")
        text(X_BALANCE_R - 30, top + 54, "Balance")
        return top + 70

    top = header(70)
    text(X_DESC, top, "BALANCE B/F")
    text(X_BALANCE_R, top, opening, right=True)
    top += 16

    for i, t in enumerate(txns):
        text(X_TXN_DATE, top, t.txn_date)
        text(X_VAL_DATE, top, t.val_date)
        text(X_DESC, top, t.desc_lines[0])
        if t.withdrawal:
            text(X_WITHDRAWAL_R, top, t.withdrawal, right=True)
        if t.deposit:
            text(X_DEPOSIT_R, top, t.deposit, right=True)
        text(X_BALANCE_R, top, t.balance, right=True)
        for extra_line in t.desc_lines[1:]:
            top += 11
            text(X_DESC, top, extra_line)
        top += 16

        if page_break_after is not None and i == page_break_after:
            c.showPage()
            top = header(70)

    text(X_DESC, top, "BALANCE C/F")
    text(X_BALANCE_R, top, closing, right=True)
    top += 16
    text(X_DESC, top, "Total Withdrawals/Deposits")
    text(X_WITHDRAWAL_R, top, total_withdrawals, right=True)
    text(X_DEPOSIT_R, top, total_deposits, right=True)

    c.showPage()
    c.save()
    return buf.getvalue()


def simple_statement() -> bytes:
    """Three expenses + one deposit, reconciles 2991.41 -> 3078.27.

    2991.41 - 2.56 - 1.90 + 89.42 - ... let's compute exactly:
    2991.41 - 2.56 = 2988.85
          - 1.90 = 2986.95
          + 89.42 = 3076.37
    """
    return build_ocbc_pdf(
        opening="2,991.41",
        closing="3,076.37",
        total_withdrawals="4.46",
        total_deposits="89.42",
        txns=[
            Txn("01 JUL", "01 JUL", ["DEBIT PURCHASE", "25/06/26", "xx-9609 CHAGEE", "S"], "2.56", None, "2,988.85"),
            Txn("02 JUL", "02 JUL", ["DEBIT PURCHASE", "27/06/26", "xx-9609 KOI THE", "S"], "1.90", None, "2,986.95"),
            Txn("02 JUL", "02 JUL", ["IBG GIRO", "SUPP", "National University"], None, "89.42", "3,076.37"),
        ],
    )


def fx_fee_statement() -> bytes:
    """A CCY CONVERSION FEE row followed by its purchase.

    2000.00 - 0.11 (fee) = 1999.89
            - 3.98 (purchase) = 1995.91
    """
    return build_ocbc_pdf(
        opening="2,000.00",
        closing="1,995.91",
        total_withdrawals="4.09",
        total_deposits="0.00",
        txns=[
            Txn("13 JUL", "13 JUL", ["CCY CONVERSION FEE", "FOR: 3.98 SGD"], "0.11", None, "1,999.89"),
            Txn("13 JUL", "13 JUL", ["DEBIT PURCHASE", "10/07/26", "xx-9609 APPLE.COM/BILL", "I"], "3.98", None, "1,995.91"),
        ],
    )


def page_break_fee_statement() -> bytes:
    """FX fee is the last row of page 1; its purchase is first on page 2.

    2000.00 - 5.00 = 1995.00 (filler)
            - 0.11 (fee, end of page 1) = 1994.89
            - 3.98 (purchase, start of page 2) = 1990.91
    """
    return build_ocbc_pdf(
        opening="2,000.00",
        closing="1,990.91",
        total_withdrawals="9.09",
        total_deposits="0.00",
        page_break_after=1,
        txns=[
            Txn("12 JUL", "12 JUL", ["DEBIT PURCHASE", "11/07/26", "xx-9609 TESCO", "S"], "5.00", None, "1,995.00"),
            Txn("13 JUL", "13 JUL", ["CCY CONVERSION FEE", "FOR: 3.98 SGD"], "0.11", None, "1,994.89"),
            Txn("13 JUL", "13 JUL", ["DEBIT PURCHASE", "10/07/26", "xx-9609 APPLE.COM/BILL", "I"], "3.98", None, "1,990.91"),
        ],
    )


def year_rollover_statement() -> bytes:
    """December statement with a 01 JAN interest row (next year).

    1000.00 + 2.35 (interest, 01 JAN) = 1002.35
    """
    return build_ocbc_pdf(
        period="1 DEC 2026 TO 31 DEC 2026",
        opening="1,000.00",
        closing="1,002.35",
        total_withdrawals="0.00",
        total_deposits="2.35",
        txns=[
            Txn("01 JAN", "31 DEC", ["INTEREST CREDIT"], None, "2.35", "1,002.35"),
        ],
    )
