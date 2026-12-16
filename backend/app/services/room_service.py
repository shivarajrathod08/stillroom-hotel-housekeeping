from app.core.exceptions import RoomNotFoundError
from app.models.room import Room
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
