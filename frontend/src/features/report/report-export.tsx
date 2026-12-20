import { Download, FileText } from "lucide-react";
import { useMemo, useState } from "react";

import type { ReportRequest, ReportScope } from "@/api/client";
import { useDownloadReport, useLocations, useReportPreview } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { countryName } from "@/lib/geo";
import { formatMoney } from "@/lib/money";

// Darker/lighter oklch danger + warning foregrounds so status text meets
// WCAG AA on the card background in both themes (mirrors imports-page STATUS_STYLE).
const DANGER_TEXT = "text-danger-foreground";
const WARNING_TEXT = "text-warning-foreground";

const SCOPE_OPTIONS: { value: ReportScope; label: string }[] = [
  { value: "trip", label: "Whole trip" },
  { value: "range", label: "Date range" },
  { value: "single_trip", label: "Single trip" },
];

function formatSpan(start: string | null, end: string | null): string {
  if (!start || !end) return "no dated transactions yet";
  const fmt = (iso: string) =>
    new Date(iso).toLocaleDateString("en-IE", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  return `${fmt(start)} – ${fmt(end)}`;
}

export function ReportExport() {
  const locations = useLocations();
  const download = useDownloadReport();

  const trips = useMemo(
    () => (locations.data ?? []).filter((l) => !l.is_base),
    [locations.data],
  );

  const [scope, setScope] = useState<ReportScope>("trip");
  const [tripId, setTripId] = useState<number | null>(null);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");

  // Build the request the current scope describes. Only send params the scope
  // uses so the preview and download stay in lock-step.
  const request = useMemo<ReportRequest>(() => {
    if (scope === "single_trip") {
      return { scope, trip_id: tripId ?? trips[0]?.id ?? null };
    }
    if (scope === "range") {
      return { scope, start: start || null, end: end || null };
    }
    return { scope };
  }, [scope, tripId, trips, start, end]);

  // A range preview only makes sense once both ends are chosen; a single-trip
  // preview needs a trip. Otherwise skip the query to avoid a 422.
  const ready =
    scope === "trip" ||
    (scope === "range" && !!start && !!end) ||
    (scope === "single_trip" && request.trip_id != null);

  const preview = useReportPreview(ready ? request : { scope });

  async function onDownload(format: "zip" | "pdf") {
    try {
      await download.mutateAsync({ format, body: request });
    } catch {
      // Error surfaced below via download.isError.
    }
  }

  const data = preview.data;
  const canDownload = ready && !!data && !preview.isFetching;

  return (
    <section aria-labelledby="report-export-heading" className="space-y-5">
      <header className="border-b border-border pb-4">
        <h2 id="report-export-heading" className="text-lg font-semibold">
          Export / Report
        </h2>
        <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
          Build a keepsake PDF of your journey plus CSV and JSON backups of
          every transaction in scope. Reading-only — nothing is changed or
          deleted.
        </p>
      </header>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
        <div className="space-y-5">
          <div className="space-y-1.5">
            <Label htmlFor="report-scope">Scope</Label>
            <Select
              id="report-scope"
              aria-label="Scope"
              options={SCOPE_OPTIONS}
              value={scope}
              onChange={(e) => setScope(e.target.value as ReportScope)}
            />
          </div>

          {scope === "single_trip" && (
            <div className="space-y-1.5">
              <Label htmlFor="report-trip">Trip</Label>
              {trips.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No trips yet — add one on the Trips page to report on it.
                </p>
              ) : (
                <Select
                  id="report-trip"
                  aria-label="Trip"
                  placeholder="Choose a trip"
                  options={trips.map((t) => ({
                    value: String(t.id),
                    label: t.city ? `${t.name} · ${t.city}` : t.name,
                  }))}
                  value={tripId != null ? String(tripId) : String(trips[0].id)}
                  onChange={(e) => setTripId(Number(e.target.value))}
                />
              )}
            </div>
          )}

          {scope === "range" && (
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="report-start">From</Label>
                <Input
                  id="report-start"
                  type="date"
                  value={start}
                  onChange={(e) => setStart(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="report-end">To</Label>
                <Input
                  id="report-end"
                  type="date"
                  value={end}
                  onChange={(e) => setEnd(e.target.value)}
                />
              </div>
            </div>
          )}

          <div className="flex flex-wrap gap-3">
            <Button
              onClick={() => onDownload("zip")}
              disabled={!canDownload || download.isPending}
            >
              <Download className="size-4" />
              {download.isPending ? "Preparing…" : "Download report (.zip)"}
            </Button>
            <Button
              variant="outline"
              onClick={() => onDownload("pdf")}
              disabled={!canDownload || download.isPending}
            >
              <FileText className="size-4" />
              PDF only
            </Button>
          </div>

          {download.isError && (
            <p className={`text-sm ${DANGER_TEXT}`} role="alert">
              {download.error instanceof Error
                ? download.error.message
                : "The download failed. Try again."}
            </p>
          )}
        </div>

        <div className="rounded-lg border border-border bg-card p-4 sm:p-5">
          {!ready ? (
            <p className="text-sm text-muted-foreground">
              {scope === "range"
                ? "Choose a start and end date to preview this report."
                : "Choose a trip to preview this report."}
            </p>
          ) : preview.isLoading || preview.isFetching ? (
            <div className="space-y-2">
              <div className="h-4 w-1/2 rounded bg-muted" />
              <div className="h-4 w-2/3 rounded bg-muted" />
            </div>
          ) : preview.isError ? (
            <p className={`text-sm ${DANGER_TEXT}`} role="alert">
              {preview.error instanceof Error
                ? preview.error.message
                : "Could not load the report preview. Try again."}
            </p>
          ) : data ? (
            <dl className="space-y-3 text-sm">
              <div className="flex items-start justify-between gap-4">
                <dt className="text-muted-foreground">Dates</dt>
                <dd className="text-right font-medium tabular-nums">
                  {formatSpan(
                    data.coverage.date_span_start,
                    data.coverage.date_span_end,
                  )}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-muted-foreground">Transactions</dt>
                <dd className="text-right font-medium tabular-nums">
                  {data.coverage.transaction_count}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-muted-foreground">Total spent</dt>
                <dd className="text-right font-medium tabular-nums">
                  <div>{formatMoney(data.totals.total.spent_eur_minor, "EUR")}</div>
                  <div className="text-muted-foreground">
                    {formatMoney(data.totals.total.spent_sgd_minor, "SGD")}
                  </div>
                </dd>
              </div>
              {data.coverage.unreviewed_count > 0 && (
                <div
                  className={`flex items-start justify-between gap-4 ${WARNING_TEXT}`}
                >
                  <dt>Awaiting review</dt>
                  <dd className="text-right font-medium tabular-nums">
                    {data.coverage.unreviewed_count}
                  </dd>
                </div>
              )}
            </dl>
          ) : (
            <p className="text-sm text-muted-foreground">
              No transactions in this scope yet.
            </p>
          )}
        </div>

        <p className="text-xs text-muted-foreground lg:col-span-2">
          The report is a snapshot — generating it never deletes or prunes your
          data. Once you have the backup saved, you can safely prune old
          statements yourself.
          {data && ` Home base: ${countryName(data.profile.home_country)}.`}
        </p>
      </div>
    </section>
  );
}
