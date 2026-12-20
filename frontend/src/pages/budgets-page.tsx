import { catColor } from "@/features/dashboard/charts";
import { useId, useState } from "react";
import { Cell, Pie, PieChart, ResponsiveContainer, Sector, type SectorProps } from "recharts";
import { useActiveProfile, useBudgetPlan, useDashboard, useSetBudget } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatMoney, toMinorUnits } from "@/lib/money";
import { budgetMonths } from "@/features/budgets/predictions";

const money = (minor: number) => formatMoney(minor, "EUR");
type Row = import("@/api/client").BudgetPlan["rows"][number] & { amount: number };

function PredictionBreakdown({ row }: { row: Row }) {
  const parts = [
    { label: "Base living", amount: row.base },
    { label: "Recurring payments", amount: row.recurring },
    { label: "Trips", amount: row.trips },
  ].filter((part) => part.amount > 0);
  return <section aria-label="Category prediction breakdown" className="w-full max-w-sm text-sm">
    <h3 className="mb-2 text-xs font-medium text-muted-foreground">Prediction breakdown</h3>
    <dl className="space-y-1.5">
      {parts.map((part) => <div key={part.label} className="flex items-baseline justify-between gap-6">
        <dt className="text-muted-foreground">{part.label}</dt>
        <dd className="shrink-0 tabular-nums">{money(part.amount)}</dd>
      </div>)}
      <div className="flex items-baseline justify-between gap-6 border-t border-border pt-2">
        <dt className="font-medium">Predicted total</dt>
        <dd className="shrink-0 font-semibold tabular-nums">{money(row.prediction)}</dd>
      </div>
    </dl>
    {!parts.length && <p className="mt-2 text-xs text-muted-foreground">No estimated costs yet. Set your own amount below.</p>}
  </section>;
}

function BudgetEditor({ rows, month }: { rows: Row[]; month: string }) {
  const selectionClipId = useId().replace(/:/g, "");
  const [drafts, setDrafts] = useState<Record<number, string>>({});
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);
  const save = useSetBudget();
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [editValue, setEditValue] = useState("");
  const selected = rows.find((row) => row.id === selectedId);
  const editMinor = toMinorUnits(editValue);
  function edit(row: Row) {
    if (saving) return;
    setSelectedId(row.id);
    setEditValue(drafts[row.id] ?? (row.amount / 100).toFixed(2));
  }
  const amounts = rows.map((r) => ({ ...r, value: toMinorUnits(drafts[r.id] ?? (r.amount / 100).toFixed(2)) }));
  const invalid = amounts.some((r) => r.value === null || !Number.isSafeInteger(r.value));
  const chart = amounts.filter((r) => r.value !== null && r.value > 0);
  const total = amounts.reduce((sum, r) => sum + (r.value ?? 0), 0);
  async function persist() {
    if (invalid) return;
    setSaving(true); setMessage("");
    try {
      for (const row of amounts) await save.mutateAsync({ category_id: row.id, month, amount_eur_minor: row.value! });
      setMessage("Budget saved for next month.");
    } catch { setMessage("Some categories may have saved. Your edits are still here—try saving again."); }
    finally { setSaving(false); }
  }
  return <section className="rounded-xl border border-border bg-card p-4 sm:p-6">
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div><h2 className="text-lg font-semibold">Your monthly plan</h2><p className="mt-1 text-sm text-muted-foreground">Click a slice or category to edit its budget.</p></div>
      <Button variant="outline" size="sm" disabled={saving} onClick={() => { setDrafts(Object.fromEntries(rows.map((r) => [r.id, (r.prediction / 100).toFixed(2)]))); setSelectedId(null); setMessage(""); }}>Use predictions</Button>
    </header>
    <div className="mt-6 grid items-center gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,2fr)_minmax(0,1fr)]">
      <div className="order-2 xl:order-1">
        <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Categories</h3>
        <ul className="grid gap-1 sm:grid-cols-2 xl:grid-cols-1">{amounts.map((row) => <li key={row.id}>
          <button type="button" disabled={saving} onClick={() => edit(row)} aria-label={`Edit ${row.name} budget`} aria-pressed={selectedId === row.id} className="flex w-full items-center gap-2 rounded-lg px-2 py-3 text-left text-sm hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50 aria-pressed:bg-accent">
            <span aria-hidden="true" className="size-3 shrink-0 rounded-full" style={{ background: catColor(row.color_token) }} />
            <span className="min-w-0 flex-1">{row.name}</span><span className="shrink-0 tabular-nums">{money(row.value ?? 0)}</span>
          </button>
        </li>)}</ul>
      </div>
      <div className="order-1 min-w-0 xl:order-2">
        <p className="text-center text-sm text-muted-foreground">Monthly total</p>
        <p className="mt-1 text-center text-3xl font-semibold tabular-nums">{money(total)}</p>
        {chart.length ? <div aria-label="Interactive budget pie chart"><ResponsiveContainer width="100%" height={360}><PieChart><Pie data={chart} dataKey="value" nameKey="name" outerRadius="85%" isAnimationActive={false}
          activeIndex={chart.findIndex((row) => row.id === selectedId)}
          activeShape={(props: unknown) => {
            const sector = props as SectorProps;
            return <g>
              <defs><clipPath id={selectionClipId}><Sector {...sector} stroke="none" /></clipPath></defs>
              <Sector {...sector} />
              <Sector {...sector} aria-hidden="true" fill="none" stroke="var(--foreground)" strokeWidth={8} strokeLinejoin="round" clipPath={`url(#${selectionClipId})`} pointerEvents="none" />
            </g>;
          }} onClick={(entry) => { const row = rows.find((r) => r.id === entry.id); if (row) edit(row); }}>{chart.map((row) => <Cell key={row.id} fill={catColor(row.color_token)} stroke="var(--card)" strokeWidth={2} className="cursor-pointer outline-none focus-visible:stroke-foreground" tabIndex={saving ? -1 : 0} role="button" aria-label={`${row.name}: ${money(row.value!)}, ${Math.round(row.value! / total * 100)} percent. Edit budget`} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); edit(row); } }} />)}</Pie></PieChart></ResponsiveContainer></div> : <div className="flex h-64 items-center justify-center text-center text-sm text-muted-foreground">Choose a category to add a budget and create your chart.</div>}
      </div>
      <aside className="order-3 space-y-4" aria-label="Prediction breakdown">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Prediction breakdown</h3>
        <dl className="grid grid-cols-3 gap-4 xl:grid-cols-1">{([
          ["Base living", rows.reduce((sum, r) => sum + r.base, 0)],
          ["Recurring", rows.reduce((sum, r) => sum + r.recurring, 0)],
          ["Trips", rows.reduce((sum, r) => sum + r.trips, 0)],
        ] as const).map(([label, amount]) => <div key={label}><dt className="text-sm text-muted-foreground">{label}</dt><dd className="mt-1 text-lg font-semibold tabular-nums">{money(amount)}</dd></div>)}</dl>
        <p className="text-xs text-muted-foreground">These are the starting estimates. Your edits change the chart and monthly total.</p>
      </aside>
    </div>
    {selected && <form className="mt-6 w-full rounded-lg border border-border bg-muted/30 p-4 sm:p-5" aria-label={`Edit ${selected.name} budget`} onSubmit={(event) => { event.preventDefault(); if (editMinor === null || !Number.isSafeInteger(editMinor)) return; setDrafts((old) => ({ ...old, [selected.id]: (editMinor / 100).toFixed(2) })); setSelectedId(null); setMessage(""); }}>
      <div className="grid items-stretch gap-6 md:grid-cols-2 md:gap-8">
      <PredictionBreakdown row={selected} />
      <div className="flex flex-col justify-center md:border-l md:border-border md:pl-8">
        <div className="space-y-2">
          <label htmlFor="category-budget" className="block text-sm font-semibold">{selected.name} budget (€)</label>
          <div className="flex flex-wrap items-center gap-3">
            <Input key={selected.id} id="category-budget" autoFocus inputMode="decimal" className="block h-10 min-w-36 flex-1 basis-36 text-right tabular-nums" value={editValue} aria-invalid={editMinor === null} onChange={(event) => setEditValue(event.target.value)} />
            <div className="ml-auto flex items-center gap-2">
            <Button type="button" variant="ghost" className="h-10 px-3" onClick={() => setSelectedId(null)}>Cancel</Button>
            <Button type="submit" className="h-10 px-4" disabled={editMinor === null || !Number.isSafeInteger(editMinor)}>Apply amount</Button>
            </div>
          </div>
        </div>
      </div>
      </div>
      {(editMinor === null || !Number.isSafeInteger(editMinor)) && <p role="alert" className="mt-2 text-sm text-danger-foreground">Enter a non-negative amount with up to two decimal places.</p>}
    </form>}
    <footer className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-5">
      <p className="text-sm text-muted-foreground">Save when you’re happy with your plan.</p>
      <Button disabled={invalid || saving || !rows.length || selectedId !== null} onClick={persist}>{saving ? "Saving…" : "Save next month’s budget"}</Button>
    </footer>
    {message && <p role="status" className="mt-3 text-sm">{message}</p>}
  </section>;
}

export function BudgetsPage() {
  const { target } = budgetMonths();
  const profile = useActiveProfile();
  const plan = useBudgetPlan(target);
  const saved = useDashboard(target);
  const queries = [plan, saved];
  const title = new Date(`${target}T12:00:00`).toLocaleDateString(undefined, { month: "long", year: "numeric" });
  return <div className="page-container page-container--wide space-y-6">
    <header><h1 className="page-title">Budget for {title}</h1><p className="page-description mt-1">Base living costs, recurring commitments and trips—all in one plan.</p></header>
    <p className="text-sm text-muted-foreground">Base estimates use your recent spending at home, or the trip planner’s country cost estimates when there’s no history. Recurring payments form each category’s baseline. Trip days replace base days; recurring commitments remain. All amounts are in EUR, with foreign recurring payments converted using cached rates.</p>
    {queries.some((q) => q.isPending) ? <p aria-busy="true">Preparing your budget…</p> : queries.some((q) => q.isError) ? <div role="alert">{plan.error instanceof Error ? plan.error.message : "Could not load budget data."} <Button variant="outline" onClick={() => queries.forEach((q) => { void q.refetch(); })}>Retry</Button></div> : <>
      <div className="flex flex-wrap gap-3 text-sm"><span className="rounded-full bg-muted px-3 py-1">{plan.data!.country}: {plan.data!.base_days} base days</span><span className="rounded-full bg-accent px-3 py-1">{plan.data!.trip_days} trip days</span></div>
      {plan.data!.trips.length > 0 && <section className="rounded-xl border border-primary/30 bg-accent/30 p-5"><h2 className="font-semibold">Trips included in predictions</h2><div className="mt-3 grid gap-3 sm:grid-cols-2">{plan.data!.trips.map((trip) => <div key={trip.id} className="rounded-lg border border-border bg-card p-3"><div className="flex justify-between gap-3"><span className="font-medium">{trip.name}</span><span className="tabular-nums">+{money(trip.amount)}</span></div><p className="text-sm text-muted-foreground">{trip.country} · {trip.days} days this month</p></div>)}</div><p className="mt-3 text-xs text-muted-foreground">Trip amounts are already included in category predictions below. Saved budgets and your edits override those totals.</p></section>}
      <BudgetEditor key={`${profile.data?.id}-${target}`} month={target} rows={plan.data!.rows.map((row) => ({ ...row, amount: saved.data!.by_category.find((c) => c.category_id === row.id)?.budget_eur_minor ?? row.prediction }))} />
    </>}
  </div>;
}
