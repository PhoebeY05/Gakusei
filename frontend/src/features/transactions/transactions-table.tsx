import { useMemo, useState } from "react";

import type { Transaction } from "@/api/client";
import {
    useAccounts,
    useCategories,
    useDeleteTransaction,
    useTransactions,
    useUpdateTransaction,
} from "@/api/hooks";
import { MoneyAmount } from "@/components/money-amount";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { countryName } from "@/lib/geo";
import { toMinorUnits } from "@/lib/money";
import { cn } from "@/lib/utils";

export function TransactionsTable() {
  const [kindFilter, setKindFilter] = useState<string>("");
  const [accountFilter, setAccountFilter] = useState<string>("");

  const accounts = useAccounts();
  const categories = useCategories();
  const txs = useTransactions({
    kind: (kindFilter || undefined) as never,
    account_id: accountFilter ? Number(accountFilter) : undefined,
    limit: 200,
  });
  const update = useUpdateTransaction();
  const del = useDeleteTransaction();

  const [editingAmount, setEditingAmount] = useState<number | null>(null);
  const [amountDraft, setAmountDraft] = useState("");

  const accountName = useMemo(() => {
    const map = new Map<number, string>();
    for (const a of accounts.data ?? []) map.set(a.id, a.name);
    return map;
  }, [accounts.data]);

  const categoryOptions = useMemo(
    () =>
      (categories.data ?? [])
        .filter((c) => c.group !== "system" || c.slug === "uncategorised")
        .map((c) => ({ value: String(c.id), label: c.name })),
    [categories.data],
  );

  const accountFilterOptions = useMemo(
    () => [
      { value: "", label: "All accounts" },
      ...(accounts.data ?? []).map((a) => ({
        value: String(a.id),
        label: a.name,
      })),
    ],
    [accounts.data],
  );

  function commitAmount(tx: Transaction) {
    const minor = toMinorUnits(amountDraft);
    setEditingAmount(null);
    if (minor === null || minor === tx.amount_minor) return;
    update.mutate({ id: tx.id, body: { amount_minor: minor } });
  }

  if (txs.isLoading) {
    return (
      <div className="space-y-2" aria-busy="true">
        {[...Array(6)].map((_, i) => (
          <div key={i} className="h-12 rounded-md bg-muted" />
        ))}
      </div>
    );
  }

  if (txs.isError) {
    return (
      <div className="rounded-md border border-danger/40 bg-danger-surface p-4 text-sm text-danger-foreground">
        Could not load transactions.{" "}
        <button className="underline" onClick={() => txs.refetch()}>
          Retry
        </button>
      </div>
    );
  }

  const items = txs.data?.items ?? [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="w-44">
          <Select
            aria-label="Filter by account"
            options={accountFilterOptions}
            value={accountFilter}
            onChange={(e) => setAccountFilter(e.target.value)}
          />
        </div>
        <div className="w-40">
          <Select
            aria-label="Filter by type"
            options={[
              { value: "", label: "All types" },
              { value: "expense", label: "Expense" },
              { value: "income", label: "Income" },
              { value: "transfer", label: "Transfer" },
              { value: "refund", label: "Refund" },
              { value: "savings", label: "Savings" },
            ]}
            value={kindFilter}
            onChange={(e) => setKindFilter(e.target.value)}
          />
        </div>
        <span className="ml-auto text-sm text-muted-foreground tabular-nums">
          {txs.data?.total ?? 0}{" "}
          {(txs.data?.total ?? 0) === 1 ? "transaction" : "transactions"}
        </span>
      </div>

      {items.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border p-10 text-center">
          <p className="text-sm font-medium">No transactions yet</p>
          <p className="mt-1 text-sm text-muted-foreground">
            Add your first one with the + button or press{" "}
            <kbd className="rounded border border-border px-1">⌘K</kbd>.
          </p>
        </div>
      ) : (
        <div
          className="overflow-x-auto rounded-lg border border-border bg-card"
          role="region"
          aria-label="Transactions table"
          tabIndex={0}
        >
          <table className="w-full min-w-[900px] text-sm">
            <thead className="bg-muted text-left text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5 font-medium">Date</th>
                <th className="px-4 py-2.5 font-medium">Merchant</th>
                <th className="px-4 py-2.5 font-medium">Account</th>
                <th className="px-4 py-2.5 font-medium">Country</th>
                <th className="px-4 py-2.5 font-medium">Category</th>
                <th className="px-4 py-2.5 text-right font-medium">Amount</th>
                <th className="px-4 py-2.5" aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              {items.map((tx) => (
                <tr
                  key={tx.id}
                  className={cn(
                    "border-t border-border transition-colors duration-[120ms] hover:bg-accent/40",
                    tx.is_excluded && "opacity-50",
                  )}
                >
                  <td className="whitespace-nowrap px-3 py-2 tabular-nums text-muted-foreground">
                    {tx.occurred_on}
                  </td>
                  <td className="px-3 py-2">
                    <span className="flex items-center gap-2">
                      {tx.merchant ?? (
                        <span className="text-muted-foreground">
                          {tx.raw_description ?? "—"}
                        </span>
                      )}
                      {tx.kind === "transfer" && (
                        <span
                          className="rounded bg-muted px-1.5 py-0.5 text-xs text-muted-foreground"
                          title="Transfer between your own accounts — excluded from spending"
                        >
                          transfer
                        </span>
                      )}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-muted-foreground">
                    {accountName.get(tx.account_id) ?? tx.account_id}
                  </td>
                  <td className="px-3 py-2">
                    <span className="inline-flex items-center gap-1.5">
                      {countryName(tx.country)}
                      {tx.review_reasons.includes("ambiguous_country") && (
                        <span
                          className="rounded bg-warning-surface px-1 text-xs text-warning-foreground"
                          title="This day crossed a border — confirm in Review"
                        >
                          ?
                        </span>
                      )}
                    </span>
                  </td>
                  <td className="px-3 py-2">
                    {tx.kind === "transfer" ? (
                      <span className="text-sm text-muted-foreground">—</span>
                    ) : (
                      <Select
                        aria-label="Category"
                        className="h-8 w-44"
                        options={[
                          { value: "", label: "Uncategorised" },
                          ...categoryOptions,
                        ]}
                        value={tx.category_id ? String(tx.category_id) : ""}
                        onChange={(e) =>
                          update.mutate({
                            id: tx.id,
                            body: {
                              category_id: e.target.value
                                ? Number(e.target.value)
                                : null,
                            },
                          })
                        }
                      />
                    )}
                  </td>
                  <td className="px-3 py-2">
                    {editingAmount === tx.id ? (
                      <Input
                        className="h-8 w-28 text-right tabular-nums"
                        inputMode="decimal"
                        value={amountDraft}
                        autoFocus
                        onChange={(e) => setAmountDraft(e.target.value)}
                        onBlur={() => commitAmount(tx)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") commitAmount(tx);
                          if (e.key === "Escape") setEditingAmount(null);
                        }}
                      />
                    ) : (
                      <button
                        className="ml-auto block w-full rounded px-1 hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-card"
                        onClick={() => {
                          setEditingAmount(tx.id);
                          setAmountDraft(
                            (tx.amount_minor / 100).toFixed(2),
                          );
                        }}
                        title="Click to edit amount"
                      >
                        <MoneyAmount tx={tx} />
                      </button>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => del.mutate(tx.id)}
                    >
                      Delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
