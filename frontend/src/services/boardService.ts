import type { BoardResponse } from "../types/api";
import { apiClient } from "./apiClient";
import { API_ENDPOINTS } from "./endpoints";

export type BoardLoader = (signal?: AbortSignal) => Promise<BoardResponse>;

export function fetchBoard(signal?: AbortSignal): Promise<BoardResponse> {
  return apiClient.get<BoardResponse>(API_ENDPOINTS.board, { signal });
}
