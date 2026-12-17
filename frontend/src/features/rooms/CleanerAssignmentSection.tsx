import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { SkeletonCard } from "../../components/ui/SkeletonCard";
import type { ApiClientError } from "../../services/apiClient";
import type { Cleaner } from "../../types/api";

export interface CleanerAssignmentSectionProps {
  taskId: number;
  cleaners: Cleaner[];
  cleanersStatus: "idle" | "loading" | "ready" | "error";
  cleanersError: ApiClientError | null;
  selectedCleanerId: number | null;
  isAssigning: boolean;
  isMutating: boolean;
  onSelectCleaner: (cleanerId: number) => void;
  onAssign: () => void;
  onRetryLoad: () => void;
}

export function CleanerAssignmentSection({
  taskId,
  cleaners,
  cleanersStatus,
  cleanersError,
  selectedCleanerId,
  isAssigning,
  isMutating,
  onSelectCleaner,
  onAssign,
  onRetryLoad,
}: CleanerAssignmentSectionProps) {
  return (
    <div className="flex flex-col gap-3">
      <h4 className="text-sm font-semibold text-sr-ink">
        Assign Active Cleaner
      </h4>

      {cleanersStatus === "loading" ? (
        <SkeletonCard label="Loading active cleaners" lines={3} />
      ) : null}

      {cleanersStatus === "error" && cleanersError ? (
        <ErrorBanner
          tone={
            cleanersError.isTimeout || cleanersError.isNetworkError
              ? "warning"
              : "error"
          }
          title="Unable to load cleaners"
          message={cleanersError.message}
          code={cleanersError.code}
          onRetry={onRetryLoad}
        />
      ) : null}

      {cleanersStatus === "ready" && cleaners.length === 0 ? (
        <EmptyState
          title="No active cleaners available"
          description="Activate a cleaner profile before assigning this task."
        />
      ) : null}

      {cleanersStatus === "ready" && cleaners.length > 0 ? (
        <>
          <div
            role="radiogroup"
            aria-label="Select active cleaner"
            className="flex flex-col gap-2"
          >
            {cleaners.map((cleaner) => {
              const isSelected = selectedCleanerId === cleaner.id;
              return (
                <label
                  key={cleaner.id}
                  className={`flex min-h-touch cursor-pointer items-center justify-between gap-3 rounded-sr border px-3.5 py-2.5 text-sm font-medium transition-colors ${
                    isSelected
                      ? "border-sr-primary bg-sr-occupied-bg text-sr-ink"
                      : "border-sr-border bg-sr-surface text-sr-ink hover:bg-sr-muted"
                  }`}
                >
                  <span className="flex items-center gap-3">
                    <input
                      type="radio"
                      name={`cleaner-select-${taskId}`}
                      value={cleaner.id}
                      aria-label={cleaner.name}
                      checked={isSelected}
                      onChange={() => onSelectCleaner(cleaner.id)}
                      className="h-4 w-4 accent-sr-primary"
                    />
                    <span>{cleaner.name}</span>
                  </span>
                  <span className="text-xs font-medium text-sr-ready-text">
                    Active
                  </span>
                </label>
              );
            })}
          </div>

          <Button
            variant="primary"
            size="lg"
            disabled={selectedCleanerId === null || isMutating}
            loading={isAssigning}
            loadingLabel="Assigning..."
            onClick={onAssign}
            className="w-full"
          >
            Assign Cleaner
          </Button>
        </>
      ) : null}
    </div>
  );
}
