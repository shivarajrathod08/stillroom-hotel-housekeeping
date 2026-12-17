import { EmptyState } from "../../components/ui/EmptyState";
import { StatusBadge } from "../../components/ui/StatusBadge";

export function RoomsFoundationPage() {
  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-headline text-2xl font-semibold tracking-tight text-sr-ink">
            Housekeeping Board
          </h1>
          <p className="mt-1 text-sm text-sr-subtle">
            Operational room board workspace foundation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status="OCCUPIED" />
          <StatusBadge status="DIRTY" />
          <StatusBadge status="READY" />
        </div>
      </div>

      <EmptyState
        title="Housekeeping board ready for Milestone 14"
        description="Room groupings, checkout actions, cleaner assignment, and task completion views will connect to the backend API in the next milestones."
      />
    </section>
  );
}
