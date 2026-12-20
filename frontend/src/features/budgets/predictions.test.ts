import { expect, it } from "vitest";
import type { Category, Dashboard } from "@/api/client";
import { budgetMonths, predictBudgets } from "./predictions";
const categories = [{ id: 1, name: "Food", slug: "food", group: "spending" }, { id: 2, slug: "income", group: "income" }, { id: 3, slug: "transfer", group: "transfer" }] as Category[];
const month = (spent?: number, budget: number | null = null) => ({ by_category: spent == null ? [] : [{ category_id: 1, spent_eur_minor: spent, budget_eur_minor: budget }] }) as Dashboard;
it("uses completed months across the year boundary", () => {
  expect(budgetMonths(new Date(2026, 11, 20))).toEqual({ target: "2027-01-01", history: ["2026-11-01", "2026-10-01", "2026-09-01"] });
});
it("counts missing months as zero and excludes income and transfers", () => {
  const rows = predictBudgets(categories, [month(9000), month(), month(3000)], month());
  expect(rows).toHaveLength(1);
  expect(rows[0]).toMatchObject({ prediction: 4000, amount: 4000, saved: false });
});
it("preserves an explicitly saved zero budget", () => {
  expect(predictBudgets(categories, [month(9000)], month(0, 0))[0]).toMatchObject({ prediction: 9000, amount: 0, saved: true });
});
it("does not predict negative budgets after refunds", () => {
  expect(predictBudgets(categories, [month(-9000)], month())[0].prediction).toBe(0);
});
