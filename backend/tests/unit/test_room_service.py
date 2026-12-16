from datetime import date, datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import RoomNotFoundError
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
