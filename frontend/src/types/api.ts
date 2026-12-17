export const ROOM_STATUSES = ["OCCUPIED", "DIRTY", "READY"] as const;
export type RoomStatus = (typeof ROOM_STATUSES)[number];

export const ARRIVAL_PRIORITIES = [
  "ARRIVING_TODAY",
  "UPCOMING_ARRIVAL",
  "NO_SCHEDULED_ARRIVAL",
] as const;
export type ArrivalPriority = (typeof ARRIVAL_PRIORITIES)[number];

export const TASK_STATUSES = ["PENDING", "IN_PROGRESS", "COMPLETED"] as const;
export type TaskStatus = (typeof TASK_STATUSES)[number];

export const TASK_TYPES = [
  "CHECKOUT_CLEAN",
  "STAYOVER_CLEAN",
  "INSPECTION",
] as const;
export type TaskType = (typeof TASK_TYPES)[number];

export const GUEST_REQUEST_STATUSES = [
  "PENDING_REVIEW",
  "NEEDS_CLARIFICATION",
  "APPROVED",
  "REJECTED",
  "REVIEWED",
] as const;
export type GuestRequestStatus = (typeof GUEST_REQUEST_STATUSES)[number];

export const REVIEW_DECISIONS = [
  "APPROVE",
  "REJECT",
  "NEEDS_CLARIFICATION",
] as const;
export type ReviewDecision = (typeof REVIEW_DECISIONS)[number];

export const CLEANING_PREFERENCES = [
  "CLEAN_ROOM",
  "SKIP_CLEANING",
  "NO_PREFERENCE",
  "UNCLEAR",
] as const;
export type CleaningPreference = (typeof CLEANING_PREFERENCES)[number];

export interface HealthResponse {
  status: string;
  database: string;
}

export interface BoardCleanerSummary {
  id: number;
  name: string;
}

export interface BoardActiveTaskSummary {
  id: number;
  task_type: TaskType;
  status: TaskStatus;
  cleaner: BoardCleanerSummary | null;
}

export interface BoardRoomSummary {
  id: number;
  room_number: string;
  status: RoomStatus;
  arrival_date: string | null;
  arrival_priority: ArrivalPriority | null;
  active_task: BoardActiveTaskSummary | null;
}

export interface BoardResponse {
  rooms: BoardRoomSummary[];
}

export interface Room {
  id: number;
  room_number: string;
  status: RoomStatus;
  arrival_date: string | null;
  created_at: string;
  updated_at: string;
}

export interface Cleaner {
  id: number;
  name: string;
  active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CleaningTask {
  id: number;
  room_id: number;
  cleaner_id: number | null;
  task_type: TaskType;
  status: TaskStatus;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface CheckoutResponse {
  room: Room;
  task: CleaningTask;
}

export interface TaskCompletionResponse {
  task: CleaningTask;
  room: Room;
}

export interface AssignCleanerPayload {
  cleaner_id: number;
}

export interface CreateCleaningTaskPayload {
  room_id: number;
  task_type?: TaskType;
}

export interface RequestedItemInterpretation {
  item_name: string;
  quantity: number | null;
  notes: string | null;
}

export interface GuestRequestInterpretation {
  summary: string;
  requested_items: RequestedItemInterpretation[];
  cleaning_preference: CleaningPreference;
  special_instructions: string | null;
  confidence: number;
  needs_clarification: boolean;
  clarification_reason: string | null;
}

export interface GuestRequest {
  id: number;
  room_id: number;
  original_text: string;
  status: GuestRequestStatus;
  review_decision: ReviewDecision | null;
  clarification_question: string | null;
  interpreted_data: GuestRequestInterpretation | null;
  staff_notes: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface GuestRequestListResponse {
  items: GuestRequest[];
  total: number;
  limit: number;
  offset: number;
}

export interface CreateGuestRequestPayload {
  room_id: number;
  original_text: string;
}

export interface GuestRequestReviewPayload {
  staff_notes?: string | null;
}

export interface GuestRequestDecisionPayload {
  decision: ReviewDecision;
  clarification_question?: string | null;
  staff_notes?: string | null;
}

export interface ApiErrorDetail {
  field: string;
  message: string;
  type: string;
}

export interface ApiErrorPayload {
  code: string;
  message: string;
  details: ApiErrorDetail[];
}

export interface ApiErrorResponse {
  error: ApiErrorPayload;
}
