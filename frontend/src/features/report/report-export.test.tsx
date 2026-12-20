import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/api/client";
import { ReportExport } from "@/features/report/report-export";
import { chooseOption } from "@/test/select";

vi.mock("@/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/api/client")>();
  return {
    ...actual,
    api: {
      listLocations: vi.fn(),
      getReportPreview: vi.fn(),
      downloadReportZip: vi.fn(),
      downloadReportPdf: vi.fn(),
    },
  };
});

const mockedApi = vi.mocked(api, true);

function renderExport() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <ReportExport />
    </QueryClientProvider>,
  );
}

const TRIP = {
  id: 5,
  name: "Paris weekend",
  country: "FR",
  city: "Paris",
  timezone: "Europe/Paris",
  start_utc: "2027-02-14T00:00:00Z",
  end_utc: "2027-02-16T00:00:00Z",
  is_base: false,
  note: null,
};

const BASE = { ...TRIP, id: 1, name: "Dublin", country: "IE", is_base: true };

function previewFixture() {
  return {
    profile: {
      home_country: "IE",
      trip_start: "2027-01-01",
      trip_end: "2027-02-28",
      primary_currency: "EUR",
      secondary_currency: "SGD",
      generated_on: "2027-03-01",
    },
    totals: {
      total: { spent_eur_minor: 125000, spent_sgd_minor: 181250 },
      by_category: [],
      base_vs_trips: { base_eur_minor: 0, trips_eur_minor: 0, home_country: "IE" },
      by_country: [],
      cash_vs_card: { cash_eur_minor: 0, card_eur_minor: 0 },
      income_eur_minor: 0,
      income_sgd_minor: 0,
      transfers_excluded_eur_minor: 0,
      emergency: {
        id: 1,
        name: "Emergency fund",
        category_id: null,
        target_eur_minor: 0,
        contributed_eur_minor: 0,
      },
    },
    trip_cards: [],
    highlights: {
      monthly_spend: [],
      biggest_expenses: [],
      top_merchants: [],
      busiest_days: [],
      most_expensive_trip: null,
      least_expensive_trip: null,
    },
    budget_vs_actual: { rows: [] },
    coverage: {
      date_span_start: "2027-01-02",
      date_span_end: "2027-02-20",
      transaction_count: 42,
      unreviewed_count: 0,
    },
  };
}

describe("ReportExport", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedApi.listLocations.mockResolvedValue([BASE, TRIP] as never);
    mockedApi.getReportPreview.mockResolvedValue(previewFixture() as never);
  });

  it("renders the three scope options", async () => {
    const user = userEvent.setup();
    renderExport();
    const scope = screen.getByLabelText("Scope");
    await user.click(scope);
    const options = await screen.findAllByRole("option");
    expect(options.map((o) => o.textContent)).toEqual([
      "Whole trip",
      "Date range",
      "Single trip",
    ]);
  });

  it("reveals the trip selector when scope is Single trip", async () => {
    const user = userEvent.setup();
    renderExport();
    expect(screen.queryByLabelText("Trip")).not.toBeInTheDocument();
    await chooseOption(user, screen.getByLabelText("Scope"), "Single trip");
    const trip = await screen.findByLabelText("Trip");
    expect(trip).toHaveTextContent("Paris weekend · Paris");
  });

  it("enables the download button once a preview loads", async () => {
    renderExport();
    const zipButton = await screen.findByRole("button", {
      name: /download report/i,
    });
    await waitFor(() => expect(zipButton).toBeEnabled());
    expect(screen.getByText("42")).toBeInTheDocument();
  });
});
