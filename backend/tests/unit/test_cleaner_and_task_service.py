from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import (
    CleanerNotFoundError,
    InactiveCleanerError,
    InvalidTaskTransitionError,
    TaskAlreadyAssignedError,
    TaskNotFoundError,
)
from app.domain.enums import TaskStatus, TaskType
from app.models.cleaner import Cleaner
from app.models.cleaning_task import CleaningTask
from app.repositories.cleaner_repository import CleanerRepository
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.services.cleaner_service import CleanerService
from app.services.task_service import TaskService


def build_cleaner(cleaner_id: int, name: str, active: bool = True) -> Cleaner:
    now = datetime.now(timezone.utc)
    return Cleaner(
        id=cleaner_id,
        name=name,
        active=active,
        created_at=now,
        updated_at=now,
    )


def build_task(
    task_id: int,
    status: TaskStatus = TaskStatus.PENDING,
    cleaner_id: int | None = None,
) -> CleaningTask:
    old = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    return CleaningTask(
        id=task_id,
        room_id=10,
        cleaner_id=cleaner_id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=status,
        created_at=old,
        updated_at=old,
        completed_at=None,
    )


def test_list_active_cleaners_returns_repository_results():
    cleaner_repository = MagicMock(spec=CleanerRepository)
    expected = [build_cleaner(1, "Elena Navarro"), build_cleaner(2, "Marcus Vance")]
    cleaner_repository.list_active.return_value = expected
    service = CleanerService(cleaner_repository)

    result = service.list_active_cleaners()

    assert result == expected
    cleaner_repository.list_active.assert_called_once_with()


def test_assign_active_cleaner_to_pending_task_succeeds():
    task_repository = MagicMock(spec=CleaningTaskRepository)
    cleaner_repository = MagicMock(spec=CleanerRepository)
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=None)
    original_updated_at = task.updated_at
    cleaner = build_cleaner(5, "Elena Navarro", active=True)
    task_repository.get_by_id.return_value = task
    cleaner_repository.get_by_id.return_value = cleaner
    task_repository.save.side_effect = lambda item: item
    service = TaskService(task_repository, cleaner_repository)

    assigned = service.assign_cleaner(task_id=1, cleaner_id=5)

    assert assigned.cleaner_id == 5
    assert assigned.status == TaskStatus.PENDING
    assert assigned.updated_at > original_updated_at
    assert assigned.updated_at.tzinfo is not None
    task_repository.save.assert_called_once_with(task)
    task_repository.commit.assert_called_once_with()


def test_assign_cleaner_raises_404_when_task_missing():
    task_repository = MagicMock(spec=CleaningTaskRepository)
    cleaner_repository = MagicMock(spec=CleanerRepository)
    task_repository.get_by_id.return_value = None
    service = TaskService(task_repository, cleaner_repository)

    with pytest.raises(TaskNotFoundError) as exc_info:
        service.assign_cleaner(task_id=999, cleaner_id=1)

    assert exc_info.value.code == "TASK_NOT_FOUND"
    assert exc_info.value.status_code == 404
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_assign_cleaner_raises_404_when_cleaner_missing():
    task_repository = MagicMock(spec=CleaningTaskRepository)
    cleaner_repository = MagicMock(spec=CleanerRepository)
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=None)
    task_repository.get_by_id.return_value = task
    cleaner_repository.get_by_id.return_value = None
    service = TaskService(task_repository, cleaner_repository)

    with pytest.raises(CleanerNotFoundError) as exc_info:
        service.assign_cleaner(task_id=1, cleaner_id=999)

    assert exc_info.value.code == "CLEANER_NOT_FOUND"
    assert exc_info.value.status_code == 404
    assert task.cleaner_id is None
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_assign_cleaner_raises_409_when_cleaner_inactive():
    task_repository = MagicMock(spec=CleaningTaskRepository)
    cleaner_repository = MagicMock(spec=CleanerRepository)
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=None)
    cleaner = build_cleaner(5, "Marcus Vance", active=False)
    task_repository.get_by_id.return_value = task
    cleaner_repository.get_by_id.return_value = cleaner
    service = TaskService(task_repository, cleaner_repository)

    with pytest.raises(InactiveCleanerError) as exc_info:
        service.assign_cleaner(task_id=1, cleaner_id=5)

    assert exc_info.value.code == "CLEANER_INACTIVE"
    assert exc_info.value.status_code == 409
    assert task.cleaner_id is None
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


@pytest.mark.parametrize("status", [TaskStatus.IN_PROGRESS, TaskStatus.COMPLETED])
def test_assign_cleaner_raises_409_when_task_not_pending(status: TaskStatus):
    task_repository = MagicMock(spec=CleaningTaskRepository)
    cleaner_repository = MagicMock(spec=CleanerRepository)
    task = build_task(1, status=status, cleaner_id=None)
    task_repository.get_by_id.return_value = task
    service = TaskService(task_repository, cleaner_repository)

    with pytest.raises(InvalidTaskTransitionError) as exc_info:
        service.assign_cleaner(task_id=1, cleaner_id=5)

    assert exc_info.value.code == "INVALID_TASK_TRANSITION"
    assert exc_info.value.status_code == 409
    assert task.cleaner_id is None
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_assign_cleaner_raises_409_when_task_already_assigned():
    task_repository = MagicMock(spec=CleaningTaskRepository)
    cleaner_repository = MagicMock(spec=CleanerRepository)
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=3)
    task_repository.get_by_id.return_value = task
    service = TaskService(task_repository, cleaner_repository)

    with pytest.raises(TaskAlreadyAssignedError) as exc_info:
        service.assign_cleaner(task_id=1, cleaner_id=5)

    assert exc_info.value.code == "TASK_ALREADY_ASSIGNED"
    assert exc_info.value.status_code == 409
    assert task.cleaner_id == 3
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_assign_cleaner_rolls_back_when_persistence_fails():
    task_repository = MagicMock(spec=CleaningTaskRepository)
    cleaner_repository = MagicMock(spec=CleanerRepository)
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=None)
    cleaner = build_cleaner(5, "Elena Navarro", active=True)
    task_repository.get_by_id.return_value = task
    cleaner_repository.get_by_id.return_value = cleaner
    task_repository.commit.side_effect = RuntimeError("db failure")
    service = TaskService(task_repository, cleaner_repository)

    with pytest.raises(RuntimeError):
        service.assign_cleaner(task_id=1, cleaner_id=5)

    task_repository.save.assert_called_once_with(task)
    task_repository.rollback.assert_called_once_with()
