import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiClientError } from "../../services/apiClient";
import type {
  BoardRoomSummary,
  CheckoutResponse,
  Cleaner,
  CleaningTask,
  TaskCompletionResponse,
} from "../../types/api";
import { RoomDetailsPanel } from "./RoomDetailsPanel";

const ACTIVE_CLEANERS: Cleaner[] = [
  {
    id: 1,
    name: "Elena Navarro",
    active: true,
    created_at: "2027-01-10T08:00:00Z",
    updated_at: "2027-01-10T08:00:00Z",
  },
  {
    id: 2,
    name: "Inactive Staff",
    active: false,
    created_at: "2027-01-10T08:00:00Z",
    updated_at: "2027-01-10T08:00:00Z",
  },
  {
    id: 3,
    name: "Marcus Vance",
    active: true,
    created_at: "2027-01-10T08:00:00Z",
    updated_at: "2027-01-10T08:00:00Z",
  },
];

const OCCUPIED_ROOM: BoardRoomSummary = {
  id: 1,
  room_number: "101",
  status: "OCCUPIED",
  arrival_date: "2027-01-12",
  arrival_priority: null,
  active_task: null,
};

const DIRTY_UNASSIGNED_ROOM: BoardRoomSummary = {
  id: 2,
  room_number: "102",
  status: "DIRTY",
  arrival_date: "2027-01-10",
  arrival_priority: "ARRIVING_TODAY",
  active_task: {
    id: 20,
    task_type: "CHECKOUT_CLEAN",
    status: "PENDING",
    cleaner: null,
  },
};

const DIRTY_ASSIGNED_ROOM: BoardRoomSummary = {
  id: 2,
  room_number: "102",
  status: "DIRTY",
  arrival_date: null,
  arrival_priority: "NO_SCHEDULED_ARRIVAL",
  active_task: {
    id: 20,
    task_type: "CHECKOUT_CLEAN",
    status: "PENDING",
    cleaner: { id: 1, name: "Elena Navarro" },
  },
};

const READY_ROOM: BoardRoomSummary = {
  id: 3,
  room_number: "103",
  status: "READY",
  arrival_date: "2027-01-15",
  arrival_priority: null,
  active_task: null,
};

describe("RoomDetailsPanel", () => {
  it("displays room information, closes cleanly, and hides invalid checkout on ready rooms", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();

    const { rerender } = render(
      <RoomDetailsPanel
        room={OCCUPIED_ROOM}
        onClose={onClose}
        onRefreshBoard={vi.fn()}
      />
    );

    expect(
      screen.getByRole("heading", { name: "Room 101" })
    ).toBeInTheDocument();
    expect(screen.getByText("Occupied")).toBeInTheDocument();
    expect(screen.getByText("Arrival: 2027-01-12")).toBeInTheDocument();
    expect(screen.queryByText("Arriving today")).not.toBeInTheDocument();
    expect(screen.queryByText("Upcoming arrival")).not.toBeInTheDocument();
    expect(screen.getByText("No active cleaning task")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Check Out Guest" })
    ).toBeInTheDocument();

    rerender(
      <RoomDetailsPanel
        room={DIRTY_UNASSIGNED_ROOM}
        onClose={onClose}
        onRefreshBoard={vi.fn()}
        onLoadCleaners={vi.fn().mockResolvedValue(ACTIVE_CLEANERS)}
      />
    );
    expect(await screen.findByText("Arriving today")).toBeInTheDocument();
    expect(
      await screen.findByRole("radio", { name: "Elena Navarro" })
    ).toBeInTheDocument();

    rerender(
      <RoomDetailsPanel
        room={READY_ROOM}
        onClose={onClose}
        onRefreshBoard={vi.fn()}
      />
    );
    expect(screen.queryByText("Upcoming arrival")).not.toBeInTheDocument();
    expect(screen.queryByText("No scheduled arrival")).not.toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: /Back to Board/i })
    );
    expect(onClose).toHaveBeenCalledTimes(1);

    rerender(
      <RoomDetailsPanel
        room={READY_ROOM}
        onClose={onClose}
        onRefreshBoard={vi.fn()}
      />
    );

    expect(
      screen.queryByRole("button", { name: "Check Out Guest" })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Mark Cleaning Completed" })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Create Cleaning Task" })
    ).not.toBeInTheDocument();
  });

  it("requires confirmation for checkout, submits once, prevents duplicate clicks, and refreshes board", async () => {
    const user = userEvent.setup();
    let resolveCheckout!: (value: CheckoutResponse) => void;
    const onCheckoutRoom = vi.fn(
      () =>
        new Promise<CheckoutResponse>((resolve) => {
          resolveCheckout = resolve;
        })
    );
    const onRefreshBoard = vi.fn().mockResolvedValue(undefined);

    render(
      <RoomDetailsPanel
        room={OCCUPIED_ROOM}
        onClose={vi.fn()}
        onRefreshBoard={onRefreshBoard}
        onCheckoutRoom={onCheckoutRoom}
      />
    );

    await user.click(screen.getByRole("button", { name: "Check Out Guest" }));
    expect(
      screen.getByRole("dialog", { name: /Confirm Guest Checkout/i })
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCheckoutRoom).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Check Out Guest" }));
    await user.click(screen.getByRole("button", { name: "Confirm Checkout" }));

    expect(onCheckoutRoom).toHaveBeenCalledTimes(1);
    expect(onCheckoutRoom).toHaveBeenCalledWith(1);
    const pendingBtn = screen.getByRole("button", { name: "Checking out..." });
    expect(pendingBtn).toBeDisabled();
    await user.click(pendingBtn);
    expect(onCheckoutRoom).toHaveBeenCalledTimes(1);

    resolveCheckout({
      room: {
        id: 1,
        room_number: "101",
        status: "DIRTY",
        arrival_date: "2027-01-12",
        created_at: "2027-01-10T08:00:00Z",
        updated_at: "2027-01-10T09:00:00Z",
      },
      task: {
        id: 15,
        room_id: 1,
        cleaner_id: null,
        task_type: "CHECKOUT_CLEAN",
        status: "PENDING",
        created_at: "2027-01-10T09:00:00Z",
        updated_at: "2027-01-10T09:00:00Z",
        completed_at: null,
      },
    });

    await waitFor(() => expect(onRefreshBoard).toHaveBeenCalledTimes(1));
    expect(
      screen.getByText(/Room 101 checked out\. Task #15 created\./i)
    ).toBeInTheDocument();
  });

  it("shows standardized error banner when checkout fails without changing room state", async () => {
    const user = userEvent.setup();
    const onCheckoutRoom = vi.fn().mockRejectedValue(
      new ApiClientError({
        status: 409,
        code: "INVALID_ROOM_TRANSITION",
        message: "Cannot check out room 101 from status DIRTY.",
      })
    );
    const onRefreshBoard = vi.fn();

    render(
      <RoomDetailsPanel
        room={OCCUPIED_ROOM}
        onClose={vi.fn()}
        onRefreshBoard={onRefreshBoard}
        onCheckoutRoom={onCheckoutRoom}
      />
    );

    await user.click(screen.getByRole("button", { name: "Check Out Guest" }));
    await user.click(screen.getByRole("button", { name: "Confirm Checkout" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("INVALID_ROOM_TRANSITION");
    expect(alert).toHaveTextContent(
      "Cannot check out room 101 from status DIRTY."
    );
    expect(onRefreshBoard).not.toHaveBeenCalled();
    expect(screen.getByText("Occupied")).toBeInTheDocument();
  });

  it("loads active cleaners, omits inactive cleaners, assigns selected cleaner, and disables completion while unassigned", async () => {
    const user = userEvent.setup();
    const onLoadCleaners = vi.fn().mockResolvedValue(ACTIVE_CLEANERS);
    let resolveAssign!: (value: CleaningTask) => void;
    const onAssignCleaner = vi.fn(
      () =>
        new Promise<CleaningTask>((resolve) => {
          resolveAssign = resolve;
        })
    );
    const onRefreshBoard = vi.fn().mockResolvedValue(undefined);

    render(
      <RoomDetailsPanel
        room={DIRTY_UNASSIGNED_ROOM}
        onClose={vi.fn()}
        onRefreshBoard={onRefreshBoard}
        onLoadCleaners={onLoadCleaners}
        onAssignCleaner={onAssignCleaner}
      />
    );

    expect(
      await screen.findByRole("radio", { name: "Elena Navarro" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("radio", { name: "Marcus Vance" })
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("radio", { name: "Inactive Staff" })
    ).not.toBeInTheDocument();

    const completeButton = screen.getByRole("button", {
      name: "Mark Cleaning Completed",
    });
    expect(completeButton).toBeDisabled();
    expect(
      screen.getByText(
        "Assign an active cleaner before completing this task."
      )
    ).toBeInTheDocument();

    const assignButton = screen.getByRole("button", { name: "Assign Cleaner" });
    expect(assignButton).toBeDisabled();

    await user.click(screen.getByRole("radio", { name: "Elena Navarro" }));
    expect(assignButton).toBeEnabled();

    await user.click(assignButton);
    expect(onAssignCleaner).toHaveBeenCalledWith(20, 1);
    const assigningBtn = screen.getByRole("button", { name: "Assigning..." });
    expect(assigningBtn).toBeDisabled();
    await user.click(assigningBtn);
    expect(onAssignCleaner).toHaveBeenCalledTimes(1);

    resolveAssign({
      id: 20,
      room_id: 2,
      cleaner_id: 1,
      task_type: "CHECKOUT_CLEAN",
      status: "PENDING",
      created_at: "2027-01-10T08:00:00Z",
      updated_at: "2027-01-10T09:05:00Z",
      completed_at: null,
    });

    await waitFor(() => expect(onRefreshBoard).toHaveBeenCalledTimes(1));
    expect(
      screen.getByText(/Assigned Elena Navarro to Room 102\./i)
    ).toBeInTheDocument();
  });

  it("handles empty cleaner list and assignment conflicts cleanly", async () => {
    const user = userEvent.setup();
    const onLoadCleaners = vi.fn().mockResolvedValueOnce([]).mockResolvedValueOnce([ACTIVE_CLEANERS[0]]);
    const onAssignCleaner = vi.fn().mockRejectedValue(
      new ApiClientError({
        status: 409,
        code: "TASK_ALREADY_ASSIGNED",
        message: "Cleaning task 20 is already assigned.",
      })
    );

    const { rerender } = render(
      <RoomDetailsPanel
        room={DIRTY_UNASSIGNED_ROOM}
        onClose={vi.fn()}
        onRefreshBoard={vi.fn()}
        onLoadCleaners={onLoadCleaners}
        onAssignCleaner={onAssignCleaner}
      />
    );

    expect(
      await screen.findByText("No active cleaners available")
    ).toBeInTheDocument();

    rerender(
      <RoomDetailsPanel
        room={{ ...DIRTY_UNASSIGNED_ROOM, id: 99 }}
        onClose={vi.fn()}
        onRefreshBoard={vi.fn()}
        onLoadCleaners={onLoadCleaners}
        onAssignCleaner={onAssignCleaner}
      />
    );

    await user.click(await screen.findByRole("radio", { name: "Elena Navarro" }));
    await user.click(screen.getByRole("button", { name: "Assign Cleaner" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("TASK_ALREADY_ASSIGNED");
  });

  it("requires confirmation to complete assigned task, prevents duplicate clicks, and handles completion errors", async () => {
    const user = userEvent.setup();
    let resolveComplete!: (value: TaskCompletionResponse) => void;
    const onCompleteTask = vi
      .fn()
      .mockRejectedValueOnce(
        new ApiClientError({
          status: 409,
          code: "TASK_ALREADY_COMPLETED",
          message: "Cleaning task 20 is already completed.",
        })
      )
      .mockImplementationOnce(
        () =>
          new Promise<TaskCompletionResponse>((resolve) => {
            resolveComplete = resolve;
          })
      );
    const onRefreshBoard = vi.fn().mockResolvedValue(undefined);

    render(
      <RoomDetailsPanel
        room={DIRTY_ASSIGNED_ROOM}
        onClose={vi.fn()}
        onRefreshBoard={onRefreshBoard}
        onCompleteTask={onCompleteTask}
      />
    );

    expect(screen.getByText("Elena Navarro")).toBeInTheDocument();
    expect(
      screen.queryByRole("radiogroup", { name: "Select active cleaner" })
    ).not.toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: "Mark Cleaning Completed" })
    );
    expect(
      screen.getByRole("dialog", { name: /Complete Cleaning Task/i })
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCompleteTask).not.toHaveBeenCalled();

    await user.click(
      screen.getByRole("button", { name: "Mark Cleaning Completed" })
    );
    await user.click(screen.getByRole("button", { name: "Complete Task" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("TASK_ALREADY_COMPLETED");
    expect(screen.getByText("Dirty")).toBeInTheDocument();
    expect(onRefreshBoard).not.toHaveBeenCalled();

    await user.click(
      screen.getByRole("button", { name: "Mark Cleaning Completed" })
    );
    await user.click(screen.getByRole("button", { name: "Complete Task" }));

    const completingBtn = screen.getByRole("button", { name: "Completing..." });
    expect(completingBtn).toBeDisabled();
    await user.click(completingBtn);
    expect(onCompleteTask).toHaveBeenCalledTimes(2);

    resolveComplete({
      task: {
        id: 20,
        room_id: 2,
        cleaner_id: 1,
        task_type: "CHECKOUT_CLEAN",
        status: "COMPLETED",
        created_at: "2027-01-10T08:00:00Z",
        updated_at: "2027-01-10T09:10:00Z",
        completed_at: "2027-01-10T09:10:00Z",
      },
      room: {
        id: 2,
        room_number: "102",
        status: "READY",
        arrival_date: null,
        created_at: "2027-01-10T08:00:00Z",
        updated_at: "2027-01-10T09:10:00Z",
      },
    });

    await waitFor(() => expect(onRefreshBoard).toHaveBeenCalledTimes(1));
    expect(
      screen.getByText(/Room 102 cleaning completed\. Room is now READY\./i)
    ).toBeInTheDocument();
  });

  it("allows creating a cleaning task on a DIRTY room without an active task and prevents duplicate submission", async () => {
    const user = userEvent.setup();
    const dirtyNoTaskRoom: BoardRoomSummary = {
      id: 2,
      room_number: "102",
      status: "DIRTY",
      arrival_date: "2027-01-10",
      arrival_priority: "ARRIVING_TODAY",
      active_task: null,
    };
    let resolveCreate!: (value: CleaningTask) => void;
    const onCreateTask = vi.fn(
      () =>
        new Promise<CleaningTask>((resolve) => {
          resolveCreate = resolve;
        })
    );
    const onRefreshBoard = vi.fn().mockResolvedValue(undefined);

    render(
      <RoomDetailsPanel
        room={dirtyNoTaskRoom}
        onClose={vi.fn()}
        onRefreshBoard={onRefreshBoard}
        onCreateTask={onCreateTask}
      />
    );

    const typeSelect = screen.getByLabelText("Task Type");
    expect(typeSelect).toHaveValue("CHECKOUT_CLEAN");
    await user.selectOptions(typeSelect, "STAYOVER_CLEAN");

    await user.click(
      screen.getByRole("button", { name: "Create Cleaning Task" })
    );

    expect(onCreateTask).toHaveBeenCalledTimes(1);
    expect(onCreateTask).toHaveBeenCalledWith({
      room_id: 2,
      task_type: "STAYOVER_CLEAN",
    });

    const creatingBtn = screen.getByRole("button", { name: "Creating Task..." });
    expect(creatingBtn).toBeDisabled();
    await user.click(creatingBtn);
    expect(onCreateTask).toHaveBeenCalledTimes(1);

    resolveCreate({
      id: 41,
      room_id: 2,
      cleaner_id: null,
      task_type: "STAYOVER_CLEAN",
      status: "PENDING",
      created_at: "2027-01-10T09:00:00Z",
      updated_at: "2027-01-10T09:00:00Z",
      completed_at: null,
    });

    await waitFor(() => expect(onRefreshBoard).toHaveBeenCalledTimes(1));
    expect(
      screen.getByText(/Cleaning task #41 created for Room 102\./i)
    ).toBeInTheDocument();
  });

  it("displays API conflict errors and refreshes board when creating a duplicate active task fails", async () => {
    const user = userEvent.setup();
    const dirtyNoTaskRoom: BoardRoomSummary = {
      id: 2,
      room_number: "102",
      status: "DIRTY",
      arrival_date: null,
      arrival_priority: "NO_SCHEDULED_ARRIVAL",
      active_task: null,
    };
    const onCreateTask = vi.fn().mockRejectedValue(
      new ApiClientError({
        status: 409,
        code: "ACTIVE_TASK_ALREADY_EXISTS",
        message: "Room 102 already has an active cleaning task.",
      })
    );
    const onRefreshBoard = vi.fn().mockResolvedValue(undefined);

    render(
      <RoomDetailsPanel
        room={dirtyNoTaskRoom}
        onClose={vi.fn()}
        onRefreshBoard={onRefreshBoard}
        onCreateTask={onCreateTask}
      />
    );

    await user.click(
      screen.getByRole("button", { name: "Create Cleaning Task" })
    );

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("ACTIVE_TASK_ALREADY_EXISTS");
    expect(alert).toHaveTextContent(
      "Room 102 already has an active cleaning task."
    );
    await waitFor(() => expect(onRefreshBoard).toHaveBeenCalledTimes(1));
  });
});
