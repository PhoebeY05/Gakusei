import { describe, expect, it } from "vitest";

import { formatMoney, toMinorUnits } from "@/lib/money";

describe("toMinorUnits", () => {
  it("parses whole and decimal amounts", () => {
    expect(toMinorUnits("4.50")).toBe(450);
    expect(toMinorUnits("10")).toBe(1000);
    expect(toMinorUnits("0.09")).toBe(9);
    expect(toMinorUnits("1234.5")).toBe(123450);
  });

  it("rejects invalid input", () => {
    expect(toMinorUnits("")).toBeNull();
    expect(toMinorUnits("abc")).toBeNull();
    expect(toMinorUnits("1.234")).toBeNull();
    expect(toMinorUnits("-5")).toBeNull();
  });
});

describe("formatMoney", () => {
  it("formats minor units with the currency symbol", () => {
    expect(formatMoney(450, "EUR")).toBe("€4.50");
    expect(formatMoney(123456, "SGD")).toContain("1,234.56");
  });

  it("applies a negative sign when requested", () => {
    expect(formatMoney(-450, "EUR", { sign: true })).toBe("-€4.50");
  });
});
