import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  mutate: vi.fn(),
  useLocations: vi.fn(),
  useRunway: vi.fn(),
  useActiveProfile: vi.fn(),
}));

vi.mock("@/api/hooks", () => ({
  useLocations: mocks.useLocations,
  useActiveProfile: mocks.useActiveProfile,
  useRunway: mocks.useRunway,
}));

import { RunwayPage } from "@/pages/runway-page";

describe("RunwayPage target date", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    mocks.useActiveProfile.mockReturnValue({ data: { id: 1 } });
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
          sgd_per_eur: 1.45,
          uses_estimated_fx_rate: false,
          as_of: "2026-12-20",
          end_date: "2027-06-18",
          days_remaining: 180,
          daily_rate_sgd_minor: 100,
          current_balance_sgd_minor: 200000,
          planned_topups_sgd_minor: 10000,
          projected_spend_sgd_minor: 180000,
          projected_ending_sgd_minor: 30000,
          buffer_sgd_minor: 20000,
          months_remaining: 6,
          suggested_monthly_transfer_sgd_minor: 0,
          lasts_until_end: true,
        },
      });
    });

    it("explains the full calculation and reserve in SGD", () => {
      render(<RunwayPage />);

      const breakdown = screen.getByRole("figure", { name: "How your balance is calculated" });
      const steps = within(breakdown).getAllByRole("listitem");
      expect(steps).toHaveLength(3);
      expect(within(breakdown).getAllByRole("img")).toHaveLength(1);
      expect(steps[0]).toHaveTextContent(/Current balance.*2,000.00/);
      expect(steps[1]).toHaveTextContent(/Planned top-ups.*100.00/);
      expect(steps[2]).toHaveTextContent(/Projected spend.*1,800.00/);
      expect(
        within(breakdown).getByText(/the unshaded portion is what’s left/i),
      ).toBeInTheDocument();
      expect(within(breakdown).getByText(/100.00 above your buffer/)).toBeInTheDocument();
      expect(screen.getByLabelText("Current balance (S$)")).toBeInTheDocument();
      expect(mocks.mutate).toHaveBeenCalledWith(expect.objectContaining({
        current_balance_sgd_minor: 2000000, planned_topups_sgd_minor: 0, buffer_sgd_minor: 20000,
      }));
    });

    it("shows a negative ending balance and the full reserve shortfall", () => {
      mocks.useRunway.mockReturnValue({
        mutate: mocks.mutate,
        isPending: false,
        data: {
          sgd_per_eur: 1.45,
          uses_estimated_fx_rate: false,
          as_of: "2026-12-20",
          end_date: "2027-06-18",
          days_remaining: 180,
          daily_rate_sgd_minor: 100,
          current_balance_sgd_minor: 100000,
          planned_topups_sgd_minor: 0,
          projected_spend_sgd_minor: 110000,
          projected_ending_sgd_minor: -10000,
          buffer_sgd_minor: 20000,
          months_remaining: 6,
          suggested_monthly_transfer_sgd_minor: 10000,
          lasts_until_end: false,
        },
      });

      render(<RunwayPage />);

      const breakdown = screen.getByRole("figure", { name: "How your balance is calculated" });
      expect(
        within(breakdown).getByText(/red marks the unfunded shortfall/i),
      ).toBeInTheDocument();
      expect(within(breakdown).getByText(/300.00 below your buffer/)).toBeInTheDocument();
      expect(screen.queryByRole("meter")).not.toBeInTheDocument();
    });

    it("explains when projected spending uses the full available balance", () => {
      mocks.useRunway.mockReturnValue({
        mutate: mocks.mutate,
        isPending: false,
        data: {
          sgd_per_eur: 1.45,
          uses_estimated_fx_rate: false,
          as_of: "2026-12-20",
          end_date: "2027-06-18",
          days_remaining: 180,
          daily_rate_sgd_minor: 100,
          current_balance_sgd_minor: 100000,
          planned_topups_sgd_minor: 0,
          projected_spend_sgd_minor: 100000,
          projected_ending_sgd_minor: 0,
          buffer_sgd_minor: 20000,
          months_remaining: 6,
          suggested_monthly_transfer_sgd_minor: 0,
          lasts_until_end: true,
        },
      });

      render(<RunwayPage />);

      const breakdown = screen.getByRole("figure", {
        name: "How your balance is calculated",
      });
      expect(within(breakdown).getByText("Expected balance")).toBeInTheDocument();
      expect(
        within(breakdown).getByText(
          /projected spending uses the full available balance/i,
        ),
      ).toBeInTheDocument();
    });

    it("leaves remaining balance unshaded below the safety buffer", () => {
      mocks.useRunway.mockReturnValue({
        mutate: mocks.mutate,
        isPending: false,
        data: {
          sgd_per_eur: 1.45,
          uses_estimated_fx_rate: false,
          as_of: "2026-12-20",
          end_date: "2027-06-18",
          days_remaining: 180,
          daily_rate_sgd_minor: 100,
          current_balance_sgd_minor: 100000,
          planned_topups_sgd_minor: 0,
          projected_spend_sgd_minor: 90000,
          projected_ending_sgd_minor: 10000,
          buffer_sgd_minor: 20000,
          months_remaining: 6,
          suggested_monthly_transfer_sgd_minor: 10000,
          lasts_until_end: false,
        },
      });

      render(<RunwayPage />);

      const breakdown = screen.getByRole("figure", {
        name: "How your balance is calculated",
      });
      expect(within(breakdown).getByText("Expected balance")).toBeInTheDocument();
      expect(
        within(breakdown).getByText(/the unshaded portion is what’s left/i),
      ).toBeInTheDocument();
    });
  });

  it("restores all inputs and calculates from saved values after remount", () => {
    const view = render(<RunwayPage />);
    fireEvent.change(screen.getByLabelText("Current balance (S$)"), { target: { value: "7654.32" } });
    fireEvent.change(screen.getByLabelText("Planned top-ups (S$)"), { target: { value: "900" } });
    fireEvent.change(screen.getByLabelText("Safety buffer (S$)"), { target: { value: "450" } });
    fireEvent.change(screen.getByLabelText("Target date"), { target: { value: "2027-08-15" } });
    view.unmount();
    mocks.mutate.mockClear();
    render(<RunwayPage />);
    expect(screen.getByLabelText("Current balance (S$)")).toHaveValue("7654.32");
    expect(screen.getByLabelText("Planned top-ups (S$)")).toHaveValue("900");
    expect(screen.getByLabelText("Safety buffer (S$)")).toHaveValue("450");
    expect(screen.getByLabelText("Target date")).toHaveValue("2027-08-15");
    expect(mocks.mutate).toHaveBeenCalledWith({
      current_balance_sgd_minor: 765432, planned_topups_sgd_minor: 90000,
      buffer_sgd_minor: 45000, end_date: "2027-08-15",
    });
  });

  it("keeps separate inputs for each trip profile", () => {
    const view = render(<RunwayPage />);
    fireEvent.change(screen.getByLabelText("Current balance (S$)"), { target: { value: "8000" } });
    mocks.useActiveProfile.mockReturnValue({ data: { id: 2 } });
    view.rerender(<RunwayPage />);
    expect(screen.getByLabelText("Current balance (S$)")).toHaveValue("20000");
    fireEvent.change(screen.getByLabelText("Current balance (S$)"), { target: { value: "4000" } });
    mocks.useActiveProfile.mockReturnValue({ data: { id: 1 } });
    view.rerender(<RunwayPage />);
    expect(screen.getByLabelText("Current balance (S$)")).toHaveValue("8000");
  });

  it("recovers safely from invalid stored data", () => {
    localStorage.setItem("budget-runway-sgd-v1:1", "{broken");
    render(<RunwayPage />);
    expect(screen.getByLabelText("Current balance (S$)")).toHaveValue("20000");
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
