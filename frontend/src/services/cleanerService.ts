import type { Cleaner } from "../types/api";
import { apiClient } from "./apiClient";
import { API_ENDPOINTS } from "./endpoints";

export function fetchActiveCleaners(signal?: AbortSignal): Promise<Cleaner[]> {
  return apiClient.get<Cleaner[]>(API_ENDPOINTS.cleaners, { signal });
}
