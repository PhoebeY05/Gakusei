import { CalendarClock, Trash2 } from "lucide-react";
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
  const today = new Date().toISOString().slice(0, 10);
  const overdue = occ.status === "expected" && occ.due_date < today;
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-2 py-3 sm:grid-cols-[7rem_minmax(0,1fr)_6rem_auto] sm:items-center">
      <span className="text-sm tabular-nums text-muted-foreground sm:col-start-1">
        <span className="sr-only sm:hidden">Due </span>
        {occ.due_date}
      </span>
      <span className="text-right text-sm tabular-nums sm:col-start-2 sm:text-left">
        <span className="sr-only sm:hidden">Amount </span>
        {formatMoney(occ.amount_minor, occ.currency)}
      </span>
      <span
        className={cn(
          "w-fit rounded px-2 py-0.5 text-xs font-medium capitalize sm:col-start-3",
          STATUS_STYLE[occ.status],
        )}
      >
        {occ.status}
      </span>
      {occ.status === "expected" && overdue && (
        <div className="flex justify-end gap-1 sm:col-start-4">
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
  onAction,
}: {
  template: RecurringTemplate;
  onDelete: () => void;
  onAction: (id: number, action: "paid" | "missed") => void;
}) {
  const matched = template.occurrences.filter(
    (o) => o.status === "matched" || o.status === "paid",
  ).length;
  const nextOccurrence =
    template.occurrences.find((occurrence) => occurrence.status === "expected") ??
    template.occurrences[0];
  return (
    <section className="border-t border-border py-5 first:border-t-0 first:pt-0">
      <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto_auto] sm:items-center">
        <div className="min-w-0">
          <h2 className="truncate font-semibold">{template.name}</h2>
          <p className="text-sm capitalize text-muted-foreground">
            {template.frequency} · {matched}/{template.occurrences.length} paid
          </p>
        </div>
        <div className="flex items-baseline justify-between gap-4 sm:block sm:text-right">
          <span className="text-sm text-muted-foreground sm:block">Amount</span>
          <span className="font-semibold tabular-nums">
            {formatMoney(template.amount_minor, template.currency)}
          </span>
        </div>
        <div className="flex items-baseline justify-between gap-4 sm:block sm:text-right">
          <span className="text-sm text-muted-foreground sm:block">Next due</span>
          <span className="tabular-nums">
            {nextOccurrence?.due_date ?? "Not scheduled"}
          </span>
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="justify-self-end"
          onClick={onDelete}
          aria-label={`Delete ${template.name} recurring expense`}
        >
          <Trash2 />
        </Button>
      </div>
      <div className="mt-4 border-y border-border">
        <div className="hidden grid-cols-[7rem_minmax(0,1fr)_6rem_auto] gap-3 bg-muted/50 px-3 py-2 text-xs font-medium text-muted-foreground sm:grid">
          <span>Due date</span>
          <span>Amount</span>
          <span>Status</span>
          <span className="sr-only">Actions</span>
        </div>
        <div className="divide-y divide-border">
          {template.occurrences.map((o) => (
            <OccurrenceRow key={o.id} occ={o} onAction={onAction} />
          ))}
        </div>
      </div>
    </section>
  );
}

export function RecurringPage() {
  const recurring = useRecurring();
  const del = useDeleteRecurring();
  const action = useOccurrenceAction();
  const [dialogOpen, setDialogOpen] = useState(false);

  const templates = recurring.data ?? [];

  return (
    <div className="page-container page-container--reading space-y-6">
      <div className="page-header">
        <div>
          <h1 className="page-title">Recurring</h1>
          <p className="page-description mt-1">
            Rent and other repeating costs, matched to real payments as they
            import.
          </p>
        </div>
        <Button className="w-full sm:w-auto" onClick={() => setDialogOpen(true)}>Add recurring</Button>
      </div>

      {recurring.isLoading ? (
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
        <div className="divide-y divide-border border-y border-border">
          {templates.map((t) => (
            <TemplateCard
              key={t.id}
              template={t}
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

      <RecurringDialog open={dialogOpen} onClose={() => setDialogOpen(false)} />
    </div>
  );
}
