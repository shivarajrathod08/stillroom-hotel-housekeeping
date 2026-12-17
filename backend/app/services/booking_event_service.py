from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import (
    BookingEventConflictError,
    InvalidRoomTransitionError,
    RoomNotFoundError,
)
from app.domain.enums import BookingEventStatus, BookingEventType, RoomStatus
from app.models.booking_event import BookingEvent
from app.models.cleaning_task import CleaningTask
from app.models.room import Room, utc_now
from app.repositories.booking_event_repository import BookingEventRepository
from app.repositories.room_repository import RoomRepository
from app.schemas.booking_event import BookingEventOutcome
from app.services.room_service import RoomService


@dataclass(frozen=True)
class BookingEventResult:
    event: BookingEvent
    room: Room
    task: CleaningTask | None
    outcome: BookingEventOutcome
    duplicate: bool


def _normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _payload_matches(
    existing: BookingEvent,
    event_type: BookingEventType,
    room_id: int,
    occurred_at: datetime,
) -> bool:
    return (
        existing.event_type == event_type
        and existing.room_id == room_id
        and _normalize_utc(existing.occurred_at) == occurred_at
    )


class BookingEventService:
    def __init__(
        self,
        booking_event_repository: BookingEventRepository,
        room_repository: RoomRepository,
        room_service: RoomService,
    ) -> None:
        self.booking_event_repository = booking_event_repository
        self.room_repository = room_repository
        self.room_service = room_service

    def _resolve_existing_event(
        self,
        existing: BookingEvent,
        event_type: BookingEventType,
        room_id: int,
        occurred_at: datetime,
    ) -> BookingEventResult:
        if not _payload_matches(existing, event_type, room_id, occurred_at):
            raise BookingEventConflictError(existing.event_id)
        room = self.room_repository.get_by_id(existing.room_id)
        if room is None:
            raise RoomNotFoundError(existing.room_id)
        return BookingEventResult(
            event=existing,
            room=room,
            task=None,
            outcome=BookingEventOutcome.DUPLICATE,
            duplicate=True,
        )

    def ingest_event(
        self,
        event_id: str,
        event_type: BookingEventType,
        room_id: int,
        occurred_at: datetime,
    ) -> BookingEventResult:
        normalized_event_id = event_id.strip()
        normalized_occurred_at = _normalize_utc(occurred_at)

        existing = self.booking_event_repository.get_by_event_id(normalized_event_id)
        if existing is not None:
            return self._resolve_existing_event(
                existing, event_type, room_id, normalized_occurred_at
            )

        room = self.room_repository.get_by_id_for_update(room_id)
        if room is None:
            self.booking_event_repository.rollback()
            raise RoomNotFoundError(room_id)

        existing_after_lock = self.booking_event_repository.get_by_event_id(
            normalized_event_id
        )
        if existing_after_lock is not None:
            self.booking_event_repository.rollback()
            return self._resolve_existing_event(
                existing_after_lock, event_type, room_id, normalized_occurred_at
            )

        is_stale = (
            room.last_booking_event_at is not None
            and normalized_occurred_at <= _normalize_utc(room.last_booking_event_at)
        )

        created_task: CleaningTask | None = None
        now = utc_now()

        try:
            if is_stale:
                processing_status = BookingEventStatus.IGNORED_STALE
                outcome = BookingEventOutcome.IGNORED_STALE
                saved_room = room
            elif event_type == BookingEventType.CHECK_OUT:
                try:
                    checkout_result = self.room_service.apply_checkout(
                        room,
                        event_occurred_at=normalized_occurred_at,
                        commit=False,
                    )
                    saved_room = checkout_result.room
                    created_task = checkout_result.task
                    processing_status = BookingEventStatus.APPLIED
                    outcome = BookingEventOutcome.APPLIED
                except InvalidRoomTransitionError:
                    saved_room = room
                    created_task = None
                    processing_status = BookingEventStatus.REJECTED_INVALID_STATE
                    outcome = BookingEventOutcome.REJECTED_INVALID_STATE
            else:
                room.status = RoomStatus.OCCUPIED
                room.last_booking_event_at = normalized_occurred_at
                room.updated_at = now
                saved_room = self.room_repository.save(room)
                processing_status = BookingEventStatus.APPLIED
                outcome = BookingEventOutcome.APPLIED

            event_record = BookingEvent(
                event_id=normalized_event_id,
                room_id=room.id,
                event_type=event_type,
                occurred_at=normalized_occurred_at,
                processing_status=processing_status,
                received_at=now,
            )
            saved_event = self.booking_event_repository.save(event_record)
            self.booking_event_repository.commit()
            return BookingEventResult(
                event=saved_event,
                room=saved_room,
                task=created_task,
                outcome=outcome,
                duplicate=False,
            )
        except IntegrityError as exc:
            self.booking_event_repository.rollback()
            concurrent_event = self.booking_event_repository.get_by_event_id(
                normalized_event_id
            )
            if concurrent_event is not None:
                return self._resolve_existing_event(
                    concurrent_event, event_type, room_id, normalized_occurred_at
                )
            if "uq_cleaning_tasks_active_room" in str(exc.orig):
                raise InvalidRoomTransitionError(
                    f"Room {room.room_number} already has an active cleaning task."
                ) from exc
            raise
        except Exception:
            self.booking_event_repository.rollback()
            raise
