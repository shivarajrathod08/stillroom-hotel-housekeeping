from datetime import date, datetime, timezone
from unittest.mock import MagicMock

from app.domain.enums import ArrivalPriority, RoomStatus, TaskStatus, TaskType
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
    assert [item.room_number for item in result] == ["102", "103", "101"]
    assert result[0].active_task is not None
    assert result[0].active_task.id == 10
    assert result[0].active_task.cleaner is None
    assert result[0].arrival_priority == ArrivalPriority.NO_SCHEDULED_ARRIVAL
    assert result[1].active_task is not None
    assert result[1].active_task.id == 11
    assert result[1].active_task.status == TaskStatus.IN_PROGRESS
    assert result[1].active_task.cleaner is not None
    assert result[1].active_task.cleaner.id == 5
    assert result[1].active_task.cleaner.name == "Elena Navarro"
    assert result[2].room_number == "101"
    assert result[2].arrival_date == date(2027, 1, 10)
    assert result[2].arrival_priority is None
    assert result[2].active_task is None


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
    assert result[0].arrival_priority is None


def test_get_board_prioritizes_dirty_arrivals_before_occupied_and_ready():
    room_repository = MagicMock(spec=RoomRepository)
    fixed_utc_now = datetime(2027, 1, 10, 14, 0, tzinfo=timezone.utc)

    rows = [
        BoardRow(
            room=build_room(1, "110", RoomStatus.READY, date(2027, 1, 10)),
            active_task=build_task(100, 1, status=TaskStatus.COMPLETED, cleaner_id=1),
            cleaner=build_cleaner(1, "Elena Navarro"),
        ),
        BoardRow(
            room=build_room(2, "109", RoomStatus.READY, None),
            active_task=None,
            cleaner=None,
        ),
        BoardRow(
            room=build_room(3, "108", RoomStatus.OCCUPIED, None),
            active_task=None,
            cleaner=None,
        ),
        BoardRow(
            room=build_room(4, "107", RoomStatus.OCCUPIED, date(2027, 1, 11)),
            active_task=None,
            cleaner=None,
        ),
        BoardRow(
            room=build_room(5, "106", RoomStatus.DIRTY, None),
            active_task=None,
            cleaner=None,
        ),
        BoardRow(
            room=build_room(6, "104", RoomStatus.DIRTY, date(2027, 1, 13)),
            active_task=build_task(101, 6),
            cleaner=None,
        ),
        BoardRow(
            room=build_room(7, "105", RoomStatus.DIRTY, date(2027, 1, 11)),
            active_task=None,
            cleaner=None,
        ),
        BoardRow(
            room=build_room(8, "103", RoomStatus.DIRTY, date(2027, 1, 11)),
            active_task=build_task(102, 8),
            cleaner=None,
        ),
        BoardRow(
            room=build_room(9, "102", RoomStatus.DIRTY, date(2027, 1, 10)),
            active_task=build_task(103, 9),
            cleaner=None,
        ),
        BoardRow(
            room=build_room(10, "101", RoomStatus.DIRTY, date(2027, 1, 10)),
            active_task=None,
            cleaner=None,
        ),
    ]
    room_repository.list_board_rows.return_value = rows
    service = BoardService(
        room_repository,
        hotel_timezone="UTC",
        now_provider=lambda: fixed_utc_now,
    )

    result = service.get_board()

    assert [item.room_number for item in result] == [
        "101",
        "102",
        "103",
        "105",
        "104",
        "106",
        "107",
        "108",
        "110",
        "109",
    ]
    assert [item.arrival_priority for item in result] == [
        ArrivalPriority.ARRIVING_TODAY,
        ArrivalPriority.ARRIVING_TODAY,
        ArrivalPriority.UPCOMING_ARRIVAL,
        ArrivalPriority.UPCOMING_ARRIVAL,
        ArrivalPriority.UPCOMING_ARRIVAL,
        ArrivalPriority.NO_SCHEDULED_ARRIVAL,
        None,
        None,
        None,
        None,
    ]
    assert result[0].active_task is None
    assert result[8].active_task is None


def test_get_board_uses_configured_hotel_timezone_at_date_boundary():
    room_repository = MagicMock(spec=RoomRepository)
    boundary_utc_now = datetime(2027, 1, 11, 3, 0, tzinfo=timezone.utc)

    room_jan_10 = build_room(1, "101", RoomStatus.DIRTY, date(2027, 1, 10))
    room_jan_11 = build_room(2, "102", RoomStatus.DIRTY, date(2027, 1, 11))
    room_repository.list_board_rows.return_value = [
        BoardRow(room=room_jan_10, active_task=None, cleaner=None),
        BoardRow(room=room_jan_11, active_task=None, cleaner=None),
    ]

    utc_service = BoardService(
        room_repository,
        hotel_timezone="UTC",
        now_provider=lambda: boundary_utc_now,
    )
    utc_board = utc_service.get_board()
    assert [item.room_number for item in utc_board] == ["102", "101"]
    assert [item.arrival_priority for item in utc_board] == [
        ArrivalPriority.ARRIVING_TODAY,
        ArrivalPriority.NO_SCHEDULED_ARRIVAL,
    ]

    ny_service = BoardService(
        room_repository,
        hotel_timezone="America/New_York",
        now_provider=lambda: boundary_utc_now,
    )
    ny_board = ny_service.get_board()
    assert [item.room_number for item in ny_board] == ["101", "102"]
    assert [item.arrival_priority for item in ny_board] == [
        ArrivalPriority.ARRIVING_TODAY,
        ArrivalPriority.UPCOMING_ARRIVAL,
    ]
