from app.core.exceptions import InvalidRoomTransitionError, RoomNotFoundError
from app.domain.enums import RoomStatus
from app.models.room import Room, utc_now
from app.repositories.room_repository import RoomRepository


class RoomService:
    def __init__(self, room_repository: RoomRepository) -> None:
        self.room_repository = room_repository

    def list_rooms(self) -> list[Room]:
        return self.room_repository.list_all()

    def get_room(self, room_id: int) -> Room:
        room = self.room_repository.get_by_id(room_id)
        if room is None:
            raise RoomNotFoundError(room_id)
        return room

    def checkout_room(self, room_id: int) -> Room:
        room = self.get_room(room_id)
        if room.status != RoomStatus.OCCUPIED:
            raise InvalidRoomTransitionError(
                f"Cannot check out room {room.room_number} from status {room.status.value}."
            )
        room.status = RoomStatus.DIRTY
        room.updated_at = utc_now()
        try:
            self.room_repository.save(room)
            self.room_repository.commit()
        except Exception:
            self.room_repository.rollback()
            raise
        return room
