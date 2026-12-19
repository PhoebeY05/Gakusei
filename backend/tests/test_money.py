"""Money precision and arithmetic tests, including property-based checks."""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.money import Money, MoneyError


def test_from_decimal_exact() -> None:
    assert Money.from_decimal("4.50", "EUR").minor_units == 450
    assert Money.from_decimal("0", "EUR").minor_units == 0
    assert Money.from_decimal("1234.56", "SGD").minor_units == 123456


def test_half_up_rounding() -> None:
    # 2.005 -> 2.01 (half up), not banker's rounding to 2.00.
    assert Money.from_decimal("2.005", "EUR").minor_units == 201
    assert Money.from_decimal("2.004", "EUR").minor_units == 200


def test_str_and_to_decimal_roundtrip() -> None:
    m = Money.from_decimal("19.99", "EUR")
    assert m.to_decimal() == Decimal("19.99")
    assert str(m) == "19.99 EUR"


def test_unsupported_currency() -> None:
    with pytest.raises(MoneyError):
        Money.from_decimal("1.00", "JPY")
    with pytest.raises(MoneyError):
        Money(100, "XXX")


def test_cross_currency_arithmetic_rejected() -> None:
    with pytest.raises(MoneyError):
        Money(100, "EUR") + Money(100, "SGD")


def test_bool_is_not_valid_minor_units() -> None:
    with pytest.raises(MoneyError):
        Money(True, "EUR")  # type: ignore[arg-type]


@given(st.integers(min_value=-10**12, max_value=10**12))
def test_decimal_minor_roundtrip(minor: int) -> None:
    m = Money(minor, "EUR")
    # Rebuilding from the decimal representation gives back the same minor units.
    assert Money.from_decimal(m.to_decimal(), "EUR").minor_units == minor


@given(
    a=st.integers(min_value=-10**9, max_value=10**9),
    b=st.integers(min_value=-10**9, max_value=10**9),
)
def test_addition_is_exact(a: int, b: int) -> None:
    assert (Money(a, "EUR") + Money(b, "EUR")).minor_units == a + b
    assert (Money(a, "EUR") - Money(b, "EUR")).minor_units == a - b


@given(
    whole=st.integers(min_value=0, max_value=10**8),
    cents=st.integers(min_value=0, max_value=99),
)
def test_decimal_string_parsing_never_drifts(whole: int, cents: int) -> None:
    amount = f"{whole}.{cents:02d}"
    assert Money.from_decimal(amount, "SGD").minor_units == whole * 100 + cents
