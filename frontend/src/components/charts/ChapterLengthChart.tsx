import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ChapterStatisticsItem } from "../../types/api";
import { formatNumber } from "../../utils/format";

interface ChapterLengthChartProps {
  chapters: ChapterStatisticsItem[];
  metric?: "total_words" | "verse_count" | "avg_words_per_verse";
  height?: number;
}

const LABELS: Record<NonNullable<ChapterLengthChartProps["metric"]>, string> = {
  total_words: "Total Words",
  verse_count: "Verses",
  avg_words_per_verse: "Avg Words / Verse",
};

export function ChapterLengthChart({
  chapters,
  metric = "total_words",
  height = 280,
}: ChapterLengthChartProps) {
  if (chapters.length === 0) {
    return (
      <div className="h-48 flex items-center justify-center text-sm text-lab-muted">
        Select a book to view chapter-level distributions.
      </div>
    );
  }

  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={chapters}
          margin={{ top: 10, right: 12, left: 4, bottom: 16 }}
        >
          <CartesianGrid stroke="var(--lab-border)" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="chapter_label"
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
              LABELS[metric],
            ]}
            labelFormatter={(_label, payload) => {
              const row = payload?.[0]?.payload as ChapterStatisticsItem | undefined;
              return row ? `${row.book_name} ${row.chapter_label}` : "";
            }}
          />
          <Bar dataKey={metric} fill="var(--lab-gold)" radius={[2, 2, 0, 0]} maxBarSize={28} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
