import { CalendarClock, Trash2 } from "lucide-react";
import { useState } from "react";

import type { RecurringOccurrence, RecurringTemplate } from "@/api/client";
import {
  useDeleteRecurring,
  useOccurrenceAction,
  useRecurring,
} from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { RecurringDialog } from "@/features/recurring/recurring-dialog";
import { formatMoney } from "@/lib/money";
import { cn } from "@/lib/utils";

const STATUS_STYLE: Record<string, string> = {
  expected: "bg-muted text-muted-foreground",
  matched: "bg-success/15 text-[oklch(0.42_0.13_150)] dark:text-[oklch(0.82_0.15_150)]",
  paid: "bg-success/15 text-[oklch(0.42_0.13_150)] dark:text-[oklch(0.82_0.15_150)]",
  missed: "bg-danger/15 text-[oklch(0.48_0.19_25)] dark:text-[oklch(0.78_0.17_25)]",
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
    <div className="flex items-center gap-3 py-2">
      <span className="w-24 shrink-0 text-sm tabular-nums text-muted-foreground">
        {occ.due_date}
      </span>
      <span className="flex-1 text-sm tabular-nums">
        {formatMoney(occ.amount_minor, occ.currency)}
      </span>
      <span
        className={cn(
          "rounded px-2 py-0.5 text-xs font-medium capitalize",
          STATUS_STYLE[occ.status],
        )}
      >
        {occ.status}
      </span>
      {occ.status === "expected" && overdue && (
        <div className="flex gap-1">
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
  return (
    <Card>
      <CardContent className="p-5">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="font-semibold">{template.name}</h2>
            <p className="text-sm text-muted-foreground">
              {formatMoney(template.amount_minor, template.currency)} ·{" "}
              {template.frequency} · {matched}/{template.occurrences.length} paid
            </p>
          </div>
          <Button
            variant="ghost"
            size="icon"
            onClick={onDelete}
            aria-label="Delete recurring expense"
          >
            <Trash2 />
          </Button>
        </div>
        <div className="mt-3 divide-y divide-border border-t border-border">
          {template.occurrences.map((o) => (
            <OccurrenceRow key={o.id} occ={o} onAction={onAction} />
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

export function RecurringPage() {
  const recurring = useRecurring();
  const del = useDeleteRecurring();
  const action = useOccurrenceAction();
  const [dialogOpen, setDialogOpen] = useState(false);

  const templates = recurring.data ?? [];

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Recurring</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Rent and other repeating costs, matched to real payments as they
            import.
          </p>
        </div>
        <Button onClick={() => setDialogOpen(true)}>Add recurring</Button>
      </div>

      {recurring.isLoading ? (
        <div className="h-32 animate-pulse rounded-md bg-muted" />
      ) : templates.length === 0 ? (
        <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-border p-12 text-center">
          <CalendarClock className="size-6 text-muted-foreground" />
          <p className="font-medium">No recurring expenses yet</p>
          <p className="text-sm text-muted-foreground">
            Add rent or a subscription and the app will track each due date.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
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
