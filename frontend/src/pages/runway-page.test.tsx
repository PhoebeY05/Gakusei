import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  mutate: vi.fn(),
  useLocations: vi.fn(),
  useRunway: vi.fn(),
}));

vi.mock("@/api/hooks", () => ({
  useLocations: mocks.useLocations,
  useRunway: mocks.useRunway,
}));

import { RunwayPage } from "@/pages/runway-page";

describe("RunwayPage target date", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.useRunway.mockReturnValue({ mutate: mocks.mutate, isPending: false });
    mocks.useLocations.mockReturnValue({
      data: [
        {
          id: 1,
          is_base: true,
          end_utc: "2027-06-01T00:00:00Z",
        },
        {
          id: 2,
          is_base: false,
          end_utc: "2027-06-18T22:00:00Z",
        },
      ],
    });
  });

  describe("RunwayPage forecast", () => {
    beforeEach(() => {
      vi.clearAllMocks();
      mocks.useRunway.mockReturnValue({
        mutate: mocks.mutate,
        isPending: false,
        data: {
          as_of: "2026-12-20",
          end_date: "2027-06-18",
          days_remaining: 180,
          daily_rate_eur_minor: 100,
          current_balance_eur_minor: 200000,
          planned_topups_eur_minor: 10000,
          projected_spend_eur_minor: 180000,
          projected_ending_eur_minor: 30000,
          buffer_eur_minor: 20000,
          months_remaining: 6,
          suggested_monthly_transfer_sgd_minor: 0,
          lasts_until_end: true,
        },
      });
    });

    it("shows the projected balance against the safety buffer", () => {
      render(<RunwayPage />);

      const meter = screen.getByRole("meter", {
        name: "Projected balance against safety buffer",
      });
      expect(meter).toHaveAttribute("aria-valuenow", "30000");
      expect(meter).toHaveAttribute("aria-valuemax", "210000");
      expect(screen.getByText("Projected spend")).toBeInTheDocument();
    });

    it("keeps a negative forecast readable while clamping the meter at zero", () => {
      mocks.useRunway.mockReturnValue({
        mutate: mocks.mutate,
        isPending: false,
        data: {
          as_of: "2026-12-20",
          end_date: "2027-06-18",
          days_remaining: 180,
          daily_rate_eur_minor: 100,
          current_balance_eur_minor: 100000,
          planned_topups_eur_minor: 0,
          projected_spend_eur_minor: 110000,
          projected_ending_eur_minor: -10000,
          buffer_eur_minor: 20000,
          months_remaining: 6,
          suggested_monthly_transfer_sgd_minor: 10000,
          lasts_until_end: false,
        },
      });

      render(<RunwayPage />);

      const meter = screen.getByRole("meter", {
        name: "Projected balance against safety buffer",
      });
      expect(meter).toHaveAttribute("aria-valuenow", "0");
      expect(meter).toHaveAttribute("aria-valuemax", "100000");
      expect(meter.getAttribute("aria-valuetext")).toContain("at target date");
    });
  });

  it("defaults to the latest non-base trip end and uses a selected date", () => {
    render(<RunwayPage />);
    const targetDate = screen.getByLabelText("Target date");

    expect(targetDate).toHaveValue("2027-06-18");
    expect(mocks.mutate).toHaveBeenCalledWith(
      expect.objectContaining({ end_date: "2027-06-18" }),
    );

    fireEvent.change(targetDate, { target: { value: "2027-07-01" } });
    expect(mocks.mutate).toHaveBeenCalledWith(
      expect.objectContaining({ end_date: "2027-07-01" }),
    );
  });
});
