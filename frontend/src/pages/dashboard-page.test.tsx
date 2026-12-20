import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ profile: vi.fn(), dashboard: vi.fn() }));
vi.mock("@/api/hooks", () => ({
  useActiveProfile: mocks.profile,
  useDashboard: mocks.dashboard,
  useForecast: () => ({ data: undefined }),
}));

import { DashboardPage } from "./dashboard-page";
import { chooseOption } from "@/test/select";

describe("Dashboard profile months", () => {
  beforeEach(() => {
    mocks.profile.mockReturnValue({ data: { id: 1, start_date: "2028-01-12", end_date: "2028-03-04" } });
    mocks.dashboard.mockReturnValue({ isLoading: true });
  });

  it("uses the profile's range and resets a chosen month when switching profiles or editing dates", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<DashboardPage />);
    await chooseOption(user, screen.getByRole("combobox", { name: "Month" }), "February 2028");
    expect(mocks.dashboard).toHaveBeenLastCalledWith("2028-02-01", true);
    mocks.profile.mockReturnValue({ data: { id: 2, start_date: "2029-06-01", end_date: "2029-07-31" } });
    rerender(<DashboardPage />);
    expect(screen.getByRole("combobox", { name: "Month" })).toHaveTextContent("June 2029");
    expect(mocks.dashboard).toHaveBeenLastCalledWith("2029-06-01", true);
    mocks.profile.mockReturnValue({ data: { id: 2, start_date: "2029-08-01", end_date: "2029-09-30" } });
    rerender(<DashboardPage />);
    expect(mocks.dashboard).toHaveBeenLastCalledWith("2029-08-01", true);
  });

  it("waits for the profile before requesting dashboard data", () => {
    mocks.profile.mockReturnValue({ isLoading: true });
    render(<DashboardPage />);
    expect(mocks.dashboard).toHaveBeenLastCalledWith(expect.any(String), false);
    expect(screen.getByRole("combobox", { name: "Month" })).toBeDisabled();
  });
});
