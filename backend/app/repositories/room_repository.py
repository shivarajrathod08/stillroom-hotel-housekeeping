from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.room import Room


class RoomRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self) -> list[Room]:
        statement = select(Room).order_by(Room.room_number.asc())
        return list(self.db.scalars(statement).all())

    def get_by_id(self, room_id: int) -> Room | None:
        statement = select(Room).where(Room.id == room_id)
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
