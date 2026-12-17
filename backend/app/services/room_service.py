from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import InvalidRoomTransitionError, RoomNotFoundError
from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.models.cleaning_task import CleaningTask
from app.models.room import Room, utc_now
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.repositories.room_repository import RoomRepository


@dataclass(frozen=True)
class CheckoutResult:
    room: Room
    task: CleaningTask


class RoomService:
    def __init__(
        self,
        room_repository: RoomRepository,
        cleaning_task_repository: CleaningTaskRepository,
    ) -> None:
        self.room_repository = room_repository
        self.cleaning_task_repository = cleaning_task_repository

    def list_rooms(self) -> list[Room]:
        return self.room_repository.list_all()

    def get_room(self, room_id: int) -> Room:
        room = self.room_repository.get_by_id(room_id)
        if room is None:
            raise RoomNotFoundError(room_id)
        return room

    def apply_checkout(
        self,
        room: Room,
        event_occurred_at: datetime | None = None,
        commit: bool = True,
    ) -> CheckoutResult:
        if room.status != RoomStatus.OCCUPIED:
            raise InvalidRoomTransitionError(
                f"Cannot check out room {room.room_number} from status {room.status.value}."
            )
        now = utc_now()
        room.status = RoomStatus.DIRTY
        room.updated_at = now
        if event_occurred_at is not None:
            room.last_booking_event_at = event_occurred_at
        task = CleaningTask(
            room_id=room.id,
            task_type=TaskType.CHECKOUT_CLEAN,
            status=TaskStatus.PENDING,
            created_at=now,
            updated_at=now,
        )
        try:
            self.room_repository.save(room)
            saved_task = self.cleaning_task_repository.save(task)
            if commit:
                self.room_repository.commit()
        except IntegrityError as exc:
            if commit:
                self.room_repository.rollback()
                raise InvalidRoomTransitionError(
                    f"Cannot check out room {room.room_number} because it already has an active cleaning task."
                ) from exc
            raise
        except Exception:
            if commit:
                self.room_repository.rollback()
            raise
        return CheckoutResult(room=room, task=saved_task)

    def checkout_room(self, room_id: int) -> CheckoutResult:
        room = self.get_room(room_id)
        return self.apply_checkout(room, commit=True)
