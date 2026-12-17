from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.enums import (
    CleaningPreference,
    GuestRequestStatus,
    ReviewDecision,
)
from app.models.guest_request import (
    MAX_CLARIFICATION_QUESTION_LENGTH,
    MAX_GUEST_REQUEST_LENGTH,
)

MAX_STAFF_NOTES_LENGTH = 1000


class RequestedItemInterpretation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_name: str = Field(min_length=1, max_length=100)
    quantity: int | None = Field(default=None, ge=1, le=50)
    notes: str | None = Field(default=None, max_length=200)

    @field_validator("item_name")
    @classmethod
    def validate_non_blank_item_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("item_name must not be empty or whitespace")
        return stripped

    @field_validator("quantity", mode="before")
    @classmethod
    def reject_boolean_quantity(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("quantity must be an integer or null")
        return value


class GuestRequestInterpretation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=300)
    requested_items: list[RequestedItemInterpretation] = Field(
        default_factory=list,
        max_length=20,
    )
    cleaning_preference: CleaningPreference
    special_instructions: str | None = Field(default=None, max_length=500)
    confidence: float = Field(ge=0.0, le=1.0)
    needs_clarification: bool
    clarification_reason: str | None = Field(default=None, max_length=300)

    @field_validator("summary")
    @classmethod
    def validate_non_blank_summary(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("summary must not be empty or whitespace")
        return stripped

    @field_validator("confidence", mode="before")
    @classmethod
    def reject_boolean_confidence(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("confidence must be a float between 0 and 1")
        return value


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


class GuestRequestDecisionRequest(BaseModel):
    decision: ReviewDecision
    clarification_question: str | None = Field(
        default=None,
        max_length=MAX_CLARIFICATION_QUESTION_LENGTH,
    )
    staff_notes: str | None = Field(default=None, max_length=MAX_STAFF_NOTES_LENGTH)

    @model_validator(mode="after")
    def validate_clarification_question_for_decision(self) -> "GuestRequestDecisionRequest":
        question = (
            self.clarification_question.strip()
            if self.clarification_question is not None
            else None
        )
        if self.decision == ReviewDecision.NEEDS_CLARIFICATION:
            if not question:
                raise ValueError(
                    "clarification_question is required when decision is NEEDS_CLARIFICATION"
                )
            self.clarification_question = question
            return self
        if question:
            raise ValueError(
                "clarification_question is only allowed when decision is NEEDS_CLARIFICATION"
            )
        self.clarification_question = None
        return self


class GuestRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    room_id: int
    original_text: str
    status: GuestRequestStatus
    review_decision: ReviewDecision | None = None
    clarification_question: str | None = None
    interpreted_data: GuestRequestInterpretation | None
    staff_notes: str | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class GuestRequestListResponse(BaseModel):
    items: list[GuestRequestResponse]
    total: int
    limit: int
    offset: int
