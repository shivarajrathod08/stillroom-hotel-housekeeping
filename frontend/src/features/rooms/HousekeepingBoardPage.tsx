import { useMemo, useState } from "react";
import { EmptyState } from "../../components/ui/EmptyState";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { SkeletonCard } from "../../components/ui/SkeletonCard";
import type { BoardLoader } from "../../services/boardService";
import type {
  CheckoutResponse,
  Cleaner,
  CleaningTask,
  CreateCleaningTaskPayload,
  RoomStatus,
  TaskCompletionResponse,
} from "../../types/api";
import { BoardControls } from "./BoardControls";
import {
  BOARD_STATUS_ORDER,
  countRoomsByStatus,
  filterBoardRooms,
  groupRoomsByStatus,
  type BoardStatusFilter,
} from "./boardFilters";
import { RoomCard } from "./RoomCard";
import { RoomDetailsPanel } from "./RoomDetailsPanel";
import { useBoard } from "./useBoard";

export interface HousekeepingBoardPageProps {
  loadBoard?: BoardLoader;
  onCheckoutRoom?: (roomId: number) => Promise<CheckoutResponse>;
  onCreateTask?: (payload: CreateCleaningTaskPayload) => Promise<CleaningTask>;
  onLoadCleaners?: (signal?: AbortSignal) => Promise<Cleaner[]>;
  onAssignCleaner?: (taskId: number, cleanerId: number) => Promise<CleaningTask>;
  onCompleteTask?: (taskId: number) => Promise<TaskCompletionResponse>;
}

const SECTION_META: Record<
  RoomStatus,
  { heading: string; emptyMessage: string; accentClass: string }
> = {
  DIRTY: {
    heading: "Dirty",
    emptyMessage: "No dirty rooms right now.",
    accentClass: "border-t-2 border-t-sr-dirty-text",
  },
  OCCUPIED: {
    heading: "Occupied",
    emptyMessage: "No occupied rooms right now.",
    accentClass: "border-t-2 border-t-sr-occupied-text",
  },
  READY: {
    heading: "Ready",
    emptyMessage: "No ready rooms right now.",
    accentClass: "border-t-2 border-t-sr-ready-text",
  },
};

export function HousekeepingBoardPage({
  loadBoard,
  onCheckoutRoom,
  onCreateTask,
  onLoadCleaners,
  onAssignCleaner,
  onCompleteTask,
}: HousekeepingBoardPageProps) {
  const { status, rooms, error, isRefreshing, refresh } = useBoard(loadBoard);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<BoardStatusFilter>("ALL");
  const [selectedRoomId, setSelectedRoomId] = useState<number | null>(null);

  const roomsMatchingSearch = useMemo(
    () =>
      filterBoardRooms(rooms, {
        searchQuery,
        statusFilter: "ALL",
      }),
    [rooms, searchQuery]
  );

  const counts = useMemo(
    () => countRoomsByStatus(roomsMatchingSearch),
    [roomsMatchingSearch]
  );

  const filteredRooms = useMemo(
    () =>
      filterBoardRooms(rooms, {
        searchQuery,
        statusFilter,
      }),
    [rooms, searchQuery, statusFilter]
  );

  const groupedRooms = useMemo(
    () => groupRoomsByStatus(filteredRooms),
    [filteredRooms]
  );

  const selectedRoom = useMemo(
    () => rooms.find((room) => room.id === selectedRoomId) ?? null,
    [rooms, selectedRoomId]
  );

  const hasActiveFilters = searchQuery.trim() !== "" || statusFilter !== "ALL";
  const visibleStatuses: readonly RoomStatus[] =
    statusFilter === "ALL" ? BOARD_STATUS_ORDER : [statusFilter];

  function resetFilters() {
    setSearchQuery("");
    setStatusFilter("ALL");
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="font-headline text-2xl font-semibold tracking-tight text-sr-ink">
          Housekeeping Board
        </h1>
        <p className="text-sm text-sr-subtle">
          Live operational view of room status and active cleaning tasks.
        </p>
      </div>

      <div className="flex flex-col gap-6 lg:flex-row lg:items-start">
        <div
          className={
            selectedRoomId !== null
              ? "hidden flex-col gap-6 lg:flex lg:min-w-0 lg:flex-1"
              : "flex w-full flex-col gap-6"
          }
        >
          <BoardControls
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            statusFilter={statusFilter}
            onStatusFilterChange={setStatusFilter}
            counts={counts}
            hasActiveFilters={hasActiveFilters && filteredRooms.length > 0}
            onResetFilters={resetFilters}
            onRefresh={() => void refresh()}
            isRefreshing={isRefreshing}
            isInitialLoading={status === "loading"}
          />

          {status === "loading" ? (
            <div
              role="status"
              aria-busy="true"
              aria-label="Loading housekeeping board"
              className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3"
            >
              <span className="sr-only">Loading housekeeping board</span>
              <SkeletonCard label="Loading dirty rooms" lines={3} />
              <SkeletonCard label="Loading occupied rooms" lines={3} />
              <SkeletonCard label="Loading ready rooms" lines={3} />
            </div>
          ) : null}

          {status === "error" && error ? (
            <ErrorBanner
              tone={
                error.isTimeout || error.isNetworkError ? "warning" : "error"
              }
              title="Unable to load housekeeping board"
              message={error.message}
              code={error.code}
              onRetry={() => void refresh()}
              retrying={isRefreshing}
            />
          ) : null}

          {status === "ready" && rooms.length === 0 ? (
            <EmptyState
              title="No rooms available"
              description="No rooms are currently registered in Stillroom."
              actionLabel="Refresh"
              onAction={() => void refresh()}
            />
          ) : null}

          {status === "ready" &&
          rooms.length > 0 &&
          filteredRooms.length === 0 ? (
            <EmptyState
              title="No matching rooms"
              description="No rooms match your current search or status filter."
              actionLabel="Reset filters"
              onAction={resetFilters}
            />
          ) : null}

          {status === "ready" && filteredRooms.length > 0 ? (
            <div
              className={
                selectedRoomId === null
                  ? "grid grid-cols-1 items-start gap-6 md:grid-cols-2 lg:grid-cols-3"
                  : "grid grid-cols-1 items-start gap-6 md:grid-cols-2 xl:grid-cols-3"
              }
            >
              {visibleStatuses.map((roomStatus) => {
                const sectionRooms = groupedRooms[roomStatus];
                const meta = SECTION_META[roomStatus];
                const headingId = `board-section-${roomStatus.toLowerCase()}`;

                return (
                  <section
                    key={roomStatus}
                    aria-labelledby={headingId}
                    className={`flex flex-col gap-3 rounded-sr border border-sr-border bg-sr-muted/40 p-4 ${meta.accentClass}`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <h2
                        id={headingId}
                        className="sr-tabular font-headline text-sm font-semibold uppercase tracking-wide text-sr-ink"
                      >
                        {meta.heading} ({sectionRooms.length})
                      </h2>
                    </div>

                    {sectionRooms.length === 0 ? (
                      <p className="rounded-sr border border-sr-border bg-sr-surface p-4 text-sm text-sr-subtle">
                        {meta.emptyMessage}
                      </p>
                    ) : (
                      <div className="flex flex-col gap-3">
                        {sectionRooms.map((room) => (
                          <RoomCard
                            key={room.id}
                            room={room}
                            isSelected={room.id === selectedRoomId}
                            onSelect={setSelectedRoomId}
                          />
                        ))}
                      </div>
                    )}
                  </section>
                );
              })}
            </div>
          ) : null}
        </div>

        {selectedRoomId !== null ? (
          <aside className="w-full lg:sticky lg:top-20 lg:w-[380px] lg:shrink-0">
            {selectedRoom ? (
              <RoomDetailsPanel
                room={selectedRoom}
                onClose={() => setSelectedRoomId(null)}
                onRefreshBoard={refresh}
                onCheckoutRoom={onCheckoutRoom}
                onCreateTask={onCreateTask}
                onLoadCleaners={onLoadCleaners}
                onAssignCleaner={onAssignCleaner}
                onCompleteTask={onCompleteTask}
              />
            ) : status === "ready" ? (
              <EmptyState
                title="Selected room unavailable"
                description="This room is no longer present on the housekeeping board."
                actionLabel="Back to Board"
                onAction={() => setSelectedRoomId(null)}
              />
            ) : null}
          </aside>
        ) : null}
      </div>
    </div>
  );
}
