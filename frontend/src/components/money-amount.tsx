import type { Transaction } from "@/api/client";
import { formatMoney } from "@/lib/money";
import { cn } from "@/lib/utils";

type Props = {
  tx: Pick<
    Transaction,
    | "amount_minor"
    | "currency"
    | "amount_eur_minor"
    | "amount_sgd_minor"
    | "fx_rate_to_eur"
    | "fx_rate_source"
  >;
  className?: string;
  /** Show the secondary (SGD) value too. Defaults to true. */
  showSecondary?: boolean;
};

const SOURCE_LABEL: Record<string, string> = {
  statement: "bank's applied rate",
  ecb: "ECB daily rate",
  cached: "last known rate (offline)",
  manual: "manually set rate",
  identity: "same currency",
};

/**
 * Dual-currency amount. Shows the original amount prominently, with the EUR and
 * SGD reporting values beneath. The rate and its source appear on hover.
 * Pending conversion (no cached value yet) is shown explicitly.
 */
export function MoneyAmount({ tx, className, showSecondary = true }: Props) {
  const original = formatMoney(tx.amount_minor, tx.currency, { sign: true });

  const eur =
    tx.amount_eur_minor != null
      ? formatMoney(tx.amount_eur_minor, "EUR", { sign: true })
      : null;
  const sgd =
    tx.amount_sgd_minor != null
      ? formatMoney(tx.amount_sgd_minor, "SGD", { sign: true })
      : null;

  const source = tx.fx_rate_source
    ? SOURCE_LABEL[tx.fx_rate_source] ?? tx.fx_rate_source
    : null;
  const title =
    tx.fx_rate_to_eur && source
      ? `Rate to EUR: ${tx.fx_rate_to_eur} (${source})`
      : undefined;

  // Build the secondary line: the reporting values that differ from the original.
  const reporting: string[] = [];
  if (tx.currency !== "EUR" && eur) reporting.push(eur);
  if (showSecondary && tx.currency !== "SGD" && sgd) reporting.push(sgd);

  return (
    <div className={cn("text-right tabular-nums", className)} title={title}>
      <div className="font-medium">{original}</div>
      {reporting.length > 0 ? (
        <div className="type-meta text-muted-foreground">
          {reporting.join(" · ")}
        </div>
      ) : tx.amount_eur_minor == null && tx.currency !== "EUR" ? (
        <div className="type-meta text-muted-foreground italic">converting…</div>
      ) : null}
    </div>
  );
}
