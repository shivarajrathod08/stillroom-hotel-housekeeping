from datetime import date

from pydantic import BaseModel, ConfigDict

from app.domain.enums import ArrivalPriority, RoomStatus, TaskStatus, TaskType


class BoardCleanerSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class BoardActiveTaskSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_type: TaskType
    status: TaskStatus
    cleaner: BoardCleanerSummary | None


class BoardRoomSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    room_number: str
    status: RoomStatus
    arrival_date: date | None
    arrival_priority: ArrivalPriority | None
    active_task: BoardActiveTaskSummary | None


class BoardResponse(BaseModel):
    rooms: list[BoardRoomSummary]
