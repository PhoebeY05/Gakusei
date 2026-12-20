import { Check, Keyboard, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { Category, Transaction } from "@/api/client";
import {
    useCategories,
    useDismissReview,
    useResolveReview,
    useReview,
} from "@/api/hooks";
import { MoneyAmount } from "@/components/money-amount";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { countryName, countryOptions } from "@/lib/geo";
import { cn } from "@/lib/utils";

const REASON_LABEL: Record<string, string> = {
  low_confidence_category: "No category matched",
  ambiguous_country: "Day crossed a border",
  statement_country_mismatch: "Statement country differs",
  possible_duplicate: "Possible duplicate",
  unmatched_transfer: "Unmatched transfer",
  unmatched_recurring: "Recurring not matched",
  parse_warning: "Import warning",
};

function ReasonBadges({ reasons }: { reasons: string[] }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {reasons.map((r) => (
        <span
          key={r}
          className="rounded bg-warning-surface px-2 py-0.5 text-xs font-medium text-warning-foreground"
        >
          {REASON_LABEL[r] ?? r}
        </span>
      ))}
    </div>
  );
}

function ReviewCard({
  tx,
  categories,
  active,
  onActivate,
  onResolveCategory,
  onResolveCountry,
  onDismiss,
}: {
  tx: Transaction;
  categories: Category[];
  active: boolean;
  onActivate: () => void;
  onResolveCategory: (categoryId: number, learn: boolean) => void;
  onResolveCountry: (country: string) => void;
  onDismiss: () => void;
}) {
  const spendingCats = categories.filter(
    (c) => c.group === "spending" || c.group === "income",
  );
  return (
    <Card
      className={cn(
        "transition-colors",
        active && "border-primary/50 bg-accent/30",
      )}
    >
      <CardContent className="space-y-4 p-4 sm:p-5">
        <button
          type="button"
          className="flex w-full items-start justify-between gap-4 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-card"
          aria-label={`Select ${tx.merchant ?? tx.raw_description ?? "transaction"} for review`}
          aria-pressed={active}
          onClick={onActivate}
        >
          <div className="min-w-0">
            <div className="font-medium">
              {tx.merchant ?? tx.raw_description ?? "Unknown"}
            </div>
            <div className="text-sm text-muted-foreground">
              {tx.occurred_on} · {countryName(tx.country)}
              {tx.statement_country && tx.statement_country !== tx.country
                ? ` (statement: ${countryName(tx.statement_country)})`
                : ""}
            </div>
          </div>
          <MoneyAmount tx={tx} />
        </button>

        <ReasonBadges reasons={tx.review_reasons} />

        <div className="flex flex-wrap items-center gap-2">
          <Select
            aria-label="Set category"
            className="h-8 w-48"
            options={[
              { value: "", label: "Choose category…" },
              ...spendingCats.map((c) => ({
                value: String(c.id),
                label: c.name,
              })),
            ]}
            value={tx.category_id ? String(tx.category_id) : ""}
            onChange={(e) =>
              e.target.value && onResolveCategory(Number(e.target.value), true)
            }
          />
          {tx.review_reasons.some((r) =>
            ["ambiguous_country", "statement_country_mismatch"].includes(r),
          ) && (
            <Select
              aria-label="Set country"
              className="h-8 w-44"
              options={[
                { value: "", label: "Set country…" },
                ...countryOptions,
              ]}
              value=""
              onChange={(e) => e.target.value && onResolveCountry(e.target.value)}
            />
          )}
          <div className="ml-auto flex gap-1">
            <Button
              variant="subtle"
              size="sm"
              onClick={onDismiss}
              title="Accept as-is (x)"
            >
              <X className="mr-1" /> Dismiss
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export function ReviewPage() {
  const review = useReview();
  const categories = useCategories();
  const resolve = useResolveReview();
  const dismiss = useDismissReview();
  const [activeIndex, setActiveIndex] = useState(0);
  const [showHelp, setShowHelp] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const items = useMemo(() => review.data?.items ?? [], [review.data]);
  const spendingCats = useMemo(
    () =>
      (categories.data ?? []).filter(
        (c) => c.group === "spending" || c.group === "income",
      ),
    [categories.data],
  );

  useEffect(() => {
    if (activeIndex >= items.length) setActiveIndex(Math.max(0, items.length - 1));
  }, [items.length, activeIndex]);

  const resolveCategory = useCallback(
    (tx: Transaction, categoryId: number, learn: boolean) => {
      resolve.mutate({
        id: tx.id,
        body: {
          category_id: categoryId,
          learn_rule: learn,
          apply_to_similar: true,
          mark_reviewed: true,
        },
      });
    },
    [resolve],
  );

  const resolveCountry = useCallback(
    (tx: Transaction, country: string) => {
      resolve.mutate({
        id: tx.id,
        body: {
          country,
          learn_rule: false,
          apply_to_similar: false,
          mark_reviewed: true,
        },
      });
    },
    [resolve],
  );

  // Keyboard-first controls.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      const tx = items[activeIndex];
      if (e.key === "?") {
        setShowHelp((s) => !s);
      } else if (e.key === "j" || e.key === "ArrowDown") {
        e.preventDefault();
        setActiveIndex((i) => Math.min(items.length - 1, i + 1));
      } else if (e.key === "k" || e.key === "ArrowUp") {
        e.preventDefault();
        setActiveIndex((i) => Math.max(0, i - 1));
      } else if (e.key === "x" && tx) {
        dismiss.mutate(tx.id);
      } else if (/^[1-9]$/.test(e.key) && tx) {
        const cat = spendingCats[Number(e.key) - 1];
        if (cat) resolveCategory(tx, cat.id, true);
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [items, activeIndex, spendingCats, dismiss, resolveCategory]);

  return (
    <div className="page-container page-container--wide space-y-6" ref={containerRef}>
      <div className="page-header">
        <div>
          <h1 className="page-title">Review</h1>
          <p className="page-description mt-1">
            Confirm the transactions the importer was unsure about.
          </p>
        </div>
        <Button className="w-full sm:w-auto" variant="ghost" size="sm" onClick={() => setShowHelp((s) => !s)}>
          <Keyboard className="mr-1" /> Shortcuts
        </Button>
      </div>

      {showHelp && (
        <div className="rounded-md border border-border bg-muted/40 p-3 text-sm">
          <p className="font-medium">Keyboard shortcuts</p>
          <ul className="mt-1 grid gap-x-6 gap-y-0.5 text-muted-foreground sm:grid-cols-2">
            <li>
              <kbd>j</kbd> / <kbd>k</kbd> — move between items
            </li>
            <li>
              <kbd>1</kbd>–<kbd>9</kbd> — assign that category
            </li>
            <li>
              <kbd>x</kbd> — dismiss (accept as-is)
            </li>
            <li>
              <kbd>?</kbd> — toggle this help
            </li>
          </ul>
          <p className="mt-2 text-xs text-muted-foreground">
            Categories by number:{" "}
            {spendingCats
              .slice(0, 9)
              .map((c, i) => `${i + 1} ${c.name}`)
              .join(" · ")}
          </p>
        </div>
      )}

      {review.isLoading ? (
        <div className="space-y-2" aria-busy="true">
          {[0, 1, 2].map((i) => (
            <div key={i} className="h-28 rounded-md bg-muted" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-border p-12 text-center">
          <Check className="size-6 text-success-foreground" />
          <p className="font-medium">Nothing to review</p>
          <p className="text-sm text-muted-foreground">
            Imported transactions the app is unsure about will show up here.
          </p>
        </div>
      ) : (
        <>
          <p className="text-sm text-muted-foreground" aria-live="polite">
            Reviewing item {activeIndex + 1} of {items.length}. Select a card or
            use j / k to move.
          </p>
          <div className="grid gap-3 lg:grid-cols-2">
            {items.map((tx, i) => (
              <ReviewCard
                key={tx.id}
                tx={tx}
                categories={categories.data ?? []}
                active={i === activeIndex}
                onActivate={() => setActiveIndex(i)}
                onResolveCategory={(cid, learn) => resolveCategory(tx, cid, learn)}
                onResolveCountry={(c) => resolveCountry(tx, c)}
                onDismiss={() => dismiss.mutate(tx.id)}
              />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
