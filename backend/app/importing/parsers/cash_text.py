"""Cash-text parser: line-based plain-text cash expenses.

Format (see docs/cash-format.txt), one expense per line, fields separated by
" | ". Only the amount is required:

    amount | category | merchant/note | date | country | currency

Rules:
- amount may embed a currency ("30 EUR", "18.90 sgd"); default EUR.
- category matched loosely by the import pipeline later; here we keep the raw
  token as the description so categorisation rules can act on it. (The explicit
  category hint is resolved by the service against real Category rows.)
- date defaults to today (the import day); accepts YYYY-MM-DD or DD/MM/YYYY.
- country: a 2-letter code, else left to location tagging.
- '#' lines and blank lines are ignored.
- A malformed line is reported as a row warning and skipped; it never fails the
  whole file.

Because cash entries have no running balance, there is no reconciliation.
Each line's dedupe hint is its normalised content, so re-importing an appended
file only adds new lines.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.importing.base import ParsedRow, ParsedStatement, StatementParser
from app.importing.countries import resolve_country
from app.money import CURRENCY_EXPONENTS

_AMOUNT_RE = re.compile(r"^\s*([\d]+(?:\.\d{1,2})?)\s*([A-Za-z]{3})?\s*$")


def _parse_amount(token: str) -> tuple[int, str] | None:
    """Parse "4.50" or "30 EUR" into (minor_units, currency)."""
    m = _AMOUNT_RE.match(token)
    if not m:
        return None
    number, ccy = m.groups()
    currency = (ccy or "EUR").upper()
    if currency not in CURRENCY_EXPONENTS:
        return None
    try:
        minor = int((Decimal(number) * 100).to_integral_value())
    except InvalidOperation:
        return None
    return minor, currency


def _parse_date(token: str, default: date) -> date | None:
    token = token.strip()
    if not token:
        return default
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(token, fmt).date()
        except ValueError:
            continue
    return None


class CashTextParser(StatementParser):
    source_id = "cash_text"

    def detect(self, filename: str, data: bytes) -> bool:
        name = filename.lower()
        return name == "cash.txt" or name.endswith(".cash.txt")

    def parse(self, filename: str, data: bytes) -> ParsedStatement:
        text = data.decode("utf-8", errors="replace")
        today = date.today()
        rows: list[ParsedRow] = []
        warnings: list[str] = []

        for lineno, raw in enumerate(text.splitlines(), start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue

            parts = [p.strip() for p in line.split("|")]
            amount = _parse_amount(parts[0]) if parts else None
            if amount is None:
                warnings.append(f"Line {lineno}: could not read amount in {raw!r}")
                continue

            minor, currency = amount
            category_token = parts[1] if len(parts) > 1 else ""
            note = parts[2] if len(parts) > 2 else ""
            date_token = parts[3] if len(parts) > 3 else ""
            country_token = parts[4] if len(parts) > 4 else ""
            currency_token = parts[5] if len(parts) > 5 else ""

            # A trailing currency field overrides the default (not an embedded one).
            if currency_token:
                cc = currency_token.strip().upper()
                if cc in CURRENCY_EXPONENTS:
                    currency = cc
                else:
                    warnings.append(
                        f"Line {lineno}: unknown currency {currency_token!r}, "
                        f"using {currency}"
                    )

            occurred = _parse_date(date_token, today)
            if occurred is None:
                warnings.append(
                    f"Line {lineno}: could not read date {date_token!r}, using today"
                )
                occurred = today

            country = resolve_country(country_token) if country_token else None

            # Description carries the note and the category token so the
            # categorisation step can use either. A line's identity for dedupe
            # is its normalised content.
            description = note or category_token or None
            dedupe_hint = "cash|" + "|".join(
                p for p in [parts[0], category_token, note, date_token] if p
            )

            rows.append(
                ParsedRow(
                    amount_minor=-abs(minor),  # cash entries are expenses
                    currency=currency,
                    occurred_on=occurred,
                    description=description,
                    merchant=note or None,
                    statement_country=country,
                    dedupe_hint=dedupe_hint,
                    category_hint_text=category_token or None,
                    # Route each line to the matching cash wallet by currency.
                    account_name_override=f"Cash ({currency})",
                )
            )

        return ParsedStatement(
            bank="Cash",
            account_currency="EUR",  # the cash account the rows attach to
            account_name="Cash (EUR)",
            rows=rows,
            warnings=warnings,
        )
