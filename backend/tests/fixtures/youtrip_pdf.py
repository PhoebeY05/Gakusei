"""Build synthetic YouTrip-style statement PDFs for committed tests.

Reproduces the real layout closely enough to exercise the parser: a header with
"My <CCY> Statement" and a period line, a column header row (Completed Date /
Description / Money Out / Money In / Balance), Opening/Closing balance rows, and
transactions whose date, two-line description, time, and amount sit at the same
x-positions as the real statement. No personal data is used.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

# x-positions (points) mirroring the real statement's columns.
X_DATE = 38
X_DESC = 143
X_OUT_RIGHT = 407  # right-aligned money-out column
X_IN_RIGHT = 482
X_BAL_RIGHT = 557

PAGE_W, PAGE_H = A4


@dataclass
class FixtureTxn:
    date_str: str  # "18 Oct 2026"
    desc_line1: str  # "SHOPEE SG MP,1"
    desc_line2: str  # "FUSIONOPOLI,SINGAPOR"
    time_str: str  # "10:11 AM"
    money_out: str | None  # "9.43" or None
    money_in: str | None
    balance: str  # "32.51"


def build_youtrip_pdf(
    *,
    currency: str = "SGD",
    period: str = "2 Oct 2026 to 31 Oct 2026",
    opening: str = "41.94",
    closing: str = "32.51",
    txns: list[FixtureTxn],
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

    # Header.
    text(X_DATE, 80, f"My {currency} Statement")
    text(X_DATE, 100, period)
    text(X_DATE, 120, "Issued on 19 Dec 2026, 3:34 PM (SGT)")
    text(X_DATE, 200, "Transactions")

    # Column header row (~top 242 in the real statement).
    text(X_DATE, 242, "Completed")
    text(X_DATE + 44, 242, "Date")
    text(X_DESC, 242, "Description")
    text(360, 242, "Money")
    text(393, 242, "Out")
    text(448, 242, "Money")
    text(475, 242, "In")
    text(526, 242, "Balance")
    text(X_DATE, 254, "(in SGT)")

    top = 277
    # Opening balance row.
    text(X_DATE, top, "2 Oct 2026")
    text(X_DESC, top, "Opening Balance")
    text(X_BAL_RIGHT, top, f"${opening}", right=True)

    top = 312
    for t in txns:
        # Description line 1 sits slightly above the date line.
        text(X_DESC, top, t.desc_line1)
        # Date line.
        text(X_DATE, top + 6, t.date_str)
        # Description line 2 + amount + balance on the mid line.
        text(X_DESC, top + 10, t.desc_line2)
        if t.money_out is not None:
            text(X_OUT_RIGHT, top + 9, f"${t.money_out}", right=True)
        if t.money_in is not None:
            text(X_IN_RIGHT, top + 9, f"${t.money_in}", right=True)
        text(X_BAL_RIGHT, top + 9, f"${t.balance}", right=True)
        # Time line.
        text(X_DATE, top + 20, t.time_str)
        top += 50

    # Closing balance row.
    text(X_DATE, top, "31 Oct 2026")
    text(X_DESC, top, "Closing Balance")
    text(X_BAL_RIGHT, top, f"${closing}", right=True)

    c.showPage()
    c.save()
    return buf.getvalue()


def single_txn_pdf() -> bytes:
    return build_youtrip_pdf(
        txns=[
            FixtureTxn(
                date_str="18 Oct 2026",
                desc_line1="SHOPEE SG MP,1",
                desc_line2="FUSIONOPOLI,SINGAPOR",
                time_str="10:11 AM",
                money_out="9.43",
                money_in=None,
                balance="32.51",
            )
        ],
    )


def multi_txn_pdf() -> bytes:
    """Two outflows and a top-up (money-in) that reconcile 41.94 -> 32.51.

    41.94 - 9.43 - 5.00 + 5.00 = 32.51.
    """
    return build_youtrip_pdf(
        txns=[
            FixtureTxn(
                "15 Oct 2026",
                "COFFEE BEAN,1",
                "ORCHARD,SINGAPOR",
                "09:00 AM",
                money_out="9.43",
                money_in=None,
                balance="32.51",
            ),
            FixtureTxn(
                "16 Oct 2026",
                "LUNCH PLACE,2",
                "PARIS,FRANC",
                "01:00 PM",
                money_out="5.00",
                money_in=None,
                balance="27.51",
            ),
            FixtureTxn(
                "17 Oct 2026",
                "REFUND,3",
                "ORCHARD,SINGAPOR",
                "11:00 AM",
                money_out=None,
                money_in="5.00",
                balance="32.51",
            ),
        ],
    )
