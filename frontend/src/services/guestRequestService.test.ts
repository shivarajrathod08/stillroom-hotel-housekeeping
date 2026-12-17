import { afterEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "./apiClient";
import { API_ENDPOINTS } from "./endpoints";
import {
  createGuestRequest,
  decideGuestRequest,
  fetchGuestRequest,
  fetchGuestRequests,
  interpretGuestRequest,
} from "./guestRequestService";
import { fetchRooms } from "./roomService";

describe("guestRequestService and fetchRooms", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetchRooms calls GET /api/v1/rooms", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue([]);

    await fetchRooms();

    expect(getSpy).toHaveBeenCalledWith(API_ENDPOINTS.rooms, {
      signal: undefined,
    });
  });

  it("fetchGuestRequests builds filtered query string and calls GET /api/v1/guest-requests", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue({
      items: [],
      total: 0,
      limit: 50,
      offset: 0,
    });

    await fetchGuestRequests({
      status: "NEEDS_CLARIFICATION",
      roomId: 1,
      limit: 50,
      offset: 0,
    });

    expect(getSpy).toHaveBeenCalledWith(
      "/api/v1/guest-requests?status=NEEDS_CLARIFICATION&room_id=1&limit=50&offset=0",
      { signal: undefined }
    );
  });

  it("fetchGuestRequest calls GET /api/v1/guest-requests/{id}", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue({ id: 8 });

    await fetchGuestRequest(8);

    expect(getSpy).toHaveBeenCalledWith(API_ENDPOINTS.guestRequest(8), {
      signal: undefined,
    });
  });

  it("createGuestRequest posts exact room_id and original_text", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue({ id: 9 });

    await createGuestRequest({
      room_id: 1,
      original_text: "  Can I have extra towels? ",
    });

    expect(postSpy).toHaveBeenCalledWith(API_ENDPOINTS.guestRequests, {
      room_id: 1,
      original_text: "  Can I have extra towels? ",
    });
  });

  it("interpretGuestRequest posts to /api/v1/guest-requests/{id}/interpret", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue({ id: 8 });

    await interpretGuestRequest(8);

    expect(postSpy).toHaveBeenCalledWith(API_ENDPOINTS.interpretGuestRequest(8));
  });

  it("decideGuestRequest posts structured decision payload to /decision", async () => {
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValue({ id: 8 });

    await decideGuestRequest(8, {
      decision: "NEEDS_CLARIFICATION",
      clarification_question: "How many towels would you like?",
      staff_notes: "Asked guest via front desk.",
    });

    expect(postSpy).toHaveBeenCalledWith(API_ENDPOINTS.decideGuestRequest(8), {
      decision: "NEEDS_CLARIFICATION",
      clarification_question: "How many towels would you like?",
      staff_notes: "Asked guest via front desk.",
    });
  });
});
