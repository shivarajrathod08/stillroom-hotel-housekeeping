export const API_ENDPOINTS = {
  health: "/api/v1/health",
  board: "/api/v1/board",
  rooms: "/api/v1/rooms",
  room: (roomId: number) => `/api/v1/rooms/${roomId}`,
  roomCheckout: (roomId: number) => `/api/v1/rooms/${roomId}/checkout`,
  cleaners: "/api/v1/cleaners",
  tasks: "/api/v1/tasks",
  assignTask: (taskId: number) => `/api/v1/tasks/${taskId}/assign`,
  completeTask: (taskId: number) => `/api/v1/tasks/${taskId}/complete`,
  guestRequests: "/api/v1/guest-requests",
  guestRequest: (requestId: number) => `/api/v1/guest-requests/${requestId}`,
  interpretGuestRequest: (requestId: number) =>
    `/api/v1/guest-requests/${requestId}/interpret`,
  decideGuestRequest: (requestId: number) =>
    `/api/v1/guest-requests/${requestId}/decision`,
  reviewGuestRequest: (requestId: number) =>
    `/api/v1/guest-requests/${requestId}/review`,
} as const;
