from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.domain.enums import RoomStatus


class RoomResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    room_number: str
    status: RoomStatus
    arrival_date: date | None
    created_at: datetime
    updated_at: datetime
