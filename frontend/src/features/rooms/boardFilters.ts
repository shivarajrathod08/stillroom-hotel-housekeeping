import type { BoardRoomSummary, RoomStatus } from "../../types/api";

export type BoardStatusFilter = "ALL" | RoomStatus;

export const BOARD_STATUS_ORDER: readonly RoomStatus[] = [
  "DIRTY",
  "OCCUPIED",
  "READY",
];

export interface BoardFilterCriteria {
  searchQuery: string;
  statusFilter: BoardStatusFilter;
}

export interface RoomStatusCounts {
  ALL: number;
  OCCUPIED: number;
  DIRTY: number;
  READY: number;
}

export function countRoomsByStatus(
  rooms: readonly BoardRoomSummary[]
): RoomStatusCounts {
  const counts: RoomStatusCounts = {
    ALL: rooms.length,
    OCCUPIED: 0,
    DIRTY: 0,
    READY: 0,
  };
  for (const room of rooms) {
    counts[room.status] += 1;
  }
  return counts;
}

export function filterBoardRooms(
  rooms: readonly BoardRoomSummary[],
  criteria: BoardFilterCriteria
): BoardRoomSummary[] {
  const normalizedQuery = criteria.searchQuery.trim().toLowerCase();
  return rooms.filter((room) => {
    if (
      criteria.statusFilter !== "ALL" &&
      room.status !== criteria.statusFilter
    ) {
      return false;
    }
    if (
      normalizedQuery &&
      !room.room_number.toLowerCase().includes(normalizedQuery)
    ) {
      return false;
    }
    return true;
  });
}

export function groupRoomsByStatus(
  rooms: readonly BoardRoomSummary[]
): Record<RoomStatus, BoardRoomSummary[]> {
  const grouped: Record<RoomStatus, BoardRoomSummary[]> = {
    DIRTY: [],
    OCCUPIED: [],
    READY: [],
  };
  for (const room of rooms) {
    grouped[room.status].push(room);
  }
  return grouped;
}
