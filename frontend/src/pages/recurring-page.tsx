import { format, parseISO } from "date-fns";
import { CalendarClock, ChevronDown, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import type { RecurringOccurrence, RecurringTemplate } from "@/api/client";
import {
  useDeleteRecurring,
  useOccurrenceAction,
  useRecurring,
} from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { RecurringDialog } from "@/features/recurring/recurring-dialog";
import { formatMoney } from "@/lib/money";
import { cn } from "@/lib/utils";

const STATUS_STYLE: Record<string, string> = {
  expected: "bg-muted text-muted-foreground",
  matched: "bg-success-surface text-success-foreground",
  paid: "bg-success-surface text-success-foreground",
  missed: "bg-danger-surface text-danger-foreground",
  skipped: "bg-muted text-muted-foreground",
};

function OccurrenceRow({
  occ,
  onAction,
}: {
  occ: RecurringOccurrence;
  onAction: (id: number, action: "paid" | "missed") => void;
}) {
  const today = format(new Date(), "yyyy-MM-dd");
  const overdue = occ.status === "expected" && occ.due_date < today;
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_5.5rem] items-center gap-x-2 gap-y-2 px-4 py-3 sm:gap-x-4 sm:px-5">
      <span className="text-sm tabular-nums text-muted-foreground">
        <span className="sr-only sm:hidden">Due </span>
        {format(parseISO(occ.due_date), "d MMM yyyy")}
      </span>
      <span className="text-right text-sm font-medium tabular-nums">
        <span className="sr-only sm:hidden">Amount </span>
        {formatMoney(occ.amount_minor, occ.currency)}
      </span>
      <span
        className={cn(
          "justify-self-end rounded-md px-2 py-1 text-xs font-medium capitalize",
          STATUS_STYLE[occ.status],
        )}
      >
        {occ.status}
      </span>
      {occ.status === "expected" && overdue && (
        <div className="col-span-3 flex justify-end gap-2">
          <Button
            variant="subtle"
            size="sm"
            onClick={() => onAction(occ.id, "paid")}
          >
            Paid
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onAction(occ.id, "missed")}
          >
            Missed
          </Button>
        </div>
      )}
    </div>
  );
}

function TemplateCard({
  template,
  onDelete,
  onEdit,
  onAction,
}: {
  template: RecurringTemplate;
  onDelete: () => void;
  onEdit: () => void;
  onAction: (id: number, action: "paid" | "missed") => void;
}) {
  const matched = template.occurrences.filter(
    (o) => o.status === "matched" || o.status === "paid",
  ).length;
  const nextOccurrence =
    [...template.occurrences].sort((a, b) => a.due_date.localeCompare(b.due_date)).find((occurrence) => occurrence.status === "expected");
  return (
    <section className="overflow-hidden rounded-xl border border-border bg-card">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-4 gap-y-4 p-4 sm:grid-cols-[minmax(0,1fr)_8rem_9rem_auto] sm:items-center sm:p-5">
        <div className="min-w-0">
          <h2 className="break-words text-base font-semibold">{template.name}</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            <span className="capitalize">{template.frequency}</span> · {matched} of {template.occurrences.length} paid
          </p>
        </div>
        <div className="col-start-1 row-start-2 sm:col-start-2 sm:row-start-1 sm:text-right">
          <p className="text-xs text-muted-foreground">Amount</p>
          <p className="mt-1 text-base font-semibold tabular-nums">{formatMoney(template.amount_minor, template.currency)}</p>
        </div>
        <div className="col-start-2 row-start-2 text-right sm:col-start-3 sm:row-start-1">
          <p className="text-xs text-muted-foreground">Next due</p>
          <p className="mt-1 text-sm tabular-nums">{nextOccurrence ? format(parseISO(nextOccurrence.due_date), "d MMM yyyy") : "Not scheduled"}</p>
        </div>
        <div className="col-start-2 row-start-1 flex justify-self-end sm:col-start-4">
        <Button variant="ghost" size="icon" onClick={onEdit} aria-label={`Edit ${template.name} recurring expense`}><Pencil className="size-4" /></Button>
        <Button variant="ghost" size="icon" className="text-muted-foreground hover:text-danger-foreground"
          onClick={onDelete} aria-label={`Delete ${template.name} recurring expense`}>
          <Trash2 className="size-4" />
        </Button>
        </div>
      </div>
      <details className="group pb-2">
        <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 px-4 py-3 text-sm text-muted-foreground hover:bg-muted/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring sm:px-5 [&::-webkit-details-marker]:hidden">
          <span>Payment schedule <span className="ml-1 tabular-nums">({template.occurrences.length})</span></span>
          <ChevronDown className="size-4 transition-transform group-open:rotate-180" aria-hidden="true" />
        </summary>
        <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_5.5rem] gap-x-2 bg-muted/30 px-4 py-2 text-xs text-muted-foreground sm:gap-x-4 sm:px-5">
          <span>Due date</span><span className="text-right">Amount</span><span className="text-right">Status</span>
        </div>
        <div className="[&>div:nth-child(even)]:bg-muted/20">
          {template.occurrences.length === 0 ? <p className="px-4 py-5 text-sm text-muted-foreground">No payments scheduled.</p> :
            [...template.occurrences].sort((a, b) => a.due_date.localeCompare(b.due_date)).map((o) => (
              <OccurrenceRow key={o.id} occ={o} onAction={onAction} />
            ))}
        </div>
      </details>
    </section>
  );
}

export function RecurringPage() {
  const recurring = useRecurring();
  const del = useDeleteRecurring();
  const action = useOccurrenceAction();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<RecurringTemplate>();

  const templates = recurring.data ?? [];

  return (
    <div className="page-container page-container--wide space-y-6">
      <div className="page-header">
        <div>
          <h1 className="page-title">Recurring</h1>
          <p className="page-description mt-1">
            Rent and other repeating costs, matched to real payments as they
            import.
          </p>
        </div>
        <Button className="w-full shrink-0 sm:w-auto" onClick={() => { setEditing(undefined); setDialogOpen(true); }}><Plus className="size-4" />Add recurring</Button>
      </div>

      {(del.isError || action.isError) && <p role="alert" className="rounded-lg bg-danger-surface p-3 text-sm text-danger-foreground">{del.error?.message ?? action.error?.message}</p>}
      {recurring.isError ? (
        <div role="alert" className="rounded-lg bg-danger-surface p-4 text-sm text-danger-foreground">Could not load recurring expenses. <button className="underline" onClick={() => recurring.refetch()}>Retry</button></div>
      ) : recurring.isLoading ? (
        <div className="h-32 rounded-md bg-muted" />
      ) : templates.length === 0 ? (
        <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-border p-12 text-center">
          <CalendarClock className="size-6 text-muted-foreground" />
          <p className="font-medium">No recurring expenses yet</p>
          <p className="text-sm text-muted-foreground">
            Add rent or a subscription and the app will track each due date.
          </p>
        </div>
      ) : (
        <div className="grid items-start gap-4 2xl:grid-cols-2">
          {templates.map((t) => (
            <TemplateCard
              key={t.id}
              template={t}
              onEdit={() => { setEditing(t); setDialogOpen(true); }}
              onDelete={() => {
                if (confirm(`Delete "${t.name}" and its schedule?`)) {
                  del.mutate(t.id);
                }
              }}
              onAction={(id, act) => action.mutate({ id, action: act })}
            />
          ))}
        </div>
      )}

      {dialogOpen && <RecurringDialog open template={editing} onClose={() => setDialogOpen(false)} />}
    </div>
  );
}
