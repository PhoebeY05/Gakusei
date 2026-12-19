import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  openQuickAdd: vi.fn(),
  useImports: vi.fn(),
  useUploadImport: vi.fn(),
}));

vi.mock("@/api/hooks", () => ({
  useImports: mocks.useImports,
  useUploadImport: mocks.useUploadImport,
}));
vi.mock("@/features/transactions/quick-add-provider", () => ({
  useQuickAdd: () => ({ open: mocks.openQuickAdd }),
}));
vi.mock("@/features/transactions/transactions-table", () => ({
  TransactionsTable: () => <div>Transaction table</div>,
}));

import { TransactionsPage } from "@/pages/transactions-page";

describe("TransactionsPage imports", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.useImports.mockReturnValue({ data: [], isLoading: false });
    mocks.useUploadImport.mockReturnValue({
      mutateAsync: vi.fn(),
      isPending: false,
    });
  });

  it("opens the upload and recent-import panel", async () => {
    const user = userEvent.setup();
    render(<TransactionsPage />);

    await user.click(screen.getByRole("button", { name: "Import" }));

    expect(
      screen.getByRole("dialog", { name: "Import transactions" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Choose a file" })).toBeInTheDocument();
    expect(screen.getByText("Recent imports")).toBeInTheDocument();
    expect(screen.getByText("No imports yet.")).toBeInTheDocument();
  });
});
