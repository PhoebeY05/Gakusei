import { PiggyBank, TrendingUp } from "lucide-react";
import { useState } from "react";

import type { Dashboard } from "@/api/client";
import { useDashboard, useForecast } from "@/api/hooks";
import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
} from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import {
    CategoryBudgetChart,
    CountryPie,
    WeeklyTrendChart,
} from "@/features/dashboard/charts";
import { useCountUp } from "@/lib/count-up";
import { countryName } from "@/lib/geo";
import { formatMoney } from "@/lib/money";
import { cn } from "@/lib/utils";

const DANGER_TEXT = "text-danger-foreground";

function eur(minor: number) {
  return formatMoney(minor, "EUR");
}

function HeadlineTotal({ data }: { data: Dashboard }) {
  const animated = useCountUp(data.total.spent_eur_minor);
  const monthName = new Date(data.month).toLocaleDateString("en-IE", {
    month: "long",
    year: "numeric",
  });
  return (
    <Card className="border-transparent bg-accent text-accent-foreground">
      <CardHeader>
        <CardTitle as="h2" className="text-sm font-medium text-accent-foreground/80">
          Spent in {monthName}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="metric-amount tabular-nums">{eur(animated)}</p>
        <p className="type-meta mt-1 text-accent-foreground/80 tabular-nums">
          {formatMoney(data.total.spent_sgd_minor, "SGD")}
        </p>
      </CardContent>
    </Card>
  );
}

function CategoryBudgets({ data }: { data: Dashboard }) {
  const overBudget = data.by_category.filter(
    (c) => c.budget_eur_minor != null && c.spent_eur_minor > c.budget_eur_minor,
  );
  return (
    <Card className="md:col-span-2">
      <CardHeader>
        <CardTitle as="h2">Spending by category</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {data.by_category.length === 0 ? (
          <p className="text-sm text-muted-foreground">No spending this month.</p>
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
      </CardContent>
    </Card>
  );
}

function BaseVsTrips({ data }: { data: Dashboard }) {
  const base = data.base_vs_trips.base_eur_minor as number;
  const trips = data.base_vs_trips.trips_eur_minor as number;
  const total = base + trips || 1;
  return (
    <Card>
      <CardHeader>
        <CardTitle as="h2">Base vs trips</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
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
        <div className="grid gap-2 text-sm sm:grid-cols-2">
          <div className="flex min-w-0 items-center justify-between gap-2">
            <span className="inline-flex min-w-0 items-center gap-1.5">
              <span className="size-2 shrink-0 rounded-full bg-primary" />
              <span className="truncate">Dublin base</span>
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
      </CardContent>
    </Card>
  );
}

function EmergencyFund({ data }: { data: Dashboard }) {
  const g = data.emergency;
  const pct =
    g.target_eur_minor > 0
      ? Math.min(100, (g.contributed_eur_minor / g.target_eur_minor) * 100)
      : 0;
  return (
    <Card>
      <CardHeader>
        <CardTitle as="h2" className="flex items-center gap-2">
          <PiggyBank className="size-4 text-cat-emergency" />
          Emergency fund
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-2">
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
      </CardContent>
    </Card>
  );
}

// The exchange semester months, plus the current month, for the selector.
const MONTH_OPTIONS = [
  { value: "", label: "This month" },
  { value: "2027-01-01", label: "January 2027" },
  { value: "2027-02-01", label: "February 2027" },
  { value: "2027-03-01", label: "March 2027" },
  { value: "2027-04-01", label: "April 2027" },
  { value: "2027-05-01", label: "May 2027" },
  { value: "2026-08-01", label: "August 2026" },
];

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
  const [month, setMonth] = useState("");
  const dash = useDashboard(month || undefined);

  const header = (
    <div className="page-header">
      <div>
        <h1 className="page-title">Dashboard</h1>
        <p className="page-description mt-1">
          Your spending, budgets and savings at a glance.
        </p>
      </div>
      <div className="w-full sm:w-44">
        <Select
          aria-label="Month"
          options={MONTH_OPTIONS}
          value={month}
          onChange={(e) => setMonth(e.target.value)}
        />
      </div>
    </div>
  );

  if (dash.isLoading) {
    return (
      <div className="page-container page-container--wide space-y-6">
        {header}
        <div className="grid gap-4 md:grid-cols-3" aria-busy="true">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="h-40 rounded-lg bg-muted" />
          ))}
        </div>
      </div>
    );
  }
  if (dash.isError || !dash.data) {
    return (
      <div className="page-container page-container--wide space-y-6">
        {header}
        <div className="rounded-md border border-danger/40 bg-danger-surface p-4 text-sm text-danger-foreground">
          Could not load the dashboard.{" "}
          <button className="underline" onClick={() => dash.refetch()}>
            Retry
          </button>
        </div>
      </div>
    );
  }

  const data = dash.data;

  return (
    <div className="page-container page-container--wide space-y-6">
      {header}

      <ForecastWarning month={month} />

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <HeadlineTotal data={data} />
        <BaseVsTrips data={data} />
        <EmergencyFund data={data} />
        <CategoryBudgets data={data} />
        <Card>
          <CardHeader>
            <CardTitle as="h2">Spending by country</CardTitle>
          </CardHeader>
          <CardContent>
            <CountryPie data={data.by_country} />
            <div className="mt-2 space-y-1">
              {data.by_country.slice(0, 5).map((c) => (
                <div
                  key={c.country}
                  className="flex justify-between text-sm"
                >
                  <span>{countryName(c.country)}</span>
                  <span className="tabular-nums text-muted-foreground">
                    {eur(c.spent_eur_minor)}
                  </span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <Card className="md:col-span-2">
          <CardHeader>
            <CardTitle as="h2" className="flex items-center gap-2">
              <TrendingUp className="size-4 text-primary" />
              Last 12 weeks
            </CardTitle>
          </CardHeader>
          <CardContent>
            <WeeklyTrendChart data={data.weekly_trend} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle as="h2">Top merchants</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1.5">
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
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
