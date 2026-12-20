import type { Category, Dashboard } from "@/api/client";

export function budgetMonths(now = new Date()) {
  const month = (offset: number) => {
    const date = new Date(now.getFullYear(), now.getMonth() + offset, 1);
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-01`;
  };
  return { target: month(1), history: [month(-1), month(-2), month(-3)] };
}

export function predictBudgets(categories: Category[], history: Dashboard[], saved: Dashboard) {
  return categories.filter((c) => !c.is_archived && (c.group === "spending" || c.slug === "uncategorised"))
    .map((category) => {
      const sum = history.reduce((total, month) => total + month.by_category.filter((row) => row.category_id === category.id || (row.category_id === null && category.slug === "uncategorised")).reduce((n, row) => n + row.spent_eur_minor, 0), 0);
      const prediction = Math.max(0, Math.round(sum / Math.max(history.length, 1)));
      const budget = saved.by_category.find((row) => row.category_id === category.id)?.budget_eur_minor;
      return { ...category, prediction, amount: budget ?? prediction, saved: budget != null };
    });
}
