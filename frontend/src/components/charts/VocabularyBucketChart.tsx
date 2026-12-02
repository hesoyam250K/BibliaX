import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { FrequencyBucket } from "../../types/api";
import { formatNumber } from "../../utils/format";

interface VocabularyBucketChartProps {
  buckets: FrequencyBucket[];
  height?: number;
}

export function VocabularyBucketChart({
  buckets,
  height = 280,
}: VocabularyBucketChartProps) {
  if (buckets.length === 0) {
    return (
      <div className="h-48 flex items-center justify-center text-sm text-lab-muted">
        No vocabulary distribution data available.
      </div>
    );
  }

  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={buckets}
          margin={{ top: 10, right: 16, left: 4, bottom: 10 }}
        >
          <CartesianGrid stroke="var(--lab-border)" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="label"
            tick={{ fill: "var(--lab-muted)", fontSize: 11 }}
            axisLine={{ stroke: "var(--lab-border)" }}
            tickLine={false}
          />
          <YAxis
            yAxisId="left"
            tick={{ fill: "var(--lab-muted)", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v: number) => formatNumber(v)}
          />
          <YAxis
            yAxisId="right"
            orientation="right"
            tick={{ fill: "var(--lab-muted)", fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v: number) => formatNumber(v)}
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
            formatter={(value: unknown, name) => [
              formatNumber(Number(value ?? 0)),
              String(name),
            ]}
          />
          <Legend wrapperStyle={{ fontSize: "12px" }} />
          <Bar
            yAxisId="left"
            dataKey="unique_words"
            name="Unique Words"
            fill="var(--lab-gold)"
            radius={[3, 3, 0, 0]}
            maxBarSize={36}
          />
          <Bar
            yAxisId="right"
            dataKey="total_occurrences"
            name="Total Occurrences"
            fill="#6c7a89"
            radius={[3, 3, 0, 0]}
            maxBarSize={36}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
