"""Money as integer minor units plus an ISO 4217 currency code.

Floats are never used for money. A ``Money`` is an exact integer count of the
currency's smallest unit (cents for EUR/SGD). Conversion to and from a decimal
string goes through ``Decimal`` so no binary-float rounding ever creeps in.

Currencies here are limited to the ones this app handles, each with a fixed
number of minor-unit digits (its "exponent"). EUR and SGD both use 2.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

# ISO 4217 minor-unit exponents for the currencies we support. Extend as needed;
# the app shows EUR and SGD, with GBP common on UK trips.
CURRENCY_EXPONENTS: dict[str, int] = {
    "EUR": 2,
    "SGD": 2,
    "GBP": 2,
    "USD": 2,
    "CHF": 2,
}


class MoneyError(ValueError):
    """Raised for invalid money construction or operations."""


def currency_exponent(currency: str) -> int:
    try:
        return CURRENCY_EXPONENTS[currency]
    except KeyError as exc:
        raise MoneyError(f"Unsupported currency: {currency!r}") from exc


@dataclass(frozen=True, slots=True)
class Money:
    """An exact monetary amount in minor units of a single currency."""

    minor_units: int
    currency: str

    def __post_init__(self) -> None:
        if not isinstance(self.minor_units, int) or isinstance(self.minor_units, bool):
            raise MoneyError("minor_units must be an int")
        # Validates the currency is known.
        currency_exponent(self.currency)

    # --- Construction ---
    @classmethod
    def from_decimal(cls, amount: Decimal | str | int, currency: str) -> Money:
        """Build from a human amount (e.g. "4.50"), rounding half-up."""
        exponent = currency_exponent(currency)
        try:
            dec = Decimal(str(amount))
        except InvalidOperation as exc:
            raise MoneyError(f"Invalid amount: {amount!r}") from exc
        quantum = Decimal(1).scaleb(-exponent)
        scaled = (dec / quantum).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        return cls(int(scaled), currency)

    @classmethod
    def zero(cls, currency: str) -> Money:
        return cls(0, currency)

    # --- Representation ---
    def to_decimal(self) -> Decimal:
        exponent = currency_exponent(self.currency)
        return (Decimal(self.minor_units) * Decimal(1).scaleb(-exponent)).quantize(
            Decimal(1).scaleb(-exponent)
        )

    def __str__(self) -> str:
        return f"{self.to_decimal()} {self.currency}"

    # --- Arithmetic (same currency only) ---
    def _check_same_currency(self, other: Money) -> None:
        if self.currency != other.currency:
            raise MoneyError(
                f"Cannot combine {self.currency} with {other.currency}; convert first"
            )

    def __add__(self, other: Money) -> Money:
        self._check_same_currency(other)
        return Money(self.minor_units + other.minor_units, self.currency)

    def __sub__(self, other: Money) -> Money:
        self._check_same_currency(other)
        return Money(self.minor_units - other.minor_units, self.currency)

    def __neg__(self) -> Money:
        return Money(-self.minor_units, self.currency)

    @property
    def is_zero(self) -> bool:
        return self.minor_units == 0
