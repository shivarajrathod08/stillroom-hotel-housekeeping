from dataclasses import dataclass

from app.core.exceptions import (
    GuestRequestAlreadyReviewedError,
    GuestRequestNotFoundError,
    RoomNotFoundError,
)
from app.domain.enums import GuestRequestStatus
from app.models.guest_request import GuestRequest
from app.models.room import utc_now
from app.repositories.guest_request_repository import GuestRequestRepository
from app.repositories.room_repository import RoomRepository


@dataclass(frozen=True)
class GuestRequestListResult:
    items: list[GuestRequest]
    total: int
    limit: int
    offset: int


class GuestRequestService:
    def __init__(
        self,
        guest_request_repository: GuestRequestRepository,
        room_repository: RoomRepository,
    ) -> None:
        self.guest_request_repository = guest_request_repository
        self.room_repository = room_repository

    def create_guest_request(
        self,
        room_id: int,
        original_text: str,
    ) -> GuestRequest:
        room = self.room_repository.get_by_id(room_id)
        if room is None:
            raise RoomNotFoundError(room_id)
        now = utc_now()
        guest_request = GuestRequest(
            room_id=room.id,
            original_text=original_text,
            status=GuestRequestStatus.PENDING_REVIEW,
            interpreted_data=None,
            staff_notes=None,
            reviewed_at=None,
            created_at=now,
            updated_at=now,
        )
        try:
            saved = self.guest_request_repository.save(guest_request)
            self.guest_request_repository.commit()
        except Exception:
            self.guest_request_repository.rollback()
            raise
        return saved

    def list_guest_requests(
        self,
        status: GuestRequestStatus | None = None,
        room_id: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> GuestRequestListResult:
        items, total = self.guest_request_repository.list_filtered(
            status=status,
            room_id=room_id,
            limit=limit,
            offset=offset,
        )
        return GuestRequestListResult(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
        )

    def get_guest_request(self, request_id: int) -> GuestRequest:
        guest_request = self.guest_request_repository.get_by_id(request_id)
        if guest_request is None:
            raise GuestRequestNotFoundError(request_id)
        return guest_request

    def review_guest_request(
        self,
        request_id: int,
        staff_notes: str | None = None,
    ) -> GuestRequest:
        guest_request = self.get_guest_request(request_id)
        if guest_request.status != GuestRequestStatus.PENDING_REVIEW:
            raise GuestRequestAlreadyReviewedError(request_id)
        now = utc_now()
        guest_request.status = GuestRequestStatus.REVIEWED
        guest_request.staff_notes = staff_notes
        guest_request.reviewed_at = now
        guest_request.updated_at = now
        try:
            saved = self.guest_request_repository.save(guest_request)
            self.guest_request_repository.commit()
        except Exception:
            self.guest_request_repository.rollback()
            raise
        return saved
