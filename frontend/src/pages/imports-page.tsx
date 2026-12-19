import { FileUp, Upload } from "lucide-react";
import { useRef, useState } from "react";

import type { ImportFileRecord, ImportResult } from "@/api/client";
import { useImports, useUploadImport } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

// Foreground uses a darkened/lightened status colour so text on the tinted
// background meets WCAG AA (>= 4.5:1) in both light and dark themes.
const STATUS_STYLE: Record<string, string> = {
  imported:
    "bg-success/15 text-[oklch(0.42_0.13_150)] dark:text-[oklch(0.82_0.15_150)]",
  partial:
    "bg-warning/20 text-[oklch(0.45_0.12_75)] dark:text-[oklch(0.85_0.14_75)]",
  failed:
    "bg-danger/15 text-[oklch(0.48_0.19_25)] dark:text-[oklch(0.78_0.17_25)]",
  duplicate: "bg-muted text-foreground",
  pending: "bg-muted text-foreground",
};

function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={cn(
        "rounded px-2 py-0.5 text-xs font-medium capitalize",
        STATUS_STYLE[status] ?? "bg-muted text-muted-foreground",
      )}
    >
      {status}
    </span>
  );
}

function ResultSummary({ result }: { result: ImportResult }) {
  return (
    <div className="rounded-md border border-border bg-muted/40 p-3 text-sm">
      <div className="flex items-center gap-2">
        <StatusBadge status={result.status} />
        <span className="text-muted-foreground">
          {result.source ?? "unknown source"}
        </span>
      </div>
      {result.message && <p className="mt-2">{result.message}</p>}
      {result.status !== "failed" && result.status !== "duplicate" && (
        <p className="mt-2 text-muted-foreground">
          {result.rows_imported} imported · {result.rows_duplicate} already seen
          {result.rows_skipped ? ` · ${result.rows_skipped} skipped` : ""}
        </p>
      )}
      {result.warnings.length > 0 && (
        <ul className="mt-2 list-inside list-disc text-xs text-muted-foreground">
          {result.warnings.slice(0, 5).map((w, i) => (
            <li key={i}>{w}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

function HistoryRow({ record }: { record: ImportFileRecord }) {
  return (
    <div className="flex items-start gap-3 py-3">
      <FileUp className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="truncate font-medium">{record.filename}</span>
          <StatusBadge status={record.status} />
        </div>
        <div className="text-sm text-muted-foreground">
          {record.status === "failed"
            ? record.message
            : `${record.rows_imported} imported · ${record.rows_duplicate} already seen` +
              (record.rows_skipped ? ` · ${record.rows_skipped} skipped` : "")}
        </div>
      </div>
    </div>
  );
}

export function ImportsPage() {
  const imports = useImports();
  const upload = useUploadImport();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [lastResult, setLastResult] = useState<ImportResult | null>(null);

  async function handleFiles(files: FileList | null) {
    if (!files || files.length === 0) return;
    for (const file of Array.from(files)) {
      try {
        const result = await upload.mutateAsync(file);
        setLastResult(result);
      } catch (err) {
        setLastResult({
          status: "failed",
          source: null,
          rows_total: 0,
          rows_imported: 0,
          rows_duplicate: 0,
          rows_skipped: 0,
          message: err instanceof Error ? err.message : "Upload failed",
          warnings: [],
          import_file_id: null,
        });
      }
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Imports</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Drop a bank statement or cash file here, or save it to your watched
          folder (see Settings) to import it automatically.
        </p>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        className={cn(
          "flex flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed p-10 text-center transition-colors",
          dragging ? "border-primary bg-accent/40" : "border-border",
        )}
      >
        <Upload className="size-6 text-muted-foreground" />
        <div>
          <p className="font-medium">Drag a file here</p>
          <p className="text-sm text-muted-foreground">
            PDF statements or .cash.txt files
          </p>
        </div>
        <Button
          variant="outline"
          onClick={() => inputRef.current?.click()}
          disabled={upload.isPending}
        >
          {upload.isPending ? "Uploading…" : "Choose a file"}
        </Button>
        <input
          ref={inputRef}
          type="file"
          className="hidden"
          multiple
          onChange={(e) => handleFiles(e.target.files)}
        />
      </div>

      {lastResult && <ResultSummary result={lastResult} />}

      <div>
        <h2 className="mb-2 text-sm font-semibold text-muted-foreground">
          Recent imports
        </h2>
        {imports.isLoading ? (
          <div className="h-24 animate-pulse rounded-md bg-muted" />
        ) : (imports.data ?? []).length === 0 ? (
          <p className="text-sm text-muted-foreground">No imports yet.</p>
        ) : (
          <Card>
            <CardContent className="divide-y divide-border pt-5">
              {(imports.data ?? []).map((r) => (
                <HistoryRow key={r.id} record={r} />
              ))}
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
