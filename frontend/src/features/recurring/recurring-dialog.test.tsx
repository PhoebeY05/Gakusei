import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import type { RecurringTemplate } from "@/api/client";

const update = vi.hoisted(() => vi.fn().mockResolvedValue({}));
vi.mock("@/api/hooks", () => ({
  useAccounts: () => ({ data: [] }),
  useCategories: () => ({ data: [] }),
  useCreateRecurring: () => ({ mutateAsync: vi.fn() }),
  useUpdateRecurring: () => ({ mutateAsync: update }),
}));
import { RecurringDialog } from "./recurring-dialog";

it("prefills the schedule and preserves matching settings when saving", async () => {
  const onClose = vi.fn();
  const template = {
    id: 42, name: "Rent", amount_minor: 85000, currency: "EUR",
    frequency: "monthly", day_of_period: 15, start_date: "2027-01-01",
    end_date: "2027-05-31", grace_days: 8, amount_tolerance_minor: 200,
    note: "Lease", category_id: null, account_id: null, occurrences: [], is_active: true,
  } as RecurringTemplate;
  render(<RecurringDialog open template={template} onClose={onClose} />);
  expect(screen.getByLabelText("Name")).toHaveValue("Rent");
  expect(screen.getByLabelText("Amount")).toHaveValue("850.00");
  expect(screen.getByLabelText("Grace days")).toHaveTextContent("8 days");
  fireEvent.change(screen.getByLabelText("Amount"), { target: { value: "900" } });
  await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
  await waitFor(() => expect(update).toHaveBeenCalledWith({
    id: 42, body: expect.objectContaining({
      amount_minor: 90000, day_of_period: 15, amount_tolerance_minor: 200, note: "Lease",
    }),
  }));
  expect(onClose).toHaveBeenCalled();
});
