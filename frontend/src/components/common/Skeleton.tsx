interface SkeletonProps {
  className?: string;
}

export function Skeleton({ className = "h-4 w-full" }: SkeletonProps) {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse bg-lab-elevated rounded ${className}`}
    />
  );
}

export function MetricCardSkeleton() {
  return (
    <div className="border border-lab-border bg-lab-surface p-4 rounded-md space-y-2.5">
      <Skeleton className="h-3 w-24" />
      <Skeleton className="h-7 w-28" />
      <Skeleton className="h-3 w-36" />
    </div>
  );
}
