import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClientError, createApiClient } from "./apiClient";
import { API_ENDPOINTS } from "./endpoints";

describe("API_ENDPOINTS", () => {
  it("defines exact backend contract paths", () => {
    expect(API_ENDPOINTS.health).toBe("/api/v1/health");
    expect(API_ENDPOINTS.board).toBe("/api/v1/board");
    expect(API_ENDPOINTS.rooms).toBe("/api/v1/rooms");
    expect(API_ENDPOINTS.room(101)).toBe("/api/v1/rooms/101");
    expect(API_ENDPOINTS.roomCheckout(101)).toBe("/api/v1/rooms/101/checkout");
    expect(API_ENDPOINTS.cleaners).toBe("/api/v1/cleaners");
    expect(API_ENDPOINTS.assignTask(12)).toBe("/api/v1/tasks/12/assign");
    expect(API_ENDPOINTS.completeTask(12)).toBe("/api/v1/tasks/12/complete");
    expect(API_ENDPOINTS.guestRequests).toBe("/api/v1/guest-requests");
    expect(API_ENDPOINTS.guestRequest(8)).toBe("/api/v1/guest-requests/8");
    expect(API_ENDPOINTS.interpretGuestRequest(8)).toBe(
      "/api/v1/guest-requests/8/interpret"
    );
    expect(API_ENDPOINTS.decideGuestRequest(8)).toBe(
      "/api/v1/guest-requests/8/decision"
    );
    expect(API_ENDPOINTS.reviewGuestRequest(8)).toBe(
      "/api/v1/guest-requests/8/review"
    );
  });
});

describe("apiClient", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("parses valid JSON response on GET", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify([{ id: 1, room_number: "101", status: "OCCUPIED" }]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );
    const client = createApiClient({
      baseUrl: "https://api.stillroom.example",
      timeoutMs: 5000,
      fetchImpl: fetchMock,
    });

    const data = await client.get<Array<{ id: number; room_number: string }>>(
      API_ENDPOINTS.rooms
    );

    expect(data).toEqual([{ id: 1, room_number: "101", status: "OCCUPIED" }]);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.stillroom.example/api/v1/rooms",
      expect.objectContaining({ method: "GET" })
    );
  });

  it("sends JSON body on POST and PATCH without automatic retries", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: 9, status: "PENDING_REVIEW" }), {
          status: 201,
          headers: { "Content-Type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: 12, cleaner_id: 2, status: "PENDING" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      );
    const client = createApiClient({
      baseUrl: "https://api.stillroom.example/",
      timeoutMs: 5000,
      fetchImpl: fetchMock,
    });

    const created = await client.post<{ id: number; status: string }, { room_id: number; original_text: string }>(
      API_ENDPOINTS.guestRequests,
      { room_id: 1, original_text: "Extra towels please." }
    );
    const assigned = await client.patch<{ id: number; cleaner_id: number }, { cleaner_id: number }>(
      API_ENDPOINTS.assignTask(12),
      { cleaner_id: 2 }
    );

    expect(created).toEqual({ id: 9, status: "PENDING_REVIEW" });
    expect(assigned).toEqual({ id: 12, cleaner_id: 2, status: "PENDING" });
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "https://api.stillroom.example/api/v1/guest-requests",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ room_id: 1, original_text: "Extra towels please." }),
        headers: expect.objectContaining({
          "Content-Type": "application/json",
          Accept: "application/json",
        }),
      })
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "https://api.stillroom.example/api/v1/tasks/12/assign",
      expect.objectContaining({ method: "PATCH" })
    );
  });

  it("parses standardized backend error payload into ApiClientError", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "ROOM_NOT_FOUND",
            message: "Room 999 was not found.",
            details: [
              {
                field: "room_id",
                message: "No room matches id 999",
                type: "not_found",
              },
            ],
          },
        }),
        { status: 404, headers: { "Content-Type": "application/json" } }
      )
    );
    const client = createApiClient({
      baseUrl: "http://localhost:8000",
      timeoutMs: 5000,
      fetchImpl: fetchMock,
    });

    await expect(client.get(API_ENDPOINTS.room(999))).rejects.toMatchObject({
      name: "ApiClientError",
      status: 404,
      code: "ROOM_NOT_FOUND",
      message: "Room 999 was not found.",
      details: [
        {
          field: "room_id",
          message: "No room matches id 999",
          type: "not_found",
        },
      ],
      isNetworkError: false,
      isTimeout: false,
    });
  });

  it("handles HTTP 204 without attempting to parse JSON", async () => {
    const jsonSpy = vi.fn(() => {
      throw new Error("json should not be called for 204");
    });
    const textSpy = vi.fn(() => {
      throw new Error("text should not be called for 204");
    });
    const response = {
      ok: true,
      status: 204,
      json: jsonSpy,
      text: textSpy,
    } as unknown as Response;

    const fetchMock = vi.fn().mockResolvedValue(response);
    const client = createApiClient({
      baseUrl: "http://localhost:8000",
      timeoutMs: 5000,
      fetchImpl: fetchMock,
    });

    const result = await client.post<void>(API_ENDPOINTS.roomCheckout(1));

    expect(result).toBeUndefined();
    expect(jsonSpy).not.toHaveBeenCalled();
    expect(textSpy).not.toHaveBeenCalled();
  });

  it("handles network failures with typed ApiClientError and no retries", async () => {
    const fetchMock = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    const client = createApiClient({
      baseUrl: "http://localhost:8000",
      timeoutMs: 5000,
      fetchImpl: fetchMock,
    });

    let captured: unknown;
    try {
      await client.post(API_ENDPOINTS.roomCheckout(1));
    } catch (err) {
      captured = err;
    }

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(captured).toBeInstanceOf(ApiClientError);
    expect(captured).toMatchObject({
      status: null,
      code: "NETWORK_ERROR",
      isNetworkError: true,
      isTimeout: false,
    });
  });

  it("handles request timeout AbortError as REQUEST_TIMEOUT", async () => {
    const abortError = new DOMException("Aborted", "AbortError");
    const fetchMock = vi.fn().mockRejectedValue(abortError);
    const client = createApiClient({
      baseUrl: "http://localhost:8000",
      timeoutMs: 100,
      fetchImpl: fetchMock,
    });

    await expect(client.get(API_ENDPOINTS.health)).rejects.toMatchObject({
      status: null,
      code: "REQUEST_TIMEOUT",
      isNetworkError: false,
      isTimeout: true,
    });
  });

  it("aborts slow responses after timeoutMs without automatic retries", async () => {
    const fetchMock = vi.fn(
      (_input: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        })
    );
    const client = createApiClient({
      baseUrl: "http://localhost:8000",
      timeoutMs: 15,
      fetchImpl: fetchMock,
    });

    await expect(client.post(API_ENDPOINTS.roomCheckout(1))).rejects.toMatchObject({
      status: null,
      code: "REQUEST_TIMEOUT",
      isTimeout: true,
      isNetworkError: false,
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("handles invalid JSON responses safely", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response("<html>502 Bad Gateway</html>", {
        status: 200,
        headers: { "Content-Type": "text/html" },
      })
    );
    const client = createApiClient({
      baseUrl: "http://localhost:8000",
      timeoutMs: 5000,
      fetchImpl: fetchMock,
    });

    await expect(client.get(API_ENDPOINTS.rooms)).rejects.toMatchObject({
      status: 200,
      code: "INVALID_JSON",
      isNetworkError: false,
    });
  });

  it("handles non-JSON server failure responses safely", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response("Service Unavailable", {
        status: 503,
        headers: { "Content-Type": "text/plain" },
      })
    );
    const client = createApiClient({
      baseUrl: "http://localhost:8000",
      timeoutMs: 5000,
      fetchImpl: fetchMock,
    });

    await expect(client.get(API_ENDPOINTS.health)).rejects.toMatchObject({
      status: 503,
      code: "SERVICE_UNAVAILABLE",
      isNetworkError: false,
    });
  });
});
