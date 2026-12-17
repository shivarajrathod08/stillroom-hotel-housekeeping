from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import (
    BookingEventConflictError,
    InvalidRoomTransitionError,
    RoomNotFoundError,
)
from app.domain.enums import (
    BookingEventStatus,
    BookingEventType,
    RoomStatus,
    TaskStatus,
    TaskType,
)
from app.models.booking_event import BookingEvent
from app.models.cleaning_task import CleaningTask
from app.models.room import Room
from app.repositories.booking_event_repository import BookingEventRepository
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.repositories.room_repository import RoomRepository
from app.services.booking_event_service import (
    BookingEventOutcome,
    BookingEventService,
)
from app.services.room_service import RoomService


def build_room(
    room_id: int,
    room_number: str,
    status: RoomStatus,
    last_booking_event_at: datetime | None = None,
) -> Room:
    now = datetime.now(timezone.utc)
    return Room(
        id=room_id,
        room_number=room_number,
        status=status,
        last_booking_event_at=last_booking_event_at,
        created_at=now,
        updated_at=now,
    )


def build_service() -> tuple[
    BookingEventService,
    MagicMock,
    MagicMock,
    MagicMock,
]:
    room_repo = MagicMock(spec=RoomRepository)
    task_repo = MagicMock(spec=CleaningTaskRepository)
    event_repo = MagicMock(spec=BookingEventRepository)
    task_repo.save.side_effect = lambda task: task
    room_repo.save.side_effect = lambda room: room
    event_repo.save.side_effect = lambda event: event
    event_repo.get_by_event_id.return_value = None
    room_service = RoomService(room_repo, task_repo)
    service = BookingEventService(
        booking_event_repository=event_repo,
        room_repository=room_repo,
        room_service=room_service,
    )
    return service, room_repo, task_repo, event_repo


def test_ingest_checkout_event_marks_room_dirty_and_creates_one_task():
    service, room_repo, task_repo, event_repo = build_service()
    room = build_room(1, "101", RoomStatus.OCCUPIED)
    room_repo.get_by_id_for_update.return_value = room
    occurred_at = datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc)

    result = service.ingest_event(
        event_id="evt-co-1",
        event_type=BookingEventType.CHECK_OUT,
        room_id=1,
        occurred_at=occurred_at,
    )

    assert result.outcome == BookingEventOutcome.APPLIED
    assert result.duplicate is False
    assert result.event.processing_status == BookingEventStatus.APPLIED
    assert result.room.status == RoomStatus.DIRTY
    assert result.room.last_booking_event_at == occurred_at
    assert result.task is not None
    assert result.task.task_type == TaskType.CHECKOUT_CLEAN
    assert result.task.status == TaskStatus.PENDING
    task_repo.save.assert_called_once()
    event_repo.save.assert_called_once()
    event_repo.commit.assert_called_once()


def test_ingest_checkin_event_marks_dirty_room_occupied_without_task():
    service, room_repo, task_repo, event_repo = build_service()
    room = build_room(2, "102", RoomStatus.DIRTY)
    room_repo.get_by_id_for_update.return_value = room
    occurred_at = datetime(2027, 1, 10, 14, 0, tzinfo=timezone.utc)

    result = service.ingest_event(
        event_id="evt-ci-1",
        event_type=BookingEventType.CHECK_IN,
        room_id=2,
        occurred_at=occurred_at,
    )

    assert result.outcome == BookingEventOutcome.APPLIED
    assert result.duplicate is False
    assert result.room.status == RoomStatus.OCCUPIED
    assert result.room.last_booking_event_at == occurred_at
    assert result.task is None
    task_repo.save.assert_not_called()
    event_repo.commit.assert_called_once()


def test_ingest_stale_or_equal_timestamp_event_is_recorded_and_ignored():
    service, room_repo, task_repo, event_repo = build_service()
    newer_ts = datetime(2027, 1, 10, 14, 0, tzinfo=timezone.utc)
    room = build_room(2, "102", RoomStatus.OCCUPIED, last_booking_event_at=newer_ts)
    room_repo.get_by_id_for_update.return_value = room

    older_result = service.ingest_event(
        event_id="evt-old-co",
        event_type=BookingEventType.CHECK_OUT,
        room_id=2,
        occurred_at=datetime(2027, 1, 10, 9, 0, tzinfo=timezone.utc),
    )

    assert older_result.outcome == BookingEventOutcome.IGNORED_STALE
    assert older_result.event.processing_status == BookingEventStatus.IGNORED_STALE
    assert older_result.room.status == RoomStatus.OCCUPIED
    assert older_result.room.last_booking_event_at == newer_ts
    assert older_result.task is None
    task_repo.save.assert_not_called()

    equal_result = service.ingest_event(
        event_id="evt-tie-co",
        event_type=BookingEventType.CHECK_OUT,
        room_id=2,
        occurred_at=newer_ts,
    )
    assert equal_result.outcome == BookingEventOutcome.IGNORED_STALE
    assert equal_result.room.status == RoomStatus.OCCUPIED
    task_repo.save.assert_not_called()


def test_ingest_identical_duplicate_event_returns_duplicate_without_mutation():
    service, room_repo, task_repo, event_repo = build_service()
    occurred_at = datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc)
    existing_event = BookingEvent(
        id=99,
        event_id="evt-dup-1",
        room_id=1,
        event_type=BookingEventType.CHECK_OUT,
        occurred_at=occurred_at,
        processing_status=BookingEventStatus.APPLIED,
        received_at=occurred_at,
    )
    room = build_room(1, "101", RoomStatus.DIRTY, last_booking_event_at=occurred_at)
    event_repo.get_by_event_id.return_value = existing_event
    room_repo.get_by_id.return_value = room

    result = service.ingest_event(
        event_id="evt-dup-1",
        event_type=BookingEventType.CHECK_OUT,
        room_id=1,
        occurred_at=occurred_at,
    )

    assert result.outcome == BookingEventOutcome.DUPLICATE
    assert result.duplicate is True
    assert result.event.id == 99
    assert result.task is None
    task_repo.save.assert_not_called()
    event_repo.save.assert_not_called()
    event_repo.commit.assert_not_called()


def test_ingest_same_event_id_with_changed_payload_raises_conflict():
    service, _room_repo, _task_repo, event_repo = build_service()
    occurred_at = datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc)
    event_repo.get_by_event_id.return_value = BookingEvent(
        id=99,
        event_id="evt-dup-1",
        room_id=1,
        event_type=BookingEventType.CHECK_OUT,
        occurred_at=occurred_at,
        processing_status=BookingEventStatus.APPLIED,
        received_at=occurred_at,
    )

    with pytest.raises(BookingEventConflictError):
        service.ingest_event(
            event_id="evt-dup-1",
            event_type=BookingEventType.CHECK_IN,
            room_id=1,
            occurred_at=occurred_at,
        )

    event_repo.save.assert_not_called()


def test_ingest_unknown_room_raises_not_found_without_saving_event():
    service, room_repo, _task_repo, event_repo = build_service()
    room_repo.get_by_id_for_update.return_value = None

    with pytest.raises(RoomNotFoundError):
        service.ingest_event(
            event_id="evt-missing-room",
            event_type=BookingEventType.CHECK_IN,
            room_id=999,
            occurred_at=datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc),
        )

    event_repo.save.assert_not_called()
    event_repo.rollback.assert_called_once()


def test_ingest_checkout_rolls_back_when_task_creation_fails():
    service, room_repo, task_repo, event_repo = build_service()
    room = build_room(1, "101", RoomStatus.OCCUPIED)
    room_repo.get_by_id_for_update.return_value = room
    task_repo.save.side_effect = RuntimeError("task insert failed")

    with pytest.raises(RuntimeError, match="task insert failed"):
        service.ingest_event(
            event_id="evt-rollback-1",
            event_type=BookingEventType.CHECK_OUT,
            room_id=1,
            occurred_at=datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc),
        )

    event_repo.rollback.assert_called_once()
    event_repo.commit.assert_not_called()


def test_ingest_checkout_on_dirty_or_ready_room_persists_rejected_outcome():
    for initial_status in (RoomStatus.DIRTY, RoomStatus.READY):
        service, room_repo, task_repo, event_repo = build_service()
        prior_ts = datetime(2027, 1, 9, 12, 0, tzinfo=timezone.utc)
        room = build_room(
            1,
            "101",
            initial_status,
            last_booking_event_at=prior_ts,
        )
        room_repo.get_by_id_for_update.return_value = room

        result = service.ingest_event(
            event_id=f"evt-invalid-co-{initial_status.value}",
            event_type=BookingEventType.CHECK_OUT,
            room_id=1,
            occurred_at=datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc),
        )

        assert result.outcome == BookingEventOutcome.REJECTED_INVALID_STATE
        assert result.duplicate is False
        assert (
            result.event.processing_status
            == BookingEventStatus.REJECTED_INVALID_STATE
        )
        assert result.room.status == initial_status
        assert result.room.last_booking_event_at == prior_ts
        assert result.task is None
        task_repo.save.assert_not_called()
        event_repo.save.assert_called_once()
        event_repo.commit.assert_called_once()
        event_repo.rollback.assert_not_called()
