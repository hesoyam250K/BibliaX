import type { ReactNode } from "react";

interface MetricCardProps {
  label: string;
  value: string | number;
  sublabel?: string;
  icon?: ReactNode;
}

export function MetricCard({ label, value, sublabel, icon }: MetricCardProps) {
  return (
    <div className="border border-lab-border bg-lab-surface px-4 py-3.5 rounded-md flex flex-col justify-between gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] uppercase tracking-wider font-medium text-lab-muted">
          {label}
        </span>
        {icon && <span className="text-lab-gold">{icon}</span>}
      </div>
      <div className="text-2xl font-semibold tracking-tight text-lab-text font-mono">
        {value}
      </div>
      {sublabel && <p className="text-xs text-lab-muted truncate">{sublabel}</p>}
    </div>
  );
}
