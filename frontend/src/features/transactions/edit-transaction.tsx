import { useState, type FormEvent } from "react";
import type { Transaction, TransactionKind, TransactionUpdate } from "@/api/client";
import { useAccounts, useCategories, useUpdateTransaction } from "@/api/hooks";
import { Modal } from "@/components/ui/modal";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { DatePicker } from "@/components/ui/date-picker";
import { countryOptions } from "@/lib/geo";
import { currencyOptions, toMinorUnits } from "@/lib/money";

export function EditTransaction({ tx, onClose }: { tx: Transaction; onClose: () => void }) {
  const accounts = useAccounts();
  const categories = useCategories();
  const update = useUpdateTransaction();
  const [draft, setDraft] = useState({
    occurred_on: tx.occurred_on, merchant: tx.merchant ?? "", account_id: String(tx.account_id),
    country: tx.country ?? "", category_id: tx.category_id == null ? "" : String(tx.category_id),
    amount: (tx.amount_minor / 100).toFixed(2), currency: tx.currency, kind: tx.kind, note: tx.note ?? "",
  });
  const [error, setError] = useState("");
  function field(key: keyof typeof draft, value: string) { setDraft((old) => ({ ...old, [key]: value })); }
  async function save(event: FormEvent) {
    event.preventDefault();
    const amount = toMinorUnits(draft.amount);
    if (amount === null || !Number.isSafeInteger(amount) || !draft.occurred_on || !draft.account_id) {
      setError("Enter a valid date, account and amount with up to two decimal places."); return;
    }
    // Only patch changed fields, preserving country assignment and imported timing metadata.
    const values: TransactionUpdate = {
      occurred_on: draft.occurred_on, merchant: draft.merchant.trim() || null,
      account_id: Number(draft.account_id), country: draft.country || null,
      category_id: draft.category_id ? Number(draft.category_id) : null,
      amount_minor: amount, currency: draft.currency, kind: draft.kind as TransactionKind,
      note: draft.note.trim() || null,
    };
    const body = Object.fromEntries(Object.entries(values).filter(([key, value]) => value !== tx[key as keyof Transaction])) as TransactionUpdate;
    setError("");
    try { if (Object.keys(body).length) await update.mutateAsync({ id: tx.id, body }); onClose(); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not save changes. Please try again."); }
  }
  const countries = [...countryOptions];
  if (tx.country && !countries.some((c) => c.value === tx.country)) countries.push({ value: tx.country, label: tx.country });
  return (
    <Modal open onClose={() => { if (!update.isPending) onClose(); }} title="Edit transaction">
      <form onSubmit={save} className="space-y-4">
        <fieldset disabled={update.isPending} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div><Label htmlFor="edit-date">Date</Label><DatePicker id="edit-date" value={draft.occurred_on} onValueChange={(v) => field("occurred_on", v)} /></div>
          <div><Label htmlFor="edit-merchant">Merchant</Label><Input id="edit-merchant" value={draft.merchant} onChange={(e) => field("merchant", e.target.value)} /></div>
          <div><Label htmlFor="edit-account">Account</Label><Select id="edit-account" value={draft.account_id} options={(accounts.data ?? []).map((a) => ({ value: String(a.id), label: a.name }))} onChange={(e) => field("account_id", e.target.value)} /></div>
          <div><Label htmlFor="edit-country">Country</Label><Select id="edit-country" value={draft.country} options={[{ value: "", label: "Unspecified" }, ...countries]} onChange={(e) => field("country", e.target.value)} /></div>
          <div><Label htmlFor="edit-category">Category</Label><Select id="edit-category" value={draft.category_id} options={[{ value: "", label: "Uncategorised" }, ...(categories.data ?? []).map((c) => ({ value: String(c.id), label: c.name }))]} onChange={(e) => field("category_id", e.target.value)} /></div>
          <div><Label htmlFor="edit-kind">Type</Label><Select id="edit-kind" value={draft.kind} options={["expense", "income", "transfer", "refund", "savings"].map((v) => ({ value: v, label: v[0].toUpperCase() + v.slice(1) }))} onChange={(e) => field("kind", e.target.value)} /></div>
          <div><Label htmlFor="edit-amount">Amount</Label><Input id="edit-amount" inputMode="decimal" value={draft.amount} onChange={(e) => field("amount", e.target.value)} /></div>
          <div><Label htmlFor="edit-currency">Currency</Label><Select id="edit-currency" value={draft.currency} options={currencyOptions} onChange={(e) => field("currency", e.target.value)} /></div>
          <div className="sm:col-span-2"><Label htmlFor="edit-note">Notes</Label><Input id="edit-note" value={draft.note} onChange={(e) => field("note", e.target.value)} /></div>
        </fieldset>
        {error && <p role="alert" className="text-sm text-danger-foreground">{error}</p>}
        <div className="flex justify-end gap-2"><Button type="button" variant="outline" disabled={update.isPending} onClick={onClose}>Cancel</Button><Button type="submit" disabled={update.isPending}>{update.isPending ? "Saving…" : "Save changes"}</Button></div>
      </form>
    </Modal>
  );
}
