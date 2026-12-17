from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.enums import BookingEventStatus, BookingEventType, RoomStatus
from app.models.booking_event import BookingEvent
from app.models.room import Room


def test_booking_event_persists_with_room_last_event_timestamp(db_session: Session):
    occurred = datetime(2027, 1, 10, 14, 0, tzinfo=timezone.utc)
    room = Room(
        room_number="971",
        status=RoomStatus.OCCUPIED,
        last_booking_event_at=occurred,
    )
    db_session.add(room)
    db_session.flush()

    event = BookingEvent(
        event_id="evt-persist-1",
        room_id=room.id,
        event_type=BookingEventType.CHECK_IN,
        occurred_at=occurred,
        processing_status=BookingEventStatus.APPLIED,
    )
    db_session.add(event)
    db_session.flush()
    db_session.expire_all()

    persisted_room = db_session.query(Room).filter_by(id=room.id).one()
    persisted_event = db_session.query(BookingEvent).filter_by(id=event.id).one()
    assert persisted_room.last_booking_event_at == occurred
    assert persisted_event.event_id == "evt-persist-1"
    assert persisted_event.processing_status == BookingEventStatus.APPLIED


def test_booking_event_enforces_unique_event_id_and_constraints(db_session: Session):
    room = Room(room_number="972", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    occurred = datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc)
    first = BookingEvent(
        event_id="evt-unique-1",
        room_id=room.id,
        event_type=BookingEventType.CHECK_OUT,
        occurred_at=occurred,
        processing_status=BookingEventStatus.APPLIED,
    )
    db_session.add(first)
    db_session.flush()

    duplicate = BookingEvent(
        event_id="evt-unique-1",
        room_id=room.id,
        event_type=BookingEventType.CHECK_OUT,
        occurred_at=occurred,
        processing_status=BookingEventStatus.APPLIED,
    )
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_booking_event_persists_rejected_invalid_state_status(db_session: Session):
    room = Room(room_number="973", status=RoomStatus.READY)
    db_session.add(room)
    db_session.flush()

    occurred = datetime(2027, 1, 10, 11, 0, tzinfo=timezone.utc)
    rejected = BookingEvent(
        event_id="evt-rejected-persist-1",
        room_id=room.id,
        event_type=BookingEventType.CHECK_OUT,
        occurred_at=occurred,
        processing_status=BookingEventStatus.REJECTED_INVALID_STATE,
    )
    db_session.add(rejected)
    db_session.flush()
    db_session.expire_all()

    persisted = db_session.query(BookingEvent).filter_by(id=rejected.id).one()
    assert persisted.processing_status == BookingEventStatus.REJECTED_INVALID_STATE
