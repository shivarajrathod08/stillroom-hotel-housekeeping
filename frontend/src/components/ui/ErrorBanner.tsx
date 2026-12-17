import { Button } from "./Button";

export type ErrorBannerTone = "error" | "warning";

export interface ErrorBannerProps {
  title: string;
  message: string;
  code?: string;
  tone?: ErrorBannerTone;
  onRetry?: () => void;
  retryLabel?: string;
  retrying?: boolean;
  className?: string;
}

const TONE_CLASSES: Record<ErrorBannerTone, string> = {
  error: "border-sr-error-border bg-sr-error-bg text-sr-error-text",
  warning: "border-sr-dirty-border bg-sr-dirty-bg text-sr-dirty-text",
};

export function ErrorBanner({
  title,
  message,
  code,
  tone = "error",
  onRetry,
  retryLabel = "Retry",
  retrying = false,
  className = "",
}: ErrorBannerProps) {
  return (
    <div
      role="alert"
      className={`rounded-sr border p-4 ${TONE_CLASSES[tone]} ${className}`.trim()}
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-sm font-semibold">{title}</p>
          <p className="mt-1 text-sm">{message}</p>
          {code ? (
            <p className="mt-1 text-xs font-medium uppercase tracking-wide opacity-80">
              {code}
            </p>
          ) : null}
        </div>
        {onRetry ? (
          <Button
            variant="secondary"
            loading={retrying}
            loadingLabel="Retrying..."
            onClick={onRetry}
            className="shrink-0"
          >
            {retryLabel}
          </Button>
        ) : null}
      </div>
    </div>
  );
}
