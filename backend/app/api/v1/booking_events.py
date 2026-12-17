from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.booking_event_repository import BookingEventRepository
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.repositories.room_repository import RoomRepository
from app.schemas.booking_event import BookingEventRequest, BookingEventResponse
from app.schemas.cleaning_task import CleaningTaskResponse
from app.schemas.error import ErrorResponse
from app.schemas.room import RoomResponse
from app.services.booking_event_service import BookingEventService
from app.services.room_service import RoomService

router = APIRouter(prefix="/booking-events", tags=["booking-events"])


def get_booking_event_service(db: Session = Depends(get_db)) -> BookingEventService:
    room_repository = RoomRepository(db)
    task_repository = CleaningTaskRepository(db)
    return BookingEventService(
        booking_event_repository=BookingEventRepository(db),
        room_repository=room_repository,
        room_service=RoomService(room_repository, task_repository),
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingEventResponse,
    summary="Ingest Booking Event",
    description=(
        "Ingests an idempotent, occurrence-time-ordered booking event (CHECK_IN or CHECK_OUT). "
        "Returns 201 for newly recorded applied, stale, or invalid-state rejected events, "
        "200 for identical duplicate replays, "
        "and 409 when an event_id is reused with a different payload."
    ),
    responses={
        200: {"model": BookingEventResponse},
        201: {"model": BookingEventResponse},
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def ingest_booking_event(
    payload: BookingEventRequest,
    response: Response,
    service: BookingEventService = Depends(get_booking_event_service),
) -> BookingEventResponse:
    result = service.ingest_event(
        event_id=payload.event_id,
        event_type=payload.event_type,
        room_id=payload.room_id,
        occurred_at=payload.occurred_at,
    )
    response.status_code = (
        status.HTTP_200_OK if result.duplicate else status.HTTP_201_CREATED
    )
    return BookingEventResponse(
        id=result.event.id,
        event_id=result.event.event_id,
        event_type=result.event.event_type,
        room_id=result.event.room_id,
        occurred_at=result.event.occurred_at,
        processing_status=result.event.processing_status,
        duplicate=result.duplicate,
        outcome=result.outcome,
        received_at=result.event.received_at,
        room=RoomResponse.model_validate(result.room),
        task=(
            CleaningTaskResponse.model_validate(result.task)
            if result.task is not None
            else None
        ),
    )
