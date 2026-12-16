from sqlalchemy.orm import Session

from app.db.seed import seed_rooms
from app.domain.enums import RoomStatus
from app.models.cleaning_task import CleaningTask
from app.models.room import Room


def test_seed_rooms_creates_ten_rooms_including_101_102_103(db_session: Session):
    db_session.query(CleaningTask).delete()
    db_session.query(Room).delete()
    db_session.flush()

    seed_rooms(db_session)

    rooms = db_session.query(Room).order_by(Room.room_number).all()
    room_numbers = {room.room_number for room in rooms}
    statuses = {room.status for room in rooms}

    assert len(rooms) == 10
    assert {"101", "102", "103"}.issubset(room_numbers)
    assert statuses == {RoomStatus.OCCUPIED, RoomStatus.DIRTY, RoomStatus.READY}


def test_seed_rooms_is_idempotent_and_preserves_existing_state(
    db_session: Session,
):
    db_session.query(CleaningTask).delete()
    db_session.query(Room).delete()
    db_session.flush()

    seed_rooms(db_session)
    room_101 = db_session.query(Room).filter_by(room_number="101").one()
    original_status = room_101.status
    updated_status = (
        RoomStatus.DIRTY
        if original_status != RoomStatus.DIRTY
        else RoomStatus.READY
    )
    room_101.status = updated_status
    db_session.flush()

    seed_rooms(db_session)

    rooms = db_session.query(Room).all()
    refetched_101 = db_session.query(Room).filter_by(room_number="101").one()
    assert len(rooms) == 10
    assert refetched_101.status == updated_status
