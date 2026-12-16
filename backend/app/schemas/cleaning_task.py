from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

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


class AssignCleanerRequest(BaseModel):
    cleaner_id: int = Field(gt=0)
