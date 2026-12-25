import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ profile: vi.fn(), dashboard: vi.fn() }));
vi.mock("@/api/hooks", () => ({
  useActiveProfile: mocks.profile,
  useDashboard: mocks.dashboard,
  useForecast: () => ({ data: undefined }),
}));

import { chooseOption } from "@/test/select";
import { DashboardPage } from "./dashboard-page";

describe("Dashboard profile months", () => {
  beforeEach(() => {
    mocks.profile.mockReturnValue({ data: { id: 1, start_date: "2028-01-12", end_date: "2028-03-04" } });
    mocks.dashboard.mockReturnValue({ isLoading: true });
  });

  it("uses the profile's range and resets a chosen month when switching profiles or editing dates", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<DashboardPage />);
    await chooseOption(user, screen.getByRole("combobox", { name: "Period" }), "February 2028");
    expect(mocks.dashboard).toHaveBeenLastCalledWith("2028-02-01", true);
    mocks.profile.mockReturnValue({ data: { id: 2, start_date: "2029-06-01", end_date: "2029-07-31" } });
    rerender(<DashboardPage />);
    expect(screen.getByRole("combobox", { name: "Period" })).toHaveTextContent("June 2029");
    expect(mocks.dashboard).toHaveBeenLastCalledWith("2029-06-01", true);
    mocks.profile.mockReturnValue({ data: { id: 2, start_date: "2029-08-01", end_date: "2029-09-30" } });
    rerender(<DashboardPage />);
    expect(mocks.dashboard).toHaveBeenLastCalledWith("2029-08-01", true);
  });

  it("consolidates preparation into one period and resets it on profile changes", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<DashboardPage />);
    await chooseOption(user, screen.getByRole("combobox", { name: "Period" }), "Preparation");
    expect(mocks.dashboard).toHaveBeenLastCalledWith("pre-trip", true);
    mocks.profile.mockReturnValue({ data: { id: 2, start_date: "2029-06-01", end_date: "2029-07-31" } });
    rerender(<DashboardPage />);
    expect(mocks.dashboard).toHaveBeenLastCalledWith("2029-06-01", true);
  });

  it("shows preparation insights only for preparation and restores the monthly dashboard", async () => {
    mocks.dashboard.mockReturnValue({ data: {
      month: "2028-01-01", total: { spent_eur_minor: 900, spent_sgd_minor: 1400 },
      by_category: [], by_country: [], base_vs_trips: { base_eur_minor: 0, trips_eur_minor: 0 },
      weekly_trend: [], top_merchants: [], cash_vs_card: { cash_eur_minor: 0, card_eur_minor: 900 },
      emergency: { target_eur_minor: 0, contributed_eur_minor: 0 },
      preparation: { first_activity: "2026-01-01", last_activity: "2027-12-01", expense_count: 1,
        refunds_eur_minor: 100, monthly_spending: [
          { month: "2026-01", spent_eur_minor: 1000 }, { month: "2027-12", spent_eur_minor: -100 },
        ], largest_expenses: [{ id: 1, merchant: "Flight booking", occurred_on: "2026-01-01", amount_eur_minor: 1000 }],
      },
    } });
    const user = userEvent.setup();
    render(<DashboardPage />);
    await chooseOption(user, screen.getByRole("combobox", { name: "Period" }), "Preparation");
    expect(screen.getByText("Largest purchases")).toBeInTheDocument();
    expect(screen.getByText("Flight booking")).toBeInTheDocument();
    expect(screen.getByText("Jan 2026")).toBeInTheDocument();
    expect(screen.getByText("Dec 2027")).toBeInTheDocument();
    expect(screen.queryByText("Dublin vs Trips")).not.toBeInTheDocument();
    expect(screen.queryByText("Spending by country")).not.toBeInTheDocument();
    expect(screen.queryByText("Last 12 weeks")).not.toBeInTheDocument();
    expect(screen.queryByText("Emergency fund")).not.toBeInTheDocument();
    await chooseOption(user, screen.getByRole("combobox", { name: "Period" }), "January 2028");
    expect(screen.getByText("Dublin vs Trips")).toBeInTheDocument();
    expect(screen.getByText("Last 12 weeks")).toBeInTheDocument();
    expect(screen.queryByText("Largest purchases")).not.toBeInTheDocument();
  });

  it("waits for the profile before requesting dashboard data", () => {
    mocks.profile.mockReturnValue({ isLoading: true });
    render(<DashboardPage />);
    expect(mocks.dashboard).toHaveBeenLastCalledWith(expect.any(String), false);
    expect(screen.getByRole("combobox", { name: "Period" })).toBeDisabled();
  });
});
