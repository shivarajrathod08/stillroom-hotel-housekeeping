import { useEffect, useState } from "react";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { formatUtcTimestamp, toClientError } from "../../lib/formatters";
import type { ApiClientError } from "../../services/apiClient";
import {
  decideGuestRequest,
  interpretGuestRequest,
} from "../../services/guestRequestService";
import type {
  GuestRequest,
  GuestRequestDecisionPayload,
} from "../../types/api";
import { GuestRequestDecisionSection } from "./GuestRequestDecisionSection";
import { GuestRequestInterpretationSection } from "./GuestRequestInterpretationSection";

export interface GuestRequestDetailsPanelProps {
  request: GuestRequest;
  roomNumber: string;
  onClose: () => void;
  onRefreshRequest: (requestId: number) => Promise<void> | void;
  onRefreshInbox: () => Promise<void> | void;
  onInterpretRequest?: (requestId: number) => Promise<GuestRequest>;
  onDecideRequest?: (
    requestId: number,
    payload: GuestRequestDecisionPayload
  ) => Promise<GuestRequest>;
  onRequestUpdated?: (updated: GuestRequest) => void;
}

export function GuestRequestDetailsPanel({
  request,
  roomNumber,
  onClose,
  onRefreshRequest,
  onRefreshInbox,
  onInterpretRequest = interpretGuestRequest,
  onDecideRequest = decideGuestRequest,
  onRequestUpdated,
}: GuestRequestDetailsPanelProps) {
  const [isInterpreting, setIsInterpreting] = useState(false);
  const [isSubmittingDecision, setIsSubmittingDecision] = useState(false);
  const [interpretError, setInterpretError] = useState<ApiClientError | null>(
    null
  );
  const [decisionError, setDecisionError] = useState<ApiClientError | null>(
    null
  );
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  useEffect(() => {
    setInterpretError(null);
    setDecisionError(null);
    setSuccessMessage(null);
  }, [request.id]);

  const isBusy = isInterpreting || isSubmittingDecision;

  async function handleInterpret() {
    if (isInterpreting || isBusy) {
      return;
    }
    setInterpretError(null);
    setSuccessMessage(null);
    setIsInterpreting(true);
    try {
      const updated = await onInterpretRequest(request.id);
      onRequestUpdated?.(updated);
      setSuccessMessage("AI interpretation proposal generated for review.");
      await onRefreshInbox();
    } catch (error) {
      const clientError = toClientError(
        error,
        "AI interpretation is currently unavailable."
      );
      setInterpretError(clientError);
      if (clientError.code === "GUEST_REQUEST_ALREADY_INTERPRETED") {
        await onRefreshRequest(request.id);
      }
    } finally {
      setIsInterpreting(false);
    }
  }

  async function handleDecision(payload: GuestRequestDecisionPayload) {
    if (isSubmittingDecision || isBusy) {
      return;
    }
    setDecisionError(null);
    setSuccessMessage(null);
    setIsSubmittingDecision(true);
    try {
      const updated = await onDecideRequest(request.id, payload);
      onRequestUpdated?.(updated);
      setSuccessMessage(`Decision recorded: ${updated.status}.`);
      await onRefreshInbox();
    } catch (error) {
      const clientError = toClientError(
        error,
        "Unable to record staff decision."
      );
      setDecisionError(clientError);
      if (clientError.status === 409) {
        await onRefreshRequest(request.id);
      }
    } finally {
      setIsSubmittingDecision(false);
    }
  }

  return (
    <article
      aria-label={`Guest Request #${request.id} details`}
      className="flex flex-col gap-4 rounded-sr border border-sr-border bg-sr-surface p-5"
    >
      <div className="flex flex-col gap-2 border-b border-sr-border pb-4">
        <button
          type="button"
          onClick={onClose}
          className="inline-flex min-h-touch w-fit items-center rounded-sr px-2 py-1 text-sm font-semibold text-sr-primary hover:bg-sr-muted"
        >
          ← Back to Requests
        </button>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="sr-tabular font-headline text-xl font-semibold text-sr-ink">
            Request #{request.id} · Room {roomNumber}
          </h2>
          <StatusBadge status={request.status} />
        </div>

        <p className="sr-tabular text-xs text-sr-subtle">
          Received {formatUtcTimestamp(request.created_at)}
        </p>
      </div>

      {successMessage ? (
        <div
          role="status"
          className="rounded-sr border border-sr-ready-border bg-sr-ready-bg p-3 text-sm font-medium text-sr-ready-text"
        >
          {successMessage}
        </div>
      ) : null}

      <section
        aria-labelledby={`original-message-${request.id}`}
        className="flex flex-col gap-2 rounded-sr border border-sr-border bg-sr-muted p-4"
      >
        <p
          id={`original-message-${request.id}`}
          className="text-xs font-semibold uppercase tracking-wide text-sr-subtle"
        >
          Original Guest Message
        </p>
        <blockquote className="whitespace-pre-wrap text-base leading-relaxed text-sr-ink">
          {request.original_text}
        </blockquote>
      </section>

      <GuestRequestInterpretationSection
        request={request}
        isInterpreting={isInterpreting}
        isBusy={isBusy}
        interpretError={interpretError}
        onInterpret={() => void handleInterpret()}
      />

      <GuestRequestDecisionSection
        request={request}
        isSubmitting={isSubmittingDecision}
        isBusy={isBusy}
        decisionError={decisionError}
        onSubmitDecision={handleDecision}
      />
    </article>
  );
}
