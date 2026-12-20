import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/api/client";
import { QuickAdd } from "@/features/transactions/quick-add";
import { chooseOption } from "@/test/select";

vi.mock("@/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/api/client")>();
  return {
    ...actual,
    api: {
      listAccounts: vi.fn(),
      createBankAccount: vi.fn(),
      listCategories: vi.fn(),
      createTransaction: vi.fn(),
    },
  };
});

const mockedApi = vi.mocked(api, true);

function renderQuickAdd() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const onClose = vi.fn();
  render(
    <QueryClientProvider client={qc}>
      <QuickAdd open onClose={onClose} />
    </QueryClientProvider>,
  );
  return { onClose };
}

describe("QuickAdd", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedApi.listAccounts.mockResolvedValue([
      {
        id: 1,
        name: "Cash (EUR)",
        kind: "cash",
        bank: "Cash",
        currency: "EUR",
        card_suffix: null,
        is_archived: false,
      },
      {
        id: 2,
        name: "Cash (SGD)",
        kind: "cash",
        bank: "Cash",
        currency: "SGD",
        card_suffix: null,
        is_archived: false,
      },
    ]);
    mockedApi.listCategories.mockResolvedValue([
      {
        id: 3,
        name: "Food & groceries",
        slug: "food",
        group: "spending",
        color_token: "cat-food",
        sort_order: 30,
        is_system: false,
        is_archived: false,
      },
    ]);
  });

  it("defaults to the EUR cash account and submits an expense", async () => {
    mockedApi.createTransaction.mockResolvedValue({ id: 10 } as never);
    const user = userEvent.setup();
    const { onClose } = renderQuickAdd();

    // Wait for the account dropdown to populate with the default.
    await waitFor(() =>
      expect(screen.getByLabelText("Account")).toHaveTextContent("Cash (EUR)"),
    );

    await user.type(screen.getByLabelText("Amount"), "4.50");
    const categoryTile = await screen.findByRole("button", {
      name: "Select Food & groceries",
    });
    await user.click(categoryTile);
    expect(categoryTile).toHaveAttribute("aria-pressed", "true");
    await user.click(
      screen.getByRole("button", { name: /add transaction/i }),
    );

    await waitFor(() =>
      expect(mockedApi.createTransaction).toHaveBeenCalledTimes(1),
    );
    const payload = mockedApi.createTransaction.mock.calls[0][0];
    expect(payload).toMatchObject({
      account_id: 1,
      category_id: 3,
      currency: "EUR",
      kind: "expense",
      amount_minor: 450,
    });
    expect(onClose).toHaveBeenCalled();
  });

  it("creates a non-cash transaction against the selected bank account", async () => {
    mockedApi.listAccounts.mockResolvedValue([
      { id: 1, name: "Cash (EUR)", kind: "cash", bank: "Cash", currency: "EUR", card_suffix: null, is_archived: false },
      { id: 9, name: "Revolut (SGD)", kind: "bank", bank: "Revolut", currency: "SGD", card_suffix: null, is_archived: false },
    ]);
    mockedApi.createTransaction.mockResolvedValue({ id: 11 } as never);
    const user = userEvent.setup();
    renderQuickAdd();
    await waitFor(() => expect(screen.getByLabelText("Account")).toHaveTextContent("Cash (EUR)"));
    await user.type(screen.getByLabelText("Amount"), "25.90");
    await user.click(screen.getByRole("button", { name: "Card or bank" }));
    expect(screen.getByLabelText("Account")).toHaveTextContent("Revolut (SGD)");
    expect(screen.getByLabelText("Currency")).toHaveTextContent("SGD");
    expect(screen.getByLabelText("Amount")).toHaveValue("25.90");
    await user.click(screen.getByRole("button", { name: "Add transaction" }));
    await waitFor(() => expect(mockedApi.createTransaction).toHaveBeenCalledWith(
      expect.objectContaining({ account_id: 9, amount_minor: 2590, currency: "SGD", kind: "expense" }),
    ));
  });

  it("does not save to a cash account when no non-cash accounts exist", async () => {
    const user = userEvent.setup();
    renderQuickAdd();
    await waitFor(() => expect(screen.getByLabelText("Account")).toHaveTextContent("Cash (EUR)"));
    await user.click(screen.getByRole("button", { name: "Card or bank" }));
    expect(screen.getByLabelText("Account")).toHaveTextContent("No card or bank accounts available");
    expect(screen.getByRole("button", { name: "Add transaction" })).toBeDisabled();
  });

  it("creates a bank account inside the form before saving the transaction", async () => {
    const bankAccount = { id: 7, name: "Travel card", kind: "bank" as const, bank: "Revolut", currency: "EUR", card_suffix: null, is_archived: false };
    mockedApi.createBankAccount.mockImplementation(async () => {
      mockedApi.listAccounts.mockResolvedValue([bankAccount]);
      return bankAccount;
    });
    mockedApi.createTransaction.mockResolvedValue({ id: 12 } as never);
    const user = userEvent.setup();
    renderQuickAdd();
    await waitFor(() => expect(screen.getByLabelText("Account")).toHaveTextContent("Cash (EUR)"));
    await user.type(screen.getByLabelText("Amount"), "12");
    await user.click(screen.getByRole("button", { name: "Card or bank" }));
    await user.click(screen.getByRole("button", { name: "Add a card or bank account" }));
    await user.type(screen.getByLabelText("Bank or card provider"), "Revolut");
    await user.type(screen.getByLabelText("Account name"), "Travel card");
    await user.click(screen.getByRole("button", { name: "Create account" }));
    await waitFor(() => expect(screen.getByLabelText("Account")).toHaveTextContent("Travel card"));
    expect(screen.getByLabelText("Amount")).toHaveValue("12");
    await user.click(screen.getByRole("button", { name: "Add transaction" }));
    await waitFor(() => expect(mockedApi.createTransaction).toHaveBeenCalledWith(expect.objectContaining({ account_id: 7, amount_minor: 1200 })));
  });

  it("supports keyboard selection from the visible category grid", async () => {
    const user = userEvent.setup();
    renderQuickAdd();

    const categoryTile = await screen.findByRole("button", {
      name: "Select Food & groceries",
    });
    categoryTile.focus();
    await user.keyboard("{Enter}");
    expect(categoryTile).toHaveAttribute("aria-pressed", "true");
  });

  it("rejects an empty amount with an inline error", async () => {
    const user = userEvent.setup();
    renderQuickAdd();
    await waitFor(() =>
      expect(screen.getByLabelText("Account")).toHaveTextContent("Cash (EUR)"),
    );
    await user.click(
      screen.getByRole("button", { name: /add transaction/i }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(/amount/i);
    expect(mockedApi.createTransaction).not.toHaveBeenCalled();
  });

  it("follows the account's currency when switched", async () => {
    const user = userEvent.setup();
    renderQuickAdd();
    await waitFor(() =>
      expect(screen.getByLabelText("Account")).toHaveTextContent("Cash (EUR)"),
    );
    await chooseOption(
      user,
      screen.getByLabelText("Account"),
      "Cash (SGD)",
    );
    expect(screen.getByLabelText("Currency")).toHaveTextContent("SGD");
  });
});
