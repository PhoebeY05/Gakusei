import { TrendingUp } from "lucide-react";

import type { Dashboard } from "@/api/client";
import { formatMoney } from "@/lib/money";
import { CategoryBudgetChart } from "./charts";
import { SpendingTotal } from "./spending-total";

const eur = (amount: number) => formatMoney(amount, "EUR");
const dateLabel = (date: string) => new Date(`${date}T00:00:00`).toLocaleDateString("en-IE", {
  day: "numeric", month: "short", year: "numeric",
});
const monthLabel = (month: string) => new Date(`${month}-01T00:00:00`).toLocaleDateString("en-IE", {
  month: "short", year: "numeric",
});

/** Preparation is a whole-period review of purchases, not a monthly travel budget. */
export function PreparationDashboard({ data }: { data: Dashboard }) {
  const prep = data.preparation;
  if (!prep) return <p role="status">Preparation insights are unavailable. Refresh to try again.</p>;
  const months = prep.monthly_spending;
  const maxMonth = Math.max(...months.map((row) => Math.abs(row.spent_eur_minor)), 1);
  const categories = [...data.by_category].sort((a, b) => b.spent_eur_minor - a.spent_eur_minor);
  const largestCategory = categories.find((category) => category.spent_eur_minor > 0);

  return (
    <div className="space-y-6">
      <div className="grid items-start gap-x-8 gap-y-6 md:grid-cols-2 lg:grid-cols-[minmax(0,1.65fr)_minmax(17rem,1fr)]">
        <div className="contents lg:flex lg:flex-col lg:gap-6">
          <SpendingTotal data={data} label="Spent on preparation" />
          <section className="min-w-0 space-y-3 border-t border-border pt-5 order-3 md:col-span-2 lg:order-none">
            <h2 className="text-lg font-semibold">Spending by category</h2>
            {categories.length ? <>
              <CategoryBudgetChart data={categories} />
              <dl className="space-y-2 text-sm">
                {categories.map((category) => <div key={category.category_id ?? "uncategorised"} className="flex justify-between gap-4">
                  <dt>{category.category_name}</dt><dd className="shrink-0 tabular-nums">{eur(category.spent_eur_minor)}</dd>
                </div>)}
              </dl>
            </> : <p className="text-sm text-muted-foreground">Add preparation expenses to see where your money went.</p>}
          </section>
        </div>
        <div className="contents lg:flex lg:flex-col lg:gap-6">
          <section className="space-y-3 order-2 md:col-start-2 md:row-start-1 lg:order-none">
            <h2 className="text-sm font-semibold">Preparation overview</h2>
            <dl className="space-y-3 text-sm">
              <div className="flex justify-between gap-4"><dt className="text-muted-foreground">Expenses recorded</dt><dd className="font-medium tabular-nums">{prep.expense_count}</dd></div>
              <div className="flex justify-between gap-4"><dt className="text-muted-foreground">Refunds deducted</dt><dd className="font-medium tabular-nums">{eur(prep.refunds_eur_minor)}</dd></div>
              {largestCategory && <div className="flex justify-between gap-4"><dt className="text-muted-foreground">Largest spending category</dt><dd className="text-right font-medium">{largestCategory.category_name}<span className="mt-1 block tabular-nums">{eur(largestCategory.spent_eur_minor)}</span></dd></div>}
            </dl>
            <p className="text-xs text-muted-foreground">
              {prep.first_activity && prep.last_activity
                ? `Recorded activity: ${dateLabel(prep.first_activity)} – ${dateLabel(prep.last_activity)}`
                : "No preparation spending recorded yet."}
            </p>
          </section>
          <section className="min-w-0 space-y-3 border-t border-border pt-5 order-4 md:col-start-2 lg:row-start-2">
            <div><h2 className="text-lg font-semibold">Largest purchases</h2><p className="mt-1 text-sm text-muted-foreground">Your five largest expenses, before refunds.</p></div>
            {prep.largest_expenses.length ? <ol className="divide-y divide-border">
              {prep.largest_expenses.map((expense) => <li key={expense.id} className="flex items-baseline justify-between gap-4 py-3 first:pt-0">
                <div className="min-w-0"><p className="break-words text-sm font-medium">{expense.merchant}</p><p className="mt-1 text-xs text-muted-foreground">{dateLabel(expense.occurred_on)}</p></div>
                <span className="shrink-0 text-sm tabular-nums">{eur(expense.amount_eur_minor)}</span>
              </li>)}
            </ol> : <p className="text-sm text-muted-foreground">No purchases in this period yet.</p>}
          </section>
        </div>
      </div>

      <div className="grid gap-x-8 gap-y-6 md:grid-cols-2 lg:grid-cols-[minmax(0,1.65fr)_minmax(17rem,1fr)]">
          <section className="min-w-0 space-y-3 border-t border-border pt-5">
            <div><h2 className="flex items-center gap-2 text-lg font-semibold"><TrendingUp className="size-4 text-primary" />Spending by month</h2><p className="mt-1 text-sm text-muted-foreground">Monthly totals after refunds. Only months with recorded activity are shown.</p></div>
            {months.length ? <ol className="space-y-3">
              {months.map((row) => <li key={row.month}>
                <div className="mb-1.5 flex justify-between gap-4 text-sm"><span>{monthLabel(row.month)}</span><span className="tabular-nums">{eur(row.spent_eur_minor)}</span></div>
                <div aria-hidden="true" className="h-2 overflow-hidden rounded-full bg-muted"><div className={row.spent_eur_minor < 0 ? "h-full bg-muted-foreground" : "h-full bg-primary"} style={{ width: `${Math.abs(row.spent_eur_minor) / maxMonth * 100}%` }} /></div>
              </li>)}
            </ol> : <p className="text-sm text-muted-foreground">Monthly totals will appear as you add expenses.</p>}
          </section>
          <section className="min-w-0 space-y-3 border-t border-border pt-5">
            <div><h2 className="text-lg font-semibold">Top merchants</h2><p className="mt-1 text-sm text-muted-foreground">Combined spending across purchases, after refunds.</p></div>
            {data.top_merchants.length ? <dl className="space-y-3 text-sm">
              {data.top_merchants.map((merchant) => <div key={merchant.merchant} className="flex justify-between gap-4"><dt className="min-w-0 break-words">{merchant.merchant}</dt><dd className="shrink-0 tabular-nums">{eur(merchant.spent_eur_minor)}</dd></div>)}
            </dl> : <p className="text-sm text-muted-foreground">No merchant spending recorded yet.</p>}
          </section>
      </div>
    </div>
  );
}
