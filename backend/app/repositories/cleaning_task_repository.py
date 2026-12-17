from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import TaskStatus
from app.models.cleaning_task import CleaningTask


class CleaningTaskRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, task_id: int) -> CleaningTask | None:
        statement = select(CleaningTask).where(CleaningTask.id == task_id)
        return self.db.scalar(statement)

    def get_by_id_for_update(self, task_id: int) -> CleaningTask | None:
        statement = (
            select(CleaningTask)
            .where(CleaningTask.id == task_id)
            .with_for_update()
        )
        return self.db.scalar(statement)

    def get_active_by_room_id(self, room_id: int) -> CleaningTask | None:
        statement = select(CleaningTask).where(
            CleaningTask.room_id == room_id,
            CleaningTask.status != TaskStatus.COMPLETED,
        )
        return self.db.scalar(statement)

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

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
