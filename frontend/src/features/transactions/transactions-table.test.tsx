import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  useAccounts: vi.fn(),
  useCategories: vi.fn(),
  useDeleteTransaction: vi.fn(),
  useTransactions: vi.fn(),
  useUpdateTransaction: vi.fn(),
}));

vi.mock("@/api/hooks", () => mocks);

import { TransactionsTable } from "@/features/transactions/transactions-table";

describe("TransactionsTable type filters", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.useAccounts.mockReturnValue({ data: [] });
    mocks.useCategories.mockReturnValue({ data: [] });
    mocks.useDeleteTransaction.mockReturnValue({ mutate: vi.fn() });
    mocks.useTransactions.mockReturnValue({
      data: { items: [], total: 0 },
      isLoading: false,
      isError: false,
    });
    mocks.useUpdateTransaction.mockReturnValue({ mutate: vi.fn() });
  });

  it("applies a selected type filter and returns to all types", async () => {
    const user = userEvent.setup();
    render(<TransactionsTable />);

    const expense = screen.getByRole("button", { name: "Expense" });
    await user.click(expense);

    expect(expense).toHaveAttribute("aria-pressed", "true");
    expect(mocks.useTransactions).toHaveBeenLastCalledWith({
      kind: "expense",
      account_id: undefined,
      limit: 200,
    });

    await user.click(screen.getByRole("button", { name: "All" }));
    expect(mocks.useTransactions).toHaveBeenLastCalledWith({
      kind: undefined,
      account_id: undefined,
      limit: 200,
    });
  });
});
