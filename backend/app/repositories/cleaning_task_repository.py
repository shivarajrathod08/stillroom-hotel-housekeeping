from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.cleaning_task import CleaningTask


class CleaningTaskRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def save(self, task: CleaningTask) -> CleaningTask:
        self.db.add(task)
        self.db.flush()
        self.db.refresh(task)
        return task

    def list_by_room_id(self, room_id: int) -> list[CleaningTask]:
        statement = (
            select(CleaningTask)
            .where(CleaningTask.room_id == room_id)
            .order_by(CleaningTask.id.asc())
        )
        return list(self.db.scalars(statement).all())
