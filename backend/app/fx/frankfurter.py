"""Client for the Frankfurter ECB exchange-rate API.

https://frankfurter.dev — free, no API key. We pin ``providers=ecb`` for a
single, stable source.

The v2 ``/rates`` endpoint returns a JSON array, one object per quote:
``[{"date": "2026-12-11", "base": "EUR", "quote": "SGD", "rate": 1.4024}]``.
The API resolves weekends/holidays to the most recent prior publication and
reports the actual date in each row's ``date``. A date with no data yet (e.g. a
future date) returns ``[]``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import httpx

BASE_URL = "https://api.frankfurter.dev/v2"


class FrankfurterError(Exception):
    """Raised when the rate API cannot be reached or returns bad data."""


@dataclass(frozen=True)
class RateResult:
    """A fetched rate set: the resolved date and quote-per-base values.

    ``rate_date`` is the date the API actually used (may precede the request on
    weekends/holidays). Empty ``rates`` means the API had no data for the date.
    """

    base: str
    rate_date: date | None
    rates: dict[str, Decimal]


def _parse_response(payload: object, base: str) -> RateResult:
    if not isinstance(payload, list):
        raise FrankfurterError(f"Unexpected response shape: {payload!r}")
    if not payload:
        return RateResult(base=base, rate_date=None, rates={})
    rates: dict[str, Decimal] = {}
    rate_date: date | None = None
    try:
        for row in payload:
            rates[row["quote"]] = Decimal(str(row["rate"]))
            rate_date = date.fromisoformat(row["date"])
    except (KeyError, TypeError, ValueError) as exc:
        raise FrankfurterError(f"Unexpected row shape: {payload!r}") from exc
    return RateResult(base=base, rate_date=rate_date, rates=rates)


def fetch_rates(
    on: date,
    base: str,
    quotes: list[str],
    *,
    client: httpx.Client | None = None,
    timeout: float = 10.0,
) -> RateResult:
    """Fetch ECB rates for ``base`` into each of ``quotes`` on date ``on``.

    Pass a preconfigured ``client`` (used in tests to inject a transport).
    Returns a result with empty ``rates`` when the API has no data for the date.
    """
    params = {
        "date": on.isoformat(),
        "base": base,
        "quotes": ",".join(quotes),
        "providers": "ecb",
    }
    owns_client = client is None
    client = client or httpx.Client(timeout=timeout)
    try:
        resp = client.get(f"{BASE_URL}/rates", params=params)
        resp.raise_for_status()
        return _parse_response(resp.json(), base)
    except httpx.HTTPError as exc:
        raise FrankfurterError(str(exc)) from exc
    finally:
        if owns_client:
            client.close()
