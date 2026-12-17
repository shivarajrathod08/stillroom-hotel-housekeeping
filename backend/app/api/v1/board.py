from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.room_repository import RoomRepository
from app.schemas.board import (
    BoardActiveTaskSummary,
    BoardCleanerSummary,
    BoardResponse,
    BoardRoomSummary,
)
from app.schemas.error import ErrorResponse
from app.services.board_service import BoardService

router = APIRouter(prefix="/board", tags=["board"])


def get_board_service(db: Session = Depends(get_db)) -> BoardService:
    return BoardService(RoomRepository(db))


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
    rooms = [
        BoardRoomSummary(
            id=item.id,
            room_number=item.room_number,
            status=item.status,
            arrival_date=item.arrival_date,
            active_task=(
                BoardActiveTaskSummary(
                    id=item.active_task.id,
                    task_type=item.active_task.task_type,
                    status=item.active_task.status,
                    cleaner=(
                        BoardCleanerSummary(
                            id=item.active_task.cleaner.id,
                            name=item.active_task.cleaner.name,
                        )
                        if item.active_task.cleaner is not None
                        else None
                    ),
                )
                if item.active_task is not None
                else None
            ),
        )
        for item in items
    ]
    return BoardResponse(rooms=rooms)
