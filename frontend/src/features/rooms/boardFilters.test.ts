import { describe, expect, it } from "vitest";
import type { BoardRoomSummary } from "../../types/api";
import {
  countRoomsByStatus,
  filterBoardRooms,
  groupRoomsByStatus,
} from "./boardFilters";

const SAMPLE_ROOMS: BoardRoomSummary[] = [
  {
    id: 1,
    room_number: "101",
    status: "OCCUPIED",
    arrival_date: null,
    arrival_priority: null,
    active_task: null,
  },
  {
    id: 2,
    room_number: "102",
    status: "DIRTY",
    arrival_date: "2027-01-10",
    arrival_priority: "UPCOMING_ARRIVAL",
    active_task: {
      id: 10,
      task_type: "CHECKOUT_CLEAN",
      status: "PENDING",
      cleaner: null,
    },
  },
  {
    id: 3,
    room_number: "103",
    status: "READY",
    arrival_date: null,
    arrival_priority: null,
    active_task: null,
  },
];

describe("boardFilters", () => {
  it("counts rooms accurately by status", () => {
    expect(countRoomsByStatus(SAMPLE_ROOMS)).toEqual({
      ALL: 3,
      OCCUPIED: 1,
      DIRTY: 1,
      READY: 1,
    });
  });

  it("filters rooms by room number search and status", () => {
    expect(
      filterBoardRooms(SAMPLE_ROOMS, { searchQuery: " 102 ", statusFilter: "ALL" })
    ).toEqual([SAMPLE_ROOMS[1]]);

    expect(
      filterBoardRooms(SAMPLE_ROOMS, { searchQuery: "10", statusFilter: "READY" })
    ).toEqual([SAMPLE_ROOMS[2]]);
  });

  it("groups rooms cleanly into DIRTY, OCCUPIED, and READY", () => {
    expect(groupRoomsByStatus(SAMPLE_ROOMS)).toEqual({
      DIRTY: [SAMPLE_ROOMS[1]],
      OCCUPIED: [SAMPLE_ROOMS[0]],
      READY: [SAMPLE_ROOMS[2]],
    });
  });
});
