from typing import Annotated

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.repositories.room_repository import RoomRepository
from app.schemas.cleaning_task import CleaningTaskResponse
from app.schemas.error import ErrorResponse
from app.schemas.room import CheckoutResponse, RoomResponse
from app.services.room_service import RoomService

router = APIRouter(prefix="/rooms", tags=["rooms"])


def get_room_service(db: Session = Depends(get_db)) -> RoomService:
    return RoomService(RoomRepository(db), CleaningTaskRepository(db))


@router.get(
    "",
    response_model=list[RoomResponse],
    responses={
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def list_rooms(
    room_service: RoomService = Depends(get_room_service),
) -> list[RoomResponse]:
    rooms = room_service.list_rooms()
    return [RoomResponse.model_validate(room) for room in rooms]


@router.get(
    "/{room_id}",
    response_model=RoomResponse,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def get_room(
    room_id: Annotated[int, Path(gt=0)],
    room_service: RoomService = Depends(get_room_service),
) -> RoomResponse:
    room = room_service.get_room(room_id)
    return RoomResponse.model_validate(room)


@router.post(
    "/{room_id}/checkout",
    response_model=CheckoutResponse,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def checkout_room(
    room_id: Annotated[int, Path(gt=0)],
    room_service: RoomService = Depends(get_room_service),
) -> CheckoutResponse:
    result = room_service.checkout_room(room_id)
    return CheckoutResponse(
        room=RoomResponse.model_validate(result.room),
        task=CleaningTaskResponse.model_validate(result.task),
    )
