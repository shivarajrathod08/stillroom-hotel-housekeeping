import type {
  AssignCleanerPayload,
  CleaningTask,
  CreateCleaningTaskPayload,
  TaskCompletionResponse,
} from "../types/api";
import { apiClient } from "./apiClient";
import { API_ENDPOINTS } from "./endpoints";

export function createCleaningTask(
  payload: CreateCleaningTaskPayload
): Promise<CleaningTask> {
  return apiClient.post<CleaningTask, CreateCleaningTaskPayload>(
    API_ENDPOINTS.tasks,
    payload
  );
}

export function assignCleaner(
  taskId: number,
  cleanerId: number
): Promise<CleaningTask> {
  return apiClient.patch<CleaningTask, AssignCleanerPayload>(
    API_ENDPOINTS.assignTask(taskId),
    { cleaner_id: cleanerId }
  );
}

export function completeTask(taskId: number): Promise<TaskCompletionResponse> {
  return apiClient.post<TaskCompletionResponse>(
    API_ENDPOINTS.completeTask(taskId)
  );
}
