import { render, screen, waitFor } from "@testing-library/react";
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
      search: undefined,
    });

    await user.click(screen.getByRole("button", { name: "All" }));
    expect(mocks.useTransactions).toHaveBeenLastCalledWith({
      kind: undefined,
      account_id: undefined,
      limit: 200,
      search: undefined,
    });
  });
  it("searches with existing filters, keeps focus while loading, and clears the search", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<TransactionsTable />);
    await user.click(screen.getByRole("button", { name: "Expense" }));
    const input = screen.getByRole("searchbox", { name: "Search transactions" });
    await user.type(input, "Coffee");
    await waitFor(() => expect(mocks.useTransactions).toHaveBeenLastCalledWith(
      expect.objectContaining({ search: "Coffee", kind: "expense" }),
    ));
    expect(screen.getByText("No matching transactions")).toBeInTheDocument();
    mocks.useTransactions.mockReturnValue({ isLoading: true });
    rerender(<TransactionsTable />);
    expect(input).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Clear search" }));
    expect(input).toHaveValue("");
    expect(mocks.useTransactions).toHaveBeenLastCalledWith(
      expect.objectContaining({ search: undefined, kind: "expense" }),
    );
  });

});
