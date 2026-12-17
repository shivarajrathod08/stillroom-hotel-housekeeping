from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.enums import GuestRequestStatus
from app.models.guest_request import MAX_GUEST_REQUEST_LENGTH

MAX_STAFF_NOTES_LENGTH = 1000


class CreateGuestRequestRequest(BaseModel):
    room_id: int = Field(gt=0)
    original_text: str = Field(min_length=1, max_length=MAX_GUEST_REQUEST_LENGTH)

    @field_validator("room_id", mode="before")
    @classmethod
    def reject_boolean_room_id(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("room_id must be a positive integer")
        return value

    @field_validator("original_text")
    @classmethod
    def validate_non_blank_original_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("original_text must not be empty or whitespace")
        return value


class GuestRequestReviewRequest(BaseModel):
    staff_notes: str | None = Field(default=None, max_length=MAX_STAFF_NOTES_LENGTH)


class GuestRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    room_id: int
    original_text: str
    status: GuestRequestStatus
    interpreted_data: dict[str, Any] | None
    staff_notes: str | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class GuestRequestListResponse(BaseModel):
    items: list[GuestRequestResponse]
    total: int
    limit: int
    offset: int
