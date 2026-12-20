import { Compass, Info, TriangleAlert } from "lucide-react";
import { useMemo, useState } from "react";

import type { TripRecommendOut } from "@/api/client";
import { useRecommendDestinations, useTripRecommendation } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import {
    Card,
    CardContent,
    CardDescription,
    CardHeader,
    CardTitle,
} from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { formatMoney } from "@/lib/money";

const WARNING_TEXT = "text-warning-foreground";

// Trip-length options (nights). Dropdown-first per DESIGN.md.
const NIGHT_OPTIONS = Array.from({ length: 14 }, (_, i) => {
  const n = i + 1;
  return { value: String(n), label: `${n} ${n === 1 ? "night" : "nights"}` };
});

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];
const MONTH_OPTIONS = MONTHS.map((m, i) => ({ value: String(i + 1), label: m }));

function eur(minor: number) {
  return formatMoney(minor, "EUR");
}

function catColor(token: string): string {
  return /^#[0-9a-f]{6}$/i.test(token) ? token : `var(--color-${token})`;
}

function sourceNote(indexSource: string, weight: number): string {
  const index =
    indexSource === "eurostat"
      ? "Eurostat per-category price levels"
      : "World Bank (UK fallback)";
  if (weight <= 0) {
    return `Based on ${index}. No past trips yet, so this is the destination baseline only.`;
  }
  const pct = Math.round(weight * 100);
  return `Based on ${index}, blended ${pct}% toward your own past-trip spending.`;
}

function CountTotal({ value }: { value: number }) {
  return <span className="tabular-nums">{eur(value)}</span>;
}

function Result({ r }: { r: TripRecommendOut }) {
  const maxLine = useMemo(
    () => Math.max(1, ...r.lines.map((l) => l.recommended_eur_minor)),
    [r.lines],
  );
  return (
    <Card>
      <CardHeader>
        <CardDescription>
          Recommended budget for {r.city} ({r.country}) over {r.trip_days}{" "}
          {r.trip_days === 1 ? "night" : "nights"}
        </CardDescription>
        <CardTitle as="h2" className="text-3xl font-semibold">
          <CountTotal value={r.total_eur_minor} />
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {r.lines.map((line) => {
            const width = `${Math.max(2, (line.recommended_eur_minor / maxLine) * 100)}%`;
            return (
              <div key={line.category_name} className="space-y-1">
                <div className="flex items-baseline justify-between text-sm">
                  <span className="font-medium">{line.category_name}</span>
                  <span className="tabular-nums text-muted-foreground">
                    {eur(line.recommended_eur_minor)}
                    <span className="ml-2 text-xs">
                      ({eur(line.per_day_eur_minor)}/day)
                    </span>
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full rounded-full"
                    style={{ width, backgroundColor: catColor(line.color_token) }}
                  />
                </div>
              </div>
            );
          })}
        </div>

        <div className="mt-4 flex items-start gap-2 rounded-md bg-accent/50 px-4 py-3 text-sm">
          <Info className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
          <p className="text-muted-foreground">
            {sourceNote(r.index_source, r.weight)}
          </p>
        </div>
      </CardContent>
    </Card>
  );
}

export function TripPlannerPanel() {
  const destinations = useRecommendDestinations();
  const recommend = useTripRecommendation();

  const [city, setCity] = useState("");
  const [nights, setNights] = useState("3");
  const [month, setMonth] = useState("");

  const cityOptions = useMemo(
    () =>
      (destinations.data ?? []).map((d) => ({
        value: d.city,
        label: d.label,
      })),
    [destinations.data],
  );

  function run() {
    const dest = destinations.data?.find((d) => d.city === city);
    if (!dest) return;
    recommend.mutate({
      country: dest.country,
      city: dest.city,
      trip_days: Number(nights),
    });
  }

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(17rem,0.8fr)_minmax(0,1.2fr)]">
      <section className="space-y-5">
        <header className="border-b border-border pb-4">
          <h2 className="text-lg font-semibold">Where are you going?</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Costs come from bundled price indices, blended with your own past
            trips when you have them.
          </p>
        </header>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
          <div className="space-y-1.5">
            <Label htmlFor="tp-city">Destination</Label>
            <Select
              id="tp-city"
              options={cityOptions}
              placeholder={
                destinations.isLoading ? "Loading…" : "Choose a city"
              }
              value={city}
              disabled={destinations.isLoading || !!destinations.error}
              onChange={(e) => setCity(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="tp-nights">Trip length</Label>
            <Select
              id="tp-nights"
              options={NIGHT_OPTIONS}
              value={nights}
              onChange={(e) => setNights(e.target.value)}
            />
          </div>
          <div className="space-y-1.5 sm:col-span-2 lg:col-span-1">
            <Label htmlFor="tp-month">Month (optional)</Label>
            <Select
              id="tp-month"
              options={MONTH_OPTIONS}
              placeholder="Any month"
              value={month}
              onChange={(e) => setMonth(e.target.value)}
            />
          </div>
        </div>
        <Button
          className="mt-4 w-full"
          onClick={run}
          disabled={!city || recommend.isPending}
        >
          {recommend.isPending ? "Working…" : "Recommend budget"}
        </Button>
      </section>

      <div className="space-y-3">
        {destinations.error && (
          <Card>
            <CardContent className="flex items-center gap-2 py-6 text-sm">
              <TriangleAlert className={`size-5 ${WARNING_TEXT}`} />
              <span className={WARNING_TEXT}>
                Couldn't load destinations. Make sure the app is running and try
                again.
              </span>
            </CardContent>
          </Card>
        )}

        {recommend.error && (
          <Card>
            <CardContent className="flex items-center gap-2 py-6 text-sm">
              <TriangleAlert className={`size-5 ${WARNING_TEXT}`} />
              <span className={WARNING_TEXT}>
                Couldn't build a recommendation. Please try again.
              </span>
            </CardContent>
          </Card>
        )}

        {recommend.data ? (
          <Result r={recommend.data} />
        ) : (
          !recommend.isPending &&
          !recommend.error && (
              <Card>
                <CardContent className="flex flex-col items-center gap-2 py-10 text-center">
                  <Compass className="size-8 text-muted-foreground" />
                  <p className="text-sm text-muted-foreground">
                    Choose a destination and length, then recommend a budget.
                  </p>
                </CardContent>
              </Card>
          )
        )}
      </div>
    </div>
  );
}

export function TripPlannerPage() {
  return (
    <div className="page-container page-container--reading space-y-6">
      <div>
        <h1 className="page-title">Trip planner</h1>
        <p className="page-description mt-1">
          Pick a destination and length to get a recommended budget, broken down
          by category.
        </p>
      </div>
      <TripPlannerPanel />
    </div>
  );
}
