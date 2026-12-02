import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { WordFrequencyItem } from "../../types/api";
import { formatNumber, formatPercent } from "../../utils/format";

interface WordFrequencyChartProps {
  items: WordFrequencyItem[];
  height?: number;
}

export function WordFrequencyChart({ items, height = 340 }: WordFrequencyChartProps) {
  if (items.length === 0) {
    return (
      <div className="h-48 flex items-center justify-center text-sm text-lab-muted">
        No matching tokens for the selected filters.
      </div>
    );
  }

  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={items}
          layout="vertical"
          margin={{ top: 8, right: 20, left: 24, bottom: 8 }}
        >
          <CartesianGrid stroke="var(--lab-border)" strokeDasharray="3 3" horizontal={false} />
          <XAxis
            type="number"
            tick={{ fill: "var(--lab-muted)", fontSize: 11 }}
            axisLine={{ stroke: "var(--lab-border)" }}
            tickLine={false}
            tickFormatter={(v: number) => formatNumber(v)}
          />
          <YAxis
            type="category"
            dataKey="word"
            width={88}
            tick={{ fill: "var(--lab-text)", fontSize: 12 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            cursor={{ fill: "var(--lab-gold-soft)" }}
            contentStyle={{
              backgroundColor: "var(--lab-surface)",
              borderColor: "var(--lab-border)",
              color: "var(--lab-text)",
              fontSize: "12px",
              borderRadius: "6px",
            }}
            formatter={(value: unknown, _name, item) => {
              const row = item?.payload as WordFrequencyItem | undefined;
              const pct = row ? ` (${formatPercent(row.percentage, 3)})` : "";
              return [`${formatNumber(Number(value ?? 0))}${pct}`, "Occurrences"];
            }}
            labelFormatter={(word) => `Token: "${word}"`}
          />
          <Bar dataKey="count" fill="var(--lab-gold)" radius={[0, 3, 3, 0]} maxBarSize={22} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
