from dataclasses import dataclass

from app.core.exceptions import (
    CleanerNotFoundError,
    InactiveCleanerError,
    InvalidRoomTransitionError,
    InvalidTaskTransitionError,
    RoomNotFoundError,
    TaskAlreadyAssignedError,
    TaskAlreadyCompletedError,
    TaskNotAssignedError,
    TaskNotFoundError,
)
from app.domain.enums import RoomStatus, TaskStatus
from app.models.cleaning_task import CleaningTask
from app.models.room import Room, utc_now
from app.repositories.cleaner_repository import CleanerRepository
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.repositories.room_repository import RoomRepository


@dataclass(frozen=True)
class TaskCompletionResult:
    task: CleaningTask
    room: Room


class TaskService:
    def __init__(
        self,
        cleaning_task_repository: CleaningTaskRepository,
        cleaner_repository: CleanerRepository,
        room_repository: RoomRepository,
    ) -> None:
        self.cleaning_task_repository = cleaning_task_repository
        self.cleaner_repository = cleaner_repository
        self.room_repository = room_repository

    def assign_cleaner(self, task_id: int, cleaner_id: int) -> CleaningTask:
        task = self.cleaning_task_repository.get_by_id(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)
        if task.status != TaskStatus.PENDING:
            raise InvalidTaskTransitionError(
                f"Cannot assign cleaner to task {task_id} in status {task.status.value}."
            )
        if task.cleaner_id is not None:
            raise TaskAlreadyAssignedError(task_id)
        cleaner = self.cleaner_repository.get_by_id(cleaner_id)
        if cleaner is None:
            raise CleanerNotFoundError(cleaner_id)
        if not cleaner.active:
            raise InactiveCleanerError(cleaner_id)
        task.cleaner_id = cleaner.id
        task.updated_at = utc_now()
        try:
            saved_task = self.cleaning_task_repository.save(task)
            self.cleaning_task_repository.commit()
        except Exception:
            self.cleaning_task_repository.rollback()
            raise
        return saved_task

    def complete_task(self, task_id: int) -> TaskCompletionResult:
        task = self.cleaning_task_repository.get_by_id(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)
        if task.status == TaskStatus.COMPLETED:
            raise TaskAlreadyCompletedError(task_id)
        if task.status != TaskStatus.PENDING:
            raise InvalidTaskTransitionError(
                f"Cannot complete task {task_id} in status {task.status.value}."
            )
        if task.cleaner_id is None:
            raise TaskNotAssignedError(task_id)
        cleaner = self.cleaner_repository.get_by_id(task.cleaner_id)
        if cleaner is None:
            raise CleanerNotFoundError(task.cleaner_id)
        if not cleaner.active:
            raise InactiveCleanerError(cleaner.id)
        room = self.room_repository.get_by_id(task.room_id)
        if room is None:
            raise RoomNotFoundError(task.room_id)
        if room.status != RoomStatus.DIRTY:
            raise InvalidRoomTransitionError(
                f"Cannot complete cleaning task for room {room.room_number} in status {room.status.value}."
            )
        now = utc_now()
        task.status = TaskStatus.COMPLETED
        task.completed_at = now
        task.updated_at = now
        room.status = RoomStatus.READY
        room.updated_at = now
        try:
            saved_task = self.cleaning_task_repository.save(task)
            saved_room = self.room_repository.save(room)
            self.cleaning_task_repository.commit()
        except Exception:
            self.cleaning_task_repository.rollback()
            raise
        return TaskCompletionResult(task=saved_task, room=saved_room)
