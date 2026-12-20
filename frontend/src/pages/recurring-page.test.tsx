import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ recurring: vi.fn(), action: vi.fn() }));
vi.mock("@/api/hooks", () => ({
  useRecurring: mocks.recurring,
  useDeleteRecurring: () => ({ mutate: vi.fn() }),
  useOccurrenceAction: () => ({ mutate: mocks.action }),
}));
vi.mock("@/features/recurring/recurring-dialog", () => ({ RecurringDialog: () => null }));
import { RecurringPage } from "./recurring-page";

beforeEach(() => {
  vi.clearAllMocks();
  mocks.recurring.mockReturnValue({ data: [{ id: 1, name: "Rent", frequency: "monthly", amount_minor: 10000, currency: "EUR", occurrences: [
    { id: 1, due_date: "2020-01-01", status: "paid", amount_minor: 10000, currency: "EUR" },
    { id: 2, due_date: "2020-02-01", status: "expected", amount_minor: 10000, currency: "EUR" },
  ] }] });
});

it("keeps schedules collapsed and exposes occurrence actions when expanded", async () => {
  const user = userEvent.setup();
  render(<RecurringPage />);
  expect(screen.getByText("1 of 2 paid", { exact: false })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Paid" })).not.toBeVisible();
  await user.click(screen.getByText(/Payment schedule/));
  await user.click(screen.getByRole("button", { name: "Paid" }));
  expect(mocks.action).toHaveBeenCalledWith({ id: 2, action: "paid" });
});

it("shows a recoverable error instead of an empty state", () => {
  mocks.recurring.mockReturnValue({ isError: true, refetch: vi.fn() });
  render(<RecurringPage />);
  expect(screen.getByRole("alert")).toHaveTextContent("Could not load");
  expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  expect(screen.queryByText("No recurring expenses yet")).not.toBeInTheDocument();
});
