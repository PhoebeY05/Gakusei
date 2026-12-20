import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/api/client";
import { TripPlannerPage } from "@/pages/trip-planner-page";
import { chooseOption } from "@/test/select";

vi.mock("@/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/api/client")>();
  return {
    ...actual,
    api: { recommendDestinations: vi.fn(), recommendTrip: vi.fn() },
  };
});

const mockedApi = vi.mocked(api, true);

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <TripPlannerPage />
    </QueryClientProvider>,
  );
}

const DESTINATIONS = [
  { city: "London", country: "GB", label: "London (GB)" },
  { city: "Lisbon", country: "PT", label: "Lisbon (PT)" },
];

const LISBON_RESULT = {
  total_eur_minor: 30000,
  trip_days: 3,
  country: "PT",
  city: "Lisbon",
  index_source: "eurostat",
  history_days: 0,
  weight: 0,
  lines: [
    {
      category_id: 1,
      category_name: "Accommodation",
      color_token: "cat-accommodation",
      per_day_eur_minor: 5000,
      recommended_eur_minor: 15000,
      source: "baseline",
    },
    {
      category_id: 3,
      category_name: "Food & groceries",
      color_token: "cat-food",
      per_day_eur_minor: 5000,
      recommended_eur_minor: 15000,
      source: "baseline",
    },
  ],
};

describe("TripPlannerPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedApi.recommendDestinations.mockResolvedValue(DESTINATIONS as never);
    mockedApi.recommendTrip.mockResolvedValue(LISBON_RESULT as never);
  });

  it("renders the destination dropdown from the endpoint", async () => {
    const user = userEvent.setup();
    renderPage();
    const select = await screen.findByRole("combobox", {
      name: "Destination",
    });
    await waitFor(() => expect(select).toBeEnabled());
    await user.click(select);
    await waitFor(() =>
      expect(screen.getByRole("option", { name: "Lisbon (PT)" })).toBeInTheDocument(),
    );
    expect(select).toBeInTheDocument();
  });

  it("recommends a budget and renders the total plus category lines", async () => {
    const user = userEvent.setup();
    renderPage();
    const destination = await screen.findByRole("combobox", {
      name: "Destination",
    });
    await waitFor(() => expect(destination).toBeEnabled());
    await chooseOption(user, destination, "Lisbon (PT)");
    await user.click(screen.getByRole("button", { name: /recommend budget/i }));

    await waitFor(() =>
      expect(mockedApi.recommendTrip).toHaveBeenCalledTimes(1),
    );
    expect(mockedApi.recommendTrip.mock.calls[0][0]).toMatchObject({
      country: "PT",
      city: "Lisbon",
      trip_days: 3,
    });

    expect(await screen.findByText("€300.00")).toBeInTheDocument();
    expect(screen.getByText("Accommodation")).toBeInTheDocument();
    expect(screen.getByText(/Eurostat per-category/i)).toBeInTheDocument();
  });
});
