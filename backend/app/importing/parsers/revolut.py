"""Revolut PDF statement parsers (two formats) plus a CSV parser.

Revolut produces two PDF shapes, both handled here:

1. **Account statement** (one currency): header "<CCY> Statement", a "Balance
   summary" table, then an "Account transactions ..." table with columns
   Date | Description | Money out | Money in | Balance. A top-up has a
   "From: *NNNN" sub-line.

2. **Consolidated "Custom Statement"**: per-currency sections "Personal Account
   (<CCY>)" each with a "Transaction statement" whose columns are Date |
   Description | Category | Money in/out (signed) | Balance | Tax withheld |
   Other taxes | Fees.

Both can contain the same transaction, so dedupe across formats relies on a
stable per-row hint (date + signed amount + normalised description).

A CSV parser is included for Revolut's exported CSV once a real export is
available; its header is validated so a layout change fails loudly.

Amounts use "S$"/"€"/"£" prefixes; the ISO currency is taken from the section
("<CCY> Statement" or "Personal Account (<CCY>)").
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import pdfplumber

from app.importing.base import (
    ParsedRow,
    ParsedStatement,
    ParseError,
    StatementParser,
)
from app.money import CURRENCY_EXPONENTS

_MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

# "19 Dec 2026" anywhere a row starts.
_ROW_DATE_RE = re.compile(r"^(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})\b")
# Money token: S$20.00, €1,234.56, -£5.00
_MONEY_RE = re.compile(r"-?[A-Z]?[$€£]\s?[\d,]+\.\d{2}")
_CARD_SUFFIX_RE = re.compile(r"\*(\d{3,4})")

_SYMBOL_TO_CCY = {"$": "SGD", "€": "EUR", "£": "GBP"}


def _parse_date(day: str, mon: str, year: str) -> date | None:
    m = _MONTHS.get(mon.upper())
    if m is None:
        return None
    return date(int(year), m, int(day))


def _money_to_minor(token: str, currency: str) -> int | None:
    neg = token.strip().startswith("-")
    digits = re.sub(r"[^\d.]", "", token)
    if not digits:
        return None
    try:
        minor = int((Decimal(digits) * 100).to_integral_value())
    except InvalidOperation:
        return None
    return -minor if neg else minor


class _RevolutBase(StatementParser):
    def _open_text(self, data: bytes) -> list[str]:
        try:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                return [p.extract_text() or "" for p in pdf.pages]
        except Exception as exc:
            raise ParseError(f"Could not open Revolut PDF: {exc}") from exc

    def _dedupe_hint(
        self, occurred: date, amount_minor: int, desc: str, balance: int | None = None
    ) -> str:
        # Normalise so the same transaction keys identically across the account
        # and consolidated formats: drop the "From: *NNNN" sub-line and collapse
        # whitespace. Include the running balance so two genuinely-distinct
        # same-day, same-amount transactions (which leave different balances) do
        # not collapse into one. Both formats print the balance, so this stays
        # stable across formats.
        norm = re.sub(r"\bfrom:\s*\*?\d+\b", "", desc, flags=re.IGNORECASE)
        norm = re.sub(r"\s+", " ", norm).strip().lower()[:50]
        bal = "" if balance is None else f"|{balance}"
        return f"revolut|{occurred.isoformat()}|{amount_minor}|{norm}{bal}"


# Column right-edge x-positions for the account-statement transaction table.
_X_OUT = 378.0
_X_IN = 455.0
_X_BALANCE = 556.0
_X_TOL = 16.0


class RevolutAccountStatementParser(_RevolutBase):
    """Format 1: single-currency account statement.

    Money out and money in are separate unsigned columns, told apart by the
    amount token's right edge (coordinate-based, like the OCBC parser), so the
    transaction sign is never guessed from the description.
    """

    source_id = "revolut_account_pdf"

    def detect(self, filename: str, data: bytes) -> bool:
        if not data.startswith(b"%PDF"):
            return False
        try:
            text = "\n".join(self._open_text(data))
        except ParseError:
            return False
        up = text.upper()
        return (
            "ACCOUNT TRANSACTIONS" in up
            and "CUSTOM STATEMENT" not in up
            and ("REVOLUT" in up or "E-MONEY" in up)
        )

    def _words_by_page(self, data: bytes) -> list[list[dict]]:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            return [p.extract_words(use_text_flow=False) for p in pdf.pages]

    def parse(self, filename: str, data: bytes) -> ParsedStatement:
        text = "\n".join(self._open_text(data))
        currency = self._detect_currency(text)
        opening, closing = self._balance_summary(text.splitlines(), currency)

        try:
            pages_words = self._words_by_page(data)
        except Exception as exc:
            raise ParseError(f"Could not read Revolut PDF words: {exc}") from exc

        rows = self._transactions_from_words(pages_words, currency, opening)

        return ParsedStatement(
            bank="Revolut",
            account_currency=currency,
            account_name=f"Revolut ({currency})",
            rows=rows,
            opening_balance_minor=opening,
            closing_balance_minor=closing,
        )

    def _detect_currency(self, text: str) -> str:
        # The statement leads with "<CCY>\nStatement".
        m = re.search(r"\b([A-Z]{3})\s*\n?\s*Statement\b", text)
        if m and m.group(1) in CURRENCY_EXPONENTS:
            return m.group(1)
        for sym, ccy in _SYMBOL_TO_CCY.items():
            if sym in text:
                return ccy
        return "SGD"

    def _balance_summary(
        self, lines: list[str], currency: str
    ) -> tuple[int | None, int | None]:
        for line in lines:
            if line.strip().startswith("Total"):
                money = _MONEY_RE.findall(line)
                if len(money) >= 4:
                    return (
                        _money_to_minor(money[0], currency),
                        _money_to_minor(money[-1], currency),
                    )
        return None, None

    def _transactions_from_words(
        self, pages_words: list[list[dict]], currency: str, opening: int | None
    ) -> list[ParsedRow]:
        # Collect raw clusters across all pages first, then derive each amount
        # from the running-balance delta (authoritative), carrying the balance
        # across page boundaries.
        clusters: list[dict] = []
        for words in pages_words:
            clusters.extend(self._page_clusters(words, currency))

        rows: list[ParsedRow] = []
        prev_balance = opening
        for c in clusters:
            balance = c["amounts"].get("balance")
            if balance is not None and prev_balance is not None:
                signed = balance - prev_balance
            else:
                # Fallback to the out/in columns when a balance is missing.
                if "out" in c["amounts"]:
                    signed = -abs(c["amounts"]["out"])
                elif "in" in c["amounts"]:
                    signed = abs(c["amounts"]["in"])
                else:
                    signed = 0
            if balance is not None:
                prev_balance = balance
            rows.append(self._build_cluster(c, currency, signed))
        return rows

    def _page_clusters(self, words: list[dict], currency: str) -> list[dict]:
        # Group words into visual lines by y.
        lines: list[list[dict]] = []
        for w in sorted(words, key=lambda x: (round(x["top"]), x["x0"])):
            if lines and abs(lines[-1][0]["top"] - w["top"]) <= 3:
                lines[-1].append(w)
            else:
                lines.append([w])
        for ln in lines:
            ln.sort(key=lambda x: x["x0"])

        # Find where the "Account transactions" table starts on this page: the
        # row after the "Date Description Money out Money in Balance" header.
        start = None
        for i, ln in enumerate(lines):
            text = " ".join(w["text"] for w in ln)
            if "Date" in text and "Description" in text and "Balance" in text:
                start = i + 1
                break
        if start is None:
            return []

        clusters: list[dict] = []
        current: dict | None = None
        for ln in lines[start:]:
            text = " ".join(w["text"] for w in ln).strip()
            if not text:
                continue
            low = text.lower()
            # Stop at the footer or the "Reverted transactions" section, whose
            # rows are reversals that must not affect the balance.
            if (
                low.startswith("report lost")
                or ("revolut" in low and "ltd" in low)
                or low.startswith("reverted")
                or low.startswith("pending")
            ):
                break
            m = _ROW_DATE_RE.match(text)
            amounts = self._amounts_by_column(ln, currency)
            if m and amounts:
                if current:
                    clusters.append(current)
                current = {
                    "date": _parse_date(*m.groups()),
                    "amounts": amounts,
                    "desc_first": self._desc_text(ln, m.end()),
                    "extra": [],
                }
            elif current is not None:
                current["extra"].append(text)
        if current:
            clusters.append(current)

        return clusters

    def _amounts_by_column(self, line: list[dict], currency: str) -> dict[str, int]:
        # Assign each money token to the nearest of the three columns by its
        # right edge. Amount widths vary, so use nearest-column (bounded) rather
        # than a tight tolerance: out ~378, in ~455, balance ~556.
        out: dict[str, int] = {}
        cols = (("out", _X_OUT), ("in", _X_IN), ("balance", _X_BALANCE))
        for w in line:
            if not _MONEY_RE.fullmatch(w["text"]):
                continue
            minor = _money_to_minor(w["text"], currency)
            if minor is None:
                continue
            x1 = w["x1"]
            col, dist = min(
                ((name, abs(x1 - cx)) for name, cx in cols), key=lambda t: t[1]
            )
            if dist <= 40:  # within the table's amount area
                out[col] = minor
        return out

    def _desc_text(self, line: list[dict], after_chars: int) -> str:
        # Description tokens: everything that is not a money amount and sits left
        # of the money columns.
        toks = [
            w["text"]
            for w in line
            if not _MONEY_RE.fullmatch(w["text"]) and w["x0"] < _X_OUT - _X_TOL
        ]
        text = " ".join(toks)
        # Drop the leading date (day, mon, year).
        return re.sub(r"^\d{1,2}\s+[A-Za-z]{3}\s+\d{4}\s*", "", text).strip()

    def _build_cluster(self, c: dict, currency: str, signed: int) -> ParsedRow:
        desc_full = " ".join([c["desc_first"], *c["extra"]]).strip()
        merchant = c["desc_first"].strip() or desc_full
        # Country hint: a trailing "(GB)" style code on a To:/From: line.
        country = None
        cm = re.search(r"\(([A-Z]{2})\)", desc_full)
        if cm:
            country = cm.group(1)
        card = _CARD_SUFFIX_RE.search(desc_full)

        return ParsedRow(
            amount_minor=signed,
            currency=currency,
            occurred_on=c["date"],
            description=desc_full or None,
            merchant=merchant or None,
            statement_country=country,
            dedupe_hint=self._dedupe_hint(
                c["date"], signed, desc_full, c["amounts"].get("balance")
            ),
            warnings=([f"card suffix *{card.group(1)}"] if card else []),
        )


class RevolutConsolidatedParser(_RevolutBase):
    """Format 2: consolidated 'Custom Statement' with per-currency sections."""

    source_id = "revolut_consolidated_pdf"

    def detect(self, filename: str, data: bytes) -> bool:
        if not data.startswith(b"%PDF"):
            return False
        try:
            text = "\n".join(self._open_text(data))
        except ParseError:
            return False
        up = text.upper()
        return "REVOLUT" in up and "CUSTOM STATEMENT" in up

    def parse(self, filename: str, data: bytes) -> ParsedStatement:
        text = "\n".join(self._open_text(data))
        lines = text.splitlines()
        rows: list[ParsedRow] = []
        current_ccy = "SGD"
        in_txn = False

        section_re = re.compile(r"Personal Account \(([A-Z]{3})\)")

        for raw in lines:
            line = raw.strip()
            up = line.upper()
            sec = section_re.search(line)
            if sec:
                current_ccy = sec.group(1)
                in_txn = False
                continue
            if up.startswith("TRANSACTION STATEMENT"):
                in_txn = True
                continue
            if not in_txn:
                continue
            if up.startswith("DATE ") or up.startswith("TOTAL"):
                continue
            m = _ROW_DATE_RE.match(line)
            if not m:
                continue
            occurred = _parse_date(*m.groups())
            money = _MONEY_RE.findall(line)
            if not money:
                continue
            # Columns: Money in/out (signed), Balance, Tax, Other, Fees.
            # The first money token is the signed transaction amount; the second
            # is the running balance (used in the dedupe hint).
            amount_minor = _money_to_minor(money[0], current_ccy) or 0
            balance = _money_to_minor(money[1], current_ccy) if len(money) > 1 else None
            rest = line[m.end():]
            for mt in money:
                rest = rest.replace(mt, "")
            # Trailing single word before the amounts is the Category.
            desc = re.sub(r"\s+", " ", rest).strip()
            category_hint = None
            cat_match = re.search(r"(Top up|Transfer|Exchange|Card payment)$", desc)
            if cat_match:
                category_hint = cat_match.group(1)
                desc = desc[: cat_match.start()].strip()

            is_topup = category_hint in {"Top up", "Transfer", "Exchange"}
            signed = amount_minor
            rows.append(
                ParsedRow(
                    amount_minor=signed,
                    currency=current_ccy,
                    occurred_on=occurred,
                    description=desc or None,
                    merchant=desc or None,
                    category_hint_text=None if is_topup else category_hint,
                    dedupe_hint=self._dedupe_hint(occurred, signed, desc, balance),
                )
            )

        if not rows:
            raise ParseError("No Revolut transactions found")

        # The consolidated file may hold multiple currencies; attach rows to the
        # first currency's account and let per-row account routing (future) or a
        # single-currency assumption handle the rest. Here we emit one statement
        # per the dominant currency.
        currency = rows[0].currency
        return ParsedStatement(
            bank="Revolut",
            account_currency=currency,
            account_name=f"Revolut ({currency})",
            rows=[r for r in rows if r.currency == currency],
            warnings=(
                ["Multiple currencies in file; only the first pocket imported"]
                if len({r.currency for r in rows}) > 1
                else []
            ),
        )


class RevolutCsvParser(StatementParser):
    """Revolut CSV export parser.

    Validates the header against the known Revolut schema so a format change
    fails loudly instead of importing garbage. Columns (typical):
    Type, Product, Started Date, Completed Date, Description, Amount, Fee,
    Currency, State, Balance.
    """

    source_id = "revolut_csv"

    _REQUIRED = {"Completed Date", "Description", "Amount", "Currency"}

    def detect(self, filename: str, data: bytes) -> bool:
        if not filename.lower().endswith(".csv"):
            return False
        try:
            header = data.decode("utf-8", "replace").splitlines()[0]
        except IndexError:
            return False
        cols = {c.strip() for c in header.split(",")}
        return self._REQUIRED.issubset(cols)

    def parse(self, filename: str, data: bytes) -> ParsedStatement:
        text = data.decode("utf-8", "replace")
        reader = csv.DictReader(io.StringIO(text))
        if reader.fieldnames is None or not self._REQUIRED.issubset(
            {c.strip() for c in reader.fieldnames}
        ):
            raise ParseError("Revolut CSV header does not match the expected schema")

        rows: list[ParsedRow] = []
        currency = "EUR"
        warnings: list[str] = []
        for i, rec in enumerate(reader, start=2):
            rec = {k.strip(): (v or "").strip() for k, v in rec.items()}
            if rec.get("State") and rec["State"].upper() != "COMPLETED":
                continue  # skip pending/reverted
            currency = rec.get("Currency") or currency
            if currency not in CURRENCY_EXPONENTS:
                warnings.append(f"Line {i}: unsupported currency {currency}")
                continue
            occurred = self._parse_dt(
                rec.get("Completed Date") or rec.get("Started Date") or ""
            )
            if occurred is None:
                warnings.append(f"Line {i}: unreadable date")
                continue
            amount = self._csv_amount(rec.get("Amount", ""), currency)
            if amount is None:
                warnings.append(f"Line {i}: unreadable amount")
                continue
            fee = self._csv_amount(rec.get("Fee", "0"), currency) or 0
            desc = rec.get("Description") or rec.get("Type") or ""
            rows.append(
                ParsedRow(
                    amount_minor=amount - abs(fee),  # fee deepens an outflow
                    currency=currency,
                    occurred_on=occurred,
                    description=desc or None,
                    merchant=desc or None,
                    fee_minor=abs(fee) or None,
                    dedupe_hint=(
                        f"revolut|{occurred.isoformat()}|{amount}|"
                        f"{desc.lower()[:40]}"
                    ),
                )
            )

        return ParsedStatement(
            bank="Revolut",
            account_currency=currency,
            account_name=f"Revolut ({currency})",
            rows=rows,
            warnings=warnings,
        )

    def _parse_dt(self, text: str) -> date | None:
        text = text.strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(text[: len(fmt) + 6], fmt).date()
            except ValueError:
                continue
        # Try just the date part.
        try:
            return datetime.strptime(text.split()[0], "%Y-%m-%d").date()
        except (ValueError, IndexError):
            return None

    def _csv_amount(self, text: str, currency: str) -> int | None:
        text = text.strip().replace(",", "")
        if not text:
            return None
        try:
            return int((Decimal(text) * 100).to_integral_value())
        except InvalidOperation:
            return None
