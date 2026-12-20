import {
  Bar,
  BarChart,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { formatMoney } from "@/lib/money";

/** A category color token ("cat-food") rendered as its CSS variable. */
export function catColor(token: string): string {
  return /^#[0-9a-f]{6}$/i.test(token) ? token : `var(--color-${token})`;
}

const COUNTRY_COLORS = [
  "var(--color-cat-accommodation)",
  "var(--color-cat-food)",
  "var(--color-cat-social)",
  "var(--color-cat-transport)",
  "var(--color-cat-academic)",
  "var(--color-cat-emergency)",
];

function countryColor(country: string): string {
  const index = [...country].reduce(
    (hash, character) => (hash * 31 + character.charCodeAt(0)) % COUNTRY_COLORS.length,
    0,
  );
  return COUNTRY_COLORS[index];
}

function eur(minor: number): string {
  return formatMoney(minor, "EUR");
}

export function CategoryBudgetChart({
  data,
}: {
  data: {
    category_name: string;
    spent_eur_minor: number;
    budget_eur_minor: number | null;
    color_token: string;
  }[];
}) {
  const rows = data.map((d) => ({
    name: d.category_name,
    spent: d.spent_eur_minor / 100,
    budget: d.budget_eur_minor ? d.budget_eur_minor / 100 : null,
    color: catColor(d.color_token),
  }));
  return (
    <div className="chart-reveal">
      <ResponsiveContainer width="100%" height={Math.max(160, rows.length * 44)}>
        <BarChart data={rows} layout="vertical" margin={{ left: 8, right: 16 }}>
        <XAxis type="number" hide />
        <YAxis
          type="category"
          dataKey="name"
          width={120}
          tick={{ fontSize: 12, fill: "var(--color-muted-foreground)" }}
          axisLine={false}
          tickLine={false}
        />
        <Tooltip
          cursor={{ fill: "var(--color-muted)" }}
          contentStyle={{
            background: "var(--color-card)",
            border: "1px solid var(--color-border)",
            borderRadius: 8,
            fontSize: 12,
          }}
          formatter={(v: number) => eur(Math.round(v * 100))}
        />
        <Bar dataKey="spent" radius={[0, 4, 4, 0]} barSize={16} isAnimationActive={false}>
          {rows.map((r, i) => (
            <Cell key={i} fill={r.color} />
          ))}
        </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function CountryPie({
  data,
}: {
  data: { country: string; spent_eur_minor: number }[];
}) {
  const rows = data
    .filter((d) => d.spent_eur_minor > 0)
    .map((d) => ({ name: d.country, value: d.spent_eur_minor / 100 }));
  if (rows.length === 0) {
    return <p className="text-sm text-muted-foreground">No spending yet.</p>;
  }
  return (
    <div className="chart-reveal">
      <ResponsiveContainer width="100%" height={200}>
        <PieChart>
        <Pie
          data={rows}
          dataKey="value"
          nameKey="name"
          innerRadius={50}
          outerRadius={80}
          paddingAngle={2}
          isAnimationActive={false}
        >
          {rows.map((row) => (
            <Cell key={row.name} fill={countryColor(row.name)} />
          ))}
        </Pie>
        <Tooltip
          contentStyle={{
            background: "var(--color-card)",
            border: "1px solid var(--color-border)",
            borderRadius: 8,
            fontSize: 12,
          }}
          formatter={(v: number) => eur(Math.round(v * 100))}
        />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

export function WeeklyTrendChart({
  data,
}: {
  data: { week: string; spent_eur_minor: number }[];
}) {
  const rows = data.map((d) => ({
    week: d.week.replace(/^\d+-/, ""),
    spent: d.spent_eur_minor / 100,
  }));
  if (rows.every((row) => row.spent === 0)) {
    return <p className="text-sm text-muted-foreground">No spending in this period yet.</p>;
  }
  return (
    <div className="chart-reveal">
      <ResponsiveContainer width="100%" height={180}>
        <LineChart data={rows} margin={{ left: 0, right: 8, top: 8 }}>
        <XAxis
          dataKey="week"
          tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }}
          axisLine={false}
          tickLine={false}
        />
        <YAxis hide />
        <Tooltip
          contentStyle={{
            background: "var(--color-card)",
            border: "1px solid var(--color-border)",
            borderRadius: 8,
            fontSize: 12,
          }}
          formatter={(v: number) => eur(Math.round(v * 100))}
        />
        <Line
          type="monotone"
          dataKey="spent"
          stroke="var(--color-primary)"
          strokeWidth={2}
          dot={false}
          isAnimationActive={false}
        />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
