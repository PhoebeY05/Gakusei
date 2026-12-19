/** Currency helpers mirroring the backend's supported set. */

export const SUPPORTED_CURRENCIES = ["EUR", "SGD", "GBP", "USD", "CHF"] as const;
export type Currency = (typeof SUPPORTED_CURRENCIES)[number];

// All supported currencies use 2 minor-unit digits.
const EXPONENT = 2;

/** Parse a user-typed decimal string into integer minor units. */
export function toMinorUnits(amount: string): number | null {
  const trimmed = amount.trim();
  if (!/^\d+(\.\d{0,2})?$/.test(trimmed)) return null;
  const [whole, frac = ""] = trimmed.split(".");
  const padded = (frac + "00").slice(0, EXPONENT);
  return Number(whole) * 100 + Number(padded);
}

/** Format integer minor units as a localized money string. */
export function formatMoney(
  minorUnits: number,
  currency: string,
  opts?: { sign?: boolean },
): string {
  const value = minorUnits / 10 ** EXPONENT;
  const formatted = new Intl.NumberFormat("en-IE", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Math.abs(value));
  if (opts?.sign && minorUnits < 0) return `-${formatted}`;
  return formatted;
}

export const currencyOptions = SUPPORTED_CURRENCIES.map((c) => ({
  value: c,
  label: c,
}));
