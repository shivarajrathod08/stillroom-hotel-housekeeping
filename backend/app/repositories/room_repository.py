from dataclasses import dataclass

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.domain.enums import TaskStatus
from app.models.cleaner import Cleaner
from app.models.cleaning_task import CleaningTask
from app.models.room import Room


@dataclass(frozen=True)
class BoardRow:
    room: Room
    active_task: CleaningTask | None
    cleaner: Cleaner | None


class RoomRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self) -> list[Room]:
        statement = select(Room).order_by(Room.room_number.asc())
        return list(self.db.scalars(statement).all())

    def list_board_rows(self) -> list[BoardRow]:
        active_task_join = and_(
            CleaningTask.room_id == Room.id,
            CleaningTask.status != TaskStatus.COMPLETED,
        )
        statement = (
            select(Room, CleaningTask, Cleaner)
            .outerjoin(CleaningTask, active_task_join)
            .outerjoin(Cleaner, CleaningTask.cleaner_id == Cleaner.id)
            .order_by(Room.room_number.asc())
        )
        rows = self.db.execute(statement).all()
        return [
            BoardRow(room=room, active_task=task, cleaner=cleaner)
            for room, task, cleaner in rows
        ]

    def get_by_id(self, room_id: int) -> Room | None:
        statement = select(Room).where(Room.id == room_id)
        return self.db.scalar(statement)

    def get_by_id_for_update(self, room_id: int) -> Room | None:
        statement = select(Room).where(Room.id == room_id).with_for_update()
        return self.db.scalar(statement)

    def save(self, room: Room) -> Room:
        self.db.add(room)
        self.db.flush()
        self.db.refresh(room)
        return room

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
