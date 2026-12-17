from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import (
    ActiveTaskExistsError,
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
from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.models.cleaner import Cleaner
from app.models.cleaning_task import CleaningTask
from app.models.room import Room
from app.repositories.cleaner_repository import CleanerRepository
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.repositories.room_repository import RoomRepository
from app.services.cleaner_service import CleanerService
from app.services.task_service import TaskCompletionResult, TaskService


def build_cleaner(cleaner_id: int, name: str, active: bool = True) -> Cleaner:
    now = datetime.now(timezone.utc)
    return Cleaner(
        id=cleaner_id,
        name=name,
        active=active,
        created_at=now,
        updated_at=now,
    )


def build_room(room_id: int, status: RoomStatus = RoomStatus.DIRTY) -> Room:
    old = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    return Room(
        id=room_id,
        room_number="101",
        status=status,
        created_at=old,
        updated_at=old,
    )


def build_task(
    task_id: int,
    status: TaskStatus = TaskStatus.PENDING,
    cleaner_id: int | None = None,
    room_id: int = 10,
) -> CleaningTask:
    old = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    return CleaningTask(
        id=task_id,
        room_id=room_id,
        cleaner_id=cleaner_id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=status,
        created_at=old,
        updated_at=old,
        completed_at=None,
    )


def build_task_service() -> tuple[TaskService, MagicMock, MagicMock, MagicMock]:
    task_repository = MagicMock(spec=CleaningTaskRepository)
    cleaner_repository = MagicMock(spec=CleanerRepository)
    room_repository = MagicMock(spec=RoomRepository)
    task_repository.save.side_effect = lambda item: item
    room_repository.save.side_effect = lambda item: item
    service = TaskService(task_repository, cleaner_repository, room_repository)
    return service, task_repository, cleaner_repository, room_repository


def test_list_active_cleaners_returns_repository_results():
    cleaner_repository = MagicMock(spec=CleanerRepository)
    expected = [build_cleaner(1, "Elena Navarro"), build_cleaner(2, "Marcus Vance")]
    cleaner_repository.list_active.return_value = expected
    service = CleanerService(cleaner_repository)

    result = service.list_active_cleaners()

    assert result == expected
    cleaner_repository.list_active.assert_called_once_with()


def test_assign_active_cleaner_to_pending_task_succeeds():
    service, task_repository, cleaner_repository, _ = build_task_service()
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=None)
    original_updated_at = task.updated_at
    cleaner = build_cleaner(5, "Elena Navarro", active=True)
    task_repository.get_by_id_for_update.return_value = task
    cleaner_repository.get_by_id.return_value = cleaner

    assigned = service.assign_cleaner(task_id=1, cleaner_id=5)

    assert assigned.cleaner_id == 5
    assert assigned.status == TaskStatus.PENDING
    assert assigned.updated_at > original_updated_at
    assert assigned.updated_at.tzinfo is not None
    task_repository.get_by_id_for_update.assert_called_once_with(1)
    task_repository.save.assert_called_once_with(task)
    task_repository.commit.assert_called_once_with()


def test_assign_cleaner_raises_404_when_task_missing():
    service, task_repository, _, _ = build_task_service()
    task_repository.get_by_id_for_update.return_value = None

    with pytest.raises(TaskNotFoundError) as exc_info:
        service.assign_cleaner(task_id=999, cleaner_id=1)

    assert exc_info.value.code == "TASK_NOT_FOUND"
    assert exc_info.value.status_code == 404
    task_repository.get_by_id_for_update.assert_called_once_with(999)
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_assign_cleaner_raises_404_when_cleaner_missing():
    service, task_repository, cleaner_repository, _ = build_task_service()
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=None)
    task_repository.get_by_id_for_update.return_value = task
    cleaner_repository.get_by_id.return_value = None

    with pytest.raises(CleanerNotFoundError) as exc_info:
        service.assign_cleaner(task_id=1, cleaner_id=999)

    assert exc_info.value.code == "CLEANER_NOT_FOUND"
    assert exc_info.value.status_code == 404
    assert task.cleaner_id is None
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_assign_cleaner_raises_409_when_cleaner_inactive():
    service, task_repository, cleaner_repository, _ = build_task_service()
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=None)
    cleaner = build_cleaner(5, "Marcus Vance", active=False)
    task_repository.get_by_id_for_update.return_value = task
    cleaner_repository.get_by_id.return_value = cleaner

    with pytest.raises(InactiveCleanerError) as exc_info:
        service.assign_cleaner(task_id=1, cleaner_id=5)

    assert exc_info.value.code == "CLEANER_INACTIVE"
    assert exc_info.value.status_code == 409
    assert task.cleaner_id is None
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


@pytest.mark.parametrize("status", [TaskStatus.IN_PROGRESS, TaskStatus.COMPLETED])
def test_assign_cleaner_raises_409_when_task_not_pending(status: TaskStatus):
    service, task_repository, _, _ = build_task_service()
    task = build_task(1, status=status, cleaner_id=None)
    task_repository.get_by_id_for_update.return_value = task

    with pytest.raises(InvalidTaskTransitionError) as exc_info:
        service.assign_cleaner(task_id=1, cleaner_id=5)

    assert exc_info.value.code == "INVALID_TASK_TRANSITION"
    assert exc_info.value.status_code == 409
    assert task.cleaner_id is None
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_assign_cleaner_raises_409_when_task_already_assigned():
    service, task_repository, _, _ = build_task_service()
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=3)
    task_repository.get_by_id_for_update.return_value = task

    with pytest.raises(TaskAlreadyAssignedError) as exc_info:
        service.assign_cleaner(task_id=1, cleaner_id=5)

    assert exc_info.value.code == "TASK_ALREADY_ASSIGNED"
    assert exc_info.value.status_code == 409
    assert task.cleaner_id == 3
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_assign_cleaner_rolls_back_when_persistence_fails():
    service, task_repository, cleaner_repository, _ = build_task_service()
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=None)
    cleaner = build_cleaner(5, "Elena Navarro", active=True)
    task_repository.get_by_id_for_update.return_value = task
    cleaner_repository.get_by_id.return_value = cleaner
    task_repository.commit.side_effect = RuntimeError("db failure")

    with pytest.raises(RuntimeError):
        service.assign_cleaner(task_id=1, cleaner_id=5)

    task_repository.save.assert_called_once_with(task)
    task_repository.rollback.assert_called_once_with()


def test_complete_assigned_pending_task_marks_completed_and_room_ready():
    service, task_repository, cleaner_repository, room_repository = build_task_service()
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=5, room_id=10)
    original_task_updated_at = task.updated_at
    cleaner = build_cleaner(5, "Elena Navarro", active=True)
    room = build_room(10, status=RoomStatus.DIRTY)
    original_room_updated_at = room.updated_at
    task_repository.get_by_id_for_update.return_value = task
    cleaner_repository.get_by_id.return_value = cleaner
    room_repository.get_by_id_for_update.return_value = room

    result = service.complete_task(task_id=1)

    assert isinstance(result, TaskCompletionResult)
    assert result.task.status == TaskStatus.COMPLETED
    assert result.task.completed_at is not None
    assert result.task.completed_at.tzinfo is not None
    assert result.task.updated_at > original_task_updated_at
    assert result.task.updated_at.tzinfo is not None
    assert result.room.status == RoomStatus.READY
    assert result.room.updated_at > original_room_updated_at
    assert result.room.updated_at.tzinfo is not None
    task_repository.get_by_id_for_update.assert_called_once_with(1)
    room_repository.get_by_id_for_update.assert_called_once_with(10)
    task_repository.save.assert_called_once_with(task)
    room_repository.save.assert_called_once_with(room)
    task_repository.commit.assert_called_once_with()


def test_complete_task_raises_404_when_task_missing():
    service, task_repository, _, room_repository = build_task_service()
    task_repository.get_by_id_for_update.return_value = None

    with pytest.raises(TaskNotFoundError) as exc_info:
        service.complete_task(task_id=999)

    assert exc_info.value.code == "TASK_NOT_FOUND"
    assert exc_info.value.status_code == 404
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    room_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_complete_task_raises_409_when_already_completed():
    service, task_repository, _, room_repository = build_task_service()
    task = build_task(1, status=TaskStatus.COMPLETED, cleaner_id=5)
    task_repository.get_by_id_for_update.return_value = task

    with pytest.raises(TaskAlreadyCompletedError) as exc_info:
        service.complete_task(task_id=1)

    assert exc_info.value.code == "TASK_ALREADY_COMPLETED"
    assert exc_info.value.status_code == 409
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    room_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_complete_task_raises_409_when_task_in_progress():
    service, task_repository, _, room_repository = build_task_service()
    task = build_task(1, status=TaskStatus.IN_PROGRESS, cleaner_id=5)
    task_repository.get_by_id_for_update.return_value = task

    with pytest.raises(InvalidTaskTransitionError) as exc_info:
        service.complete_task(task_id=1)

    assert exc_info.value.code == "INVALID_TASK_TRANSITION"
    assert exc_info.value.status_code == 409
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    room_repository.save.assert_not_called()


def test_complete_task_raises_409_when_task_unassigned():
    service, task_repository, _, room_repository = build_task_service()
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=None)
    task_repository.get_by_id_for_update.return_value = task

    with pytest.raises(TaskNotAssignedError) as exc_info:
        service.complete_task(task_id=1)

    assert exc_info.value.code == "TASK_NOT_ASSIGNED"
    assert exc_info.value.status_code == 409
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    room_repository.save.assert_not_called()


def test_complete_task_raises_409_when_cleaner_inactive():
    service, task_repository, cleaner_repository, room_repository = build_task_service()
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=5)
    cleaner = build_cleaner(5, "Marcus Vance", active=False)
    task_repository.get_by_id_for_update.return_value = task
    cleaner_repository.get_by_id.return_value = cleaner

    with pytest.raises(InactiveCleanerError) as exc_info:
        service.complete_task(task_id=1)

    assert exc_info.value.code == "CLEANER_INACTIVE"
    assert exc_info.value.status_code == 409
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    room_repository.save.assert_not_called()


@pytest.mark.parametrize("room_status", [RoomStatus.OCCUPIED, RoomStatus.READY])
def test_complete_task_raises_409_when_room_not_dirty(room_status: RoomStatus):
    service, task_repository, cleaner_repository, room_repository = build_task_service()
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=5, room_id=10)
    cleaner = build_cleaner(5, "Elena Navarro", active=True)
    room = build_room(10, status=room_status)
    task_repository.get_by_id_for_update.return_value = task
    cleaner_repository.get_by_id.return_value = cleaner
    room_repository.get_by_id_for_update.return_value = room

    with pytest.raises(InvalidRoomTransitionError) as exc_info:
        service.complete_task(task_id=1)

    assert exc_info.value.code == "INVALID_ROOM_TRANSITION"
    assert exc_info.value.status_code == 409
    assert task.status == TaskStatus.PENDING
    assert room.status == room_status
    task_repository.rollback.assert_called_once_with()
    task_repository.save.assert_not_called()
    room_repository.save.assert_not_called()


def test_complete_task_rolls_back_when_room_save_fails():
    service, task_repository, cleaner_repository, room_repository = build_task_service()
    task = build_task(1, status=TaskStatus.PENDING, cleaner_id=5, room_id=10)
    cleaner = build_cleaner(5, "Elena Navarro", active=True)
    room = build_room(10, status=RoomStatus.DIRTY)
    task_repository.get_by_id_for_update.return_value = task
    cleaner_repository.get_by_id.return_value = cleaner
    room_repository.get_by_id_for_update.return_value = room
    room_repository.save.side_effect = RuntimeError("room save failed")

    with pytest.raises(RuntimeError):
        service.complete_task(task_id=1)

    task_repository.save.assert_called_once_with(task)
    room_repository.save.assert_called_once_with(room)
    task_repository.commit.assert_not_called()
    task_repository.rollback.assert_called_once_with()


def test_create_task_for_dirty_room_without_active_task_succeeds():
    service, task_repository, _, room_repository = build_task_service()
    room = build_room(10, status=RoomStatus.DIRTY)
    room_repository.get_by_id_for_update.return_value = room
    task_repository.get_active_by_room_id.return_value = None

    created = service.create_task(room_id=10, task_type=TaskType.CHECKOUT_CLEAN)

    assert created.room_id == 10
    assert created.task_type == TaskType.CHECKOUT_CLEAN
    assert created.status == TaskStatus.PENDING
    assert created.cleaner_id is None
    assert created.created_at.tzinfo is not None
    assert created.updated_at.tzinfo is not None
    room_repository.get_by_id_for_update.assert_called_once_with(10)
    task_repository.get_active_by_room_id.assert_called_once_with(10)
    task_repository.save.assert_called_once()
    task_repository.commit.assert_called_once_with()


def test_create_task_raises_404_when_room_missing():
    service, task_repository, _, room_repository = build_task_service()
    room_repository.get_by_id_for_update.return_value = None

    with pytest.raises(RoomNotFoundError) as exc_info:
        service.create_task(room_id=999, task_type=TaskType.CHECKOUT_CLEAN)

    assert exc_info.value.code == "ROOM_NOT_FOUND"
    assert exc_info.value.status_code == 404
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


@pytest.mark.parametrize("room_status", [RoomStatus.OCCUPIED, RoomStatus.READY])
def test_create_task_raises_409_when_room_not_dirty(room_status: RoomStatus):
    service, task_repository, _, room_repository = build_task_service()
    room = build_room(10, status=room_status)
    room_repository.get_by_id_for_update.return_value = room

    with pytest.raises(InvalidRoomTransitionError) as exc_info:
        service.create_task(room_id=10, task_type=TaskType.CHECKOUT_CLEAN)

    assert exc_info.value.code == "INVALID_ROOM_TRANSITION"
    assert exc_info.value.status_code == 409
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_create_task_raises_409_when_active_task_exists():
    service, task_repository, _, room_repository = build_task_service()
    room = build_room(10, status=RoomStatus.DIRTY)
    existing = build_task(55, status=TaskStatus.PENDING, room_id=10)
    room_repository.get_by_id_for_update.return_value = room
    task_repository.get_active_by_room_id.return_value = existing

    with pytest.raises(ActiveTaskExistsError) as exc_info:
        service.create_task(room_id=10, task_type=TaskType.STAYOVER_CLEAN)

    assert exc_info.value.code == "ACTIVE_TASK_ALREADY_EXISTS"
    assert exc_info.value.status_code == 409
    task_repository.save.assert_not_called()
    task_repository.commit.assert_not_called()


def test_create_task_rolls_back_and_converts_integrity_error_to_conflict():
    service, task_repository, _, room_repository = build_task_service()
    room = build_room(10, status=RoomStatus.DIRTY)
    room_repository.get_by_id_for_update.return_value = room
    task_repository.get_active_by_room_id.return_value = None
    task_repository.save.side_effect = IntegrityError("insert", {}, Exception("uq_cleaning_tasks_active_room"))

    with pytest.raises(ActiveTaskExistsError) as exc_info:
        service.create_task(room_id=10, task_type=TaskType.CHECKOUT_CLEAN)

    assert exc_info.value.code == "ACTIVE_TASK_ALREADY_EXISTS"
    assert exc_info.value.status_code == 409
    task_repository.rollback.assert_called_once_with()
    task_repository.commit.assert_not_called()


def test_create_task_rolls_back_on_unexpected_persistence_error():
    service, task_repository, _, room_repository = build_task_service()
    room = build_room(10, status=RoomStatus.DIRTY)
    room_repository.get_by_id_for_update.return_value = room
    task_repository.get_active_by_room_id.return_value = None
    task_repository.save.side_effect = RuntimeError("unexpected failure")

    with pytest.raises(RuntimeError):
        service.create_task(room_id=10, task_type=TaskType.CHECKOUT_CLEAN)

    task_repository.rollback.assert_called_once_with()
    task_repository.commit.assert_not_called()
