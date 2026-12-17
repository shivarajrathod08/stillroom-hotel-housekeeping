import { Button } from "../../components/ui/Button";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { StatusBadge } from "../../components/ui/StatusBadge";
import type { ApiClientError } from "../../services/apiClient";
import type { GuestRequest } from "../../types/api";

const LOW_CONFIDENCE_THRESHOLD = 0.7;

export interface GuestRequestInterpretationSectionProps {
  request: GuestRequest;
  isInterpreting: boolean;
  isBusy: boolean;
  interpretError: ApiClientError | null;
  onInterpret: () => void;
}

export function GuestRequestInterpretationSection({
  request,
  isInterpreting,
  isBusy,
  interpretError,
  onInterpret,
}: GuestRequestInterpretationSectionProps) {
  const canRunInterpretation =
    request.interpreted_data === null &&
    (request.status === "PENDING_REVIEW" ||
      request.status === "NEEDS_CLARIFICATION");

  const interpretation = request.interpreted_data;
  const isLowConfidence =
    interpretation !== null &&
    (interpretation.confidence < LOW_CONFIDENCE_THRESHOLD ||
      interpretation.cleaning_preference === "UNCLEAR" ||
      interpretation.needs_clarification);

  const canRetryInterpret =
    canRunInterpretation &&
    interpretError !== null &&
    interpretError.code !== "GUEST_REQUEST_ALREADY_INTERPRETED" &&
    interpretError.code !== "GUEST_REQUEST_NOT_FOUND";

  return (
    <section
      aria-labelledby="ai-interpretation-heading"
      className="flex flex-col gap-3 rounded-sr border border-sr-border bg-sr-surface p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3
          id="ai-interpretation-heading"
          className="font-headline text-sm font-semibold uppercase tracking-wide text-sr-ink"
        >
          AI Interpretation Proposal
        </h3>
        {interpretation ? (
          <span className="sr-tabular rounded-full border border-sr-border bg-sr-muted px-2.5 py-0.5 text-xs font-semibold text-sr-ink">
            Confidence: {interpretation.confidence.toFixed(2)}
          </span>
        ) : null}
      </div>

      <p className="rounded-sr border border-sr-occupied-border bg-sr-occupied-bg px-3 py-2 text-xs font-medium text-sr-occupied-text">
        Review-only proposal. AI suggestions require staff confirmation and do
        not modify room status or create cleaning tasks automatically.
      </p>

      {interpretError ? (
        <ErrorBanner
          tone={
            interpretError.isTimeout ||
            interpretError.isNetworkError ||
            interpretError.status === 503
              ? "warning"
              : "error"
          }
          title="AI interpretation unavailable"
          message={`${interpretError.message} The original guest message remains preserved for manual review.`}
          code={interpretError.code}
          onRetry={canRetryInterpret ? onInterpret : undefined}
          retryLabel="Retry Interpretation"
          retrying={isInterpreting}
        />
      ) : null}

      {interpretation === null ? (
        <div className="flex flex-col gap-3">
          <p className="text-sm text-sr-subtle">
            {canRunInterpretation
              ? "No structured AI interpretation yet. You may run AI interpretation or decide manually below."
              : "No AI interpretation was recorded for this request."}
          </p>
          {canRunInterpretation && !interpretError ? (
            <Button
              variant="secondary"
              size="lg"
              disabled={isBusy}
              loading={isInterpreting}
              loadingLabel="Interpreting..."
              onClick={onInterpret}
              className="w-full sm:w-fit"
            >
              Run AI Interpretation
            </Button>
          ) : null}
        </div>
      ) : (
        <div className="flex flex-col gap-3 text-sm">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-sr-subtle">
              Summary
            </p>
            <p className="mt-1 text-sr-ink">{interpretation.summary}</p>
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-sr-subtle">
              Requested Items
            </p>
            {interpretation.requested_items.length === 0 ? (
              <p className="mt-1 text-sm text-sr-subtle">No specific items listed</p>
            ) : (
              <ul className="mt-1.5 flex flex-col gap-2">
                {interpretation.requested_items.map((item, index) => (
                  <li
                    key={`${item.item_name}-${index}`}
                    className="rounded-sr border border-sr-border bg-sr-canvas px-3 py-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-sr-ink">
                        {item.item_name}
                      </span>
                      <span className="sr-tabular text-xs font-medium text-sr-subtle">
                        Quantity:{" "}
                        {item.quantity !== null ? item.quantity : "Unspecified"}
                      </span>
                    </div>
                    {item.notes ? (
                      <p className="mt-1 text-xs text-sr-subtle">{item.notes}</p>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-sr-border pt-3">
            <span className="text-xs font-semibold uppercase tracking-wide text-sr-subtle">
              Cleaning Preference
            </span>
            <StatusBadge status={interpretation.cleaning_preference} />
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-sr-subtle">
              Special Instructions
            </p>
            <p className="mt-1 text-sm text-sr-ink">
              {interpretation.special_instructions ?? "None"}
            </p>
          </div>

          {isLowConfidence ? (
            <div className="rounded-sr border border-sr-dirty-border bg-sr-dirty-bg p-3 text-sm text-sr-dirty-text">
              <p className="font-semibold">Clarification Recommended</p>
              <p className="mt-1">
                {interpretation.clarification_reason ??
                  "Low interpretation confidence or unclear instructions. Verify details before approving."}
              </p>
            </div>
          ) : null}
        </div>
      )}
    </section>
  );
}
