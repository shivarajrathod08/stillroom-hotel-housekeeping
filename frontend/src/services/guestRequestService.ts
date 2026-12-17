import type {
  CreateGuestRequestPayload,
  GuestRequest,
  GuestRequestDecisionPayload,
  GuestRequestListResponse,
  GuestRequestStatus,
} from "../types/api";
import { apiClient } from "./apiClient";
import { API_ENDPOINTS } from "./endpoints";

export interface FetchGuestRequestsParams {
  status?: GuestRequestStatus;
  roomId?: number;
  limit?: number;
  offset?: number;
  signal?: AbortSignal;
}

export function fetchGuestRequests(
  params: FetchGuestRequestsParams = {}
): Promise<GuestRequestListResponse> {
  const searchParams = new URLSearchParams();
  if (params.status !== undefined) {
    searchParams.set("status", params.status);
  }
  if (params.roomId !== undefined) {
    searchParams.set("room_id", String(params.roomId));
  }
  if (params.limit !== undefined) {
    searchParams.set("limit", String(params.limit));
  }
  if (params.offset !== undefined) {
    searchParams.set("offset", String(params.offset));
  }
  const query = searchParams.toString();
  const path = query
    ? `${API_ENDPOINTS.guestRequests}?${query}`
    : API_ENDPOINTS.guestRequests;
  return apiClient.get<GuestRequestListResponse>(path, {
    signal: params.signal,
  });
}

export function fetchGuestRequest(
  requestId: number,
  signal?: AbortSignal
): Promise<GuestRequest> {
  return apiClient.get<GuestRequest>(API_ENDPOINTS.guestRequest(requestId), {
    signal,
  });
}

export function createGuestRequest(
  payload: CreateGuestRequestPayload
): Promise<GuestRequest> {
  return apiClient.post<GuestRequest, CreateGuestRequestPayload>(
    API_ENDPOINTS.guestRequests,
    payload
  );
}

export function interpretGuestRequest(
  requestId: number
): Promise<GuestRequest> {
  return apiClient.post<GuestRequest>(
    API_ENDPOINTS.interpretGuestRequest(requestId)
  );
}

export function decideGuestRequest(
  requestId: number,
  payload: GuestRequestDecisionPayload
): Promise<GuestRequest> {
  return apiClient.post<GuestRequest, GuestRequestDecisionPayload>(
    API_ENDPOINTS.decideGuestRequest(requestId),
    payload
  );
}
