from datetime import date, datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import InvalidRoomTransitionError, RoomNotFoundError
from app.domain.enums import RoomStatus
from app.models.room import Room
from app.repositories.room_repository import RoomRepository
from app.services.room_service import RoomService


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


def test_list_rooms_returns_rooms_from_repository():
    repository = MagicMock(spec=RoomRepository)
    expected = [
        build_room(1, "101", RoomStatus.OCCUPIED),
        build_room(2, "102", RoomStatus.DIRTY, date(2027, 1, 10)),
    ]
    repository.list_all.return_value = expected
    service = RoomService(repository)

    result = service.list_rooms()

    assert result == expected
    repository.list_all.assert_called_once_with()


def test_get_room_returns_matching_room():
    repository = MagicMock(spec=RoomRepository)
    expected = build_room(1, "101", RoomStatus.OCCUPIED)
    repository.get_by_id.return_value = expected
    service = RoomService(repository)

    result = service.get_room(1)

    assert result == expected
    repository.get_by_id.assert_called_once_with(1)


def test_get_room_raises_not_found_when_missing():
    repository = MagicMock(spec=RoomRepository)
    repository.get_by_id.return_value = None
    service = RoomService(repository)

    with pytest.raises(RoomNotFoundError) as exc_info:
        service.get_room(999)

    assert exc_info.value.code == "ROOM_NOT_FOUND"
    assert exc_info.value.status_code == 404
    repository.get_by_id.assert_called_once_with(999)


def test_checkout_occupied_room_transitions_to_dirty_and_commits():
    repository = MagicMock(spec=RoomRepository)
    room = build_room(1, "101", RoomStatus.OCCUPIED)
    original_updated_at = room.updated_at
    repository.get_by_id.return_value = room
    service = RoomService(repository)

    updated = service.checkout_room(1)

    assert updated.status == RoomStatus.DIRTY
    assert updated.updated_at >= original_updated_at
    assert updated.updated_at.tzinfo is not None
    repository.save.assert_called_once_with(room)
    repository.commit.assert_called_once_with()


def test_checkout_missing_room_raises_not_found():
    repository = MagicMock(spec=RoomRepository)
    repository.get_by_id.return_value = None
    service = RoomService(repository)

    with pytest.raises(RoomNotFoundError) as exc_info:
        service.checkout_room(999)

    assert exc_info.value.code == "ROOM_NOT_FOUND"
    assert exc_info.value.status_code == 404
    repository.save.assert_not_called()
    repository.commit.assert_not_called()


@pytest.mark.parametrize("initial_status", [RoomStatus.DIRTY, RoomStatus.READY])
def test_checkout_non_occupied_room_raises_conflict(initial_status: RoomStatus):
    repository = MagicMock(spec=RoomRepository)
    room = build_room(2, "102", initial_status)
    repository.get_by_id.return_value = room
    service = RoomService(repository)

    with pytest.raises(InvalidRoomTransitionError) as exc_info:
        service.checkout_room(2)

    assert exc_info.value.code == "INVALID_ROOM_TRANSITION"
    assert exc_info.value.status_code == 409
    assert room.status == initial_status
    repository.save.assert_not_called()
    repository.commit.assert_not_called()


def test_checkout_rolls_back_transaction_when_persistence_fails():
    repository = MagicMock(spec=RoomRepository)
    room = build_room(1, "101", RoomStatus.OCCUPIED)
    repository.get_by_id.return_value = room
    repository.commit.side_effect = RuntimeError("db failure")
    service = RoomService(repository)

    with pytest.raises(RuntimeError):
        service.checkout_room(1)

    repository.save.assert_called_once_with(room)
    repository.rollback.assert_called_once_with()

