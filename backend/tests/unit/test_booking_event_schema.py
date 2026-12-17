from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.domain.enums import BookingEventType
from app.schemas.booking_event import BookingEventRequest


def test_booking_event_request_normalizes_timezone_to_utc():
    payload = BookingEventRequest(
        event_id="  evt-1  ",
        event_type=BookingEventType.CHECK_IN,
        room_id=1,
        occurred_at="2027-01-10T15:30:00+05:30",
    )

    assert payload.event_id == "evt-1"
    assert payload.event_type == BookingEventType.CHECK_IN
    assert payload.room_id == 1
    assert payload.occurred_at == datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc)


def test_booking_event_request_rejects_naive_timestamp():
    with pytest.raises(ValidationError):
        BookingEventRequest(
            event_id="evt-naive",
            event_type=BookingEventType.CHECK_OUT,
            room_id=1,
            occurred_at="2027-01-10T10:00:00",
        )


def test_booking_event_request_rejects_blank_or_long_event_id():
    with pytest.raises(ValidationError):
        BookingEventRequest(
            event_id="   ",
            event_type=BookingEventType.CHECK_IN,
            room_id=1,
            occurred_at="2027-01-10T10:00:00Z",
        )

    with pytest.raises(ValidationError):
        BookingEventRequest(
            event_id="e" * 129,
            event_type=BookingEventType.CHECK_IN,
            room_id=1,
            occurred_at="2027-01-10T10:00:00Z",
        )


@pytest.mark.parametrize("bad_room_id", [0, -1, True, False, "abc"])
def test_booking_event_request_rejects_invalid_room_id(bad_room_id: object):
    with pytest.raises(ValidationError):
        BookingEventRequest(
            event_id="evt-bad-room",
            event_type=BookingEventType.CHECK_IN,
            room_id=bad_room_id,
            occurred_at="2027-01-10T10:00:00Z",
        )


def test_booking_event_request_rejects_invalid_event_type_and_malformed_timestamp():
    with pytest.raises(ValidationError):
        BookingEventRequest(
            event_id="evt-bad-type",
            event_type="CANCEL",
            room_id=1,
            occurred_at="2027-01-10T10:00:00Z",
        )

    with pytest.raises(ValidationError):
        BookingEventRequest(
            event_id="evt-bad-ts",
            event_type=BookingEventType.CHECK_IN,
            room_id=1,
            occurred_at="not-a-timestamp",
        )
