"""FX service tests: resolution priority, weekend fallback, offline, conversion."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import httpx
import pytest

from app.fx.service import FxService, RateUnavailableError
from app.models.base import RateSource


def make_transport(responses: dict[str, list[dict]]) -> httpx.MockTransport:
    """Mock transport keyed by the requested `date` query param.

    Each value is the JSON array the real API would return for that date.
    """

    def handler(request: httpx.Request) -> httpx.Response:
        requested = request.url.params.get("date")
        rows = responses.get(requested, [])
        return httpx.Response(200, json=rows)

    return httpx.MockTransport(handler)


def client_for(responses: dict[str, list[dict]]) -> httpx.Client:
    return httpx.Client(transport=make_transport(responses))


def test_fetches_and_caches_then_serves_from_cache(db_session) -> None:
    responses = {
        "2027-01-15": [
            {"date": "2027-01-15", "base": "EUR", "quote": "SGD", "rate": 1.45},
            {"date": "2027-01-15", "base": "EUR", "quote": "GBP", "rate": 0.86},
        ]
    }
    http = client_for(responses)
    fx = FxService(db_session, http_client=http)

    first = fx.resolve_rate("EUR", "SGD", date(2027, 1, 15))
    assert first.rate == Decimal("1.45")
    assert first.source == RateSource.ecb

    # Second call must not need the network: break the transport and retry.
    fx2 = FxService(db_session, http_client=client_for({}))
    cached = fx2.resolve_rate("EUR", "SGD", date(2027, 1, 15))
    assert cached.rate == Decimal("1.45")


def test_weekend_request_resolves_to_prior_business_day(db_session) -> None:
    # API resolves Sunday 2027-01-17 to Friday 2027-01-15.
    responses = {
        "2027-01-17": [
            {"date": "2027-01-15", "base": "EUR", "quote": "SGD", "rate": 1.45},
        ]
    }
    fx = FxService(db_session, http_client=client_for(responses))
    resolved = fx.resolve_rate("EUR", "SGD", date(2027, 1, 17))
    assert resolved.rate_date == date(2027, 1, 15)

    # A second request for the same Sunday is served from cache (no network).
    fx2 = FxService(db_session, http_client=client_for({}))
    again = fx2.resolve_rate("EUR", "SGD", date(2027, 1, 17))
    assert again.rate == Decimal("1.45")


def test_offline_falls_back_to_latest_cached(db_session) -> None:
    seed = {
        "2027-01-10": [
            {"date": "2027-01-10", "base": "EUR", "quote": "SGD", "rate": 1.40},
        ]
    }
    FxService(db_session, http_client=client_for(seed)).resolve_rate(
        "EUR", "SGD", date(2027, 1, 10)
    )

    # Now offline (empty transport) and asked for a later date.
    offline = FxService(db_session, http_client=client_for({}))
    resolved = offline.resolve_rate("EUR", "SGD", date(2027, 1, 20))
    assert resolved.rate == Decimal("1.40")
    assert resolved.source == RateSource.cached


def test_no_rate_anywhere_raises(db_session) -> None:
    fx = FxService(db_session, http_client=client_for({}))
    with pytest.raises(RateUnavailableError):
        fx.resolve_rate("EUR", "SGD", date(2027, 1, 20))


def test_identity_rate_for_same_currency(db_session) -> None:
    fx = FxService(db_session, http_client=client_for({}))
    r = fx.resolve_rate("EUR", "EUR", date(2027, 1, 15))
    assert r.rate == Decimal(1)
    assert r.source == RateSource.identity


def test_convert_eur_to_sgd_rounds_half_up(db_session) -> None:
    responses = {
        "2027-01-15": [
            {"date": "2027-01-15", "base": "EUR", "quote": "SGD", "rate": 1.4567},
        ]
    }
    fx = FxService(db_session, http_client=client_for(responses))
    # 4.50 EUR -> 450 minor; 4.50 * 1.4567 = 6.55515 -> 6.56 SGD.
    sgd_minor, rate = fx.convert(450, "EUR", "SGD", date(2027, 1, 15))
    assert sgd_minor == 656
    assert rate.source == RateSource.ecb


def test_convert_sgd_to_eur_inverts(db_session) -> None:
    responses = {
        "2027-01-15": [
            {"date": "2027-01-15", "base": "EUR", "quote": "SGD", "rate": 1.45},
        ]
    }
    fx = FxService(db_session, http_client=client_for(responses))
    # 14.50 SGD / 1.45 = 10.00 EUR.
    eur_minor, _ = fx.convert(1450, "SGD", "EUR", date(2027, 1, 15))
    assert eur_minor == 1000


def test_convert_cross_currency_through_eur(db_session) -> None:
    responses = {
        "2027-01-15": [
            {"date": "2027-01-15", "base": "EUR", "quote": "SGD", "rate": 1.50},
            {"date": "2027-01-15", "base": "EUR", "quote": "GBP", "rate": 0.90},
        ]
    }
    fx = FxService(db_session, http_client=client_for(responses))
    # 15.00 SGD -> 10.00 EUR -> 9.00 GBP.
    gbp_minor, _ = fx.convert(1500, "SGD", "GBP", date(2027, 1, 15))
    assert gbp_minor == 900
