import { CheckCircle2, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { LocationPeriod, Runway } from "@/api/client";
import { useLocations, useRunway } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import {
    Card,
    CardContent,
    CardDescription,
    CardHeader,
    CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatMoney, toMinorUnits } from "@/lib/money";
import { cn } from "@/lib/utils";

const DANGER_TEXT = "text-[oklch(0.48_0.19_25)] dark:text-[oklch(0.78_0.17_25)]";
const WARNING_TEXT = "text-[oklch(0.45_0.12_75)] dark:text-[oklch(0.85_0.14_75)]";
const SUCCESS_TEXT = "text-[oklch(0.42_0.13_150)] dark:text-[oklch(0.82_0.15_150)]";

function eur(minor: number) {
  return formatMoney(minor, "EUR");
}

function Line({
  label,
  value,
  strong,
  negative,
}: {
  label: string;
  value: string;
  strong?: boolean;
  negative?: boolean;
}) {
  return (
    <div className="flex items-center justify-between py-1.5 text-sm">
      <span className="text-muted-foreground">{label}</span>
      <span
        className={cn(
          "tabular-nums",
          strong && "font-semibold",
          negative && DANGER_TEXT,
        )}
      >
        {value}
      </span>
    </div>
  );
}

function Result({ r }: { r: Runway }) {
  const endLabel = new Date(`${r.end_date}T00:00:00`).toLocaleDateString(
    undefined,
    { year: "numeric", month: "long", day: "numeric" },
  );
  return (
    <Card>
      <CardHeader>
        <CardTitle
          as="h2"
          className={cn(
            "flex items-center gap-2",
            r.lasts_until_end ? SUCCESS_TEXT : WARNING_TEXT,
          )}
        >
          {r.lasts_until_end ? (
            <CheckCircle2 className="size-5" />
          ) : (
            <TriangleAlert className="size-5" />
          )}
          {r.lasts_until_end
            ? `Your money should last until ${endLabel}`
            : `You may run short before ${endLabel}`}
        </CardTitle>
        <CardDescription>
          {r.days_remaining} days to {r.end_date}, at an estimated{" "}
          {eur(r.daily_rate_eur_minor)}/day.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="divide-y divide-border">
          <Line label="Current balance" value={eur(r.current_balance_eur_minor)} />
          <Line label="Planned top-ups" value={eur(r.planned_topups_eur_minor)} />
          <Line
            label={`Projected spend to ${r.end_date}`}
            value={`− ${eur(r.projected_spend_eur_minor)}`}
          />
          <Line
            label={`Projected balance on ${r.end_date}`}
            value={formatMoney(r.projected_ending_eur_minor, "EUR", {
              sign: true,
            })}
            strong
            negative={r.projected_ending_eur_minor < 0}
          />
          <Line label="Safety buffer" value={eur(r.buffer_eur_minor)} />
        </div>
        {r.suggested_monthly_transfer_sgd_minor > 0 ? (
          <div className="mt-4 rounded-md bg-accent/50 px-4 py-3 text-sm">
            Transfer about{" "}
            <span className="font-semibold">
              {formatMoney(r.suggested_monthly_transfer_sgd_minor, "SGD")}
            </span>{" "}
            from your Singapore bank each month (over ~{r.months_remaining} months)
            to stay above your buffer.
          </div>
        ) : (
          <div className={cn("mt-4 rounded-md bg-success/10 px-4 py-3 text-sm", SUCCESS_TEXT)}>
            No transfer needed — you're projected to stay above your buffer.
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export function RunwayPage() {
  const runway = useRunway();
  const locations = useLocations();
  const inferredEndDate = useMemo(() => {
    const endDates = (locations.data ?? [])
      .filter((location: LocationPeriod) => !location.is_base && location.end_utc)
      .map((location) => location.end_utc!.slice(0, 10))
      .sort();
    return endDates.at(-1) ?? null;
  }, [locations.data]);
  const [balance, setBalance] = useState("2000");
  const [topups, setTopups] = useState("0");
  const [buffer, setBuffer] = useState("200");
  const [selectedEndDate, setSelectedEndDate] = useState<string | null>(null);
  const endDate = selectedEndDate ?? inferredEndDate ?? "2027-05-31";

  const run = useCallback((targetEndDate = endDate) => {
    const b = toMinorUnits(balance);
    const t = toMinorUnits(topups);
    const buf = toMinorUnits(buffer);
    if (b === null) return;
    runway.mutate({
      current_balance_eur_minor: b,
      planned_topups_eur_minor: t ?? 0,
      buffer_eur_minor: buf ?? 20000,
      end_date: targetEndDate,
    });
  }, [balance, buffer, endDate, runway.mutate, topups]);

  // Run once on mount with the defaults so the page isn't empty.
  useEffect(() => {
    run();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const previousInferredDate = useRef(inferredEndDate);
  useEffect(() => {
    if (
      !selectedEndDate &&
      inferredEndDate &&
      previousInferredDate.current !== inferredEndDate
    ) {
      run(inferredEndDate);
    }
    previousInferredDate.current = inferredEndDate;
  }, [inferredEndDate, run, selectedEndDate]);

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Runway</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          See if your money will last to the date you choose, and how much to
          transfer from Singapore.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle as="h2">Your numbers</CardTitle>
          <CardDescription>
            Enter what you have now in EUR and any planned top-ups.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {locations.isError && (
            <p role="alert" className={cn("mb-3 text-sm", DANGER_TEXT)}>
              Trip dates could not be loaded. Choose a target date manually or check
              the Trips page; the default date is 31 May 2027.
            </p>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="rw-balance">Current balance (€)</Label>
              <Input
                id="rw-balance"
                inputMode="decimal"
                value={balance}
                onChange={(e) => setBalance(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="rw-topups">Planned top-ups (€)</Label>
              <Input
                id="rw-topups"
                inputMode="decimal"
                value={topups}
                onChange={(e) => setTopups(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="rw-buffer">Safety buffer (€)</Label>
              <Input
                id="rw-buffer"
                inputMode="decimal"
                value={buffer}
                onChange={(e) => setBuffer(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="rw-end-date">Target date</Label>
              <Input
                id="rw-end-date"
                type="date"
                value={endDate}
                onChange={(e) => {
                  if (!e.target.value) return;
                  setSelectedEndDate(e.target.value);
                  run(e.target.value);
                }}
              />
            </div>
          </div>
          <Button className="mt-4" onClick={() => run()} disabled={runway.isPending}>
            {runway.isPending ? "Calculating…" : "Recalculate"}
          </Button>
        </CardContent>
      </Card>

      {runway.data && <Result r={runway.data} />}
    </div>
  );
}
