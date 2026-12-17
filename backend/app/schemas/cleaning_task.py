from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.enums import TaskStatus, TaskType


class CleaningTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    room_id: int
    cleaner_id: int | None
    task_type: TaskType
    status: TaskStatus
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


def reject_boolean_int(value: object, field_name: str) -> object:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a positive integer")
    return value


class CreateCleaningTaskRequest(BaseModel):
    room_id: int = Field(gt=0)
    task_type: TaskType = TaskType.CHECKOUT_CLEAN

    @field_validator("room_id", mode="before")
    @classmethod
    def reject_boolean_room_id(cls, value: object) -> object:
        return reject_boolean_int(value, "room_id")


class AssignCleanerRequest(BaseModel):
    cleaner_id: int = Field(gt=0)

    @field_validator("cleaner_id", mode="before")
    @classmethod
    def reject_boolean_cleaner_id(cls, value: object) -> object:
        return reject_boolean_int(value, "cleaner_id")
