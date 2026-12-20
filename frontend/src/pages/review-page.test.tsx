import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/api/client";
import { ReviewPage } from "@/pages/review-page";

vi.mock("@/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/api/client")>();
  return {
    ...actual,
    api: {
      listReview: vi.fn(),
      reviewCount: vi.fn(),
      listCategories: vi.fn(),
      resolveReview: vi.fn(),
      dismissReview: vi.fn(),
    },
  };
});

const mockedApi = vi.mocked(api, true);

function renderReview() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <ReviewPage />
    </QueryClientProvider>,
  );
}

const CATEGORIES = [
  { id: 1, name: "Accommodation", slug: "accommodation", group: "spending", color_token: "cat-accommodation", sort_order: 10, is_system: false, is_archived: false },
  { id: 3, name: "Food & groceries", slug: "food", group: "spending", color_token: "cat-food", sort_order: 30, is_system: false, is_archived: false },
];

function flaggedTx(id = 7, merchant = "Mystery Cafe") {
  return {
    id,
    account_id: 1,
    category_id: null,
    kind: "expense",
    amount_minor: 700,
    currency: "EUR",
    amount_eur_minor: 700,
    amount_sgd_minor: 1015,
    fx_rate_to_eur: "1",
    fx_rate_source: "identity",
    occurred_on: "2027-01-20",
    occurred_at_utc: null,
    source_timezone: null,
    time_precision: "date",
    posted_on: null,
    merchant,
    raw_description: null,
    note: null,
    country: "IE",
    statement_country: null,
    country_is_override: false,
    transfer_group_id: null,
    is_manual: true,
    review_reasons: ["low_confidence_category"],
    is_reviewed: false,
    is_excluded: false,
    created_at: "2027-01-20T00:00:00Z",
    updated_at: "2027-01-20T00:00:00Z",
  };
}

describe("ReviewPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedApi.reviewCount.mockResolvedValue({ count: 1 });
    mockedApi.listCategories.mockResolvedValue(CATEGORIES as never);
    mockedApi.resolveReview.mockResolvedValue({ id: 7 } as never);
    mockedApi.dismissReview.mockResolvedValue({ id: 7 } as never);
  });

  it("shows flagged transactions with their reason", async () => {
    mockedApi.listReview.mockResolvedValue({
      items: [flaggedTx()],
      total: 1,
    } as never);
    renderReview();
    expect(await screen.findByText("Mystery Cafe")).toBeInTheDocument();
    expect(screen.getByText(/no category matched/i)).toBeInTheDocument();
  });

  it("empty state when nothing to review", async () => {
    mockedApi.listReview.mockResolvedValue({ items: [], total: 0 } as never);
    renderReview();
    expect(await screen.findByText(/nothing to review/i)).toBeInTheDocument();
  });

  it("assigns a category by pressing a number key and learns a rule", async () => {
    mockedApi.listReview.mockResolvedValue({
      items: [flaggedTx()],
      total: 1,
    } as never);
    const user = userEvent.setup();
    renderReview();
    await screen.findByText("Mystery Cafe");

    // Press "2" -> second spending category (Food & groceries, id 3).
    await user.keyboard("2");
    await waitFor(() =>
      expect(mockedApi.resolveReview).toHaveBeenCalledTimes(1),
    );
    const [id, body] = mockedApi.resolveReview.mock.calls[0];
    expect(id).toBe(7);
    expect(body).toMatchObject({
      category_id: 3,
      learn_rule: true,
      mark_reviewed: true,
    });
  });

  it("dismisses with the x key", async () => {
    mockedApi.listReview.mockResolvedValue({
      items: [flaggedTx()],
      total: 1,
    } as never);
    const user = userEvent.setup();
    renderReview();
    await screen.findByText("Mystery Cafe");
    await user.keyboard("x");
    await waitFor(() =>
      expect(mockedApi.dismissReview).toHaveBeenCalledWith(7),
    );
  });

  it("selects a review card so shortcuts act on the clicked transaction", async () => {
    mockedApi.listReview.mockResolvedValue({
      items: [flaggedTx(), flaggedTx(8, "Corner Shop")],
      total: 2,
    } as never);
    const user = userEvent.setup();
    renderReview();

    await user.click(
      await screen.findByRole("button", {
        name: "Select Corner Shop for review",
      }),
    );
    await user.keyboard("x");

    await waitFor(() =>
      expect(mockedApi.dismissReview).toHaveBeenCalledWith(8),
    );
  });
});
