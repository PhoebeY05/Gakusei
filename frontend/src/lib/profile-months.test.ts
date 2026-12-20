import { describe, expect, it } from "vitest";

import { profileMonths } from "./profile-months";

describe("profileMonths", () => {
  const profile = { start_date: "2026-12-28", end_date: "2027-02-02", home_timezone: "Europe/Dublin" };

  it("includes partial months across a year boundary and defaults to the nearest trip month", () => {
    expect(profileMonths(profile, new Date("2026-08-01T12:00Z"))).toEqual({
      options: [
        { value: "2026-12-01", label: "December 2026" },
        { value: "2027-01-01", label: "January 2027" },
        { value: "2027-02-01", label: "February 2027" },
      ],
      defaultMonth: "2026-12-01",
    });
    expect(profileMonths(profile, new Date("2027-01-12T12:00Z")).defaultMonth).toBe("2027-01-01");
    expect(profileMonths(profile, new Date("2027-07-12T12:00Z")).defaultMonth).toBe("2027-02-01");
  });

  it("handles a one-day trip and leap day", () => {
    const result = profileMonths({ start_date: "2028-02-29", end_date: "2028-02-29" });
    expect(result.options).toEqual([{ value: "2028-02-01", label: "February 2028" }]);
    expect(result.defaultMonth).toBe("2028-02-01");
  });

  it("falls back to the current month in the profile timezone without legacy choices", () => {
    const result = profileMonths({ home_timezone: "Asia/Singapore" }, new Date("2026-12-31T18:00Z"));
    expect(result).toEqual({ options: [{ value: "2027-01-01", label: "January 2027" }], defaultMonth: "2027-01-01" });
  });
});
