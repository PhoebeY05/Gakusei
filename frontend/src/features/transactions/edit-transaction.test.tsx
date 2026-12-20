import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import type { Transaction } from "@/api/client";
const save = vi.hoisted(() => vi.fn());
vi.mock("@/api/hooks", () => ({
  useAccounts: () => ({ data: [{ id: 1, name: "Card" }] }),
  useCategories: () => ({ data: [] }),
  useUpdateTransaction: () => ({ mutateAsync: save, isPending: false }),
}));
vi.mock("@/components/ui/modal", () => ({ Modal: ({ children }: { children: React.ReactNode }) => <div>{children}</div> }));
vi.mock("@/components/ui/select", () => ({ Select: ({ options, ...props }: { options: {value: string; label: string}[] }) => <select {...props}>{options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select> }));
import { EditTransaction } from "./edit-transaction";
const tx = { id: 7, account_id: 1, category_id: null, occurred_on: "2026-12-07", merchant: "Shop", country: "IE", amount_minor: 1234, currency: "EUR", kind: "expense", note: null } as Transaction;
beforeEach(() => { save.mockReset(); save.mockResolvedValue({}); });
it("saves only changed fields including country", async () => {
  const close = vi.fn();
  render(<EditTransaction tx={tx} onClose={close} />);
  fireEvent.change(screen.getByLabelText("Country"), { target: { value: "SG" } });
  fireEvent.change(screen.getByLabelText("Merchant"), { target: { value: "New shop" } });
  fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
  await waitFor(() => expect(close).toHaveBeenCalled());
  expect(save).toHaveBeenCalledWith({ id: 7, body: { country: "SG", merchant: "New shop" } });
});
it("cancels without saving", () => {
  const close = vi.fn();
  render(<EditTransaction tx={tx} onClose={close} />);
  fireEvent.change(screen.getByLabelText("Amount"), { target: { value: "99" } });
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(close).toHaveBeenCalled(); expect(save).not.toHaveBeenCalled();
});
it("keeps edits open when saving fails", async () => {
  save.mockRejectedValue(new Error("Unable to save"));
  const close = vi.fn();
  render(<EditTransaction tx={tx} onClose={close} />);
  fireEvent.change(screen.getByLabelText("Amount"), { target: { value: "99" } });
  fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Unable to save");
  expect(close).not.toHaveBeenCalled();
});
