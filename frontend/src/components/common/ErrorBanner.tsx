import { AlertTriangle, RotateCw } from "lucide-react";

interface ErrorBannerProps {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export function ErrorBanner({
  title = "Unable to load data",
  message,
  onRetry,
}: ErrorBannerProps) {
  return (
    <div
      role="alert"
      className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border border-red-500/30 bg-red-500/5 px-4 py-3.5 rounded-md"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="h-4 w-4 text-red-400 mt-0.5 shrink-0" />
        <div className="text-sm">
          <p className="font-medium text-lab-text">{title}</p>
          <p className="text-lab-muted mt-0.5">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium border border-lab-border bg-lab-surface hover:border-lab-gold text-lab-text rounded transition-colors self-start sm:self-center shrink-0"
        >
          <RotateCw className="h-3.5 w-3.5" />
          Retry
        </button>
      )}
    </div>
  );
}
