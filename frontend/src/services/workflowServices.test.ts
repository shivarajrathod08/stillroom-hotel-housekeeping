import { afterEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "./apiClient";
import { fetchActiveCleaners } from "./cleanerService";
import { API_ENDPOINTS } from "./endpoints";
import { checkoutRoom, fetchRoom } from "./roomService";
import { assignCleaner, completeTask, createCleaningTask } from "./taskService";

describe("room, cleaner, and task services", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetchRoom calls GET /api/v1/rooms/{id}", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue({
      id: 1,
      room_number: "101",
      status: "OCCUPIED",
      arrival_date: null,
      created_at: "2027-01-10T08:00:00Z",
      updated_at: "2027-01-10T08:00:00Z",
    });

    const room = await fetchRoom(1);

    expect(room.room_number).toBe("101");
    expect(getSpy).toHaveBeenCalledWith(API_ENDPOINTS.room(1), {
      signal: undefined,
    });
  });

  it("checkoutRoom calls POST /api/v1/rooms/{id}/checkout", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue({
      room: { id: 1, room_number: "101", status: "DIRTY" },
      task: { id: 10, room_id: 1, cleaner_id: null, status: "PENDING" },
    });

    const result = await checkoutRoom(1);

    expect(result.room.status).toBe("DIRTY");
    expect(result.task.id).toBe(10);
    expect(postSpy).toHaveBeenCalledWith(API_ENDPOINTS.roomCheckout(1));
  });

  it("fetchActiveCleaners calls GET /api/v1/cleaners", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue([
      {
        id: 2,
        name: "Elena Navarro",
        active: true,
        created_at: "2027-01-10T08:00:00Z",
        updated_at: "2027-01-10T08:00:00Z",
      },
    ]);

    const cleaners = await fetchActiveCleaners();

    expect(cleaners).toHaveLength(1);
    expect(getSpy).toHaveBeenCalledWith(API_ENDPOINTS.cleaners, {
      signal: undefined,
    });
  });

  it("assignCleaner calls PATCH /api/v1/tasks/{id}/assign with cleaner_id", async () => {
    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValue({
      id: 10,
      room_id: 1,
      cleaner_id: 2,
      task_type: "CHECKOUT_CLEAN",
      status: "PENDING",
    });

    const task = await assignCleaner(10, 2);

    expect(task.cleaner_id).toBe(2);
    expect(patchSpy).toHaveBeenCalledWith(API_ENDPOINTS.assignTask(10), {
      cleaner_id: 2,
    });
  });

  it("completeTask calls POST /api/v1/tasks/{id}/complete", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue({
      task: { id: 10, status: "COMPLETED" },
      room: { id: 1, status: "READY" },
    });

    const result = await completeTask(10);

    expect(result.task.status).toBe("COMPLETED");
    expect(result.room.status).toBe("READY");
    expect(postSpy).toHaveBeenCalledWith(API_ENDPOINTS.completeTask(10));
  });

  it("createCleaningTask calls POST /api/v1/tasks with room_id and task_type", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue({
      id: 31,
      room_id: 2,
      cleaner_id: null,
      task_type: "STAYOVER_CLEAN",
      status: "PENDING",
      created_at: "2027-01-10T09:00:00Z",
      updated_at: "2027-01-10T09:00:00Z",
      completed_at: null,
    });

    const task = await createCleaningTask({
      room_id: 2,
      task_type: "STAYOVER_CLEAN",
    });

    expect(task.id).toBe(31);
    expect(task.task_type).toBe("STAYOVER_CLEAN");
    expect(postSpy).toHaveBeenCalledWith("/api/v1/tasks", {
      room_id: 2,
      task_type: "STAYOVER_CLEAN",
    });
  });
});
