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
