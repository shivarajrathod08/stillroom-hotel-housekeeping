import { StatusBadge } from "../../components/ui/StatusBadge";
import type { BoardRoomSummary } from "../../types/api";
import { ArrivalPriorityBadge } from "./ArrivalPriorityBadge";

export interface RoomCardProps {
  room: BoardRoomSummary;
  isSelected?: boolean;
  onSelect?: (roomId: number) => void;
}

export function RoomCard({
  room,
  isSelected = false,
  onSelect,
}: RoomCardProps) {
  return (
    <article
      className={`rounded-sr border bg-sr-surface transition-colors ${
        isSelected
          ? "border-sr-primary ring-1 ring-sr-primary"
          : "border-sr-border hover:border-sr-subtle"
      }`}
    >
      <button
        type="button"
        aria-label={`Inspect Room ${room.room_number}`}
        aria-pressed={isSelected}
        onClick={() => onSelect?.(room.id)}
        className="w-full min-h-touch rounded-sr p-4 text-left"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-col items-start gap-1.5">
            <h3 className="sr-tabular font-headline text-lg font-semibold tracking-tight text-sr-ink">
              Room {room.room_number}
            </h3>
            <div className="flex flex-wrap items-center gap-1.5">
              <ArrivalPriorityBadge
                status={room.status}
                priority={room.arrival_priority}
              />
              {room.arrival_date ? (
                <p className="inline-flex items-center rounded-sr border border-sr-border bg-sr-muted/70 px-2 py-0.5 text-xs font-medium text-sr-ink">
                  Arrival: {room.arrival_date}
                </p>
              ) : null}
            </div>
          </div>
          <StatusBadge status={room.status} className="shrink-0" />
        </div>

        {room.active_task ? (
          <div className="mt-3 rounded-sr border border-sr-border bg-sr-muted/60 p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold tracking-wide text-sr-ink">
                {room.active_task.task_type}
              </span>
              <StatusBadge status={room.active_task.status} />
            </div>
            <p className="mt-2 text-xs text-sr-subtle">
              Cleaner:{" "}
              {room.active_task.cleaner ? (
                <span className="font-semibold text-sr-ink">
                  {room.active_task.cleaner.name}
                </span>
              ) : (
                <span className="font-medium text-sr-dirty-text">
                  Unassigned
                </span>
              )}
            </p>
          </div>
        ) : (
          <p className="mt-3 text-xs text-sr-subtle">No active cleaning task</p>
        )}

        <div className="mt-3 flex items-center justify-end text-xs font-semibold text-sr-primary">
          <span>{isSelected ? "Selected ›" : "View details ›"}</span>
        </div>
      </button>
    </article>
  );
}
