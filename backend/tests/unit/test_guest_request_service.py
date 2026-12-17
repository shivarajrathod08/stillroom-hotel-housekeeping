from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import (
    GuestRequestAlreadyReviewedError,
    GuestRequestNotFoundError,
    RoomNotFoundError,
)
from app.domain.enums import GuestRequestStatus, RoomStatus
from app.models.guest_request import GuestRequest
from app.models.room import Room
from app.repositories.guest_request_repository import GuestRequestRepository
from app.repositories.room_repository import RoomRepository
from app.services.guest_request_service import (
    GuestRequestListResult,
    GuestRequestService,
)


def build_room(room_id: int = 1, room_number: str = "101") -> Room:
    now = datetime.now(timezone.utc)
    return Room(
        id=room_id,
        room_number=room_number,
        status=RoomStatus.OCCUPIED,
        created_at=now,
        updated_at=now,
    )


def build_guest_request(
    request_id: int = 1,
    room_id: int = 1,
    original_text: str = "Can I have extra towels, and please skip cleaning today.",
    status: GuestRequestStatus = GuestRequestStatus.PENDING_REVIEW,
    staff_notes: str | None = None,
    reviewed_at: datetime | None = None,
) -> GuestRequest:
    old = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    return GuestRequest(
        id=request_id,
        room_id=room_id,
        original_text=original_text,
        status=status,
        interpreted_data=None,
        staff_notes=staff_notes,
        reviewed_at=reviewed_at,
        created_at=old,
        updated_at=old,
    )


def build_service() -> tuple[GuestRequestService, MagicMock, MagicMock]:
    request_repository = MagicMock(spec=GuestRequestRepository)
    room_repository = MagicMock(spec=RoomRepository)
    request_repository.save.side_effect = lambda item: item
    service = GuestRequestService(request_repository, room_repository)
    return service, request_repository, room_repository


def test_create_guest_request_persists_original_text_as_pending_review():
    service, request_repository, room_repository = build_service()
    room_repository.get_by_id.return_value = build_room(1, "101")
    message = "  Can I have extra towels?  "

    created = service.create_guest_request(room_id=1, original_text=message)

    assert created.room_id == 1
    assert created.original_text == message
    assert created.status == GuestRequestStatus.PENDING_REVIEW
    assert created.interpreted_data is None
    assert created.staff_notes is None
    assert created.reviewed_at is None
    assert created.created_at.tzinfo is not None
    assert created.updated_at.tzinfo is not None
    request_repository.save.assert_called_once()
    request_repository.commit.assert_called_once_with()


def test_create_guest_request_raises_404_for_missing_room():
    service, request_repository, room_repository = build_service()
    room_repository.get_by_id.return_value = None

    with pytest.raises(RoomNotFoundError) as exc_info:
        service.create_guest_request(room_id=999, original_text="Extra pillows")

    assert exc_info.value.code == "ROOM_NOT_FOUND"
    assert exc_info.value.status_code == 404
    request_repository.save.assert_not_called()
    request_repository.commit.assert_not_called()


def test_create_guest_request_rolls_back_when_persistence_fails():
    service, request_repository, room_repository = build_service()
    room_repository.get_by_id.return_value = build_room(1, "101")
    request_repository.commit.side_effect = RuntimeError("db failure")

    with pytest.raises(RuntimeError):
        service.create_guest_request(room_id=1, original_text="Extra towels")

    request_repository.save.assert_called_once()
    request_repository.rollback.assert_called_once_with()


def test_list_guest_requests_delegates_filters_and_pagination():
    service, request_repository, _ = build_service()
    expected_items = [build_guest_request(2), build_guest_request(1)]
    request_repository.list_filtered.return_value = (expected_items, 2)

    result = service.list_guest_requests(
        status=GuestRequestStatus.PENDING_REVIEW,
        room_id=1,
        limit=10,
        offset=0,
    )

    assert isinstance(result, GuestRequestListResult)
    assert result.items == expected_items
    assert result.total == 2
    assert result.limit == 10
    assert result.offset == 0
    request_repository.list_filtered.assert_called_once_with(
        status=GuestRequestStatus.PENDING_REVIEW,
        room_id=1,
        limit=10,
        offset=0,
    )


def test_get_guest_request_returns_matching_item():
    service, request_repository, _ = build_service()
    expected = build_guest_request(5)
    request_repository.get_by_id.return_value = expected

    result = service.get_guest_request(5)

    assert result == expected
    request_repository.get_by_id.assert_called_once_with(5)


def test_get_guest_request_raises_404_when_missing():
    service, request_repository, _ = build_service()
    request_repository.get_by_id.return_value = None

    with pytest.raises(GuestRequestNotFoundError) as exc_info:
        service.get_guest_request(999)

    assert exc_info.value.code == "GUEST_REQUEST_NOT_FOUND"
    assert exc_info.value.status_code == 404


def test_review_guest_request_marks_reviewed_with_utc_timestamp_and_preserves_text():
    service, request_repository, _ = build_service()
    original_message = "Can I have extra towels, and please skip cleaning today."
    guest_request = build_guest_request(
        request_id=3,
        original_text=original_message,
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    original_updated_at = guest_request.updated_at
    request_repository.get_by_id.return_value = guest_request

    reviewed = service.review_guest_request(
        request_id=3,
        staff_notes="Delivered two bath towels; housekeeping skipped.",
    )

    assert reviewed.status == GuestRequestStatus.REVIEWED
    assert reviewed.original_text == original_message
    assert reviewed.staff_notes == "Delivered two bath towels; housekeeping skipped."
    assert reviewed.reviewed_at is not None
    assert reviewed.reviewed_at.tzinfo is not None
    assert reviewed.updated_at > original_updated_at
    assert reviewed.updated_at.tzinfo is not None
    request_repository.save.assert_called_once_with(guest_request)
    request_repository.commit.assert_called_once_with()


def test_review_guest_request_raises_404_when_missing():
    service, request_repository, _ = build_service()
    request_repository.get_by_id.return_value = None

    with pytest.raises(GuestRequestNotFoundError) as exc_info:
        service.review_guest_request(request_id=999, staff_notes="Checked")

    assert exc_info.value.code == "GUEST_REQUEST_NOT_FOUND"
    assert exc_info.value.status_code == 404
    request_repository.save.assert_not_called()


def test_review_guest_request_raises_409_when_already_reviewed():
    service, request_repository, _ = build_service()
    existing_reviewed_at = datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc)
    guest_request = build_guest_request(
        request_id=4,
        status=GuestRequestStatus.REVIEWED,
        staff_notes="Initial note",
        reviewed_at=existing_reviewed_at,
    )
    request_repository.get_by_id.return_value = guest_request

    with pytest.raises(GuestRequestAlreadyReviewedError) as exc_info:
        service.review_guest_request(request_id=4, staff_notes="Overwrite attempt")

    assert exc_info.value.code == "GUEST_REQUEST_ALREADY_REVIEWED"
    assert exc_info.value.status_code == 409
    assert guest_request.staff_notes == "Initial note"
    assert guest_request.reviewed_at == existing_reviewed_at
    request_repository.save.assert_not_called()
    request_repository.commit.assert_not_called()


def test_review_guest_request_rolls_back_when_persistence_fails():
    service, request_repository, _ = build_service()
    guest_request = build_guest_request(request_id=3)
    request_repository.get_by_id.return_value = guest_request
    request_repository.save.side_effect = RuntimeError("db error")

    with pytest.raises(RuntimeError):
        service.review_guest_request(request_id=3, staff_notes="Handled")

    request_repository.rollback.assert_called_once_with()
    request_repository.commit.assert_not_called()
