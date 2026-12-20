import { ArrowLeft, Compass, MapPin, Pencil, Plane, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";

import type { LocationPeriod } from "@/api/client";
import { useDeleteLocation, useLocations } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useQuickAdd } from "@/features/transactions/quick-add-provider";
import { TripDialog } from "@/features/trips/trip-dialog";
import { countryName } from "@/lib/geo";
import { TripPlannerPanel } from "@/pages/trip-planner-page";

function formatRange(startIso: string, endIso: string | null): string {
  const opts: Intl.DateTimeFormatOptions = {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  };
  const start = new Date(startIso).toLocaleString("en-IE", opts);
  if (!endIso) return `${start} → open`;
  const end = new Date(endIso).toLocaleString("en-IE", opts);
  return `${start} → ${end}`;
}

function PeriodRow({
  period,
  onEdit,
  onDelete,
  showMarker = true,
}: {
  period: LocationPeriod;
  onEdit: () => void;
  onDelete?: () => void;
  showMarker?: boolean;
}) {
  return (
    <div className="flex items-center gap-4">
      {showMarker && (
        <div
          className="flex size-9 shrink-0 items-center justify-center rounded-full bg-muted"
          aria-hidden
        >
          <MapPin className="size-4 text-muted-foreground" />
        </div>
      )}
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="font-medium">{period.name}</span>
          {period.is_base && (
            <span className="rounded bg-muted px-1.5 py-0.5 text-xs text-muted-foreground">
              base
            </span>
          )}
        </div>
        <div className="text-sm text-muted-foreground">
          {countryName(period.country)}
          {period.city ? ` · ${period.city}` : ""} ·{" "}
          {formatRange(period.start_utc, period.end_utc)}
        </div>
      </div>
      <div className="flex items-center gap-1">
        <Button variant="ghost" size="icon" onClick={onEdit} aria-label="Edit trip">
          <Pencil />
        </Button>
        {!period.is_base && onDelete && (
          <Button
            variant="ghost"
            size="icon"
            onClick={onDelete}
            aria-label="Delete trip"
          >
            <Trash2 />
          </Button>
        )}
      </div>
    </div>
  );
}

type TripsPageProps = {
  initialView?: "trips" | "planner";
};

export function TripsPage({ initialView = "trips" }: TripsPageProps) {
  const locations = useLocations();
  const del = useDeleteLocation();
  const quickAdd = useQuickAdd();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<LocationPeriod | null>(null);
  const [view, setView] = useState(initialView);
  const [plannerMounted, setPlannerMounted] = useState(
    initialView === "planner",
  );

  function openAdd() {
    setEditing(null);
    setDialogOpen(true);
  }
  function openEdit(period: LocationPeriod) {
    setEditing(period);
    setDialogOpen(true);
  }
  function openPlanner() {
    setPlannerMounted(true);
    setView("planner");
  }

  const periods = locations.data ?? [];
  const base = periods.find((period) => period.is_base);
  const trips = periods.filter((period) => !period.is_base);
  const isPlanning = view === "planner";

  useEffect(() => {
    quickAdd.setFloatingActionHidden(isPlanning);
    return () => quickAdd.setFloatingActionHidden(false);
  }, [isPlanning, quickAdd.setFloatingActionHidden]);

  return (
    <div className="page-container page-container--reading space-y-6">
      <div className="page-header">
        <div>
          <h1 className="page-title">
            {isPlanning ? "Plan a trip" : "Trips"}
          </h1>
          <p className="page-description mt-1">
            {isPlanning
              ? "Pick a destination and length to get a recommended budget, broken down by category."
              : "Weekend and short trips that override your Dublin base. Expenses on these dates are tagged with the trip's country."}
          </p>
        </div>
        {isPlanning ? (
          <Button
            type="button"
            variant="outline"
            className="w-full sm:w-auto"
            onClick={() => setView("trips")}
          >
            <ArrowLeft aria-hidden="true" />
            Your trips
          </Button>
        ) : (
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
            <Button
              type="button"
              variant="outline"
              className="w-full sm:w-auto"
              onClick={openPlanner}
            >
              <Compass aria-hidden="true" />
              Plan a trip
            </Button>
            <Button className="w-full sm:w-auto" onClick={openAdd}>
              Add trip
            </Button>
          </div>
        )}
      </div>

      {!isPlanning &&
        (locations.isLoading ? (
          <div className="space-y-2" aria-busy="true">
            {[0, 1, 2].map((i) => (
              <div key={i} className="h-16 rounded-md bg-muted" />
            ))}
          </div>
        ) : locations.isError ? (
          <div className="rounded-md border border-danger/40 bg-danger-surface p-4 text-sm text-danger-foreground">
            Could not load trips.{" "}
            <button className="underline" onClick={() => locations.refetch()}>
              Retry
            </button>
          </div>
        ) : (
          <div className="space-y-7">
            {base && (
              <section aria-labelledby="home-base-heading">
                <h2 id="home-base-heading" className="mb-3 text-sm font-semibold">
                  Home base
                </h2>
                <Card>
                  <CardContent className="p-4">
                    <PeriodRow period={base} onEdit={() => openEdit(base)} />
                  </CardContent>
                </Card>
              </section>
            )}

            <section aria-labelledby="trips-list-heading">
              <div className="mb-3 flex items-baseline justify-between gap-3">
                <h2 id="trips-list-heading" className="text-sm font-semibold">
                  Trips
                </h2>
                <span className="text-sm text-muted-foreground tabular-nums">
                  {trips.length} {trips.length === 1 ? "trip" : "trips"}
                </span>
              </div>
              {trips.length === 0 ? (
                <div className="rounded-lg border border-dashed border-border px-5 py-8 text-center">
                  <p className="font-medium">No trips yet</p>
                  <p className="mt-1 text-sm text-muted-foreground">
                    Add a trip to keep its dates and spending together.
                  </p>
                </div>
              ) : (
                <div className="relative ml-4 border-l border-border">
                  {trips.map((period) => (
                    <div
                      key={period.id}
                      className="relative border-b border-border py-4 pl-6 last:border-0"
                    >
                      <div
                        className="absolute -left-[18px] top-4 flex size-9 items-center justify-center rounded-full border border-border bg-background"
                        aria-hidden="true"
                      >
                        <Plane className="size-4 text-primary" />
                      </div>
                      <PeriodRow
                        period={period}
                        showMarker={false}
                        onEdit={() => openEdit(period)}
                        onDelete={() => {
                          if (confirm(`Delete trip "${period.name}"?`)) {
                            del.mutate(period.id);
                          }
                        }}
                      />
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        ))}

      {plannerMounted && (
        <div hidden={!isPlanning}>
          <TripPlannerPanel />
        </div>
      )}

      <TripDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        editing={editing}
      />
    </div>
  );
}
