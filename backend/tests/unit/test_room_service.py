from datetime import date, datetime, timezone
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import InvalidRoomTransitionError, RoomNotFoundError
from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.models.cleaning_task import CleaningTask
from app.models.room import Room
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.repositories.room_repository import RoomRepository
from app.services.room_service import CheckoutResult, RoomService


def build_room(
    room_id: int,
    room_number: str,
    status: RoomStatus,
    arrival_date: date | None = None,
) -> Room:
    now = datetime.now(timezone.utc)
    return Room(
        id=room_id,
        room_number=room_number,
        status=status,
        arrival_date=arrival_date,
        created_at=now,
        updated_at=now,
    )


def build_service() -> tuple[RoomService, MagicMock, MagicMock]:
    room_repository = MagicMock(spec=RoomRepository)
    task_repository = MagicMock(spec=CleaningTaskRepository)
    task_repository.save.side_effect = lambda task: task
    service = RoomService(room_repository, task_repository)
    return service, room_repository, task_repository


def test_list_rooms_returns_rooms_from_repository():
    service, room_repository, _ = build_service()
    expected = [
        build_room(1, "101", RoomStatus.OCCUPIED),
        build_room(2, "102", RoomStatus.DIRTY, date(2027, 1, 10)),
    ]
    room_repository.list_all.return_value = expected

    result = service.list_rooms()

    assert result == expected
    room_repository.list_all.assert_called_once_with()


def test_get_room_returns_matching_room():
    service, room_repository, _ = build_service()
    expected = build_room(1, "101", RoomStatus.OCCUPIED)
    room_repository.get_by_id.return_value = expected

    result = service.get_room(1)

    assert result == expected
    room_repository.get_by_id.assert_called_once_with(1)


def test_get_room_raises_not_found_when_missing():
    service, room_repository, _ = build_service()
    room_repository.get_by_id.return_value = None

    with pytest.raises(RoomNotFoundError) as exc_info:
        service.get_room(999)

    assert exc_info.value.code == "ROOM_NOT_FOUND"
    assert exc_info.value.status_code == 404
    room_repository.get_by_id.assert_called_once_with(999)


def test_checkout_occupied_room_transitions_to_dirty_and_creates_task():
    service, room_repository, task_repository = build_service()
    room = build_room(1, "101", RoomStatus.OCCUPIED)
    original_updated_at = room.updated_at
    room_repository.get_by_id.return_value = room

    result = service.checkout_room(1)

    assert isinstance(result, CheckoutResult)
    assert result.room.status == RoomStatus.DIRTY
    assert result.room.updated_at >= original_updated_at
    assert result.room.updated_at.tzinfo is not None
    assert isinstance(result.task, CleaningTask)
    assert result.task.room_id == 1
    assert result.task.task_type == TaskType.CHECKOUT_CLEAN
    assert result.task.status == TaskStatus.PENDING
    room_repository.save.assert_called_once_with(room)
    task_repository.save.assert_called_once()
    room_repository.commit.assert_called_once_with()


def test_checkout_missing_room_raises_not_found_without_creating_task():
    service, room_repository, task_repository = build_service()
    room_repository.get_by_id.return_value = None

    with pytest.raises(RoomNotFoundError) as exc_info:
        service.checkout_room(999)

    assert exc_info.value.code == "ROOM_NOT_FOUND"
    assert exc_info.value.status_code == 404
    room_repository.save.assert_not_called()
    task_repository.save.assert_not_called()
    room_repository.commit.assert_not_called()


@pytest.mark.parametrize("initial_status", [RoomStatus.DIRTY, RoomStatus.READY])
def test_checkout_non_occupied_room_raises_conflict_without_creating_task(
    initial_status: RoomStatus,
):
    service, room_repository, task_repository = build_service()
    room = build_room(2, "102", initial_status)
    room_repository.get_by_id.return_value = room

    with pytest.raises(InvalidRoomTransitionError) as exc_info:
        service.checkout_room(2)

    assert exc_info.value.code == "INVALID_ROOM_TRANSITION"
    assert exc_info.value.status_code == 409
    assert room.status == initial_status
    room_repository.save.assert_not_called()
    task_repository.save.assert_not_called()
    room_repository.commit.assert_not_called()


def test_checkout_rolls_back_transaction_when_task_creation_fails():
    service, room_repository, task_repository = build_service()
    room = build_room(1, "101", RoomStatus.OCCUPIED)
    room_repository.get_by_id.return_value = room
    task_repository.save.side_effect = RuntimeError("task failure")

    with pytest.raises(RuntimeError):
        service.checkout_room(1)

    room_repository.save.assert_called_once_with(room)
    task_repository.save.assert_called_once()
    room_repository.commit.assert_not_called()
    room_repository.rollback.assert_called_once_with()


def test_checkout_rolls_back_transaction_when_commit_fails():
    service, room_repository, task_repository = build_service()
    room = build_room(1, "101", RoomStatus.OCCUPIED)
    room_repository.get_by_id.return_value = room
    room_repository.commit.side_effect = RuntimeError("commit failure")

    with pytest.raises(RuntimeError):
        service.checkout_room(1)

    room_repository.save.assert_called_once_with(room)
    task_repository.save.assert_called_once()
    room_repository.rollback.assert_called_once_with()


def test_checkout_converts_integrity_error_to_conflict():
    service, room_repository, task_repository = build_service()
    room = build_room(1, "101", RoomStatus.OCCUPIED)
    room_repository.get_by_id.return_value = room
    task_repository.save.side_effect = IntegrityError(
        "insert",
        {},
        Exception("uq_cleaning_tasks_active_room"),
    )

    with pytest.raises(InvalidRoomTransitionError) as exc_info:
        service.checkout_room(1)

    assert exc_info.value.code == "INVALID_ROOM_TRANSITION"
    assert exc_info.value.status_code == 409
    room_repository.rollback.assert_called_once_with()
    room_repository.commit.assert_not_called()
