from app.core.exceptions import (
    CleanerNotFoundError,
    InactiveCleanerError,
    InvalidTaskTransitionError,
    TaskAlreadyAssignedError,
    TaskNotFoundError,
)
from app.domain.enums import TaskStatus
from app.models.cleaning_task import CleaningTask
from app.models.room import utc_now
from app.repositories.cleaner_repository import CleanerRepository
from app.repositories.cleaning_task_repository import CleaningTaskRepository


class TaskService:
    def __init__(
        self,
        cleaning_task_repository: CleaningTaskRepository,
        cleaner_repository: CleanerRepository,
    ) -> None:
        self.cleaning_task_repository = cleaning_task_repository
        self.cleaner_repository = cleaner_repository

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
