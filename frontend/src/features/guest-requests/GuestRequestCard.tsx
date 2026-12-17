import { StatusBadge } from "../../components/ui/StatusBadge";
import { formatUtcTimestamp } from "../../lib/formatters";
import type { GuestRequest } from "../../types/api";

export interface GuestRequestCardProps {
  request: GuestRequest;
  roomNumber: string;
  isSelected?: boolean;
  onSelect: (requestId: number) => void;
}

export function GuestRequestCard({
  request,
  roomNumber,
  isSelected = false,
  onSelect,
}: GuestRequestCardProps) {
  const needsClarificationBorder =
    !isSelected && request.status === "NEEDS_CLARIFICATION";

  return (
    <article
      className={`rounded-sr border bg-sr-surface transition-colors ${
        isSelected
          ? "border-sr-primary ring-1 ring-sr-primary"
          : needsClarificationBorder
            ? "border-sr-dirty-border hover:border-sr-dirty-text"
            : "border-sr-border hover:border-sr-subtle"
      }`}
    >
      <button
        type="button"
        aria-label={`Inspect Request #${request.id}`}
        aria-pressed={isSelected}
        onClick={() => onSelect(request.id)}
        className="w-full min-h-touch rounded-sr p-4 text-left"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-baseline gap-2">
            <h3 className="sr-tabular font-headline text-base font-semibold text-sr-ink">
              Room {roomNumber}
            </h3>
            <span className="sr-tabular text-xs text-sr-subtle">
              #{request.id}
            </span>
          </div>
          <StatusBadge status={request.status} />
        </div>

        <p className="mt-2 line-clamp-2 text-sm text-sr-ink">
          {request.original_text}
        </p>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-sr-subtle">
          <div className="flex flex-wrap items-center gap-1.5">
            <span
              className={`rounded-full border px-2 py-0.5 font-medium ${
                request.interpreted_data
                  ? "border-sr-occupied-border bg-sr-occupied-bg text-sr-occupied-text"
                  : "border-sr-border bg-sr-muted text-sr-subtle"
              }`}
            >
              {request.interpreted_data ? "AI Interpreted" : "Not Interpreted"}
            </span>
            {request.review_decision ? (
              <span className="rounded-full border border-sr-border bg-sr-canvas px-2 py-0.5 font-medium text-sr-ink">
                {request.review_decision}
              </span>
            ) : null}
          </div>
          <span className="sr-tabular">
            {formatUtcTimestamp(request.created_at)}
          </span>
        </div>
      </button>
    </article>
  );
}
