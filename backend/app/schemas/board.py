from datetime import date

from pydantic import BaseModel

from app.domain.enums import RoomStatus, TaskStatus, TaskType


class BoardCleanerSummary(BaseModel):
    id: int
    name: str


class BoardActiveTaskSummary(BaseModel):
    id: int
    task_type: TaskType
    status: TaskStatus
    cleaner: BoardCleanerSummary | None


class BoardRoomSummary(BaseModel):
    id: int
    room_number: str
    status: RoomStatus
    arrival_date: date | None
    active_task: BoardActiveTaskSummary | None


class BoardResponse(BaseModel):
    rooms: list[BoardRoomSummary]
