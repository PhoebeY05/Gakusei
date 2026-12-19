"""YouTrip PDF statement parser.

Layout (from real samples):
- Header: name, "My <CCY> Statement", period "D Mon YYYY to D Mon YYYY",
  "Issued on ... (SGT)".
- Columns: Completed Date (SGT) | Description | Money Out | Money In | Balance.
  Date is on one line, the time ("10:11 AM") on the next; the description wraps
  across two lines as "NAME,CITY,COUNTRY" (country often truncated).
- Opening Balance and Closing Balance rows bracket the transactions and drive
  reconciliation.
- Amounts are "$x.yz"; Money Out vs Money In vs Balance are distinguished by
  x-position, not sign.

Strategy: extract words with coordinates, group them into visual rows by y, then
assign each amount token to a column by its x-band (learned from the header
positions). Transactions are anchored on a date token ("D Mon YYYY").
"""

from __future__ import annotations

import io
import re
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pdfplumber

from app.importing.base import (
    ParsedRow,
    ParsedStatement,
    ParseError,
    StatementParser,
)
from app.importing.countries import resolve_country

SGT = ZoneInfo("Asia/Singapore")
UTC = ZoneInfo("UTC")

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

_DATE_RE = re.compile(r"^(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})$")
_AMOUNT_RE = re.compile(r"^\$?([\d,]+\.\d{2})$")
_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})\s*(AM|PM)$", re.IGNORECASE)


def _parse_date(text: str) -> date | None:
    m = _DATE_RE.match(text.strip())
    if not m:
        return None
    day, mon, year = m.groups()
    month = _MONTHS.get(mon.lower())
    if month is None:
        return None
    return date(int(year), month, int(day))


def _parse_amount_minor(text: str) -> int | None:
    m = _AMOUNT_RE.match(text.strip())
    if not m:
        return None
    return int((Decimal(m.group(1).replace(",", "")) * 100).to_integral_value())


class YouTripParser(StatementParser):
    source_id = "youtrip_pdf"

    def detect(self, filename: str, data: bytes) -> bool:
        if not data.startswith(b"%PDF"):
            return False
        name = filename.lower()
        if "youtrip" in name:
            return True
        try:
            text = self._first_page_text(data)
        except Exception:
            return False
        return "youtrip" in text.lower() or "you technologies" in text.lower()

    def _first_page_text(self, data: bytes) -> str:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            return pdf.pages[0].extract_text() or ""

    def parse(self, filename: str, data: bytes) -> ParsedStatement:
        try:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                words = []
                full_text_parts = []
                for page in pdf.pages:
                    words.extend(page.extract_words(use_text_flow=False))
                    full_text_parts.append(page.extract_text() or "")
                full_text = "\n".join(full_text_parts)
        except Exception as exc:  # pragma: no cover - corrupt file
            raise ParseError(f"Could not open YouTrip PDF: {exc}") from exc

        currency = self._detect_currency(full_text)
        period_start, period_end = self._detect_period(full_text)
        x_bands = self._column_bands(words)

        rows_by_y = self._group_rows(words)
        opening, closing, txn_rows = self._classify_rows(rows_by_y, x_bands)

        parsed_rows: list[ParsedRow] = []
        for row in txn_rows:
            parsed = self._row_to_parsed(row, x_bands, currency)
            if parsed is not None:
                parsed_rows.append(parsed)

        return ParsedStatement(
            bank="YouTrip",
            account_currency=currency,
            account_name=f"YouTrip ({currency})",
            rows=parsed_rows,
            opening_balance_minor=opening,
            closing_balance_minor=closing,
            period_start=period_start,
            period_end=period_end,
        )

    # --- Header parsing ---

    def _detect_currency(self, text: str) -> str:
        m = re.search(r"My\s+([A-Z]{3})\s+Statement", text)
        if m:
            return m.group(1)
        m = re.search(r"\b(SGD|EUR|USD|GBP)\s+Statement", text)
        return m.group(1) if m else "SGD"

    def _detect_period(self, text: str) -> tuple[date | None, date | None]:
        m = re.search(
            r"(\d{1,2}\s+[A-Za-z]{3}\s+\d{4})\s+to\s+(\d{1,2}\s+[A-Za-z]{3}\s+\d{4})",
            text,
        )
        if not m:
            return None, None
        return _parse_date(m.group(1)), _parse_date(m.group(2))

    # --- Column geometry ---

    def _column_bands(self, words: list[dict]) -> dict[str, float]:
        """Find representative x-centres for Money Out, Money In, Balance.

        Anchors on the "Out", "In", "Balance" header tokens. The "In" of the
        "Money In" header is the one to the right of "Money"; a stray "(in SGT)"
        token on the far left is ignored by requiring x0 > 300.
        """
        centres: dict[str, float] = {}
        for w in words:
            t = w["text"].strip().lower()
            cx = (w["x0"] + w["x1"]) / 2
            if w["x0"] < 300:
                continue  # left-hand columns (date/description) and footnotes
            if t == "out" and "out" not in centres:
                centres["out"] = cx
            elif t == "in" and "in" not in centres:
                centres["in"] = cx
            elif t == "balance" and "balance" not in centres:
                centres["balance"] = cx
        # Sensible fallbacks on a 595pt-wide A4 page.
        centres.setdefault("out", 388.0)
        centres.setdefault("in", 465.0)
        centres.setdefault("balance", 541.0)
        return centres

    # --- Row grouping ---

    def _group_rows(self, words: list[dict]) -> list[list[dict]]:
        """Cluster words into visual rows by their vertical position."""
        rows: list[list[dict]] = []
        for w in sorted(words, key=lambda x: (round(x["top"]), x["x0"])):
            placed = False
            for row in rows:
                if abs(row[0]["top"] - w["top"]) <= 4:
                    row.append(w)
                    placed = True
                    break
            if not placed:
                rows.append([w])
        for row in rows:
            row.sort(key=lambda x: x["x0"])
        rows.sort(key=lambda r: r[0]["top"])
        return rows

    def _row_text(self, row: list[dict]) -> str:
        return " ".join(w["text"] for w in row)

    # --- Row classification ---

    def _classify_rows(
        self, rows: list[list[dict]], x_bands: dict[str, float]
    ) -> tuple[int | None, int | None, list[dict]]:
        """Pull opening/closing balances and collect transaction clusters.

        A transaction visually spans the date line, a description line, and a
        time line. We anchor on the row that starts with a date, then attach the
        following description/time rows until the next date or a balance row.
        """
        opening: int | None = None
        closing: int | None = None

        # First pass: locate the opening/closing balance amounts.
        for row in rows:
            text = self._row_text(row).lower()
            if "opening balance" in text:
                opening = self._last_amount(row)
            elif "closing balance" in text:
                closing = self._last_amount(row)

        # Identify date-anchor rows that are real transactions (not the
        # opening/closing balance rows, which also start with a date).
        anchors: list[tuple[float, date]] = []
        balance_tops: list[float] = []
        for row in rows:
            low = self._row_text(row).lower()
            top = row[0]["top"]
            if "opening balance" in low or "closing balance" in low:
                balance_tops.append(top)
                continue
            d = self._row_date(row)
            if d is not None:
                anchors.append((top, d))

        if not anchors:
            return opening, closing, []

        # Build a cluster per anchor. Assign every content row (description,
        # time, amount) to the nearest anchor by vertical distance, as a
        # transaction's lines straddle its date line. Rows nearer a balance row
        # than any anchor are left out.
        anchor_tops = [t for t, _ in anchors]
        clusters: list[dict] = [
            {"date": d, "rows": [], "amounts": [], "desc": []} for _, d in anchors
        ]
        for row in rows:
            low = self._row_text(row).lower()
            if "opening balance" in low or "closing balance" in low:
                continue
            top = row[0]["top"]
            nearest_anchor = min(range(len(anchors)), key=lambda i: abs(anchor_tops[i] - top))
            anchor_dist = abs(anchor_tops[nearest_anchor] - top)
            # Skip rows that clearly belong to a balance line, not a txn.
            if balance_tops and min(abs(bt - top) for bt in balance_tops) < anchor_dist:
                continue
            # Ignore rows far from any transaction (headers, footnotes).
            if anchor_dist > 30:
                continue
            clusters[nearest_anchor]["rows"].append(row)
            self._collect_row(clusters[nearest_anchor], row, x_bands)

        return opening, closing, clusters

    def _row_date(self, row: list[dict]) -> date | None:
        # A date spans three adjacent tokens: "15" "Oct" "2026".
        texts = [w["text"] for w in row]
        for i in range(len(texts) - 2):
            candidate = " ".join(texts[i : i + 3])
            d = _parse_date(candidate)
            if d is not None:
                return d
        return None

    def _collect_row(
        self, cluster: dict, row: list[dict], x_bands: dict[str, float]
    ) -> None:
        # Indices that form a 3-token date ("18" "Oct" "2026") are skipped so
        # the day/year numbers are not mistaken for description or amounts.
        texts = [w["text"] for w in row]
        date_idx: set[int] = set()
        for i in range(len(texts) - 2):
            if _parse_date(" ".join(texts[i : i + 3])) is not None:
                date_idx.update({i, i + 1, i + 2})

        for i, w in enumerate(row):
            if i in date_idx:
                continue
            t = w["text"]
            # Combined time token "10:11" + "AM" handled below; skip here.
            if re.match(r"^\d{1,2}:\d{2}$", t) or t.upper() in ("AM", "PM"):
                continue
            amt = _parse_amount_minor(t)
            if amt is not None:
                cx = (w["x0"] + w["x1"]) / 2
                cluster["amounts"].append((cx, amt))
            else:
                cluster["desc"].append((w, t))

        # Capture a time if present. YouTrip splits it as "10:11" then "AM".
        for i, w in enumerate(row):
            if re.match(r"^\d{1,2}:\d{2}$", w["text"]):
                hh, mm = w["text"].split(":")
                ampm = ""
                if i + 1 < len(row) and row[i + 1]["text"].upper() in ("AM", "PM"):
                    ampm = row[i + 1]["text"].upper()
                if "time" not in cluster:
                    cluster["time"] = (int(hh), int(mm), ampm or "AM")

    def _last_amount(self, row: list[dict]) -> int | None:
        amounts = [
            _parse_amount_minor(w["text"])
            for w in row
            if _parse_amount_minor(w["text"]) is not None
        ]
        return amounts[-1] if amounts else None

    # --- Cluster -> ParsedRow ---

    def _row_to_parsed(
        self, cluster: dict, x_bands: dict[str, float], currency: str
    ) -> ParsedRow | None:
        amounts: list[tuple[float, int]] = cluster["amounts"]
        if not amounts:
            return None

        # Classify each amount by nearest column band.
        money_out = money_in = None
        for cx, amt in amounts:
            col = min(x_bands, key=lambda k: abs(x_bands[k] - cx))
            if col == "out":
                money_out = amt
            elif col == "in":
                money_in = amt
            # 'balance' amounts are ignored for the transaction value.

        if money_out is None and money_in is None:
            return None

        # Sign: money out is negative (expense), money in positive (income).
        if money_out is not None:
            amount_minor = -money_out
        else:
            amount_minor = money_in or 0

        occurred_on: date = cluster["date"]
        occurred_at_utc = None
        if "time" in cluster:
            hh, mm, ampm = cluster["time"]
            if ampm.upper() == "PM" and hh != 12:
                hh += 12
            elif ampm.upper() == "AM" and hh == 12:
                hh = 0
            local = datetime(
                occurred_on.year,
                occurred_on.month,
                occurred_on.day,
                hh,
                mm,
                tzinfo=SGT,
            )
            occurred_at_utc = local.astimezone(UTC)

        desc_tokens = [t for _w, t in cluster["desc"]]
        description = " ".join(desc_tokens).strip() or None
        merchant, country = self._split_merchant_country(desc_tokens)

        dedupe_hint = (
            f"{occurred_on.isoformat()}|{amount_minor}|{(description or '')[:40]}"
        )

        return ParsedRow(
            amount_minor=amount_minor,
            currency=currency,
            occurred_on=occurred_on,
            occurred_at_utc=occurred_at_utc,
            source_timezone="Asia/Singapore" if occurred_at_utc else None,
            description=description,
            merchant=merchant,
            statement_country=country,
            dedupe_hint=dedupe_hint,
        )

    def _split_merchant_country(
        self, tokens: list[str]
    ) -> tuple[str | None, str | None]:
        """Descriptions look like "NAME,CITY,COUNTRY" (country truncated)."""
        joined = " ".join(tokens).strip()
        if not joined:
            return None, None
        parts = [p.strip() for p in joined.split(",") if p.strip()]
        if not parts:
            return joined or None, None
        country = resolve_country(parts[-1]) if len(parts) >= 2 else None
        merchant = parts[0]
        return merchant or None, country
