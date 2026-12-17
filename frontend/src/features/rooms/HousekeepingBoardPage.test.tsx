import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiClientError } from "../../services/apiClient";
import type { BoardResponse } from "../../types/api";
import { HousekeepingBoardPage } from "./HousekeepingBoardPage";

const SAMPLE_BOARD: BoardResponse = {
  rooms: [
    {
      id: 1,
      room_number: "101",
      status: "OCCUPIED",
      arrival_date: null,
      active_task: null,
    },
    {
      id: 2,
      room_number: "102",
      status: "DIRTY",
      arrival_date: "2027-01-10",
      active_task: {
        id: 20,
        task_type: "CHECKOUT_CLEAN",
        status: "PENDING",
        cleaner: { id: 1, name: "Elena Navarro" },
      },
    },
    {
      id: 3,
      room_number: "103",
      status: "READY",
      arrival_date: null,
      active_task: null,
    },
    {
      id: 4,
      room_number: "105",
      status: "DIRTY",
      arrival_date: null,
      active_task: {
        id: 21,
        task_type: "STAYOVER_CLEAN",
        status: "PENDING",
        cleaner: null,
      },
    },
  ],
};

describe("HousekeepingBoardPage", () => {
  it("shows loading skeletons while fetching board data", () => {
    const neverResolving = vi.fn(
      () => new Promise<BoardResponse>(() => undefined)
    );

    render(<HousekeepingBoardPage loadBoard={neverResolving} />);

    expect(
      screen.getByRole("status", { name: "Loading housekeeping board" })
    ).toBeInTheDocument();
  });

  it("renders rooms in status sections with tasks, cleaners, unassigned state, and no fabricated tasks", async () => {
    const loadBoard = vi.fn().mockResolvedValue(SAMPLE_BOARD);

    render(<HousekeepingBoardPage loadBoard={loadBoard} />);

    expect(await screen.findByText("Room 101")).toBeInTheDocument();

    const dirtySection = screen.getByRole("region", { name: /Dirty/i });
    expect(within(dirtySection).getByText("Room 102")).toBeInTheDocument();
    expect(within(dirtySection).getByText("Arrival: 2027-01-10")).toBeInTheDocument();
    expect(within(dirtySection).getByText("CHECKOUT_CLEAN")).toBeInTheDocument();
    expect(within(dirtySection).getByText("Elena Navarro")).toBeInTheDocument();
    expect(within(dirtySection).getByText("Room 105")).toBeInTheDocument();
    expect(within(dirtySection).getByText("STAYOVER_CLEAN")).toBeInTheDocument();
    expect(within(dirtySection).getByText("Unassigned")).toBeInTheDocument();

    const occupiedSection = screen.getByRole("region", { name: /Occupied/i });
    expect(within(occupiedSection).getByText("Room 101")).toBeInTheDocument();
    expect(
      within(occupiedSection).getByText("No active cleaning task")
    ).toBeInTheDocument();

    const readySection = screen.getByRole("region", { name: /Ready/i });
    expect(within(readySection).getByText("Room 103")).toBeInTheDocument();
    expect(
      within(readySection).getByText("No active cleaning task")
    ).toBeInTheDocument();
  });

  it("filters by room number and status, updates counts, and resets filters", async () => {
    const user = userEvent.setup();
    const loadBoard = vi.fn().mockResolvedValue(SAMPLE_BOARD);

    render(<HousekeepingBoardPage loadBoard={loadBoard} />);
    await screen.findByText("Room 101");

    expect(screen.getByRole("button", { name: /All \(4\)/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Dirty \(2\)/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Occupied \(1\)/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Ready \(1\)/i })).toBeInTheDocument();

    const searchInput = screen.getByLabelText("Search room number");
    await user.type(searchInput, "102");

    expect(screen.getByText("Room 102")).toBeInTheDocument();
    expect(screen.queryByText("Room 101")).not.toBeInTheDocument();
    expect(screen.queryByText("Room 103")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /All \(1\)/i })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Ready \(0\)/i }));
    expect(screen.getByText("No matching rooms")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Reset filters" }));
    expect(screen.getByText("Room 101")).toBeInTheDocument();
    expect(screen.getByText("Room 102")).toBeInTheDocument();
    expect(screen.getByText("Room 103")).toBeInTheDocument();
    expect(screen.getByText("Room 105")).toBeInTheDocument();
  });

  it("shows empty board and empty status sections without errors", async () => {
    const loadBoard = vi
      .fn()
      .mockResolvedValueOnce({ rooms: [] })
      .mockResolvedValueOnce({
        rooms: [SAMPLE_BOARD.rooms[0]],
      });

    const { rerender } = render(<HousekeepingBoardPage loadBoard={loadBoard} />);
    expect(
      await screen.findByRole("heading", { name: "No rooms available" })
    ).toBeInTheDocument();

    const loadSingleRoom = vi.fn().mockResolvedValue({
      rooms: [SAMPLE_BOARD.rooms[0]],
    });
    rerender(<HousekeepingBoardPage loadBoard={loadSingleRoom} />);
    await userEvent.click(screen.getByRole("button", { name: "Refresh" }));

    expect(await screen.findByText("Room 101")).toBeInTheDocument();
    const dirtySection = screen.getByRole("region", { name: /Dirty/i });
    expect(
      within(dirtySection).getByText("No dirty rooms right now.")
    ).toBeInTheDocument();
  });

  it("renders error banner on API failure and retries on click", async () => {
    const user = userEvent.setup();
    const loadBoard = vi
      .fn()
      .mockRejectedValueOnce(
        new ApiClientError({
          status: 503,
          code: "DATABASE_UNAVAILABLE",
          message: "Database service is temporarily unavailable.",
        })
      )
      .mockResolvedValueOnce(SAMPLE_BOARD);

    render(<HousekeepingBoardPage loadBoard={loadBoard} />);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Database service is temporarily unavailable.");
    expect(alert).toHaveTextContent("DATABASE_UNAVAILABLE");
    expect(screen.queryByText("No rooms available")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Retry" }));

    expect(await screen.findByText("Room 101")).toBeInTheDocument();
    expect(loadBoard).toHaveBeenCalledTimes(2);
  });

  it("supports manual refresh to load updated server state", async () => {
    const user = userEvent.setup();
    const loadBoard = vi
      .fn()
      .mockResolvedValueOnce({ rooms: [SAMPLE_BOARD.rooms[0]] })
      .mockResolvedValueOnce(SAMPLE_BOARD);

    render(<HousekeepingBoardPage loadBoard={loadBoard} />);
    await screen.findByText("Room 101");
    expect(screen.queryByText("Room 102")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Refresh" }));

    expect(await screen.findByText("Room 102")).toBeInTheDocument();
    expect(loadBoard).toHaveBeenCalledTimes(2);
  });

  it("opens room details on selection, executes checkout -> assign -> complete with board refresh, and closes cleanly", async () => {
    const user = userEvent.setup();
    const room101Occupied = SAMPLE_BOARD.rooms[0];
    const room101Dirty = {
      id: 1,
      room_number: "101",
      status: "DIRTY" as const,
      arrival_date: null,
      active_task: {
        id: 50,
        task_type: "CHECKOUT_CLEAN" as const,
        status: "PENDING" as const,
        cleaner: null,
      },
    };
    const room101Assigned = {
      ...room101Dirty,
      active_task: {
        ...room101Dirty.active_task,
        cleaner: { id: 1, name: "Elena Navarro" },
      },
    };
    const room101Ready = {
      id: 1,
      room_number: "101",
      status: "READY" as const,
      arrival_date: null,
      active_task: null,
    };

    const loadBoard = vi
      .fn()
      .mockResolvedValueOnce({ rooms: [room101Occupied] })
      .mockResolvedValueOnce({ rooms: [room101Dirty] })
      .mockResolvedValueOnce({ rooms: [room101Assigned] })
      .mockResolvedValueOnce({ rooms: [room101Ready] });

    const onCheckoutRoom = vi.fn().mockResolvedValue({
      room: {
        id: 1,
        room_number: "101",
        status: "DIRTY",
        arrival_date: null,
        created_at: "2027-01-10T08:00:00Z",
        updated_at: "2027-01-10T09:00:00Z",
      },
      task: {
        id: 50,
        room_id: 1,
        cleaner_id: null,
        task_type: "CHECKOUT_CLEAN",
        status: "PENDING",
        created_at: "2027-01-10T09:00:00Z",
        updated_at: "2027-01-10T09:00:00Z",
        completed_at: null,
      },
    });
    const onLoadCleaners = vi.fn().mockResolvedValue([
      {
        id: 1,
        name: "Elena Navarro",
        active: true,
        created_at: "2027-01-10T08:00:00Z",
        updated_at: "2027-01-10T08:00:00Z",
      },
    ]);
    const onAssignCleaner = vi.fn().mockResolvedValue({
      id: 50,
      room_id: 1,
      cleaner_id: 1,
      task_type: "CHECKOUT_CLEAN",
      status: "PENDING",
      created_at: "2027-01-10T09:00:00Z",
      updated_at: "2027-01-10T09:05:00Z",
      completed_at: null,
    });
    const onCompleteTask = vi.fn().mockResolvedValue({
      task: {
        id: 50,
        room_id: 1,
        cleaner_id: 1,
        task_type: "CHECKOUT_CLEAN",
        status: "COMPLETED",
        created_at: "2027-01-10T09:00:00Z",
        updated_at: "2027-01-10T09:10:00Z",
        completed_at: "2027-01-10T09:10:00Z",
      },
      room: {
        id: 1,
        room_number: "101",
        status: "READY",
        arrival_date: null,
        created_at: "2027-01-10T08:00:00Z",
        updated_at: "2027-01-10T09:10:00Z",
      },
    });

    render(
      <HousekeepingBoardPage
        loadBoard={loadBoard}
        onCheckoutRoom={onCheckoutRoom}
        onLoadCleaners={onLoadCleaners}
        onAssignCleaner={onAssignCleaner}
        onCompleteTask={onCompleteTask}
      />
    );

    await user.click(
      await screen.findByRole("button", { name: /Inspect Room 101/i })
    );

    const details = screen.getByRole("region", { name: "Room 101 details" });
    expect(details).toBeInTheDocument();

    await user.click(
      within(details).getByRole("button", { name: "Check Out Guest" })
    );
    await user.click(screen.getByRole("button", { name: "Confirm Checkout" }));

    expect(await screen.findByText("CHECKOUT_CLEAN", { selector: "span" })).toBeInTheDocument();
    const dirtySection = screen.getByRole("region", { name: /Dirty/i });
    expect(within(dirtySection).getByText("Room 101")).toBeInTheDocument();

    await user.click(await screen.findByRole("radio", { name: "Elena Navarro" }));
    await user.click(screen.getByRole("button", { name: "Assign Cleaner" }));

    expect(await within(dirtySection).findByText("Elena Navarro")).toBeInTheDocument();

    await user.click(
      within(details).getByRole("button", { name: "Mark Cleaning Completed" })
    );
    await user.click(screen.getByRole("button", { name: "Complete Task" }));

    const readySection = await screen.findByRole("region", { name: /Ready/i });
    expect(within(readySection).getByText("Room 101")).toBeInTheDocument();
    expect(within(readySection).getByText("No active cleaning task")).toBeInTheDocument();

    await user.click(within(details).getByRole("button", { name: /Back to Board/i }));
    expect(
      screen.queryByRole("region", { name: "Room 101 details" })
    ).not.toBeInTheDocument();
  });

  it("handles a selected room disappearing on board refresh cleanly", async () => {
    const user = userEvent.setup();
    const loadBoard = vi
      .fn()
      .mockResolvedValueOnce({ rooms: [SAMPLE_BOARD.rooms[0]] })
      .mockResolvedValueOnce({ rooms: [SAMPLE_BOARD.rooms[2]] });

    render(<HousekeepingBoardPage loadBoard={loadBoard} />);

    await user.click(
      await screen.findByRole("button", { name: /Inspect Room 101/i })
    );
    expect(
      screen.getByRole("region", { name: "Room 101 details" })
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Refresh" }));

    expect(
      await screen.findByRole("heading", { name: "Selected room unavailable" })
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Back to Board" }));
    expect(
      screen.queryByRole("heading", { name: "Selected room unavailable" })
    ).not.toBeInTheDocument();
  });
});
