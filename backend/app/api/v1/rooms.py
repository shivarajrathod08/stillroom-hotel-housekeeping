from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.repositories.room_repository import RoomRepository
from app.schemas.room import RoomResponse
from app.services.room_service import RoomService

router = APIRouter(prefix="/rooms", tags=["rooms"])


def get_room_service(db: Session = Depends(get_db)) -> RoomService:
    return RoomService(RoomRepository(db), CleaningTaskRepository(db))


@router.get("", response_model=list[RoomResponse])
def list_rooms(
    room_service: RoomService = Depends(get_room_service),
) -> list[RoomResponse]:
    rooms = room_service.list_rooms()
    return [RoomResponse.model_validate(room) for room in rooms]


@router.get("/{room_id}", response_model=RoomResponse)
def get_room(
    room_id: int,
    room_service: RoomService = Depends(get_room_service),
) -> RoomResponse:
    room = room_service.get_room(room_id)
    return RoomResponse.model_validate(room)


@router.post("/{room_id}/checkout", response_model=RoomResponse)
def checkout_room(
    room_id: int,
    room_service: RoomService = Depends(get_room_service),
) -> RoomResponse:
    result = room_service.checkout_room(room_id)
    return RoomResponse.model_validate(result.room)
