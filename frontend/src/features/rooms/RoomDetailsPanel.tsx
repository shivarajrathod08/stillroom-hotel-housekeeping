import { useCallback, useEffect, useState } from "react";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { FormField } from "../../components/ui/FormField";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { toClientError } from "../../lib/formatters";
import type { ApiClientError } from "../../services/apiClient";
import { fetchActiveCleaners } from "../../services/cleanerService";
import { checkoutRoom } from "../../services/roomService";
import {
  assignCleaner,
  completeTask,
  createCleaningTask,
} from "../../services/taskService";
import {
  TASK_TYPES,
  type BoardRoomSummary,
  type CheckoutResponse,
  type Cleaner,
  type CleaningTask,
  type CreateCleaningTaskPayload,
  type TaskCompletionResponse,
  type TaskType,
} from "../../types/api";
import { ArrivalPriorityBadge } from "./ArrivalPriorityBadge";
import { CleanerAssignmentSection } from "./CleanerAssignmentSection";

export interface RoomDetailsPanelProps {
  room: BoardRoomSummary;
  onClose: () => void;
  onRefreshBoard: () => Promise<void> | void;
  onCheckoutRoom?: (roomId: number) => Promise<CheckoutResponse>;
  onCreateTask?: (payload: CreateCleaningTaskPayload) => Promise<CleaningTask>;
  onLoadCleaners?: (signal?: AbortSignal) => Promise<Cleaner[]>;
  onAssignCleaner?: (taskId: number, cleanerId: number) => Promise<CleaningTask>;
  onCompleteTask?: (taskId: number) => Promise<TaskCompletionResponse>;
}

type PendingConfirmation = "checkout" | "complete" | null;

export function RoomDetailsPanel({
  room,
  onClose,
  onRefreshBoard,
  onCheckoutRoom = checkoutRoom,
  onCreateTask = createCleaningTask,
  onLoadCleaners = fetchActiveCleaners,
  onAssignCleaner = assignCleaner,
  onCompleteTask = completeTask,
}: RoomDetailsPanelProps) {
  const [confirmation, setConfirmation] = useState<PendingConfirmation>(null);
  const [isCheckingOut, setIsCheckingOut] = useState(false);
  const [isCreatingTask, setIsCreatingTask] = useState(false);
  const [isAssigning, setIsAssigning] = useState(false);
  const [isCompleting, setIsCompleting] = useState(false);
  const [selectedTaskType, setSelectedTaskType] =
    useState<TaskType>("CHECKOUT_CLEAN");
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

  const isMutating =
    isCheckingOut || isCreatingTask || isAssigning || isCompleting;

  useEffect(() => {
    setConfirmation(null);
    setSelectedTaskType("CHECKOUT_CLEAN");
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
  }, [
    room.id,
    needsCleanerAssignment,
    room.active_task?.id,
    loadAvailableCleaners,
  ]);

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

  async function handleCreateTask() {
    if (
      isCreatingTask ||
      isMutating ||
      room.status !== "DIRTY" ||
      room.active_task !== null
    ) {
      return;
    }
    setActionError(null);
    setSuccessMessage(null);
    setIsCreatingTask(true);
    try {
      const created = await onCreateTask({
        room_id: room.id,
        task_type: selectedTaskType,
      });
      setSuccessMessage(
        `Cleaning task #${created.id} created for Room ${room.room_number}.`
      );
      await onRefreshBoard();
    } catch (error) {
      const clientError = toClientError(
        error,
        "Unable to create a cleaning task."
      );
      setActionError(clientError);
      if (
        clientError.code === "ACTIVE_TASK_ALREADY_EXISTS" ||
        clientError.status === 409
      ) {
        await onRefreshBoard();
      }
    } finally {
      setIsCreatingTask(false);
    }
  }

  async function handleAssignCleaner() {
    if (
      !room.active_task ||
      selectedCleanerId === null ||
      isAssigning ||
      isMutating
    ) {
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
          {room.status === "DIRTY" || room.arrival_date ? (
            <div className="mt-1 flex flex-wrap items-center gap-1.5">
              <ArrivalPriorityBadge
                status={room.status}
                priority={room.arrival_priority}
              />
              {room.arrival_date ? (
                <p className="inline-flex w-fit items-center rounded-sr border border-sr-border bg-sr-muted/70 px-2.5 py-0.5 text-xs font-medium text-sr-ink">
                  Arrival: {room.arrival_date}
                </p>
              ) : null}
            </div>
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
          <div className="flex flex-col gap-3">
            <p className="text-sm text-sr-subtle">No active cleaning task</p>
            {room.status === "DIRTY" ? (
              <div className="flex flex-col gap-3 border-t border-sr-border pt-3">
                <FormField
                  id={`create-task-type-${room.id}`}
                  label="Task Type"
                >
                  {(controlProps) => (
                    <select
                      {...controlProps}
                      value={selectedTaskType}
                      disabled={isMutating}
                      onChange={(event) =>
                        setSelectedTaskType(event.target.value as TaskType)
                      }
                      className="min-h-touch w-full rounded-sr border border-sr-border bg-sr-surface px-3.5 py-2 text-sm text-sr-ink"
                    >
                      {TASK_TYPES.map((taskType) => (
                        <option key={taskType} value={taskType}>
                          {taskType}
                        </option>
                      ))}
                    </select>
                  )}
                </FormField>
                <Button
                  variant="primary"
                  size="lg"
                  disabled={isMutating}
                  loading={isCreatingTask}
                  loadingLabel="Creating Task..."
                  onClick={() => void handleCreateTask()}
                  className="w-full"
                >
                  Create Cleaning Task
                </Button>
              </div>
            ) : null}
          </div>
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
              <CleanerAssignmentSection
                taskId={room.active_task.id}
                cleaners={cleaners}
                cleanersStatus={cleanersStatus}
                cleanersError={cleanersError}
                selectedCleanerId={selectedCleanerId}
                isAssigning={isAssigning}
                isMutating={isMutating}
                onSelectCleaner={setSelectedCleanerId}
                onAssign={() => void handleAssignCleaner()}
                onRetryLoad={() => void loadAvailableCleaners()}
              />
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
