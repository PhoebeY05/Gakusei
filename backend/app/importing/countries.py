"""Resolve truncated country words from statements to ISO alpha-2 codes.

YouTrip (Mastercard) descriptions carry a country field that is often cut off,
e.g. "SINGAPOR" for Singapore or "IRELAN" for Ireland. We match the (possibly
truncated) token against known country names by prefix.
"""

from __future__ import annotations

# Country name (upper) -> ISO alpha-2, limited to realistic exchange locations.
_COUNTRY_NAMES: dict[str, str] = {
    "SINGAPORE": "SG",
    "IRELAND": "IE",
    "UNITED KINGDOM": "GB",
    "FRANCE": "FR",
    "SPAIN": "ES",
    "PORTUGAL": "PT",
    "ITALY": "IT",
    "GERMANY": "DE",
    "NETHERLANDS": "NL",
    "BELGIUM": "BE",
    "AUSTRIA": "AT",
    "SWITZERLAND": "CH",
    "CZECH REPUBLIC": "CZ",
    "CZECHIA": "CZ",
    "POLAND": "PL",
    "HUNGARY": "HU",
    "GREECE": "GR",
    "DENMARK": "DK",
    "SWEDEN": "SE",
    "NORWAY": "NO",
    "FINLAND": "FI",
    "ICELAND": "IS",
    "CROATIA": "HR",
}

# Common ISO codes appearing literally in a statement.
_CODES = {v for v in _COUNTRY_NAMES.values()}


def resolve_country(token: str | None) -> str | None:
    """Best-effort map a statement country token to an ISO alpha-2 code."""
    if not token:
        return None
    t = token.strip().upper().rstrip(".")
    if not t:
        return None
    if len(t) == 2 and t in _CODES:
        return t
    # Exact or prefix match against known country names.
    for name, code in _COUNTRY_NAMES.items():
        if name == t or name.startswith(t) or t.startswith(name):
            return code
    return None
