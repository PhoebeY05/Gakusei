import { PiggyBank, TrendingUp } from "lucide-react";
import { useState } from "react";

import type { Dashboard } from "@/api/client";
import { useActiveProfile, useDashboard, useForecast } from "@/api/hooks";
import { Select } from "@/components/ui/select";
import {
  CategoryBudgetChart,
  CountryPie,
  WeeklyTrendChart,
} from "@/features/dashboard/charts";
import { PreparationDashboard } from "@/features/dashboard/preparation-dashboard";
import { SpendingTotal } from "@/features/dashboard/spending-total";
import { countryName } from "@/lib/geo";
import { formatMoney } from "@/lib/money";
import { profileMonths } from "@/lib/profile-months";
import { cn } from "@/lib/utils";

const DANGER_TEXT = "text-danger-foreground";

function eur(minor: number) {
  return formatMoney(minor, "EUR");
}

function CategoryBudgets({
  data,
  className,
}: {
  data: Dashboard;
  className?: string;
}) {
  const overBudget = data.by_category.filter(
    (c) => c.budget_eur_minor != null && c.spent_eur_minor > c.budget_eur_minor,
  );
  return (
    <section
      className={cn("min-w-0 space-y-3 border-t border-border pt-5", className)}
    >
      <h2 className="text-lg font-semibold">Spending by category</h2>
      {data.by_category.length === 0 ? (
        <p className="text-sm text-muted-foreground">No spending in this period.</p>
      ) : (
        <>
          <CategoryBudgetChart data={data.by_category} />
          <div className="space-y-1.5">
            {data.by_category
              .filter((c) => c.budget_eur_minor != null)
              .map((c) => {
                const over =
                  c.budget_eur_minor != null &&
                  c.spent_eur_minor > c.budget_eur_minor;
                return (
                  <div
                    key={c.category_id ?? c.category_name}
                    className="flex items-center justify-between text-sm"
                  >
                    <span>{c.category_name}</span>
                    <span
                      className={cn(
                        "tabular-nums",
                        over ? DANGER_TEXT : "text-muted-foreground",
                      )}
                    >
                      {eur(c.spent_eur_minor)} / {eur(c.budget_eur_minor!)}
                    </span>
                  </div>
                );
              })}
          </div>
          {overBudget.length > 0 && (
            <p className="rounded-md bg-danger-surface px-3 py-2 text-sm text-danger-foreground">
              Over budget: {overBudget.map((c) => c.category_name).join(", ")}
            </p>
          )}
        </>
      )}
    </section>
  );
}

function BaseVsTrips({ data }: { data: Dashboard }) {
  const base = data.base_vs_trips.base_eur_minor as number;
  const trips = data.base_vs_trips.trips_eur_minor as number;
  const total = base + trips || 1;
  return (
    <section className="space-y-3">
      <h2 className="text-sm font-semibold">Dublin vs Trips</h2>
      <div className="flex h-3 overflow-hidden rounded-full bg-muted">
        <div
          className="bg-primary"
          style={{ width: `${(base / total) * 100}%` }}
        />
        <div
          className="bg-chart-trip"
          style={{ width: `${(trips / total) * 100}%` }}
        />
      </div>
      <div className="grid gap-2 text-sm">
        <div className="flex min-w-0 items-center justify-between gap-2">
          <span className="inline-flex min-w-0 items-center gap-1.5">
            <span className="size-2 shrink-0 rounded-full bg-primary" />
            <span className="truncate">Dublin</span>
          </span>
          <span className="shrink-0 tabular-nums text-muted-foreground">
            {eur(base)}
          </span>
        </div>
        <div className="flex min-w-0 items-center justify-between gap-2">
          <span className="inline-flex min-w-0 items-center gap-1.5">
            <span className="size-2 shrink-0 rounded-full bg-chart-trip" />
            <span>Trips</span>
          </span>
          <span className="shrink-0 tabular-nums text-muted-foreground">
            {eur(trips)}
          </span>
        </div>
      </div>
    </section>
  );
}

function EmergencyFund({
  data,
  className,
}: {
  data: Dashboard;
  className?: string;
}) {
  const g = data.emergency;
  const pct =
    g.target_eur_minor > 0
      ? Math.min(100, (g.contributed_eur_minor / g.target_eur_minor) * 100)
      : 0;
  return (
    <section className={cn("space-y-2", className)}>
      <h2 className="flex items-center gap-2 text-sm font-semibold">
        <PiggyBank className="size-4 text-cat-emergency" />
        Emergency fund
      </h2>
      <p className="text-2xl font-semibold tabular-nums">
        {eur(g.contributed_eur_minor)}
      </p>
      {g.target_eur_minor > 0 ? (
        <>
          <div className="h-2 overflow-hidden rounded-full bg-muted">
            <div
              className="h-full bg-cat-emergency"
              style={{ width: `${pct}%` }}
            />
          </div>
          <p className="text-sm text-muted-foreground tabular-nums">
            {Math.round(pct)}% of {eur(g.target_eur_minor)} goal
          </p>
        </>
      ) : (
        <p className="text-sm text-muted-foreground">
          Set a target in Goals to track progress.
        </p>
      )}
    </section>
  );
}

function DashboardContext({
  data,
  className,
}: {
  data: Dashboard;
  className?: string;
}) {
  return (
    <div className={cn("grid gap-5 sm:grid-cols-2 xl:grid-cols-1", className)}>
      <BaseVsTrips data={data} />
      <EmergencyFund
        data={data}
        className="border-t border-border pt-4 sm:border-l sm:border-t-0 sm:pl-4 sm:pt-0 xl:border-l-0 xl:border-t xl:pl-0 xl:pt-4"
      />
    </div>
  );
}

function CountrySpending({
  data,
  className,
}: {
  data: Dashboard;
  className?: string;
}) {
  return (
    <section
      className={cn("min-w-0 space-y-3 border-t border-border pt-5", className)}
    >
      <h2 className="text-lg font-semibold">Spending by country</h2>
      <CountryPie data={data.by_country} />
      <div className="mt-2 space-y-1">
        {data.by_country.slice(0, 5).map((country) => (
          <div
            key={country.country}
            className="flex justify-between text-sm"
          >
            <span>{countryName(country.country)}</span>
            <span className="tabular-nums text-muted-foreground">
              {eur(country.spent_eur_minor)}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}

function ForecastWarning({ month }: { month: string }) {
  const forecast = useForecast(month || undefined);
  const over = (forecast.data?.categories ?? []).filter((c) => c.over_budget);
  if (over.length === 0) return null;
  return (
    <div className="rounded-md border border-warning/40 bg-warning-surface px-4 py-3 text-sm text-warning-foreground">
      <span className="font-medium">Heads up:</span>{" "}
      {over
        .map(
          (c) =>
            `${c.category_name} is on track for ${eur(c.projected_eur_minor)}` +
            (c.budget_eur_minor ? ` (budget ${eur(c.budget_eur_minor)})` : ""),
        )
        .join("; ")}
      .
    </div>
  );
}

export function DashboardPage() {
  const profile = useActiveProfile();
  const { options: months, defaultMonth } = profileMonths(profile.data);
  const options = profile.data?.start_date
    ? [{ value: "pre-trip", label: "Preparation" }, ...months]
    : months;
  const scope = `${profile.data?.id}:${profile.data?.start_date}:${profile.data?.end_date}`;
  const [selection, setSelection] = useState({ scope: "", month: "" });
  const month = selection.scope === scope && options.some((option) => option.value === selection.month)
    ? selection.month
    : defaultMonth;
  const dash = useDashboard(month, !!profile.data);

  const header = (
    <div className="page-header">
      <div>
        <h1 className="page-title">Dashboard</h1>
        <p className="page-description mt-1">
          {month === "pre-trip" ? "Understand what you spent getting ready for your trip." : "Your spending, budgets and savings at a glance."}
        </p>
      </div>
      <div className="w-full sm:w-56">
        <Select
          aria-label="Period"
          options={options}
          disabled={profile.isLoading || profile.isError}
          value={month}
          onChange={(e) => setSelection({ scope, month: e.target.value })}
        />
      </div>
    </div>
  );

  if (profile.isLoading || dash.isLoading) {
    return (
      <div className="page-container page-container--wide space-y-6">
        {header}
        <div
          className="grid gap-x-8 gap-y-6 md:grid-cols-2 lg:grid-cols-[minmax(0,1.65fr)_minmax(17rem,1fr)]"
          aria-busy="true"
        >
          <div className="h-36 rounded-lg bg-accent/70" />
          <div className="space-y-4 md:col-start-2 md:row-start-1">
            <div className="h-20 rounded-md bg-muted" />
            <div className="h-20 rounded-md bg-muted" />
          </div>
          <div className="h-56 border-t border-border pt-5 md:col-span-2 lg:col-start-1 lg:row-start-2" />
          <div className="h-40 border-t border-border pt-5 md:col-start-2 lg:row-start-2" />
        </div>
      </div>
    );
  }
  if (profile.isError || dash.isError || !dash.data) {
    return (
      <div className="page-container page-container--wide space-y-6">
        {header}
        <div className="rounded-md border border-danger/40 bg-danger-surface p-4 text-sm text-danger-foreground">
          Could not load the dashboard.{" "}
          <button className="underline" onClick={() => profile.isError ? profile.refetch() : dash.refetch()}>
            Retry
          </button>
        </div>
      </div>
    );
  }

  const data = dash.data;

  if (month === "pre-trip") {
    return (
      <div className="page-container page-container--wide space-y-6">
        {header}
        <PreparationDashboard data={data} />
      </div>
    );
  }

  return (
    <div className="page-container page-container--wide space-y-6">
      {header}

      {!profile.data?.start_date && (
        <p className="text-sm text-muted-foreground">
          Showing the current month. <a href="/settings#profile-settings" className="font-medium text-primary underline underline-offset-4">Set trip dates</a> to show the months in your trip.
        </p>
      )}
      <ForecastWarning month={month} />

      <div className="grid items-start gap-x-8 gap-y-6 md:grid-cols-2 lg:grid-cols-[minmax(0,1.65fr)_minmax(17rem,1fr)]">
        <div className="contents lg:flex lg:flex-col lg:gap-6">
          <SpendingTotal data={data} label={`Spent in ${new Date(data.month).toLocaleDateString("en-IE", { month: "long", year: "numeric" })}`} />
          <CategoryBudgets
            data={data}
            className="order-3 md:col-span-2 lg:order-none"
          />
        </div>
        <div className="contents lg:flex lg:flex-col lg:gap-6">
          <DashboardContext
            data={data}
            className="order-2 md:col-start-2 md:row-start-1 lg:order-none"
          />
          <CountrySpending
            data={data}
            className="order-4 md:col-start-2 lg:row-start-2"
          />
        </div>
      </div>

      <div className="grid gap-x-8 gap-y-6 md:grid-cols-2 lg:grid-cols-[minmax(0,1.65fr)_minmax(17rem,1fr)]">
        <section className="min-w-0 space-y-3 border-t border-border pt-5 md:col-span-2 lg:col-span-1">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <TrendingUp className="size-4 text-primary" />
            Last 12 weeks
          </h2>
          <WeeklyTrendChart data={data.weekly_trend} />
        </section>
        <section className="min-w-0 space-y-1.5 border-t border-border pt-5">
          <h2 className="mb-3 text-lg font-semibold">Top merchants</h2>
          {data.top_merchants.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nothing yet.</p>
          ) : (
            data.top_merchants.map((m) => (
              <div
                key={m.merchant}
                className="flex justify-between text-sm"
              >
                <span className="truncate">{m.merchant}</span>
                <span className="tabular-nums text-muted-foreground">
                  {eur(m.spent_eur_minor)}
                </span>
              </div>
            ))
          )}
          <div className="mt-3 flex justify-between border-t border-border pt-2 text-sm">
            <span className="text-muted-foreground">Cash</span>
            <span className="tabular-nums">
              {eur(data.cash_vs_card.cash_eur_minor as number)}
            </span>
          </div>
          <div className="flex justify-between text-sm">
            <span className="text-muted-foreground">Card</span>
            <span className="tabular-nums">
              {eur(data.cash_vs_card.card_eur_minor as number)}
            </span>
          </div>
        </section>
      </div>
    </div>
  );
}
