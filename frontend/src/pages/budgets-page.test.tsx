import { cloneElement, type ReactElement } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
const save = vi.hoisted(() => vi.fn().mockResolvedValue({}));
vi.mock("@/api/hooks", () => ({
  useActiveProfile: () => ({ data: { id: 1 } }),
  useSetBudget: () => ({ mutateAsync: save }),
  useDashboard: () => ({ data: { by_category: [] } }),
  useBudgetPlan: () => ({ data: { country: "IE", base_days: 31, trip_days: 0, trips: [], rows: [
    { id: 1, name: "Food", color_token: "cat-food", prediction: 20000, base: 20000, recurring: 0, trips: 0 },
    { id: 2, name: "Social", color_token: "cat-social", prediction: 0, base: 0, recurring: 0, trips: 0 },
  ] } }),
}));
vi.mock("recharts", async (original) => ({
  ...await original<typeof import("recharts")>(),
  ResponsiveContainer: ({ children }: { children: ReactElement }) => cloneElement(children, { width: 500, height: 360 } as object),
}));
import { BudgetsPage } from "./budgets-page";

it("edits a pie slice, supports zero-value categories, and saves applied amounts", async () => {
  render(<BudgetsPage />);
  fireEvent.click(screen.getByRole("img", { name: /Food:.*Edit budget/ }));
  const amount = screen.getByLabelText("Food budget (€)");
  fireEvent.change(amount, { target: { value: "250" } });
  fireEvent.click(screen.getByRole("button", { name: "Apply amount" }));
  expect(screen.getByRole("img", { name: /Food:.*Edit budget/ })).toHaveAttribute("aria-label", expect.stringContaining("250.00"));
  fireEvent.click(screen.getByRole("button", { name: "Edit Social budget" }));
  fireEvent.change(screen.getByLabelText("Social budget (€)"), { target: { value: "50" } });
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  fireEvent.click(screen.getByRole("button", { name: "Save next month’s budget" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
  expect(save).toHaveBeenCalledWith(expect.objectContaining({ category_id: 1, amount_eur_minor: 25000 }));
  expect(save).toHaveBeenCalledWith(expect.objectContaining({ category_id: 2, amount_eur_minor: 0 }));
});
