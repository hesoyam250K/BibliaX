import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { BookStatisticsItem } from "../../types/api";
import { formatNumber } from "../../utils/format";

interface BookWordChartProps {
  books: BookStatisticsItem[];
  metric?: "total_words" | "verse_count" | "avg_words_per_verse";
  height?: number;
}

const METRIC_LABELS: Record<NonNullable<BookWordChartProps["metric"]>, string> = {
  total_words: "Total Words",
  verse_count: "Verses",
  avg_words_per_verse: "Avg Words / Verse",
};

export function BookWordChart({
  books,
  metric = "total_words",
  height = 300,
}: BookWordChartProps) {
  if (books.length === 0) {
    return (
      <div className="h-48 flex items-center justify-center text-sm text-lab-muted">
        No book statistics available for the current filter.
      </div>
    );
  }

  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={books}
          margin={{ top: 10, right: 12, left: 4, bottom: 20 }}
        >
          <CartesianGrid stroke="var(--lab-border)" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="book_code"
            tick={{ fill: "var(--lab-muted)", fontSize: 11 }}
            axisLine={{ stroke: "var(--lab-border)" }}
            tickLine={false}
          />
          <YAxis
            tick={{ fill: "var(--lab-muted)", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v: number) =>
              metric === "avg_words_per_verse" ? String(v) : formatNumber(v)
            }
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
            formatter={(value: unknown) => [
              formatNumber(Number(value ?? 0)),
              METRIC_LABELS[metric],
            ]}
            labelFormatter={(_label, payload) => {
              const row = payload?.[0]?.payload as BookStatisticsItem | undefined;
              return row ? `${row.book_name} (${row.book_code})` : "";
            }}
          />
          <Bar dataKey={metric} fill="var(--lab-gold)" radius={[3, 3, 0, 0]} maxBarSize={36} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
