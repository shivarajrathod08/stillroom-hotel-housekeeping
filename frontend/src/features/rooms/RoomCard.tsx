import { StatusBadge } from "../../components/ui/StatusBadge";
import type { BoardRoomSummary } from "../../types/api";

export interface RoomCardProps {
  room: BoardRoomSummary;
}

export function RoomCard({ room }: RoomCardProps) {
  return (
    <article className="rounded-sr border border-sr-border bg-sr-surface p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="sr-tabular font-headline text-lg font-semibold tracking-tight text-sr-ink">
            Room {room.room_number}
          </h3>
          {room.arrival_date ? (
            <p className="mt-1 inline-flex items-center rounded-sr border border-sr-dirty-border bg-sr-dirty-bg px-2 py-0.5 text-xs font-medium text-sr-dirty-text">
              Arrival: {room.arrival_date}
            </p>
          ) : null}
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
              <span className="font-medium text-sr-dirty-text">Unassigned</span>
            )}
          </p>
        </div>
      ) : (
        <p className="mt-3 text-xs text-sr-subtle">No active cleaning task</p>
      )}
    </article>
  );
}
