import { EditTransaction } from "./edit-transaction";
import { useEffect, useMemo, useState } from "react";

import type { Transaction, TransactionKind } from "@/api/client";
import {
    useAccounts,
    useCategories,
    useDeleteTransaction,
    useTransactions,
} from "@/api/hooks";
import { MoneyAmount } from "@/components/money-amount";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { countryName } from "@/lib/geo";
import { cn } from "@/lib/utils";

const KIND_OPTIONS: { value: TransactionKind | ""; label: string }[] = [
  { value: "", label: "All" },
  { value: "expense", label: "Expense" },
  { value: "income", label: "Income" },
  { value: "transfer", label: "Transfer" },
  { value: "refund", label: "Refund" },
  { value: "savings", label: "Savings" },
];

export function TransactionsTable() {
  const [kindFilter, setKindFilter] = useState<TransactionKind | "">("");
  const [accountFilter, setAccountFilter] = useState<string>("");

  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search]);

  const accounts = useAccounts();
  const categories = useCategories();
  const txs = useTransactions({
    kind: kindFilter || undefined,
    account_id: accountFilter ? Number(accountFilter) : undefined,
    limit: 200,
    search: debouncedSearch || undefined,
  });
  const del = useDeleteTransaction();

  const [editing, setEditing] = useState<Transaction | null>(null);

  const accountName = useMemo(() => {
    const map = new Map<number, string>();
    for (const a of accounts.data ?? []) map.set(a.id, a.name);
    return map;
  }, [accounts.data]);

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

  const items = txs.data?.items ?? [];

  return (
    <div className="space-y-4">
      {editing && <EditTransaction key={editing.id} tx={editing} onClose={() => setEditing(null)} />}
      <div className="flex items-center gap-2">
        <Input
          type="search"
          aria-label="Search transactions"
          placeholder="Search merchants, descriptions or notes"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className="max-w-lg"
        />
        {search && <Button variant="ghost" onClick={() => { setSearch(""); setDebouncedSearch(""); }}>Clear search</Button>}
      </div>
      <div className="flex flex-col gap-3 xl:flex-row xl:items-center">
        <div className="w-full sm:w-52">
          <Select
            aria-label="Filter by account"
            options={accountFilterOptions}
            value={accountFilter}
            onChange={(e) => setAccountFilter(e.target.value)}
          />
        </div>
        <div className="flex min-w-0 flex-1 items-center gap-3">
          <div
            role="group"
            aria-label="Filter by transaction type"
            className="flex w-max min-w-0 max-w-full divide-x divide-border overflow-x-auto rounded-lg border border-border bg-card"
          >
            {KIND_OPTIONS.map((option) => {
              const selected = kindFilter === option.value;
              return (
                <Button
                  key={option.value || "all"}
                  type="button"
                  variant={selected ? "subtle" : "ghost"}
                  size="sm"
                  aria-pressed={selected}
                  className={cn(
                    "min-h-11 shrink-0 rounded-none px-3 text-sm first:rounded-l-md last:rounded-r-md",
                  )}
                  onClick={() => setKindFilter(option.value)}
                >
                  {option.label}
                </Button>
              );
            })}
          </div>
          <span className="ml-auto shrink-0 text-sm text-muted-foreground tabular-nums">
            {txs.data?.total ?? 0}{" "}
            {(txs.data?.total ?? 0) === 1 ? "transaction" : "transactions"}
          </span>
        </div>
      </div>

      {txs.isLoading ? (
        <div className="space-y-2" aria-busy="true" aria-label="Loading transactions">
          {[...Array(6)].map((_, i) => <div key={i} className="h-12 rounded-md bg-muted" />)}
        </div>
      ) : txs.isError ? (
        <div role="alert" className="rounded-md border border-danger/40 bg-danger-surface p-4 text-sm text-danger-foreground">
          Could not load transactions. <button className="underline" onClick={() => txs.refetch()}>Retry</button>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border p-10 text-center">
          <p className="text-sm font-medium">{debouncedSearch || kindFilter || accountFilter ? "No matching transactions" : "No transactions yet"}</p>
          <p className="mt-1 text-sm text-muted-foreground">
            {debouncedSearch || kindFilter || accountFilter
              ? "Try another search or adjust your filters."
              : <>Add your first one with the + button or press <kbd className="rounded border border-border px-1">⌘K</kbd>.</>}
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
                    {tx.kind === "transfer" ? "—" : categories.data?.find((c) => c.id === tx.category_id)?.name ?? "Uncategorised"}
                  </td>
                  <td className="px-3 py-2 text-right"><MoneyAmount tx={tx} /></td>
                  <td className="px-3 py-2 text-right">
                    <Button variant="ghost" size="sm" onClick={() => setEditing(tx)}>Edit</Button>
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
