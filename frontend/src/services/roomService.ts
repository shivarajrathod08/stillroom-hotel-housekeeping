import type { CheckoutResponse, Room } from "../types/api";
import { apiClient } from "./apiClient";
import { API_ENDPOINTS } from "./endpoints";

export function fetchRooms(signal?: AbortSignal): Promise<Room[]> {
  return apiClient.get<Room[]>(API_ENDPOINTS.rooms, { signal });
}

export function fetchRoom(roomId: number, signal?: AbortSignal): Promise<Room> {
  return apiClient.get<Room>(API_ENDPOINTS.room(roomId), { signal });
}

export function checkoutRoom(roomId: number): Promise<CheckoutResponse> {
  return apiClient.post<CheckoutResponse>(API_ENDPOINTS.roomCheckout(roomId));
}
