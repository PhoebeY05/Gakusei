import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Transaction } from "@/api/client";
import { MoneyAmount } from "@/components/money-amount";

function tx(overrides: Partial<Transaction>): Transaction {
  return {
    amount_minor: 450,
    currency: "EUR",
    amount_eur_minor: 450,
    amount_sgd_minor: 653,
    fx_rate_to_eur: "1",
    fx_rate_source: "identity",
    ...overrides,
  } as Transaction;
}

describe("MoneyAmount", () => {
  it("shows only the original for a EUR amount (no redundant EUR line)", () => {
    render(<MoneyAmount tx={tx({})} showSecondary={false} />);
    expect(screen.getByText("€4.50")).toBeInTheDocument();
  });

  it("shows the EUR value for a foreign-currency amount", () => {
    render(
      <MoneyAmount
        tx={tx({
          currency: "SGD",
          amount_minor: 1450,
          amount_eur_minor: 1000,
          amount_sgd_minor: 1450,
          fx_rate_to_eur: "0.69",
          fx_rate_source: "ecb",
        })}
      />,
    );
    // Original SGD and converted EUR both visible.
    expect(screen.getByText(/S\$|SGD|1,450|14\.50/)).toBeInTheDocument();
    expect(screen.getByText("€10.00")).toBeInTheDocument();
  });

  it("shows a converting placeholder when EUR value is not cached yet", () => {
    render(
      <MoneyAmount
        tx={tx({
          currency: "SGD",
          amount_minor: 1450,
          amount_eur_minor: null,
          amount_sgd_minor: null,
          fx_rate_to_eur: null,
          fx_rate_source: null,
        })}
      />,
    );
    expect(screen.getByText(/converting/i)).toBeInTheDocument();
  });

  it("exposes the rate and source on hover", () => {
    const { container } = render(
      <MoneyAmount
        tx={tx({
          currency: "SGD",
          amount_minor: 1450,
          amount_eur_minor: 1000,
          fx_rate_to_eur: "0.69",
          fx_rate_source: "ecb",
        })}
      />,
    );
    const titled = container.querySelector("[title]");
    expect(titled?.getAttribute("title")).toMatch(/0\.69/);
    expect(titled?.getAttribute("title")).toMatch(/ECB/i);
  });
});
