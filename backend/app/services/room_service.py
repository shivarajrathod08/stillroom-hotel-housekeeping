from dataclasses import dataclass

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

    def checkout_room(self, room_id: int) -> CheckoutResult:
        room = self.get_room(room_id)
        if room.status != RoomStatus.OCCUPIED:
            raise InvalidRoomTransitionError(
                f"Cannot check out room {room.room_number} from status {room.status.value}."
            )
        now = utc_now()
        room.status = RoomStatus.DIRTY
        room.updated_at = now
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
            self.room_repository.commit()
        except Exception:
            self.room_repository.rollback()
            raise
        return CheckoutResult(room=room, task=saved_task)
