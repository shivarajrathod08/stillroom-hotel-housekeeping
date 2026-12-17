import type { ArrivalPriority, RoomStatus } from "../../types/api";

const PRIORITY_META: Record<
  ArrivalPriority,
  { label: string; className: string }
> = {
  ARRIVING_TODAY: {
    label: "Arriving today",
    className:
      "border-sr-error-border bg-sr-error-bg text-sr-error-text font-semibold",
  },
  UPCOMING_ARRIVAL: {
    label: "Upcoming arrival",
    className:
      "border-sr-dirty-border bg-sr-dirty-bg text-sr-dirty-text font-medium",
  },
  NO_SCHEDULED_ARRIVAL: {
    label: "No scheduled arrival",
    className:
      "border-sr-border bg-sr-muted text-sr-subtle font-medium",
  },
};

export interface ArrivalPriorityBadgeProps {
  status: RoomStatus;
  priority: ArrivalPriority | null;
}

export function ArrivalPriorityBadge({
  status,
  priority,
}: ArrivalPriorityBadgeProps) {
  if (status !== "DIRTY" || priority === null) {
    return null;
  }

  const meta = PRIORITY_META[priority];
  return (
    <span
      data-priority={priority}
      className={`inline-flex items-center rounded-sr border px-2 py-0.5 text-xs ${meta.className}`}
    >
      {meta.label}
    </span>
  );
}
