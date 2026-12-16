from datetime import date, datetime, timezone

from app.domain.enums import RoomStatus
from app.models.room import Room


def test_room_status_defines_expected_operational_values():
    assert RoomStatus.OCCUPIED.value == "OCCUPIED"
    assert RoomStatus.DIRTY.value == "DIRTY"
    assert RoomStatus.READY.value == "READY"
    assert [status.value for status in RoomStatus] == ["OCCUPIED", "DIRTY", "READY"]


def test_room_entity_holds_required_fields():
    now = datetime.now(timezone.utc)
    room = Room(
        room_number="101",
        status=RoomStatus.OCCUPIED,
        arrival_date=date(2027, 1, 10),
        created_at=now,
        updated_at=now,
    )

    assert room.room_number == "101"
    assert room.status == RoomStatus.OCCUPIED
    assert room.arrival_date == date(2027, 1, 10)
    assert room.created_at == now
    assert room.updated_at == now
