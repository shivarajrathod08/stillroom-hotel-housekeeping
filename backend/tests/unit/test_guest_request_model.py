from datetime import datetime, timezone

from app.domain.enums import GuestRequestStatus
from app.models.guest_request import GuestRequest


def test_guest_request_status_defines_expected_values():
    assert GuestRequestStatus.PENDING_REVIEW.value == "PENDING_REVIEW"
    assert GuestRequestStatus.REVIEWED.value == "REVIEWED"
    assert [status.value for status in GuestRequestStatus] == [
        "PENDING_REVIEW",
        "NEEDS_CLARIFICATION",
        "APPROVED",
        "REJECTED",
        "REVIEWED",
    ]


def test_guest_request_entity_holds_required_fields():
    now = datetime.now(timezone.utc)
    request = GuestRequest(
        room_id=1,
        original_text="Can I have extra towels, and please skip cleaning today.",
        status=GuestRequestStatus.PENDING_REVIEW,
        interpreted_data=None,
        staff_notes=None,
        reviewed_at=None,
        created_at=now,
        updated_at=now,
    )

    assert request.room_id == 1
    assert (
        request.original_text
        == "Can I have extra towels, and please skip cleaning today."
    )
    assert request.status == GuestRequestStatus.PENDING_REVIEW
    assert request.interpreted_data is None
    assert request.staff_notes is None
    assert request.reviewed_at is None
    assert request.created_at == now
    assert request.updated_at == now
