from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.domain.enums import RoomStatus
from app.models.room import Room


def test_persist_valid_room_with_utc_timestamps(db_session: Session):
    room = Room(
        room_number="901",
        status=RoomStatus.OCCUPIED,
        arrival_date=date(2027, 2, 1),
    )
    db_session.add(room)
    db_session.flush()

    assert room.id is not None
    assert room.room_number == "901"
    assert room.status == RoomStatus.OCCUPIED
    assert room.arrival_date == date(2027, 2, 1)
    assert room.created_at.tzinfo is not None
    assert room.updated_at.tzinfo is not None


def test_reject_duplicate_room_number_in_database(db_session: Session):
    first = Room(room_number="902", status=RoomStatus.READY)
    db_session.add(first)
    db_session.flush()

    duplicate = Room(room_number="902", status=RoomStatus.DIRTY)
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_persist_all_valid_room_statuses(db_session: Session):
    rooms = [
        Room(room_number="911", status=RoomStatus.OCCUPIED),
        Room(room_number="912", status=RoomStatus.DIRTY),
        Room(room_number="913", status=RoomStatus.READY),
    ]
    db_session.add_all(rooms)
    db_session.flush()

    persisted_statuses = {
        r.room_number: r.status
        for r in db_session.query(Room)
        .filter(Room.room_number.in_(["911", "912", "913"]))
        .all()
    }
    assert persisted_statuses == {
        "911": RoomStatus.OCCUPIED,
        "912": RoomStatus.DIRTY,
        "913": RoomStatus.READY,
    }


def test_reject_blank_room_number_in_database(db_session: Session):
    room = Room(room_number="   ", status=RoomStatus.READY)
    db_session.add(room)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_reject_invalid_status_at_orm_and_database_levels(db_session: Session):
    invalid_room = Room(room_number="903", status="INVALID")
    db_session.add(invalid_room)
    with pytest.raises((LookupError, StatementError)):
        db_session.flush()
    db_session.rollback()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO rooms (room_number, status) VALUES ('904', 'INVALID')"
            )
        )
    db_session.rollback()
