"""OCBC FRANK ACCOUNT PDF statement parser.

Layout (from real samples):
- RC4-encrypted with an owner password only; pdfplumber/pdfminer opens it with
  an empty password.
- Columns: Transaction Date | Value Date | Description | Cheque | Withdrawal |
  Deposit | Balance. Amounts are right-aligned; the column is decided by the
  token's right edge (x1): Withdrawal ~379, Deposit ~464, Balance ~560.
- Dates are "DD MON" with no year; the year comes from the statement period
  ("1 JUL 2026 TO 31 JUL 2026"). A transaction dated after the period end
  (e.g. "01 AUG" inside a July statement) rolls into the next month/year.
- A transaction spans several lines: the first carries the dates + amount +
  balance; following lines are extra description. Rows are anchored on the
  leftmost transaction-date token.
- BALANCE B/F (opening) and BALANCE C/F (closing) plus "Total Withdrawals/
  Deposits" drive reconciliation.
- FX: a "CCY CONVERSION FEE" row (a small withdrawal) is followed by "FOR: x
  SGD"; it belongs to the next DEBIT PURCHASE and can sit across a page break.
- The running balance is authoritative for amount direction (new - previous),
  which avoids any ambiguity about which column a value landed in.
- Rotated legal text sits in the far-left margin (x0 < ~85) and page-2 is a
  code legend; both are ignored.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pdfplumber

from app.importing.base import (
    ParsedRow,
    ParsedStatement,
    ParseError,
    StatementParser,
)

_MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

_DAYMON_RE = re.compile(r"^(\d{2})\s+([A-Z]{3})$")
_AMOUNT_RE = re.compile(r"^-?[\d,]+\.\d{2}$")
_PERIOD_RE = re.compile(
    r"(\d{1,2})\s+([A-Z]{3})\s+(\d{4})\s+TO\s+(\d{1,2})\s+([A-Z]{3})\s+(\d{4})"
)
_CARD_DATE_RE = re.compile(r"^\d{2}/\d{2}/\d{2}$")

# Column right-edge x-positions (points) and a tolerance band.
X_WITHDRAWAL = 379.0
X_DEPOSIT = 464.0
X_BALANCE = 560.0
X_MARGIN_MIN = 85.0  # drop rotated legal text left of this


def _amount_minor(text: str) -> int | None:
    if not _AMOUNT_RE.match(text):
        return None
    return int((Decimal(text.replace(",", "")) * 100).to_integral_value())


@dataclass
class _Row:
    top: float
    words: list[dict]


class OcbcParser(StatementParser):
    source_id = "ocbc_pdf"

    def detect(self, filename: str, data: bytes) -> bool:
        if not data.startswith(b"%PDF"):
            return False
        if "ocbc" in filename.lower():
            return True
        try:
            with pdfplumber.open(io.BytesIO(data), password="") as pdf:
                text = (pdf.pages[0].extract_text() or "").upper()
            return "OCBC" in text and "STATEMENT OF ACCOUNT" in text
        except Exception:
            return False

    def parse(self, filename: str, data: bytes) -> ParsedStatement:
        try:
            with pdfplumber.open(io.BytesIO(data), password="") as pdf:
                pages_words = [p.extract_words(use_text_flow=False) for p in pdf.pages]
                full_text = "\n".join((p.extract_text() or "") for p in pdf.pages)
        except Exception as exc:
            raise ParseError(f"Could not open OCBC PDF: {exc}") from exc

        period_start, period_end = self._detect_period(full_text)
        if period_start is None or period_end is None:
            raise ParseError("Could not find the statement period")

        rows = self._collect_rows(pages_words)
        opening, closing, parsed, warnings = self._extract_transactions(
            rows, period_start, period_end
        )

        return ParsedStatement(
            bank="OCBC",
            account_currency="SGD",
            account_name="OCBC FRANK ACCOUNT",
            rows=parsed,
            opening_balance_minor=opening,
            closing_balance_minor=closing,
            period_start=period_start,
            period_end=period_end,
            warnings=warnings,
        )

    # --- Header ---

    def _detect_period(self, text: str) -> tuple[date | None, date | None]:
        m = _PERIOD_RE.search(text.upper())
        if not m:
            return None, None
        d1, mon1, y1, d2, mon2, y2 = m.groups()
        start = date(int(y1), _MONTHS[mon1], int(d1))
        end = date(int(y2), _MONTHS[mon2], int(d2))
        return start, end

    # --- Row assembly ---

    def _collect_rows(self, pages_words: list[list[dict]]) -> list[_Row]:
        """Flatten pages into visual rows, dropping margin/legend noise.

        Page numbering restarts per page, so we keep page order and group by y
        within each page, then concatenate. The transaction stream is continuous
        across pages.
        """
        all_rows: list[_Row] = []
        for words in pages_words:
            # Drop rotated legal text (the reg number and side legal strip are
            # non-upright), far-left margin text, and anything right of the
            # balance column. Headers/legend are handled separately.
            kept = [
                w
                for w in words
                if w.get("upright", True)
                and X_MARGIN_MIN <= w["x0"] <= X_BALANCE + 20
            ]
            buckets: list[_Row] = []
            for w in sorted(kept, key=lambda x: (round(x["top"]), x["x0"])):
                placed = False
                for row in buckets:
                    if abs(row.top - w["top"]) <= 3:
                        row.words.append(w)
                        placed = True
                        break
                if not placed:
                    buckets.append(_Row(top=w["top"], words=[w]))
            buckets.sort(key=lambda r: r.top)
            for r in buckets:
                r.words.sort(key=lambda x: x["x0"])
            all_rows.extend(buckets)
        return all_rows

    def _row_text(self, row: _Row) -> str:
        return " ".join(w["text"] for w in row.words)

    def _leading_date(self, row: _Row) -> date | None:
        """A transaction row starts with a 'DD MON' transaction date."""
        texts = [w["text"] for w in row.words]
        if len(texts) >= 2:
            m = _DAYMON_RE.match(f"{texts[0]} {texts[1]}")
            if m:
                day, mon = m.groups()
                if mon in _MONTHS:
                    return date(2000, _MONTHS[mon], int(day))  # year filled later
        return None

    # Noise fragments that mark header/footer/legend rows, never transactions.
    _NOISE = (
        "STATEMENT OF ACCOUNT",
        "OCBC BANK",
        "CHULIA STREET",
        "PAGE ",
        " OF ",
        "DESCRIPTION CHEQUE",
        "VALUE DATE",
        "CODE DESCRIPTION",
        "DEPOSIT INSURANCE",
        "NON-BANK DEPOSITORS",
        "INTERNET BANKING",
        "CUSTOMER SERVICE",
        "RNB05",
        "NOITAROPROC",  # reversed rotated text
        "GNIKNAB",
    )

    def _is_continuation(self, row: _Row) -> bool:
        """A description continuation line: in the description column, short,
        no balance amount, and free of header/footer/legend markers."""
        if "balance" in self._amounts_by_column(row):
            return False
        text = self._row_text(row).upper()
        if any(marker in text for marker in self._NOISE):
            return False
        # Continuation text starts in the description column (x0 ~ 137) and is
        # not an excessively long line (legend/footer lines are very long).
        if not row.words:
            return False
        first_x0 = row.words[0]["x0"]
        if first_x0 > 240:  # amounts-only or far-right stray tokens
            return False
        return len(text) <= 60

    def _amounts_by_column(self, row: _Row) -> dict[str, int]:
        """Classify amount tokens into withdrawal/deposit/balance by right edge.

        A token is only assigned to a column when its right edge is within the
        tolerance band of that column, so a value sitting elsewhere (e.g. inside
        a description) is not mistaken for a balance.
        """
        tol = 14.0
        out: dict[str, int] = {}
        for w in row.words:
            minor = _amount_minor(w["text"])
            if minor is None:
                continue
            x1 = w["x1"]
            for col, cx in (
                ("withdrawal", X_WITHDRAWAL),
                ("deposit", X_DEPOSIT),
                ("balance", X_BALANCE),
            ):
                if abs(x1 - cx) <= tol:
                    out[col] = minor
                    break
        return out

    # --- Transaction extraction ---

    def _extract_transactions(
        self, rows: list[_Row], period_start: date, period_end: date
    ) -> tuple[int | None, int | None, list[ParsedRow], list[str]]:
        opening: int | None = None
        closing: int | None = None
        total_w: int | None = None
        total_d: int | None = None
        warnings: list[str] = []

        # Locate opening/closing/totals from text rows first.
        for row in rows:
            text = self._row_text(row).upper()
            cols = self._amounts_by_column(row)
            if "BALANCE B/F" in text and opening is None:
                opening = cols.get("balance")
            elif "BALANCE C/F" in text:
                closing = cols.get("balance")
            elif "TOTAL WITHDRAWALS/DEPOSITS" in text:
                amounts = [
                    _amount_minor(w["text"])
                    for w in row.words
                    if _amount_minor(w["text"]) is not None
                ]
                if len(amounts) >= 2:
                    total_w, total_d = amounts[-2], amounts[-1]

        # Build transaction clusters anchored on leading dates. A real anchor
        # row also carries a balance-column amount; this excludes the page-2
        # code legend, repeated page headers, and footer/legal text, none of
        # which have a value in the balance column. Continuation rows are kept
        # only while they look like description text (no stray balance amount).
        reached_cf = False
        clusters: list[dict] = []
        current: dict | None = None
        for row in rows:
            text = self._row_text(row).upper()
            if "BALANCE C/F" in text or "TOTAL WITHDRAWALS" in text:
                # End of the transaction table; ignore everything after.
                if current is not None:
                    clusters.append(current)
                    current = None
                reached_cf = True
                continue
            if reached_cf or "BALANCE B/F" in text:
                continue
            cols = self._amounts_by_column(row)
            d = self._leading_date(row)
            if d is not None and "balance" in cols:
                if current is not None:
                    clusters.append(current)
                current = {"date_md": d, "rows": [row]}
            elif current is not None and self._is_continuation(row):
                current["rows"].append(row)
            else:
                # A non-anchor, non-continuation row (header/legend/footer) ends
                # the current cluster without joining it.
                if current is not None:
                    clusters.append(current)
                    current = None
        if current is not None:
            clusters.append(current)

        prev_balance = opening
        parsed: list[ParsedRow] = []
        pending_fee: int | None = None  # a CCY CONVERSION FEE awaiting its purchase

        for cluster in clusters:
            built = self._build_row(
                cluster, period_start, period_end, prev_balance
            )
            if built is None:
                continue
            row_obj, new_balance, is_fee = built

            if is_fee:
                # Hold the fee; attach to the next purchase.
                pending_fee = (pending_fee or 0) + abs(row_obj.amount_minor)
                prev_balance = new_balance
                continue

            if pending_fee:
                # Fold the fee into the purchase so the row reflects the true
                # cost and the signed amounts still reconcile (the fee's own
                # balance delta was removed with its row).
                row_obj.fee_minor = pending_fee
                row_obj.amount_minor -= pending_fee  # amount is negative for spend
                row_obj.warnings.append(
                    f"Includes FX conversion fee of {pending_fee / 100:.2f} SGD"
                )
                pending_fee = None

            parsed.append(row_obj)
            prev_balance = new_balance

        if pending_fee:
            warnings.append(
                f"Unmatched FX conversion fee of {pending_fee / 100:.2f} SGD"
            )

        # Reconciliation cross-check against the printed totals.
        if total_w is not None and total_d is not None and opening is not None:
            net = total_d - total_w
            if closing is not None and opening + net != closing:
                warnings.append(
                    f"Totals row ({total_d} in / {total_w} out) does not match "
                    f"opening->closing"
                )

        return opening, closing, parsed, warnings

    def _build_row(
        self,
        cluster: dict,
        period_start: date,
        period_end: date,
        prev_balance: int | None,
    ) -> tuple[ParsedRow, int, bool] | None:
        rows: list[_Row] = cluster["rows"]
        first = rows[0]

        # The balance on the anchor row; amount direction derives from its delta.
        cols = self._amounts_by_column(first)
        balance = cols.get("balance")

        occurred_on = self._resolve_year(
            cluster["date_md"], period_start, period_end
        )

        # Description: tokens after the two date columns on the first row, plus
        # all following rows. A DD/MM/YY card date on line 2 is the real spend
        # date for DEBIT PURCHASE rows.
        desc_tokens: list[str] = []
        card_date: date | None = None
        first_texts = [w["text"] for w in first.words]
        # Skip the leading "DD MON DD MON" (transaction + value date).
        skip = 0
        if len(first_texts) >= 4 and _DAYMON_RE.match(
            f"{first_texts[2]} {first_texts[3]}"
        ):
            skip = 4
        elif len(first_texts) >= 2:
            skip = 2
        for t in first_texts[skip:]:
            if _amount_minor(t) is None:
                desc_tokens.append(t)
        for r in rows[1:]:
            for t in (w["text"] for w in r.words):
                if _CARD_DATE_RE.match(t) and card_date is None:
                    card_date = self._parse_card_date(t)
                elif _amount_minor(t) is None:
                    desc_tokens.append(t)

        description = " ".join(desc_tokens).strip()
        is_fee = "CCY CONVERSION FEE" in description.upper()

        # Amount direction from the balance delta (authoritative).
        if balance is not None and prev_balance is not None:
            delta = balance - prev_balance
            amount_minor = delta  # negative = withdrawal, positive = deposit
            new_balance = balance
        else:
            # Fallback to column classification if balance is missing.
            w = cols.get("withdrawal")
            d = cols.get("deposit")
            amount_minor = (d or 0) - (w or 0)
            new_balance = balance if balance is not None else (prev_balance or 0)

        merchant = self._merchant_from(description)

        row = ParsedRow(
            amount_minor=amount_minor,
            currency="SGD",
            occurred_on=card_date or occurred_on,
            posted_on=occurred_on if card_date else None,
            description=description or None,
            merchant=merchant,
            dedupe_hint=(
                f"{(card_date or occurred_on).isoformat()}|{amount_minor}|"
                f"{description[:40]}"
            ),
        )
        return row, new_balance, is_fee

    def _resolve_year(
        self, date_md: date, period_start: date, period_end: date
    ) -> date:
        """Attach the correct year to a DD MON date using the period.

        Handles a statement spanning a year boundary (Dec->Jan) and rows dated
        just after the period end (e.g. 01 AUG interest in a July statement).
        """
        month, day = date_md.month, date_md.day
        # Try the start year, then the end year; pick the one that lands within
        # or just after the period.
        candidates = []
        for year in {period_start.year, period_end.year, period_end.year + 1}:
            try:
                candidates.append(date(year, month, day))
            except ValueError:
                continue
        # Prefer a date within [start, end]; else the closest one after start.
        in_period = [c for c in candidates if period_start <= c <= period_end]
        if in_period:
            return min(in_period)
        after = [c for c in candidates if c >= period_start]
        if after:
            return min(after)
        return min(candidates, key=lambda c: abs((c - period_start).days))

    def _parse_card_date(self, text: str) -> date | None:
        try:
            dd, mm, yy = text.split("/")
            return date(2000 + int(yy), int(mm), int(dd))
        except (ValueError, IndexError):
            return None

    def _merchant_from(self, description: str) -> str | None:
        """Best-effort merchant from the OCBC description lines.

        Strips the leading transaction-type words and the card prefix, and a
        trailing location letter ("...S" / "...I") that is stuck to the name.
        """
        if not description:
            return None
        text = description
        # Remove a card prefix like "xx-9609".
        text = re.sub(r"\bxx-\d{4}\b", "", text)
        # Remove leading known transaction types.
        for prefix in (
            "DEBIT PURCHASE",
            "FAST PAYMENT",
            "FUND TRANSFER",
            "PAYMENT/TRANSFER",
            "NETS QR",
            "IBG GIRO",
            "GIRO",
            "CASH WITHDRAWAL ATM",
            "CASH REBATE",
            "INTEREST CREDIT",
            "CREDIT ADVICE",
            "COLLECTION/TRANSFER",
        ):
            if text.upper().startswith(prefix):
                text = text[len(prefix):]
                break
        text = text.strip()
        # Drop a trailing standalone location letter.
        text = re.sub(r"\s+[SI]$", "", text)
        return text.strip() or None
