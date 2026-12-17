from datetime import date, datetime, timezone
from unittest.mock import MagicMock

from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.models.cleaner import Cleaner
from app.models.cleaning_task import CleaningTask
from app.models.room import Room
from app.repositories.room_repository import BoardRow, RoomRepository
from app.services.board_service import BoardService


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


def build_task(
    task_id: int,
    room_id: int,
    status: TaskStatus = TaskStatus.PENDING,
    task_type: TaskType = TaskType.CHECKOUT_CLEAN,
    cleaner_id: int | None = None,
) -> CleaningTask:
    now = datetime.now(timezone.utc)
    return CleaningTask(
        id=task_id,
        room_id=room_id,
        cleaner_id=cleaner_id,
        task_type=task_type,
        status=status,
        created_at=now,
        updated_at=now,
        completed_at=now if status == TaskStatus.COMPLETED else None,
    )


def build_cleaner(cleaner_id: int, name: str, active: bool = True) -> Cleaner:
    now = datetime.now(timezone.utc)
    return Cleaner(
        id=cleaner_id,
        name=name,
        active=active,
        created_at=now,
        updated_at=now,
    )


def test_get_board_returns_empty_list_when_no_rooms():
    room_repository = MagicMock(spec=RoomRepository)
    room_repository.list_board_rows.return_value = []
    service = BoardService(room_repository)

    result = service.get_board()

    assert result == []
    room_repository.list_board_rows.assert_called_once_with()


def test_get_board_maps_rooms_tasks_and_cleaners():
    room_repository = MagicMock(spec=RoomRepository)
    room_101 = build_room(1, "101", RoomStatus.OCCUPIED, date(2027, 1, 10))
    room_102 = build_room(2, "102", RoomStatus.DIRTY)
    room_103 = build_room(3, "103", RoomStatus.DIRTY)
    task_102 = build_task(10, 2, status=TaskStatus.PENDING, cleaner_id=None)
    task_103 = build_task(11, 3, status=TaskStatus.IN_PROGRESS, cleaner_id=5)
    cleaner = build_cleaner(5, "Elena Navarro")
    room_repository.list_board_rows.return_value = [
        BoardRow(room=room_101, active_task=None, cleaner=None),
        BoardRow(room=room_102, active_task=task_102, cleaner=None),
        BoardRow(room=room_103, active_task=task_103, cleaner=cleaner),
    ]
    service = BoardService(room_repository)

    result = service.get_board()

    assert len(result) == 3
    assert result[0].room_number == "101"
    assert result[0].arrival_date == date(2027, 1, 10)
    assert result[0].active_task is None
    assert result[1].active_task is not None
    assert result[1].active_task.id == 10
    assert result[1].active_task.cleaner is None
    assert result[2].active_task is not None
    assert result[2].active_task.id == 11
    assert result[2].active_task.status == TaskStatus.IN_PROGRESS
    assert result[2].active_task.cleaner is not None
    assert result[2].active_task.cleaner.id == 5
    assert result[2].active_task.cleaner.name == "Elena Navarro"


def test_get_board_excludes_completed_tasks_defensively():
    room_repository = MagicMock(spec=RoomRepository)
    room_104 = build_room(4, "104", RoomStatus.READY)
    completed_task = build_task(12, 4, status=TaskStatus.COMPLETED, cleaner_id=5)
    cleaner = build_cleaner(5, "Elena Navarro")
    room_repository.list_board_rows.return_value = [
        BoardRow(room=room_104, active_task=completed_task, cleaner=cleaner),
    ]
    service = BoardService(room_repository)

    result = service.get_board()

    assert len(result) == 1
    assert result[0].room_number == "104"
    assert result[0].active_task is None
