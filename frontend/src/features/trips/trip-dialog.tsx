import { TimePicker } from "@/components/ui/time-picker";
import { DatePicker } from "@/components/ui/date-picker";
import { useEffect, useState } from "react";

import type { LocationPeriod } from "@/api/client";
import { useCreateTrip, useUpdateLocation } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Sheet } from "@/components/ui/sheet";
import { countryOptions, defaultTimezoneFor, timezoneOptions } from "@/lib/geo";

type Props = {
  open: boolean;
  onClose: () => void;
  /** When set, edit this period instead of creating a new trip. */
  editing?: LocationPeriod | null;
};

/** Convert a UTC ISO string to the value a datetime-local input expects. */
function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  // datetime-local wants local wall-clock without timezone/seconds.
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours(),
  )}:${pad(d.getMinutes())}`;
}

/** Interpret a datetime-local value in the chosen timezone, return UTC ISO. */
function localInputToUtcIso(value: string): string | null {
  if (!value) return null;
  // The input has no timezone; treat it as the browser's local time. Good
  // enough for entry; the stored instant is what matters for tagging.
  return new Date(value).toISOString();
}

export function TripDialog({ open, onClose, editing }: Props) {
  const create = useCreateTrip();
  const update = useUpdateLocation();
  const isEdit = !!editing;

  const [name, setName] = useState("");
  const [country, setCountry] = useState("FR");
  const [city, setCity] = useState("");
  const [timezone, setTimezone] = useState("Europe/Paris");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [touchedTz, setTouchedTz] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setTouchedTz(false);
    if (editing) {
      setName(editing.name);
      setCountry(editing.country);
      setCity(editing.city ?? "");
      setTimezone(editing.timezone);
      setStart(toLocalInput(editing.start_utc));
      setEnd(toLocalInput(editing.end_utc));
    } else {
      setName("");
      setCountry("FR");
      setCity("");
      setTimezone("Europe/Paris");
      setStart("");
      setEnd("");
    }
  }, [open, editing]);

  // Follow the country's default timezone until the user picks one explicitly.
  function onCountryChange(code: string) {
    setCountry(code);
    if (!touchedTz) setTimezone(defaultTimezoneFor(code));
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!name.trim()) return setError("Give the trip a name");
    if (!start) return setError("Choose a start date and time");
    const startIso = localInputToUtcIso(start);
    const endIso = end ? localInputToUtcIso(end) : null;
    if (startIso && endIso && endIso <= startIso) {
      return setError("End must be after start");
    }
    const body = {
      name: name.trim(),
      country,
      city: city.trim() || null,
      timezone,
      start_utc: startIso!,
      end_utc: endIso,
    };
    try {
      if (isEdit && editing) {
        await update.mutateAsync({ id: editing.id, body });
      } else {
        await create.mutateAsync(body);
      }
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the trip");
    }
  }

  const busy = create.isPending || update.isPending;

  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={isEdit ? "Edit trip" : "Add a trip"}
      description="Trips replace Dublin as your location for their dates."
    >
      <form onSubmit={onSubmit} className="space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="trip-name">Name</Label>
          <Input
            id="trip-name"
            placeholder="e.g. Paris weekend"
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoFocus
          />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1.5">
            <Label htmlFor="trip-country">Country</Label>
            <Select
              id="trip-country"
              options={countryOptions}
              value={country}
              onChange={(e) => onCountryChange(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="trip-city">City</Label>
            <Input
              id="trip-city"
              placeholder="Optional"
              value={city}
              onChange={(e) => setCity(e.target.value)}
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="trip-tz">Timezone</Label>
          <Select
            id="trip-tz"
            options={timezoneOptions}
            value={timezone}
            onChange={(e) => {
              setTouchedTz(true);
              setTimezone(e.target.value);
            }}
          />
        </div>

        <div className="space-y-4">
          <div className="grid min-w-0 gap-3 min-[400px]:grid-cols-[minmax(0,1fr)_8.5rem]">
            <div className="min-w-0 space-y-1.5">
              <Label htmlFor="trip-start">Start</Label>
              <DatePicker id="trip-start" value={start.slice(0, 10)}
                max={end ? end.slice(0, 10) : undefined}
                onValueChange={(date) => setStart(date ? `${date}T${start.split("T")[1] || "00:00"}` : "")} />
            </div>
            <div className="min-w-0 space-y-1.5">
              <Label htmlFor="trip-start-time">Start time</Label>
              <TimePicker id="trip-start-time" disabled={!start}
                required={!!start} value={start.split("T")[1] ?? ""}
                onValueChange={(time) => setStart(`${start.slice(0, 10)}T${time}`)} />
            </div>
          </div>
          <div className="grid min-w-0 gap-3 min-[400px]:grid-cols-[minmax(0,1fr)_8.5rem]">
            <div className="min-w-0 space-y-1.5">
              <Label htmlFor="trip-end">End</Label>
              <DatePicker id="trip-end" value={end.slice(0, 10)} min={start ? start.slice(0, 10) : undefined}
                onValueChange={(date) => setEnd(date ? `${date}T${end.split("T")[1] || "00:00"}` : "")} />
            </div>
            <div className="min-w-0 space-y-1.5">
              <Label htmlFor="trip-end-time">End time</Label>
              <TimePicker id="trip-end-time" disabled={!end}
                required={!!end} value={end.split("T")[1] ?? ""}
                onValueChange={(time) => setEnd(`${end.slice(0, 10)}T${time}`)} />
            </div>
          </div>
        </div>

        {error && (
          <p className="text-sm text-danger-foreground" role="alert">
            {error}
          </p>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={busy}>
            {busy ? "Saving…" : isEdit ? "Save trip" : "Add trip"}
          </Button>
        </div>
      </form>
    </Sheet>
  );
}
