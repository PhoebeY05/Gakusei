import type { Dashboard } from "@/api/client";
import { useCountUp } from "@/lib/count-up";
import { formatMoney } from "@/lib/money";

export function SpendingTotal({ data, label }: { data: Dashboard; label: string }) {
  const animated = useCountUp(data.total.spent_eur_minor);
  return (
    <section className="rounded-lg bg-accent px-6 py-5 text-accent-foreground">
      <h2 className="text-sm font-medium text-accent-foreground/80">{label}</h2>
      <p className="metric-amount mt-2 tabular-nums">{formatMoney(animated, "EUR")}</p>
      <p className="type-meta mt-1 text-accent-foreground/80 tabular-nums">
        {formatMoney(data.total.spent_sgd_minor, "SGD")}
      </p>
    </section>
  );
}
