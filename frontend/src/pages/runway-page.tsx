import { CheckCircle2, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { LocationPeriod, Runway } from "@/api/client";
import { useLocations, useRunway } from "@/api/hooks";
import { DatePicker } from "@/components/ui/date-picker";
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

const DANGER_TEXT = "text-danger-foreground";
const WARNING_TEXT = "text-warning-foreground";
const SUCCESS_TEXT = "text-success-foreground";

function eur(minor: number) {
  return formatMoney(minor, "EUR");
}

function Result({ r }: { r: Runway }) {
  const endLabel = new Date(`${r.end_date}T00:00:00`).toLocaleDateString(
    undefined,
    { year: "numeric", month: "long", day: "numeric" },
  );
  const totalFunds = Math.max(
    0,
    r.current_balance_eur_minor + r.planned_topups_eur_minor,
  );
  const scaleMax = Math.max(
    totalFunds,
    0,
    r.buffer_eur_minor,
    r.projected_ending_eur_minor,
  );
  const meterMax = Math.max(scaleMax, 1);
  const projectedBalance = Math.max(
    0,
    Math.min(r.projected_ending_eur_minor, meterMax),
  );
  const buffer = Math.max(0, Math.min(r.buffer_eur_minor, meterMax));
  const balanceRatio = projectedBalance / meterMax;
  const bufferRatio = buffer / meterMax;
  const balanceColor =
    r.projected_ending_eur_minor < 0
      ? "bg-danger-foreground"
      : r.lasts_until_end
        ? "bg-success-foreground"
        : "bg-warning-foreground";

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
      <CardContent className="space-y-5">
        <div>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-sm text-muted-foreground">Projected balance</p>
              <p
                className={cn(
                  "mt-1 text-3xl font-semibold tabular-nums",
                  r.projected_ending_eur_minor < 0
                    ? DANGER_TEXT
                    : r.lasts_until_end
                      ? SUCCESS_TEXT
                      : WARNING_TEXT,
                )}
              >
                {formatMoney(r.projected_ending_eur_minor, "EUR", {
                  sign: true,
                })}
              </p>
            </div>
            <div className="text-sm">
              <p className="flex items-center justify-end gap-1.5 text-muted-foreground">
                <span
                  aria-hidden="true"
                  className="h-3 w-0.5 bg-foreground"
                />
                Safety buffer
              </p>
              <p className="mt-1 font-semibold tabular-nums">
                {eur(r.buffer_eur_minor)}
              </p>
            </div>
          </div>

          <div className="mt-5">
            <div
              className="relative h-3 rounded-full bg-muted"
              role="meter"
              aria-label="Projected balance against safety buffer"
              aria-valuemin={0}
              aria-valuemax={meterMax}
              aria-valuenow={projectedBalance}
              aria-valuetext={`${
                eur(r.projected_ending_eur_minor)
              } at target date; safety buffer ${eur(r.buffer_eur_minor)}`}
            >
              <div
                aria-hidden="true"
                className={cn(
                  "absolute inset-0 w-full origin-left rounded-full",
                  balanceColor,
                )}
                style={{ transform: `scaleX(${balanceRatio})` }}
              />
              <span
                aria-hidden="true"
                className="absolute -bottom-1 -top-1 w-0.5 -translate-x-1/2 bg-foreground"
                style={{ left: `${bufferRatio * 100}%` }}
              />
            </div>
            <div className="mt-2 flex items-center justify-between gap-2 text-xs text-muted-foreground">
              <span>{eur(0)}</span>
              <span>{eur(scaleMax)}</span>
            </div>
          </div>
        </div>

        <dl className="grid grid-cols-3 gap-3 text-sm">
          <div className="min-w-0">
            <dt className="text-xs text-muted-foreground">Current balance</dt>
            <dd className="mt-1 font-medium tabular-nums">
              {eur(r.current_balance_eur_minor)}
            </dd>
          </div>
          <div className="min-w-0">
            <dt className="text-xs text-muted-foreground">Planned top-ups</dt>
            <dd className="mt-1 font-medium tabular-nums">
              {eur(r.planned_topups_eur_minor)}
            </dd>
          </div>
          <div className="min-w-0">
            <dt className="text-xs text-muted-foreground">Projected spend</dt>
            <dd className="mt-1 font-medium tabular-nums">
              {eur(r.projected_spend_eur_minor)}
            </dd>
          </div>
        </dl>

        {r.suggested_monthly_transfer_sgd_minor > 0 ? (
          <div className="rounded-md bg-accent/50 px-4 py-3 text-sm">
            Transfer about{" "}
            <span className="font-semibold">
              {formatMoney(r.suggested_monthly_transfer_sgd_minor, "SGD")}
            </span>{" "}
            from your Singapore bank each month (over ~{r.months_remaining} months)
            to stay above your buffer.
          </div>
        ) : (
          <div
            className={cn(
              "rounded-md bg-success-surface px-4 py-3 text-sm",
              SUCCESS_TEXT,
            )}
          >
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
    <div className="page-container page-container--reading space-y-6">
      <div>
        <h1 className="page-title">Runway</h1>
        <p className="page-description mt-1">
          See if your money will last to the date you choose, and how much to
          transfer from Singapore.
        </p>
      </div>

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(17rem,0.8fr)_minmax(0,1.2fr)]">
        <section className="space-y-5">
          <header className="border-b border-border pb-4">
            <h2 className="text-lg font-semibold">Your numbers</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Enter what you have now in EUR and any planned top-ups.
            </p>
          </header>
            {locations.isError && (
              <p role="alert" className={cn("mb-3 text-sm", DANGER_TEXT)}>
                Trip dates could not be loaded. Choose a target date manually or check
                the Trips page; the default date is 31 May 2027.
              </p>
            )}
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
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
                <DatePicker
                  id="rw-end-date"
                  required
                  value={endDate}
                  onValueChange={(value) => {
                    if (!value) return;
                    setSelectedEndDate(value);
                    run(value);
                  }}
                />
              </div>
            </div>
            <Button className="mt-4 w-full" onClick={() => run()} disabled={runway.isPending}>
              {runway.isPending ? "Calculating…" : "Recalculate"}
            </Button>
        </section>

        <div className="lg:sticky lg:top-4">
          {runway.isError && (
            <p role="alert" className={cn("mb-3 text-sm", DANGER_TEXT)}>
              {runway.error instanceof Error
                ? runway.error.message
                : "Could not calculate the runway. Try again."}
            </p>
          )}
          {runway.data ? (
            <Result r={runway.data} />
          ) : (
            <Card>
              <CardContent className="py-8 text-center text-sm text-muted-foreground">
                {runway.isPending
                  ? "Calculating your first estimate…"
                  : "Your estimate will appear here."}
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
