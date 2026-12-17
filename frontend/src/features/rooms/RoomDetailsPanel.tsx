import { useCallback, useEffect, useState } from "react";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { SkeletonCard } from "../../components/ui/SkeletonCard";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { ApiClientError } from "../../services/apiClient";
import { fetchActiveCleaners } from "../../services/cleanerService";
import { checkoutRoom } from "../../services/roomService";
import { assignCleaner, completeTask } from "../../services/taskService";
import type {
  BoardRoomSummary,
  CheckoutResponse,
  Cleaner,
  CleaningTask,
  TaskCompletionResponse,
} from "../../types/api";

export interface RoomDetailsPanelProps {
  room: BoardRoomSummary;
  onClose: () => void;
  onRefreshBoard: () => Promise<void> | void;
  onCheckoutRoom?: (roomId: number) => Promise<CheckoutResponse>;
  onLoadCleaners?: (signal?: AbortSignal) => Promise<Cleaner[]>;
  onAssignCleaner?: (taskId: number, cleanerId: number) => Promise<CleaningTask>;
  onCompleteTask?: (taskId: number) => Promise<TaskCompletionResponse>;
}

type PendingConfirmation = "checkout" | "complete" | null;

function toClientError(error: unknown, fallbackMessage: string): ApiClientError {
  if (error instanceof ApiClientError) {
    return error;
  }
  return new ApiClientError({
    status: null,
    code: "UNKNOWN_ERROR",
    message: fallbackMessage,
  });
}

export function RoomDetailsPanel({
  room,
  onClose,
  onRefreshBoard,
  onCheckoutRoom = checkoutRoom,
  onLoadCleaners = fetchActiveCleaners,
  onAssignCleaner = assignCleaner,
  onCompleteTask = completeTask,
}: RoomDetailsPanelProps) {
  const [confirmation, setConfirmation] = useState<PendingConfirmation>(null);
  const [isCheckingOut, setIsCheckingOut] = useState(false);
  const [isAssigning, setIsAssigning] = useState(false);
  const [isCompleting, setIsCompleting] = useState(false);
  const [selectedCleanerId, setSelectedCleanerId] = useState<number | null>(
    null
  );
  const [cleaners, setCleaners] = useState<Cleaner[]>([]);
  const [cleanersStatus, setCleanersStatus] = useState<
    "idle" | "loading" | "ready" | "error"
  >("idle");
  const [cleanersError, setCleanersError] = useState<ApiClientError | null>(
    null
  );
  const [actionError, setActionError] = useState<ApiClientError | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const needsCleanerAssignment =
    room.active_task !== null &&
    room.active_task.status === "PENDING" &&
    room.active_task.cleaner === null;

  const canCompleteTask =
    room.status === "DIRTY" &&
    room.active_task !== null &&
    room.active_task.status === "PENDING" &&
    room.active_task.cleaner !== null;

  const isMutating = isCheckingOut || isAssigning || isCompleting;

  useEffect(() => {
    setConfirmation(null);
    setSelectedCleanerId(null);
    setActionError(null);
    setSuccessMessage(null);
  }, [room.id]);

  const loadAvailableCleaners = useCallback(
    async (signal?: AbortSignal) => {
      setCleanersStatus("loading");
      setCleanersError(null);
      try {
        const result = await onLoadCleaners(signal);
        if (signal?.aborted) {
          return;
        }
        setCleaners(result.filter((cleaner) => cleaner.active));
        setCleanersStatus("ready");
      } catch (error) {
        if (signal?.aborted) {
          return;
        }
        setCleanersError(
          toClientError(error, "Unable to load active cleaners right now.")
        );
        setCleanersStatus("error");
      }
    },
    [onLoadCleaners]
  );

  useEffect(() => {
    if (!needsCleanerAssignment) {
      setCleaners([]);
      setCleanersStatus("idle");
      setCleanersError(null);
      return;
    }
    const controller = new AbortController();
    void loadAvailableCleaners(controller.signal);
    return () => controller.abort();
  }, [room.id, needsCleanerAssignment, room.active_task?.id, loadAvailableCleaners]);

  async function handleConfirmCheckout() {
    if (isCheckingOut || isMutating) {
      return;
    }
    setActionError(null);
    setSuccessMessage(null);
    setIsCheckingOut(true);
    try {
      const response = await onCheckoutRoom(room.id);
      setConfirmation(null);
      setSuccessMessage(
        `Room ${response.room.room_number} checked out. Task #${response.task.id} created.`
      );
      await onRefreshBoard();
    } catch (error) {
      setConfirmation(null);
      setActionError(
        toClientError(error, "Unable to complete guest checkout.")
      );
    } finally {
      setIsCheckingOut(false);
    }
  }

  async function handleAssignCleaner() {
    if (!room.active_task || selectedCleanerId === null || isAssigning || isMutating) {
      return;
    }
    const chosenCleaner = cleaners.find(
      (cleaner) => cleaner.id === selectedCleanerId
    );
    setActionError(null);
    setSuccessMessage(null);
    setIsAssigning(true);
    try {
      await onAssignCleaner(room.active_task.id, selectedCleanerId);
      setSuccessMessage(
        `Assigned ${chosenCleaner?.name ?? "cleaner"} to Room ${room.room_number}.`
      );
      setSelectedCleanerId(null);
      await onRefreshBoard();
    } catch (error) {
      setActionError(toClientError(error, "Unable to assign cleaner."));
    } finally {
      setIsAssigning(false);
    }
  }

  async function handleConfirmCompleteTask() {
    if (!room.active_task || isCompleting || isMutating) {
      return;
    }
    setActionError(null);
    setSuccessMessage(null);
    setIsCompleting(true);
    try {
      const response = await onCompleteTask(room.active_task.id);
      setConfirmation(null);
      setSuccessMessage(
        `Room ${response.room.room_number} cleaning completed. Room is now READY.`
      );
      await onRefreshBoard();
    } catch (error) {
      setConfirmation(null);
      setActionError(
        toClientError(error, "Unable to complete the cleaning task.")
      );
    } finally {
      setIsCompleting(false);
    }
  }

  return (
    <section
      aria-label={`Room ${room.room_number} details`}
      className="flex flex-col gap-4 rounded-sr border border-sr-border bg-sr-surface p-5"
    >
      <div className="flex items-center justify-between gap-3 border-b border-sr-border pb-4">
        <div className="flex flex-col gap-1">
          <button
            type="button"
            onClick={onClose}
            className="inline-flex min-h-touch w-fit items-center rounded-sr px-2 py-1 text-sm font-semibold text-sr-primary hover:bg-sr-muted"
          >
            ← Back to Board
          </button>
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="sr-tabular font-headline text-xl font-semibold text-sr-ink">
              Room {room.room_number}
            </h2>
            <StatusBadge status={room.status} />
          </div>
          {room.arrival_date ? (
            <p className="mt-1 inline-flex w-fit items-center rounded-sr border border-sr-dirty-border bg-sr-dirty-bg px-2.5 py-1 text-xs font-medium text-sr-dirty-text">
              Arrival: {room.arrival_date}
            </p>
          ) : null}
        </div>
      </div>

      {successMessage ? (
        <div
          role="status"
          className="rounded-sr border border-sr-ready-border bg-sr-ready-bg p-3 text-sm font-medium text-sr-ready-text"
        >
          {successMessage}
        </div>
      ) : null}

      {actionError ? (
        <ErrorBanner
          tone={
            actionError.isTimeout || actionError.isNetworkError
              ? "warning"
              : "error"
          }
          title="Action could not be completed"
          message={actionError.message}
          code={actionError.code}
        />
      ) : null}

      {room.status === "OCCUPIED" ? (
        <div className="flex flex-col gap-3 rounded-sr border border-sr-border bg-sr-canvas p-4">
          <h3 className="font-headline text-sm font-semibold uppercase tracking-wide text-sr-ink">
            Room Actions
          </h3>
          <p className="text-sm text-sr-subtle">
            Checking out this occupied room marks it dirty and creates one
            pending cleaning task.
          </p>
          <Button
            variant="primary"
            size="lg"
            disabled={isMutating}
            onClick={() => setConfirmation("checkout")}
            className="w-full"
          >
            Check Out Guest
          </Button>
        </div>
      ) : null}

      <div className="flex flex-col gap-3 rounded-sr border border-sr-border bg-sr-canvas p-4">
        <h3 className="font-headline text-sm font-semibold uppercase tracking-wide text-sr-ink">
          Cleaning Task
        </h3>

        {room.active_task === null ? (
          <p className="text-sm text-sr-subtle">No active cleaning task</p>
        ) : (
          <div className="flex flex-col gap-4">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-sr border border-sr-border bg-sr-surface p-3">
              <div className="flex flex-col gap-1">
                <span className="text-xs font-semibold tracking-wide text-sr-ink">
                  {room.active_task.task_type}
                </span>
                <span className="text-xs text-sr-subtle">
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
                </span>
              </div>
              <StatusBadge status={room.active_task.status} />
            </div>

            {needsCleanerAssignment ? (
              <div className="flex flex-col gap-3">
                <h4 className="text-sm font-semibold text-sr-ink">
                  Assign Active Cleaner
                </h4>

                {cleanersStatus === "loading" ? (
                  <SkeletonCard label="Loading active cleaners" lines={3} />
                ) : null}

                {cleanersStatus === "error" && cleanersError ? (
                  <ErrorBanner
                    tone={
                      cleanersError.isTimeout || cleanersError.isNetworkError
                        ? "warning"
                        : "error"
                    }
                    title="Unable to load cleaners"
                    message={cleanersError.message}
                    code={cleanersError.code}
                    onRetry={() => void loadAvailableCleaners()}
                  />
                ) : null}

                {cleanersStatus === "ready" && cleaners.length === 0 ? (
                  <EmptyState
                    title="No active cleaners available"
                    description="Activate a cleaner profile before assigning this task."
                  />
                ) : null}

                {cleanersStatus === "ready" && cleaners.length > 0 ? (
                  <>
                    <div
                      role="radiogroup"
                      aria-label="Select active cleaner"
                      className="flex flex-col gap-2"
                    >
                      {cleaners.map((cleaner) => {
                        const isSelected = selectedCleanerId === cleaner.id;
                        return (
                          <label
                            key={cleaner.id}
                            className={`flex min-h-touch cursor-pointer items-center justify-between gap-3 rounded-sr border px-3.5 py-2.5 text-sm font-medium transition-colors ${
                              isSelected
                                ? "border-sr-primary bg-sr-occupied-bg text-sr-ink"
                                : "border-sr-border bg-sr-surface text-sr-ink hover:bg-sr-muted"
                            }`}
                          >
                            <span className="flex items-center gap-3">
                              <input
                                type="radio"
                                name={`cleaner-select-${room.active_task?.id ?? 0}`}
                                value={cleaner.id}
                                aria-label={cleaner.name}
                                checked={isSelected}
                                onChange={() => setSelectedCleanerId(cleaner.id)}
                                className="h-4 w-4 accent-sr-primary"
                              />
                              <span>{cleaner.name}</span>
                            </span>
                            <span className="text-xs font-medium text-sr-ready-text">
                              Active
                            </span>
                          </label>
                        );
                      })}
                    </div>

                    <Button
                      variant="primary"
                      size="lg"
                      disabled={selectedCleanerId === null || isMutating}
                      loading={isAssigning}
                      loadingLabel="Assigning..."
                      onClick={() => void handleAssignCleaner()}
                      className="w-full"
                    >
                      Assign Cleaner
                    </Button>
                  </>
                ) : null}
              </div>
            ) : null}

            {room.active_task.status === "PENDING" ? (
              <div className="flex flex-col gap-2 border-t border-sr-border pt-3">
                <Button
                  variant="primary"
                  size="lg"
                  disabled={!canCompleteTask || isMutating}
                  onClick={() => setConfirmation("complete")}
                  className="w-full"
                >
                  Mark Cleaning Completed
                </Button>
                {room.active_task.cleaner === null ? (
                  <p className="text-xs text-sr-subtle">
                    Assign an active cleaner before completing this task.
                  </p>
                ) : null}
              </div>
            ) : null}
          </div>
        )}
      </div>

      <ConfirmDialog
        open={confirmation === "checkout"}
        title={`Confirm Guest Checkout — Room ${room.room_number}`}
        description={`Checking out Room ${room.room_number} changes its status to DIRTY and creates one PENDING cleaning task.`}
        confirmLabel="Confirm Checkout"
        confirmingLabel="Checking out..."
        confirming={isCheckingOut}
        onConfirm={() => void handleConfirmCheckout()}
        onCancel={() => setConfirmation(null)}
      />

      <ConfirmDialog
        open={confirmation === "complete"}
        title={`Complete Cleaning Task — Room ${room.room_number}`}
        description={`Confirm ${room.active_task?.cleaner?.name ?? "the assigned cleaner"} finished ${room.active_task?.task_type ?? "cleaning"} for Room ${room.room_number}. Room ${room.room_number} will become READY.`}
        confirmLabel="Complete Task"
        confirmingLabel="Completing..."
        confirming={isCompleting}
        onConfirm={() => void handleConfirmCompleteTask()}
        onCancel={() => setConfirmation(null)}
      />
    </section>
  );
}
