import { EmptyState } from "../../components/ui/EmptyState";
import { StatusBadge } from "../../components/ui/StatusBadge";

export function GuestRequestsFoundationPage() {
  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-headline text-2xl font-semibold tracking-tight text-sr-ink">
            Guest Requests
          </h1>
          <p className="mt-1 text-sm text-sr-subtle">
            Guest request triage and staff review workspace foundation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status="PENDING_REVIEW" />
          <StatusBadge status="NEEDS_CLARIFICATION" />
          <StatusBadge status="APPROVED" />
          <StatusBadge status="REJECTED" />
        </div>
      </div>

      <EmptyState
        title="Guest request workflow ready for Milestone 16"
        description="Guest request submission, AI interpretation review, and structured staff decision controls will be built in Milestone 16."
      />
    </section>
  );
}
