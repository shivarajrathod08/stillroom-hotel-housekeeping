from datetime import datetime, timezone

from app.domain.enums import BookingEventStatus, BookingEventType
from app.models.booking_event import BookingEvent


def test_booking_event_enums_have_expected_values():
    assert BookingEventType.CHECK_IN.value == "CHECK_IN"
    assert BookingEventType.CHECK_OUT.value == "CHECK_OUT"
    assert BookingEventStatus.APPLIED.value == "APPLIED"
    assert BookingEventStatus.IGNORED_STALE.value == "IGNORED_STALE"
    assert (
        BookingEventStatus.REJECTED_INVALID_STATE.value
        == "REJECTED_INVALID_STATE"
    )


def test_booking_event_model_holds_expected_fields():
    occurred = datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc)
    received = datetime(2027, 1, 10, 10, 1, tzinfo=timezone.utc)
    event = BookingEvent(
        event_id="evt-101",
        room_id=1,
        event_type=BookingEventType.CHECK_OUT,
        occurred_at=occurred,
        processing_status=BookingEventStatus.APPLIED,
        received_at=received,
    )

    assert event.event_id == "evt-101"
    assert event.room_id == 1
    assert event.event_type == BookingEventType.CHECK_OUT
    assert event.occurred_at == occurred
    assert event.processing_status == BookingEventStatus.APPLIED
    assert event.received_at == received
