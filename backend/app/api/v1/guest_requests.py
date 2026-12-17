from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.domain.enums import GuestRequestStatus
from app.integrations.llm_provider import LLMProvider, build_llm_provider
from app.repositories.guest_request_repository import GuestRequestRepository
from app.repositories.room_repository import RoomRepository
from app.schemas.error import ErrorResponse
from app.schemas.guest_request import (
    CreateGuestRequestRequest,
    GuestRequestDecisionRequest,
    GuestRequestListResponse,
    GuestRequestResponse,
    GuestRequestReviewRequest,
)
from app.services.guest_request_service import GuestRequestService

router = APIRouter(prefix="/guest-requests", tags=["guest-requests"])


def get_llm_provider() -> LLMProvider:
    return build_llm_provider(get_settings())


def get_guest_request_service(
    db: Session = Depends(get_db),
    llm_provider: LLMProvider = Depends(get_llm_provider),
) -> GuestRequestService:
    settings = get_settings()
    return GuestRequestService(
        GuestRequestRepository(db),
        RoomRepository(db),
        llm_provider=llm_provider,
        confidence_threshold=settings.llm_confidence_threshold,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=GuestRequestResponse,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def create_guest_request(
    payload: CreateGuestRequestRequest,
    service: GuestRequestService = Depends(get_guest_request_service),
) -> GuestRequestResponse:
    guest_request = service.create_guest_request(
        room_id=payload.room_id,
        original_text=payload.original_text,
    )
    return GuestRequestResponse.model_validate(guest_request)


@router.get(
    "",
    response_model=GuestRequestListResponse,
    responses={
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def list_guest_requests(
    request_status: Annotated[GuestRequestStatus | None, Query(alias="status")] = None,
    room_id: Annotated[int | None, Query(gt=0)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    service: GuestRequestService = Depends(get_guest_request_service),
) -> GuestRequestListResponse:
    result = service.list_guest_requests(
        status=request_status,
        room_id=room_id,
        limit=limit,
        offset=offset,
    )
    return GuestRequestListResponse(
        items=[GuestRequestResponse.model_validate(item) for item in result.items],
        total=result.total,
        limit=result.limit,
        offset=result.offset,
    )


@router.get(
    "/{request_id}",
    response_model=GuestRequestResponse,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def get_guest_request(
    request_id: Annotated[int, Path(gt=0)],
    service: GuestRequestService = Depends(get_guest_request_service),
) -> GuestRequestResponse:
    guest_request = service.get_guest_request(request_id)
    return GuestRequestResponse.model_validate(guest_request)


@router.post(
    "/{request_id}/interpret",
    response_model=GuestRequestResponse,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def interpret_guest_request(
    request_id: Annotated[int, Path(gt=0)],
    service: GuestRequestService = Depends(get_guest_request_service),
) -> GuestRequestResponse:
    guest_request = service.interpret_guest_request(request_id)
    return GuestRequestResponse.model_validate(guest_request)


@router.post(
    "/{request_id}/decision",
    response_model=GuestRequestResponse,
    summary="Record Staff Decision",
    description="Record an explicit staff decision (APPROVE, REJECT, or NEEDS_CLARIFICATION) for a guest request without triggering automatic room or task changes.",
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def decide_guest_request(
    request_id: Annotated[int, Path(gt=0)],
    payload: GuestRequestDecisionRequest,
    service: GuestRequestService = Depends(get_guest_request_service),
) -> GuestRequestResponse:
    guest_request = service.decide_guest_request(
        request_id=request_id,
        decision=payload.decision,
        clarification_question=payload.clarification_question,
        staff_notes=payload.staff_notes,
    )
    return GuestRequestResponse.model_validate(guest_request)


@router.post(
    "/{request_id}/review",
    response_model=GuestRequestResponse,
    summary="Mark Request Reviewed (Legacy)",
    description="Legacy manual review endpoint preserved for backward compatibility. Use POST /decision for structured APPROVE, REJECT, or NEEDS_CLARIFICATION decisions.",
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def review_guest_request(
    request_id: Annotated[int, Path(gt=0)],
    payload: Annotated[
        GuestRequestReviewRequest,
        Body(),
    ] = GuestRequestReviewRequest(),
    service: GuestRequestService = Depends(get_guest_request_service),
) -> GuestRequestResponse:
    guest_request = service.review_guest_request(
        request_id=request_id,
        staff_notes=payload.staff_notes,
    )
    return GuestRequestResponse.model_validate(guest_request)
