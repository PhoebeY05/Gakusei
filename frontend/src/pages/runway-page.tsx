import { CheckCircle2, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { LocationPeriod, Runway } from "@/api/client";
import { useActiveProfile, useLocations, useRunway } from "@/api/hooks";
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

function sgd(minor: number) {
  return formatMoney(minor, "SGD", { sign: true });
}

function BalanceBreakdown({ r }: { r: Runway }) {
  const available = r.current_balance_sgd_minor + r.planned_topups_sgd_minor;
  const spend = r.projected_spend_sgd_minor;
  const ending = r.projected_ending_sgd_minor;
  const maximum = Math.max(available, spend, 1);
  const percent = (amount: number) => `${amount / maximum * 100}%`;
  const margin = ending - r.buffer_sgd_minor;
  const hatching = {
    backgroundImage: "repeating-linear-gradient(135deg, transparent 0px, transparent 5px, var(--card) 5px, var(--card) 7px)",
  };
  const items = [
    { label: "Current balance", amount: r.current_balance_sgd_minor, color: "bg-chart-base", prefix: "" },
    { label: "Planned top-ups", amount: r.planned_topups_sgd_minor, color: "bg-cat-income", prefix: "+ " },
    { label: "Projected spend", amount: spend, color: "bg-muted-foreground", prefix: "− " },
  ];

  return (
    <figure aria-label="How your balance is calculated" className="space-y-4">
      <figcaption>
        <h3 className="font-semibold">How your balance adds up</h3>
        <p className="mt-1 text-xs text-muted-foreground">Current balance + top-ups − spending = expected balance</p>
      </figcaption>

      <div role="img" aria-label={`Current balance ${sgd(r.current_balance_sgd_minor)} plus planned top-ups ${sgd(r.planned_topups_sgd_minor)}, less projected spending ${sgd(spend)}, leaves ${sgd(ending)}.`}>
        <div className="relative h-10 overflow-hidden rounded-lg">
          <div className="absolute inset-x-0 bottom-0 h-10 overflow-hidden rounded-lg bg-muted">
          <div className="absolute inset-y-0 left-0 bg-chart-base" style={{ width: percent(r.current_balance_sgd_minor) }} />
          <div className="absolute inset-y-0 bg-cat-income" style={{ left: percent(r.current_balance_sgd_minor), width: percent(r.planned_topups_sgd_minor) }} />
          <div className="absolute inset-y-0 left-0 opacity-70" style={{ ...hatching, width: percent(Math.min(spend, available)) }} />
          {ending < 0 && <div className="absolute inset-y-0 bg-danger-foreground" style={{ left: percent(available), width: percent(-ending) }} />}
          </div>
        </div>
        <div aria-hidden="true" className="mt-2 flex justify-between gap-3 text-xs tabular-nums text-muted-foreground">
          <span>{sgd(0)}</span><span>{sgd(Math.max(available, spend))}</span>
        </div>
      </div>

      <ul className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
        {items.map(({ label, amount, color, prefix }, index) => (
          <li key={label} className="min-w-0">
            <span className="flex items-center gap-2 text-xs text-muted-foreground">
              <span aria-hidden="true" className={cn("size-2.5 shrink-0 rounded-sm", color)} style={index === 2 ? hatching : undefined} />
              {label}
            </span>
            <span className="mt-1 block break-words font-semibold tabular-nums">
              {prefix}{sgd(amount)}
            </span>
          </li>
        ))}
      </ul>
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="text-muted-foreground">Expected balance</span>
        <span className={cn("font-semibold tabular-nums", ending < 0 && DANGER_TEXT)}>
          {sgd(ending)}
        </span>
      </div>
      <p className="text-xs text-muted-foreground">
        Stripes show spending;{" "}
        {ending < 0
          ? "red marks the unfunded shortfall."
          : ending > 0
            ? "the unshaded portion is what’s left."
            : "projected spending uses the full available balance."}{" "}
        {sgd(r.daily_rate_sgd_minor)}/day × {r.days_remaining} days = {sgd(spend)}.
      </p>

      <div className="rounded-lg bg-muted/40 p-3 text-sm">
        <div className="flex flex-wrap justify-between gap-2">
          <span className="text-muted-foreground">Safety buffer</span>
          <span className="font-medium tabular-nums">{sgd(r.buffer_sgd_minor)}</span>
        </div>
        <p className={cn("mt-1 font-medium", margin >= 0 ? SUCCESS_TEXT : DANGER_TEXT)}>
          {sgd(Math.abs(margin))} {margin >= 0 ? "above" : "below"} your buffer
        </p>
      </div>
    </figure>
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
          {sgd(r.daily_rate_sgd_minor)}/day.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <BalanceBreakdown r={r} />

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
        <p className="text-xs text-muted-foreground">
          All amounts in SGD. Spending estimates converted at €1 = S$ {r.sgd_per_eur?.toFixed(4)}{r.uses_estimated_fx_rate ? " (estimated fallback rate)" : ""}.
        </p>
      </CardContent>
    </Card>
  );
}

type SavedRunwayInputs = {
  balance: string;
  topups: string;
  buffer: string;
  selectedEndDate: string | null;
};

function readInputs(key: string): SavedRunwayInputs {
  const defaults = { balance: "20000", topups: "0", buffer: "200", selectedEndDate: null };
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? "null");
    if (!saved || typeof saved !== "object") return defaults;
    const amount = (value: unknown, fallback: string) =>
      typeof value === "string" && (value === "" || /^\d+(\.\d{0,2})?$/.test(value)) ? value : fallback;
    return {
      balance: amount(saved.balance, defaults.balance),
      topups: amount(saved.topups, defaults.topups),
      buffer: amount(saved.buffer, defaults.buffer),
      selectedEndDate: typeof saved.selectedEndDate === "string" && /^\d{4}-\d{2}-\d{2}$/.test(saved.selectedEndDate) ? saved.selectedEndDate : null,
    };
  } catch {
    return defaults;
  }
}

export function RunwayPage() {
  const profile = useActiveProfile();
  if (!profile.data) return <div className="page-container page-container--reading">
    <h1 className="page-title">Runway</h1>
    <p className="mt-4 text-sm text-muted-foreground" role={profile.isError ? "alert" : "status"}>
      {profile.isError ? "Could not load your trip profile." : "Loading your saved inputs…"}
    </p>
    {profile.isError && <Button className="mt-3" variant="outline" onClick={() => profile.refetch()}>Retry</Button>}
  </div>;
  return <ProfileRunway key={profile.data.id} profileId={profile.data.id} />;
}

function ProfileRunway({ profileId }: { profileId: number }) {
  const runway = useRunway();
  const locations = useLocations();
  const inferredEndDate = useMemo(() => {
    const endDates = (locations.data ?? [])
      .filter((location: LocationPeriod) => !location.is_base && location.end_utc)
      .map((location) => location.end_utc!.slice(0, 10))
      .sort();
    return endDates.at(-1) ?? null;
  }, [locations.data]);
  const storageKey = `budget-runway-sgd-v1:${profileId}`;
  const [saved] = useState(() => readInputs(storageKey));
  const [balance, setBalance] = useState(saved.balance);
  const [topups, setTopups] = useState(saved.topups);
  const [buffer, setBuffer] = useState(saved.buffer);
  const [selectedEndDate, setSelectedEndDate] = useState<string | null>(saved.selectedEndDate);
  const [saveFailed, setSaveFailed] = useState(false);
  useEffect(() => {
    try {
      localStorage.setItem(storageKey, JSON.stringify({ balance, topups, buffer, selectedEndDate }));
      setSaveFailed(false);
    } catch {
      setSaveFailed(true);
    }
  }, [storageKey, balance, topups, buffer, selectedEndDate]);
  const endDate = selectedEndDate ?? inferredEndDate ?? "2027-05-31";

  const run = useCallback((targetEndDate = endDate) => {
    const b = toMinorUnits(balance);
    const t = toMinorUnits(topups);
    const buf = toMinorUnits(buffer);
    if (b === null) return;
    runway.mutate({
      current_balance_sgd_minor: b,
      planned_topups_sgd_minor: t ?? 0,
      buffer_sgd_minor: buf ?? 20000,
      end_date: targetEndDate,
    });
  }, [balance, buffer, endDate, runway.mutate, topups]);

  // Calculate from restored inputs when this profile is opened.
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
              Enter what you have now in SGD and any planned top-ups.
            </p>
          </header>
            {saveFailed && <p role="alert" className="text-sm text-danger-foreground">Your browser could not save these inputs. They may reset when you leave this page.</p>}
            {locations.isError && (
              <p role="alert" className={cn("mb-3 text-sm", DANGER_TEXT)}>
                Trip dates could not be loaded. Choose a target date manually or check
                the Trips page; the default date is 31 May 2027.
              </p>
            )}
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
              <div className="space-y-1.5">
                <Label htmlFor="rw-balance">Current balance (S$)</Label>
                <Input
                  id="rw-balance"
                  inputMode="decimal"
                  value={balance}
                  onChange={(e) => setBalance(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rw-topups">Planned top-ups (S$)</Label>
                <Input
                  id="rw-topups"
                  inputMode="decimal"
                  value={topups}
                  onChange={(e) => setTopups(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rw-buffer">Safety buffer (S$)</Label>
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
