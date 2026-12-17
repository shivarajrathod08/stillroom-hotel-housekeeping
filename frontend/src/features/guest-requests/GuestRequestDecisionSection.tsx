import { useEffect, useState } from "react";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { FormField } from "../../components/ui/FormField";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { formatUtcTimestamp } from "../../lib/formatters";
import type { ApiClientError } from "../../services/apiClient";
import type {
  GuestRequest,
  GuestRequestDecisionPayload,
} from "../../types/api";

export const MAX_CLARIFICATION_QUESTION_LENGTH = 500;
export const MAX_STAFF_NOTES_LENGTH = 1000;

export interface GuestRequestDecisionSectionProps {
  request: GuestRequest;
  isSubmitting: boolean;
  isBusy: boolean;
  decisionError: ApiClientError | null;
  onSubmitDecision: (payload: GuestRequestDecisionPayload) => Promise<void>;
}

type PendingModalDecision = "APPROVE" | "REJECT" | null;

export function GuestRequestDecisionSection({
  request,
  isSubmitting,
  isBusy,
  decisionError,
  onSubmitDecision,
}: GuestRequestDecisionSectionProps) {
  const [staffNotes, setStaffNotes] = useState(request.staff_notes ?? "");
  const [clarificationMode, setClarificationMode] = useState(false);
  const [clarificationQuestion, setClarificationQuestion] = useState("");
  const [questionError, setQuestionError] = useState<string | null>(null);
  const [notesError, setNotesError] = useState<string | null>(null);
  const [pendingModal, setPendingModal] = useState<PendingModalDecision>(null);

  useEffect(() => {
    setStaffNotes(request.staff_notes ?? "");
    setClarificationMode(false);
    setClarificationQuestion("");
    setQuestionError(null);
    setNotesError(null);
    setPendingModal(null);
  }, [request.id, request.status, request.staff_notes]);

  const canDecide =
    request.status === "PENDING_REVIEW" ||
    request.status === "NEEDS_CLARIFICATION";
  const canRequestClarification = request.status === "PENDING_REVIEW";

  function validateNotes(): string | null {
    if (staffNotes.length > MAX_STAFF_NOTES_LENGTH) {
      return `Staff notes must be at most ${MAX_STAFF_NOTES_LENGTH} characters.`;
    }
    return null;
  }

  function normalizedNotes(): string | null {
    const trimmed = staffNotes.trim();
    return trimmed.length > 0 ? trimmed : null;
  }

  function openDecisionConfirmation(decision: "APPROVE" | "REJECT") {
    const nextNotesError = validateNotes();
    setNotesError(nextNotesError);
    if (nextNotesError) {
      return;
    }
    setPendingModal(decision);
  }

  async function handleConfirmModalDecision() {
    if (!pendingModal || isSubmitting || isBusy) {
      return;
    }
    const decision = pendingModal;
    await onSubmitDecision({
      decision,
      clarification_question: null,
      staff_notes: normalizedNotes(),
    });
    setPendingModal(null);
  }

  async function handleSubmitClarification() {
    if (isSubmitting || isBusy) {
      return;
    }
    const trimmedQuestion = clarificationQuestion.trim();
    const nextNotesError = validateNotes();
    let nextQuestionError: string | null = null;
    if (trimmedQuestion.length === 0) {
      nextQuestionError =
        "Clarification question is required for NEEDS_CLARIFICATION.";
    } else if (trimmedQuestion.length > MAX_CLARIFICATION_QUESTION_LENGTH) {
      nextQuestionError = `Clarification question must be at most ${MAX_CLARIFICATION_QUESTION_LENGTH} characters.`;
    }

    setNotesError(nextNotesError);
    setQuestionError(nextQuestionError);
    if (nextNotesError || nextQuestionError) {
      return;
    }

    await onSubmitDecision({
      decision: "NEEDS_CLARIFICATION",
      clarification_question: trimmedQuestion,
      staff_notes: normalizedNotes(),
    });
  }

  if (!canDecide) {
    return (
      <section
        aria-labelledby="recorded-decision-heading"
        className="flex flex-col gap-3 rounded-sr border border-sr-border bg-sr-surface p-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3
            id="recorded-decision-heading"
            className="font-headline text-sm font-semibold uppercase tracking-wide text-sr-ink"
          >
            Recorded Staff Decision
          </h3>
          <StatusBadge status={request.status} />
        </div>

        <dl className="flex flex-col gap-2 text-sm">
          {request.review_decision ? (
            <div className="flex justify-between gap-3">
              <dt className="text-sr-subtle">Decision</dt>
              <dd className="font-semibold text-sr-ink">
                {request.review_decision}
              </dd>
            </div>
          ) : null}
          {request.clarification_question ? (
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-sr-subtle">
                Clarification Question
              </dt>
              <dd className="mt-1 text-sr-ink">
                {request.clarification_question}
              </dd>
            </div>
          ) : null}
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-sr-subtle">
              Staff Notes
            </dt>
            <dd className="mt-1 text-sr-ink">
              {request.staff_notes ?? "None"}
            </dd>
          </div>
          {request.reviewed_at ? (
            <div className="flex justify-between gap-3 border-t border-sr-border pt-2 text-xs text-sr-subtle">
              <dt>Reviewed At</dt>
              <dd className="sr-tabular">
                {formatUtcTimestamp(request.reviewed_at)}
              </dd>
            </div>
          ) : null}
        </dl>

        <p className="text-xs text-sr-subtle">
          Final decision recorded. No further review transitions permitted.
        </p>
      </section>
    );
  }

  return (
    <section
      aria-labelledby="staff-decision-heading"
      className="flex flex-col gap-4 rounded-sr border border-sr-border bg-sr-surface p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3
          id="staff-decision-heading"
          className="font-headline text-sm font-semibold uppercase tracking-wide text-sr-ink"
        >
          Staff Decision
        </h3>
        <StatusBadge status={request.status} />
      </div>

      {request.status === "NEEDS_CLARIFICATION" &&
      request.clarification_question ? (
        <div className="rounded-sr border border-sr-dirty-border bg-sr-dirty-bg p-3 text-sm text-sr-dirty-text">
          <p className="text-xs font-semibold uppercase tracking-wide">
            Open Clarification Question
          </p>
          <p className="mt-1 font-medium">{request.clarification_question}</p>
        </div>
      ) : null}

      {decisionError ? (
        <ErrorBanner
          tone={
            decisionError.isTimeout || decisionError.isNetworkError
              ? "warning"
              : "error"
          }
          title="Unable to record decision"
          message={decisionError.message}
          code={decisionError.code}
        />
      ) : null}

      <p className="text-xs text-sr-subtle">
        Recording a decision updates the guest request status only. It does not
        execute housekeeping tasks automatically.
      </p>

      <FormField
        id={`staff-notes-${request.id}`}
        label="Staff Notes (Optional)"
        hint={`${staffNotes.length} / ${MAX_STAFF_NOTES_LENGTH}`}
        error={notesError}
      >
        {(controlProps) => (
          <textarea
            {...controlProps}
            rows={2}
            value={staffNotes}
            disabled={isSubmitting || isBusy}
            onChange={(event) => {
              setStaffNotes(event.target.value);
              if (notesError) {
                setNotesError(null);
              }
            }}
            placeholder="Optional internal note for shift handoff..."
            className={`w-full rounded-sr border bg-sr-canvas px-3.5 py-2 text-sm text-sr-ink placeholder:text-sr-subtle ${
              notesError ? "border-sr-error-text" : "border-sr-border"
            }`}
          />
        )}
      </FormField>

      {clarificationMode && canRequestClarification ? (
        <div className="flex flex-col gap-3 rounded-sr border border-sr-dirty-border bg-sr-dirty-bg/40 p-3">
          <FormField
            id={`clarification-question-${request.id}`}
            label="Clarification Question"
            required
            hint={`${clarificationQuestion.trim().length} / ${MAX_CLARIFICATION_QUESTION_LENGTH}`}
            error={questionError}
          >
            {(controlProps) => (
              <textarea
                {...controlProps}
                rows={3}
                value={clarificationQuestion}
                disabled={isSubmitting || isBusy}
                onChange={(event) => {
                  setClarificationQuestion(event.target.value);
                  if (questionError) {
                    setQuestionError(null);
                  }
                }}
                placeholder="Ask what needs clarification (max 500 characters)..."
                className={`w-full rounded-sr border bg-sr-surface px-3.5 py-2 text-sm text-sr-ink placeholder:text-sr-subtle ${
                  questionError ? "border-sr-error-text" : "border-sr-border"
                }`}
              />
            )}
          </FormField>

          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button
              variant="secondary"
              disabled={isSubmitting || isBusy}
              onClick={() => {
                setClarificationMode(false);
                setQuestionError(null);
              }}
            >
              Cancel Clarification
            </Button>
            <Button
              variant="primary"
              loading={isSubmitting}
              loadingLabel="Submitting..."
              disabled={isBusy}
              onClick={() => void handleSubmitClarification()}
            >
              Submit Clarification Request
            </Button>
          </div>
        </div>
      ) : null}

      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
        <Button
          variant="primary"
          size="lg"
          disabled={isBusy || isSubmitting}
          loading={isSubmitting && pendingModal === null && !clarificationMode}
          loadingLabel="Submitting..."
          onClick={() => openDecisionConfirmation("APPROVE")}
          className="flex-1"
        >
          Approve
        </Button>
        <Button
          variant="danger"
          size="lg"
          disabled={isBusy || isSubmitting}
          onClick={() => openDecisionConfirmation("REJECT")}
          className="flex-1"
        >
          Reject
        </Button>
        {canRequestClarification && !clarificationMode ? (
          <Button
            variant="secondary"
            size="lg"
            disabled={isBusy || isSubmitting}
            onClick={() => setClarificationMode(true)}
            className="flex-1"
          >
            Needs Clarification
          </Button>
        ) : null}
      </div>

      <ConfirmDialog
        open={pendingModal === "APPROVE"}
        title="Confirm Approval"
        description={`Approve Guest Request #${request.id}? Approved requests become terminal and cannot be modified afterward.`}
        confirmLabel="Confirm Approval"
        confirmingLabel="Submitting..."
        confirming={isSubmitting}
        onConfirm={() => void handleConfirmModalDecision()}
        onCancel={() => setPendingModal(null)}
      />

      <ConfirmDialog
        open={pendingModal === "REJECT"}
        title="Confirm Rejection"
        description={`Reject Guest Request #${request.id}? Rejected requests become terminal and cannot be modified afterward.`}
        confirmLabel="Confirm Rejection"
        confirmingLabel="Submitting..."
        confirmVariant="danger"
        confirming={isSubmitting}
        onConfirm={() => void handleConfirmModalDecision()}
        onCancel={() => setPendingModal(null)}
      />
    </section>
  );
}
