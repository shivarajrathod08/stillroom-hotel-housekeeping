from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.cleaner_repository import CleanerRepository
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.repositories.room_repository import RoomRepository
from app.schemas.cleaning_task import (
    AssignCleanerRequest,
    CleaningTaskResponse,
    CreateCleaningTaskRequest,
)
from app.schemas.error import ErrorResponse
from app.schemas.room import RoomResponse, TaskCompletionResponse
from app.services.task_service import TaskService

router = APIRouter(prefix="/tasks", tags=["tasks"])


def get_task_service(db: Session = Depends(get_db)) -> TaskService:
    return TaskService(
        CleaningTaskRepository(db),
        CleanerRepository(db),
        RoomRepository(db),
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=CleaningTaskResponse,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def create_cleaning_task(
    payload: CreateCleaningTaskRequest,
    task_service: TaskService = Depends(get_task_service),
) -> CleaningTaskResponse:
    task = task_service.create_task(
        room_id=payload.room_id,
        task_type=payload.task_type,
    )
    return CleaningTaskResponse.model_validate(task)


@router.patch(
    "/{task_id}/assign",
    response_model=CleaningTaskResponse,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def assign_cleaner(
    task_id: Annotated[int, Path(gt=0)],
    payload: AssignCleanerRequest,
    task_service: TaskService = Depends(get_task_service),
) -> CleaningTaskResponse:
    task = task_service.assign_cleaner(task_id=task_id, cleaner_id=payload.cleaner_id)
    return CleaningTaskResponse.model_validate(task)


@router.post(
    "/{task_id}/complete",
    response_model=TaskCompletionResponse,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def complete_task(
    task_id: Annotated[int, Path(gt=0)],
    task_service: TaskService = Depends(get_task_service),
) -> TaskCompletionResponse:
    result = task_service.complete_task(task_id=task_id)
    return TaskCompletionResponse(
        task=CleaningTaskResponse.model_validate(result.task),
        room=RoomResponse.model_validate(result.room),
    )
