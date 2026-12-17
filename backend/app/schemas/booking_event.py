from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.enums import BookingEventStatus, BookingEventType
from app.models.booking_event import MAX_BOOKING_EVENT_ID_LENGTH
from app.schemas.cleaning_task import CleaningTaskResponse
from app.schemas.room import RoomResponse


class BookingEventOutcome(str, Enum):
    APPLIED = "APPLIED"
    DUPLICATE = "DUPLICATE"
    IGNORED_STALE = "IGNORED_STALE"
    REJECTED_INVALID_STATE = "REJECTED_INVALID_STATE"


class BookingEventRequest(BaseModel):
    event_id: str = Field(min_length=1, max_length=MAX_BOOKING_EVENT_ID_LENGTH)
    event_type: BookingEventType
    room_id: int = Field(gt=0)
    occurred_at: datetime

    @field_validator("event_id")
    @classmethod
    def validate_non_blank_event_id(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("event_id must not be empty or whitespace")
        return stripped

    @field_validator("room_id", mode="before")
    @classmethod
    def reject_boolean_room_id(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("room_id must be a positive integer")
        return value

    @field_validator("occurred_at")
    @classmethod
    def require_timezone_aware_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must include timezone information")
        return value.astimezone(timezone.utc)


class BookingEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    event_type: BookingEventType
    room_id: int
    occurred_at: datetime
    processing_status: BookingEventStatus
    duplicate: bool
    outcome: BookingEventOutcome
    received_at: datetime
    room: RoomResponse
    task: CleaningTaskResponse | None = None
