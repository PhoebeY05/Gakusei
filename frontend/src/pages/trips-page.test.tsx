import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  useCreateTrip: vi.fn(),
  useDeleteLocation: vi.fn(),
  useLocations: vi.fn(),
  useRecommendDestinations: vi.fn(),
  useTripRecommendation: vi.fn(),
  useUpdateLocation: vi.fn(),
  setFloatingActionHidden: vi.fn(),
}));

vi.mock("@/api/hooks", () => mocks);
vi.mock("@/features/transactions/quick-add-provider", () => ({
  useQuickAdd: () => ({
    setFloatingActionHidden: mocks.setFloatingActionHidden,
  }),
}));

import { TripsPage } from "@/pages/trips-page";
import { chooseOption } from "@/test/select";

describe("TripsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.useLocations.mockReturnValue({
      data: [],
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    });
    mocks.useDeleteLocation.mockReturnValue({ mutate: vi.fn() });
    mocks.useCreateTrip.mockReturnValue({
      mutateAsync: vi.fn(),
      isPending: false,
    });
    mocks.useUpdateLocation.mockReturnValue({
      mutateAsync: vi.fn(),
      isPending: false,
    });
    mocks.useRecommendDestinations.mockReturnValue({
      data: [
        { city: "Lisbon", country: "PT", label: "Lisbon (PT)" },
      ],
      isLoading: false,
      error: null,
    });
    mocks.useTripRecommendation.mockReturnValue({
      mutate: vi.fn(),
      data: undefined,
      isPending: false,
      error: null,
    });
  });

  it("opens planning in place and preserves its selection when returning to trips", async () => {
    const user = userEvent.setup();
    render(<TripsPage />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Trips" }),
    ).toBeInTheDocument();
    expect(mocks.useRecommendDestinations).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Plan a trip" }));
    expect(mocks.setFloatingActionHidden).toHaveBeenLastCalledWith(true);
    const destination = screen.getByRole("combobox", { name: "Destination" });
    await chooseOption(user, destination, "Lisbon (PT)");

    await user.click(screen.getByRole("button", { name: "Your trips" }));
    expect(mocks.setFloatingActionHidden).toHaveBeenLastCalledWith(false);
    expect(
      screen.getByRole("heading", { level: 1, name: "Trips" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("combobox", { name: "Destination" }),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Plan a trip" }));
    expect(
      screen.getByRole("combobox", { name: "Destination" }),
    ).toHaveTextContent("Lisbon (PT)");
  });
});
