class AppError(Exception):
    def __init__(
        self,
        message: str,
        code: str,
        status_code: int,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details if details is not None else []


class RoomNotFoundError(AppError):
    def __init__(self, room_id: int) -> None:
        super().__init__(
            message=f"Room {room_id} was not found.",
            code="ROOM_NOT_FOUND",
            status_code=404,
        )


class InvalidRoomTransitionError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            code="INVALID_ROOM_TRANSITION",
            status_code=409,
        )


class TaskNotFoundError(AppError):
    def __init__(self, task_id: int) -> None:
        super().__init__(
            message=f"Cleaning task {task_id} was not found.",
            code="TASK_NOT_FOUND",
            status_code=404,
        )


class CleanerNotFoundError(AppError):
    def __init__(self, cleaner_id: int) -> None:
        super().__init__(
            message=f"Cleaner {cleaner_id} was not found.",
            code="CLEANER_NOT_FOUND",
            status_code=404,
        )


class InactiveCleanerError(AppError):
    def __init__(self, cleaner_id: int) -> None:
        super().__init__(
            message=f"Cleaner {cleaner_id} is inactive.",
            code="CLEANER_INACTIVE",
            status_code=409,
        )


class InvalidTaskTransitionError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            code="INVALID_TASK_TRANSITION",
            status_code=409,
        )


class TaskAlreadyAssignedError(AppError):
    def __init__(self, task_id: int) -> None:
        super().__init__(
            message=f"Cleaning task {task_id} is already assigned.",
            code="TASK_ALREADY_ASSIGNED",
            status_code=409,
        )


class TaskAlreadyCompletedError(AppError):
    def __init__(self, task_id: int) -> None:
        super().__init__(
            message=f"Cleaning task {task_id} is already completed.",
            code="TASK_ALREADY_COMPLETED",
            status_code=409,
        )


class TaskNotAssignedError(AppError):
    def __init__(self, task_id: int) -> None:
        super().__init__(
            message=f"Cleaning task {task_id} must be assigned to an active cleaner before completion.",
            code="TASK_NOT_ASSIGNED",
            status_code=409,
        )


class GuestRequestNotFoundError(AppError):
    def __init__(self, request_id: int) -> None:
        super().__init__(
            message=f"Guest request {request_id} was not found.",
            code="GUEST_REQUEST_NOT_FOUND",
            status_code=404,
        )


class GuestRequestAlreadyReviewedError(AppError):
    def __init__(self, request_id: int) -> None:
        super().__init__(
            message=f"Guest request {request_id} has already been reviewed.",
            code="GUEST_REQUEST_ALREADY_REVIEWED",
            status_code=409,
        )


class GuestRequestAlreadyInterpretedError(AppError):
    def __init__(self, request_id: int) -> None:
        super().__init__(
            message=f"Guest request {request_id} has already been interpreted.",
            code="GUEST_REQUEST_ALREADY_INTERPRETED",
            status_code=409,
        )


class AIProviderUnavailableError(AppError):
    def __init__(self) -> None:
        super().__init__(
            message="AI interpretation is currently unavailable. The guest request remains saved for manual staff review.",
            code="AI_PROVIDER_UNAVAILABLE",
            status_code=503,
        )


class AIProviderRateLimitedError(AppError):
    def __init__(self) -> None:
        super().__init__(
            message="AI interpretation is temporarily rate limited. The guest request remains saved for manual staff review.",
            code="AI_PROVIDER_RATE_LIMITED",
            status_code=503,
        )


class AIInterpretationInvalidError(AppError):
    def __init__(self) -> None:
        super().__init__(
            message="AI response could not be validated. The guest request remains saved for manual staff review.",
            code="AI_INTERPRETATION_INVALID",
            status_code=502,
        )


class InvalidGuestRequestTransitionError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            code="INVALID_GUEST_REQUEST_TRANSITION",
            status_code=409,
        )


class InvalidClarificationQuestionError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=422,
        )


class BookingEventConflictError(AppError):
    def __init__(self, event_id: str) -> None:
        super().__init__(
            message=f"Booking event {event_id} was already received with a different payload.",
            code="BOOKING_EVENT_CONFLICT",
            status_code=409,
        )


class ActiveTaskExistsError(AppError):
    def __init__(self, room_number: str) -> None:
        super().__init__(
            message=f"Room {room_number} already has an active cleaning task.",
            code="ACTIVE_TASK_ALREADY_EXISTS",
            status_code=409,
        )
