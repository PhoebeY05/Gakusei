import { categoryColor } from "@/lib/category-color";
import { Check } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import type { TransactionKind } from "@/api/client";
import { useAccounts, useCategories, useCreateTransaction } from "@/api/hooks";
import { DatePicker } from "@/components/ui/date-picker";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Sheet } from "@/components/ui/sheet";
import { currencyOptions, toMinorUnits } from "@/lib/money";
import { cn } from "@/lib/utils";

const KIND_OPTIONS: { value: TransactionKind; label: string }[] = [
  { value: "expense", label: "Expense" },
  { value: "income", label: "Income" },
  { value: "refund", label: "Refund" },
];

function todayISO(): string {
  return new Date().toISOString().slice(0, 10);
}

type Props = { open: boolean; onClose: () => void };

/**
 * Quick-add sheet for logging an expense fast. Defaults to a EUR cash expense
 * today. Category choices are visible tiles; other constrained values use
 * dropdowns. Only the amount, merchant and note are typed.
 */
export function QuickAdd({ open, onClose }: Props) {
  const accounts = useAccounts();
  const categories = useCategories();
  const create = useCreateTransaction();

  const [accountId, setAccountId] = useState<string>("");
  const [categoryId, setCategoryId] = useState<string>("");
  const [kind, setKind] = useState<TransactionKind>("expense");
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState("EUR");
  const [occurredOn, setOccurredOn] = useState(todayISO());
  const [merchant, setMerchant] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  // Default to the EUR cash wallet and reset the form each time it opens.
  useEffect(() => {
    if (!open) return;
    const cashEur = accounts.data?.find(
      (a) => a.kind === "cash" && a.currency === "EUR",
    );
    const firstAccount = accounts.data?.[0];
    const chosen = cashEur ?? firstAccount;
    setAccountId(chosen ? String(chosen.id) : "");
    setCurrency(chosen?.currency ?? "EUR");
    setCategoryId("");
    setKind("expense");
    setAmount("");
    setOccurredOn(todayISO());
    setMerchant("");
    setNote("");
    setError(null);
  }, [open, accounts.data]);

  const accountOptions = useMemo(
    () =>
      (accounts.data ?? []).map((a) => ({
        value: String(a.id),
        label: `${a.name}`,
      })),
    [accounts.data],
  );

  const categoryOptions = useMemo(
    () =>
      (categories.data ?? [])
        .filter((c) => c.group === "spending" || c.group === "income")
        .map((c) => ({
          value: String(c.id),
          label: c.name,
          colorToken: c.color_token,
        })),
    [categories.data],
  );
  // When the account changes, follow its currency by default.
  function onAccountChange(value: string) {
    setAccountId(value);
    const acc = accounts.data?.find((a) => String(a.id) === value);
    if (acc) setCurrency(acc.currency);
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const minor = toMinorUnits(amount);
    if (minor === null || minor <= 0) {
      setError("Enter an amount like 4.50");
      return;
    }
    if (!accountId) {
      setError("Choose an account");
      return;
    }
    try {
      await create.mutateAsync({
        account_id: Number(accountId),
        category_id: categoryId ? Number(categoryId) : null,
        kind,
        amount_minor: minor,
        currency,
        occurred_on: occurredOn,
        time_precision: "date",
        merchant: merchant.trim() || null,
        note: note.trim() || null,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title="Add a transaction">
      <form onSubmit={onSubmit} className="space-y-4">
        <div className="grid grid-cols-[1fr_auto] gap-3">
          <div className="space-y-1.5">
            <Label htmlFor="qa-amount">Amount</Label>
            <Input
              id="qa-amount"
              inputMode="decimal"
              placeholder="0.00"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="tabular-nums"
              aria-describedby={error ? "qa-error" : undefined}
              autoFocus
            />
          </div>
          <div className="w-28 space-y-1.5">
            <Label htmlFor="qa-currency">Currency</Label>
            <Select
              id="qa-currency"
              options={currencyOptions}
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="qa-account">Account</Label>
          <Select
            id="qa-account"
            options={accountOptions}
            value={accountId}
            placeholder={accountOptions.length ? undefined : "No accounts yet"}
            onChange={(e) => onAccountChange(e.target.value)}
          />
        </div>

        <div className="space-y-3">
          <div className="space-y-1.5">
            <Label htmlFor="qa-kind">Type</Label>
            <Select
              id="qa-kind"
              options={KIND_OPTIONS}
              value={kind}
              onChange={(e) => setKind(e.target.value as TransactionKind)}
            />
          </div>
          <div className="grid gap-y-2.5">
            <Label id="qa-category-label">Category</Label>
            <div
              role="group"
              aria-labelledby="qa-category-label"
              className="grid grid-cols-3 gap-2"
            >
              <Button
                type="button"
                variant="outline"
                aria-label="Select Uncategorised"
                aria-pressed={!categoryId}
                className={cn(
                  "h-auto min-h-16 w-full flex-col items-start justify-between whitespace-normal rounded-lg px-2 py-2 text-left text-[11px] font-normal leading-tight",
                  !categoryId
                    ? "border-primary bg-accent/70 text-accent-foreground"
                    : "border-border bg-card hover:border-primary/50 hover:bg-muted/40",
                )}
                onClick={() => setCategoryId("")}
              >
                <span className="flex w-full items-center justify-between">
                  <span
                    aria-hidden="true"
                    className="size-2.5 rounded-full bg-muted-foreground/50"
                  />
                  <Check
                    aria-hidden="true"
                    className={cn(
                      "size-3.5 text-primary",
                      categoryId && "opacity-0",
                    )}
                  />
                </span>
                <span className="w-full">Uncategorised</span>
              </Button>
              {categoryOptions.map((option) => {
                const isSelected = categoryId === option.value;
                return (
                  <Button
                    key={option.value}
                    type="button"
                    variant="outline"
                    aria-label={`Select ${option.label}`}
                    aria-pressed={isSelected}
                    title={option.label}
                    className={cn(
                      "h-auto min-h-16 w-full flex-col items-start justify-between whitespace-normal rounded-lg px-2 py-2 text-left text-[11px] font-normal leading-tight",
                      isSelected
                        ? "border-primary bg-accent/70 text-accent-foreground"
                        : "border-border bg-card hover:border-primary/50 hover:bg-muted/40",
                    )}
                    onClick={() => setCategoryId(option.value)}
                  >
                    <span className="flex w-full items-center justify-between">
                      <span
                        aria-hidden="true"
                        className="size-2.5 rounded-full"
                        style={{
                          backgroundColor: categoryColor(option.colorToken),
                        }}
                      />
                      <Check
                        aria-hidden="true"
                        className={cn(
                          "size-3.5 text-primary",
                          !isSelected && "opacity-0",
                        )}
                      />
                    </span>
                    <span className="w-full">{option.label}</span>
                  </Button>
                );
              })}
            </div>
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="qa-date">Date</Label>
          <DatePicker
            id="qa-date"
            value={occurredOn}
            onValueChange={(value) => setOccurredOn(value)}
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="qa-merchant">Merchant</Label>
          <Input
            id="qa-merchant"
            placeholder="e.g. Tesco, coffee cart"
            value={merchant}
            onChange={(e) => setMerchant(e.target.value)}
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="qa-note">Note</Label>
          <Input
            id="qa-note"
            placeholder="Optional"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </div>

        {error && (
          <p id="qa-error" className="text-sm text-danger-foreground" role="alert">
            {error}
          </p>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={create.isPending}>
            {create.isPending ? "Saving…" : "Add transaction"}
          </Button>
        </div>
      </form>
    </Sheet>
  );
}
