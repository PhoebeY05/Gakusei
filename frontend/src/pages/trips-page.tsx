import { MapPin, Pencil, Plane, Trash2 } from "lucide-react";
import { useState } from "react";

import type { LocationPeriod } from "@/api/client";
import { useDeleteLocation, useLocations } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { TripDialog } from "@/features/trips/trip-dialog";
import { countryName } from "@/lib/geo";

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
}: {
  period: LocationPeriod;
  onEdit: () => void;
  onDelete: () => void;
}) {
  return (
    <div className="flex items-center gap-4 py-3">
      <div
        className="flex size-9 items-center justify-center rounded-full"
        style={{
          backgroundColor: period.is_base
            ? "var(--color-muted)"
            : "color-mix(in oklch, var(--color-primary) 18%, transparent)",
        }}
        aria-hidden
      >
        {period.is_base ? (
          <MapPin className="size-4 text-muted-foreground" />
        ) : (
          <Plane className="size-4 text-primary" />
        )}
      </div>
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
        {!period.is_base && (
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

export function TripsPage() {
  const locations = useLocations();
  const del = useDeleteLocation();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<LocationPeriod | null>(null);

  function openAdd() {
    setEditing(null);
    setDialogOpen(true);
  }
  function openEdit(period: LocationPeriod) {
    setEditing(period);
    setDialogOpen(true);
  }

  const periods = locations.data ?? [];

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Trips</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Weekend and short trips that override your Dublin base. Expenses on
            these dates are tagged with the trip's country.
          </p>
        </div>
        <Button onClick={openAdd}>Add trip</Button>
      </div>

      {locations.isLoading ? (
        <div className="space-y-2" aria-busy="true">
          {[0, 1, 2].map((i) => (
            <div key={i} className="h-16 animate-pulse rounded-md bg-muted" />
          ))}
        </div>
      ) : locations.isError ? (
        <div className="rounded-md border border-danger/40 bg-danger/5 p-4 text-sm">
          Could not load trips.{" "}
          <button className="underline" onClick={() => locations.refetch()}>
            Retry
          </button>
        </div>
      ) : (
        <Card>
          <CardContent className="divide-y divide-border pt-5">
            {periods.map((p) => (
              <PeriodRow
                key={p.id}
                period={p}
                onEdit={() => openEdit(p)}
                onDelete={() => {
                  if (confirm(`Delete trip "${p.name}"?`)) del.mutate(p.id);
                }}
              />
            ))}
          </CardContent>
        </Card>
      )}

      <TripDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        editing={editing}
      />
    </div>
  );
}
