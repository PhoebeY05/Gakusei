"""FX service: resolve rates (cache -> fetch -> fallback) and convert amounts.

Rate resolution for a (base, quote, date), in priority order:
  1. An exact cached row for that date.
  2. A fresh fetch from Frankfurter (ECB). The API already resolves weekends/
     holidays to the prior business day; we cache under the resolved date and
     also remember it for the requested date so repeats are instant and offline.
  3. The latest cached rate at or before the date (offline / future-date
     fallback), flagged as ``cached`` so callers can mark the row for review.

Statement-supplied rates (the bank's own applied rate) are handled by callers:
they pass the rate directly to ``convert_with_rate`` rather than resolving one.

All arithmetic uses Decimal; results are returned as integer minor units.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.fx.frankfurter import FrankfurterError, fetch_rates
from app.models.base import RateSource
from app.models.fx_rate import FxRate
from app.money import currency_exponent

# Currencies we proactively cache against EUR whenever we fetch.
TARGET_QUOTES = ["SGD", "GBP", "USD", "CHF"]


@dataclass(frozen=True)
class ResolvedRate:
    rate: Decimal  # units of quote per one unit of base
    base: str
    quote: str
    rate_date: date  # the date the rate actually applies to
    source: RateSource


class RateUnavailableError(Exception):
    """No rate could be resolved from cache or network for a pair/date."""


def _minor_to_decimal(minor: int, currency: str) -> Decimal:
    return Decimal(minor).scaleb(-currency_exponent(currency))


def _decimal_to_minor(amount: Decimal, currency: str) -> int:
    quantum = Decimal(1).scaleb(-currency_exponent(currency))
    return int((amount / quantum).quantize(Decimal(1), rounding=ROUND_HALF_UP))


class FxService:
    def __init__(self, session: Session, *, http_client: httpx.Client | None = None):
        self.session = session
        self._http = http_client

    # --- Cache access ---

    def _cached_exact(self, base: str, quote: str, on: date) -> FxRate | None:
        return self.session.scalar(
            select(FxRate).where(
                FxRate.base == base,
                FxRate.quote == quote,
                FxRate.rate_date == on,
            )
        )

    def _cached_for_request(self, base: str, quote: str, on: date) -> FxRate | None:
        # A prior request for this exact calendar date (covers resolved weekends).
        return self.session.scalar(
            select(FxRate).where(
                FxRate.base == base,
                FxRate.quote == quote,
                FxRate.requested_date == on,
            )
        )

    def _latest_at_or_before(self, base: str, quote: str, on: date) -> FxRate | None:
        return self.session.scalar(
            select(FxRate)
            .where(
                FxRate.base == base,
                FxRate.quote == quote,
                FxRate.rate_date <= on,
            )
            .order_by(FxRate.rate_date.desc())
            .limit(1)
        )

    def _store(
        self,
        *,
        base: str,
        quote: str,
        rate: Decimal,
        rate_date: date,
        requested: date,
        source: RateSource,
    ) -> FxRate:
        existing = self._cached_exact(base, quote, rate_date)
        if existing is not None:
            return existing
        row = FxRate(
            base=base,
            quote=quote,
            rate=str(rate),
            rate_date=rate_date,
            requested_date=requested,
            source=source,
        )
        self.session.add(row)
        self.session.flush()
        return row

    # --- Resolution ---

    def resolve_rate(
        self, base: str, quote: str, on: date, *, allow_network: bool = True
    ) -> ResolvedRate:
        """Resolve a single pair for a date using the priority chain."""
        if base == quote:
            return ResolvedRate(Decimal(1), base, quote, on, RateSource.identity)

        exact = self._cached_exact(base, quote, on)
        if exact is not None:
            return self._as_resolved(exact)

        req_hit = self._cached_for_request(base, quote, on)
        if req_hit is not None:
            return self._as_resolved(req_hit)

        if allow_network:
            try:
                fetched = self._fetch_and_cache(base, on)
            except FrankfurterError:
                fetched = None
            if fetched is not None and quote in fetched:
                return fetched[quote]

        # Fallback: most recent cached rate at or before the date.
        latest = self._latest_at_or_before(base, quote, on)
        if latest is not None:
            return ResolvedRate(
                Decimal(str(latest.rate)),
                base,
                quote,
                latest.rate_date,
                RateSource.cached,
            )

        raise RateUnavailableError(f"No {base}->{quote} rate for {on.isoformat()}")

    def _as_resolved(self, row: FxRate) -> ResolvedRate:
        return ResolvedRate(
            Decimal(str(row.rate)), row.base, row.quote, row.rate_date, row.source
        )

    def _fetch_and_cache(
        self, base: str, on: date
    ) -> dict[str, ResolvedRate] | None:
        quotes = [q for q in TARGET_QUOTES if q != base]
        result = fetch_rates(on, base, quotes, client=self._http)
        if not result.rates or result.rate_date is None:
            return None
        resolved: dict[str, ResolvedRate] = {}
        for quote, rate in result.rates.items():
            self._store(
                base=base,
                quote=quote,
                rate=rate,
                rate_date=result.rate_date,
                requested=on,
                source=RateSource.ecb,
            )
            resolved[quote] = ResolvedRate(
                rate, base, quote, result.rate_date, RateSource.ecb
            )
        return resolved

    # --- Conversion ---

    def convert(
        self,
        amount_minor: int,
        from_currency: str,
        to_currency: str,
        on: date,
        *,
        allow_network: bool = True,
    ) -> tuple[int, ResolvedRate]:
        """Convert minor units between currencies on a date.

        Cross-currency pairs route through EUR (the ECB base), composing the two
        legs so e.g. SGD->GBP works even though both are quoted against EUR.
        """
        if from_currency == to_currency:
            return amount_minor, ResolvedRate(
                Decimal(1), from_currency, to_currency, on, RateSource.identity
            )

        amount = _minor_to_decimal(amount_minor, from_currency)

        if from_currency == "EUR" or to_currency == "EUR":
            rate = self._direct_rate(
                from_currency, to_currency, on, allow_network=allow_network
            )
            converted = amount * rate.rate
            return _decimal_to_minor(converted, to_currency), rate

        # Neither side is EUR: compose from_currency->EUR->to_currency.
        to_eur = self.resolve_rate("EUR", from_currency, on, allow_network=allow_network)
        from_eur = self.resolve_rate("EUR", to_currency, on, allow_network=allow_network)
        eur_amount = amount / to_eur.rate
        converted = eur_amount * from_eur.rate
        composed = ResolvedRate(
            from_eur.rate / to_eur.rate,
            from_currency,
            to_currency,
            min(to_eur.rate_date, from_eur.rate_date),
            # The weaker of the two sources governs confidence.
            RateSource.cached
            if RateSource.cached in (to_eur.source, from_eur.source)
            else from_eur.source,
        )
        return _decimal_to_minor(converted, to_currency), composed

    def _direct_rate(
        self, from_currency: str, to_currency: str, on: date, *, allow_network: bool
    ) -> ResolvedRate:
        if from_currency == "EUR":
            return self.resolve_rate(
                "EUR", to_currency, on, allow_network=allow_network
            )
        # to_currency == "EUR": invert the EUR->from rate.
        eur_to_from = self.resolve_rate(
            "EUR", from_currency, on, allow_network=allow_network
        )
        return ResolvedRate(
            Decimal(1) / eur_to_from.rate,
            from_currency,
            "EUR",
            eur_to_from.rate_date,
            eur_to_from.source,
        )
