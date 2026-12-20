import { useState } from "react";

import { useAccounts, useCategories, useCreateRecurring, useUpdateRecurring } from "@/api/hooks";
import { DatePicker } from "@/components/ui/date-picker";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Sheet } from "@/components/ui/sheet";
import { currencyOptions, toMinorUnits } from "@/lib/money";

import type { RecurringTemplate } from "@/api/client";

type Props = { open: boolean; onClose: () => void; template?: RecurringTemplate };

const DAY_OF_MONTH = Array.from({ length: 31 }, (_, i) => ({
  value: String(i + 1),
  label: `${i + 1}`,
}));

const DAY_OF_WEEK = [
  { value: "0", label: "Monday" },
  { value: "1", label: "Tuesday" },
  { value: "2", label: "Wednesday" },
  { value: "3", label: "Thursday" },
  { value: "4", label: "Friday" },
  { value: "5", label: "Saturday" },
  { value: "6", label: "Sunday" },
];

export function RecurringDialog({ open, onClose, template }: Props) {
  const accounts = useAccounts();
  const categories = useCategories();
  const create = useCreateRecurring();
  const update = useUpdateRecurring();
  const pending = create.isPending || update.isPending;

  const [name, setName] = useState(template?.name ?? "");
  const [amount, setAmount] = useState(template ? (template.amount_minor / 100).toFixed(2) : "");
  const [currency, setCurrency] = useState(template?.currency ?? "EUR");
  const [frequency, setFrequency] = useState<"monthly" | "weekly">(template?.frequency === "weekly" ? "weekly" : "monthly");
  const [dayOfPeriod, setDayOfPeriod] = useState(String(template?.day_of_period ?? 1));
  const [startDate, setStartDate] = useState(template?.start_date ?? "2027-01-01");
  const [endDate, setEndDate] = useState(template ? template.end_date ?? "" : "2027-05-31");
  const [categoryId, setCategoryId] = useState(template?.category_id ? String(template.category_id) : "");
  const [accountId, setAccountId] = useState(template?.account_id ? String(template.account_id) : "");
  const [graceDays, setGraceDays] = useState(String(template?.grace_days ?? 5));
  const [error, setError] = useState<string | null>(null);

  function reset() {
    setName("");
    setAmount("");
    setCurrency("EUR");
    setFrequency("monthly");
    setDayOfPeriod("1");
    setStartDate("2027-01-01");
    setEndDate("2027-05-31");
    setCategoryId("");
    setAccountId("");
    setGraceDays("5");
    setError(null);
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const minor = toMinorUnits(amount);
    if (!name.trim()) return setError("Give it a name");
    if (minor === null || minor <= 0) return setError("Enter an amount like 850");
    if (!startDate) return setError("Choose a start date");
    if (endDate && endDate < startDate) return setError("End date must be on or after start date");
    try {
      const body = {
        name: name.trim(),
        amount_minor: minor,
        currency,
        frequency,
        day_of_period: Number(dayOfPeriod),
        start_date: startDate,
        end_date: endDate || null,
        category_id: categoryId ? Number(categoryId) : null,
        account_id: accountId ? Number(accountId) : null,
        grace_days: Number(graceDays),
        amount_tolerance_minor: template?.amount_tolerance_minor ?? 0,
        note: template?.note ?? null,
      };
      if (template) await update.mutateAsync({ id: template.id, body });
      else await create.mutateAsync(body);
      reset();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    }
  }

  const categoryOptions = (categories.data ?? [])
    .filter((c) => c.group === "spending")
    .map((c) => ({ value: String(c.id), label: c.name }));
  const accountOptions = (accounts.data ?? []).map((a) => ({
    value: String(a.id),
    label: a.name,
  }));

  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={template ? "Edit recurring expense" : "Add a recurring expense"}
      description={template ? "Changes update pending payments. Paid, matched and missed payments keep their history." : "Rent and other repeating costs. Expected entries are matched to real payments as they import."}
    >
      <form onSubmit={onSubmit} className="space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="rec-name">Name</Label>
          <Input
            id="rec-name"
            placeholder="e.g. Rent"
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoFocus
          />
        </div>

        <div className="grid grid-cols-[1fr_auto] gap-3">
          <div className="space-y-1.5">
            <Label htmlFor="rec-amount">Amount</Label>
            <Input
              id="rec-amount"
              inputMode="decimal"
              placeholder="850.00"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="tabular-nums"
            />
          </div>
          <div className="w-28 space-y-1.5">
            <Label htmlFor="rec-currency">Currency</Label>
            <Select
              id="rec-currency"
              options={currencyOptions}
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1.5">
            <Label htmlFor="rec-freq">Frequency</Label>
            <Select
              id="rec-freq"
              options={[
                { value: "monthly", label: "Monthly" },
                { value: "weekly", label: "Weekly" },
              ]}
              value={frequency}
              onChange={(e) => {
                const f = e.target.value as "monthly" | "weekly";
                setFrequency(f);
                setDayOfPeriod(f === "monthly" ? "1" : "0");
              }}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="rec-day">
              {frequency === "monthly" ? "Day of month" : "Day of week"}
            </Label>
            <Select
              id="rec-day"
              options={frequency === "monthly" ? DAY_OF_MONTH : DAY_OF_WEEK}
              value={dayOfPeriod}
              onChange={(e) => setDayOfPeriod(e.target.value)}
            />
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="rec-start">Starts</Label>
            <DatePicker
              id="rec-start"
              value={startDate}
              max={endDate || undefined}
              onValueChange={(value) => setStartDate(value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="rec-end">Ends</Label>
            <DatePicker
              id="rec-end"
              value={endDate}
              min={startDate || undefined}
              onValueChange={(value) => setEndDate(value)}
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1.5">
            <Label htmlFor="rec-category">Category</Label>
            <Select
              id="rec-category"
              options={[{ value: "", label: "Uncategorised" }, ...categoryOptions]}
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="rec-account">Account</Label>
            <Select
              id="rec-account"
              options={[{ value: "", label: "Any account" }, ...accountOptions]}
              value={accountId}
              onChange={(e) => setAccountId(e.target.value)}
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="rec-grace">Grace days</Label>
          <Select
            id="rec-grace"
            options={[...new Set([3, 5, 7, 10, 14, Number(graceDays)])].sort((a, b) => a - b).map((d) => ({
              value: String(d),
              label: `${d} days`,
            }))}
            value={graceDays}
            onChange={(e) => setGraceDays(e.target.value)}
          />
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
          <Button type="submit" disabled={pending}>
            {pending ? "Saving…" : template ? "Save changes" : "Add"}
          </Button>
        </div>
      </form>
    </Sheet>
  );
}
