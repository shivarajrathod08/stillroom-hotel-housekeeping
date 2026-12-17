from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.repositories.room_repository import RoomRepository
from app.schemas.board import BoardResponse, BoardRoomSummary
from app.schemas.error import ErrorResponse
from app.services.board_service import BoardService

router = APIRouter(prefix="/board", tags=["board"])


def get_board_service(db: Session = Depends(get_db)) -> BoardService:
    settings = get_settings()
    return BoardService(
        RoomRepository(db),
        hotel_timezone=settings.hotel_timezone,
    )


@router.get(
    "",
    response_model=BoardResponse,
    responses={
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def get_board(
    board_service: BoardService = Depends(get_board_service),
) -> BoardResponse:
    items = board_service.get_board()
    return BoardResponse(
        rooms=[BoardRoomSummary.model_validate(item) for item in items]
    )
