from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import (
    GuestRequestNotFoundError,
    InvalidClarificationQuestionError,
    InvalidGuestRequestTransitionError,
)
from app.domain.enums import GuestRequestStatus, ReviewDecision
from app.models.guest_request import GuestRequest
from app.repositories.guest_request_repository import GuestRequestRepository
from app.repositories.room_repository import RoomRepository
from app.services.guest_request_service import GuestRequestService


def build_guest_request(
    request_id: int = 1,
    status: GuestRequestStatus = GuestRequestStatus.PENDING_REVIEW,
    review_decision: ReviewDecision | None = None,
    clarification_question: str | None = None,
    interpreted_data: dict | None = None,
) -> GuestRequest:
    old = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    return GuestRequest(
        id=request_id,
        room_id=37,
        original_text="Can I have extra towels, and please skip cleaning today.",
        status=status,
        review_decision=review_decision,
        clarification_question=clarification_question,
        interpreted_data=interpreted_data,
        staff_notes=None,
        reviewed_at=None,
        created_at=old,
        updated_at=old,
    )


def build_service() -> tuple[GuestRequestService, MagicMock]:
    request_repository = MagicMock(spec=GuestRequestRepository)
    room_repository = MagicMock(spec=RoomRepository)
    request_repository.save.side_effect = lambda item: item
    service = GuestRequestService(request_repository, room_repository)
    return service, request_repository


def test_approve_pending_request_sets_approved_and_preserves_text_and_ai_data():
    service, request_repository = build_service()
    ai_payload = {
        "summary": "Extra towels and skip cleaning.",
        "requested_items": [{"item_name": "extra towels", "quantity": None, "notes": None}],
        "cleaning_preference": "SKIP_CLEANING",
        "special_instructions": None,
        "confidence": 0.91,
        "needs_clarification": False,
        "clarification_reason": None,
    }
    guest_request = build_guest_request(interpreted_data=ai_payload)
    original_updated_at = guest_request.updated_at
    request_repository.get_by_id_for_update.return_value = guest_request

    decided = service.decide_guest_request(
        request_id=1,
        decision=ReviewDecision.APPROVE,
        staff_notes="Extra towels delivered. Guest requested no cleaning today.",
    )

    assert decided.status == GuestRequestStatus.APPROVED
    assert decided.review_decision == ReviewDecision.APPROVE
    assert decided.clarification_question is None
    assert (
        decided.staff_notes
        == "Extra towels delivered. Guest requested no cleaning today."
    )
    assert decided.original_text == "Can I have extra towels, and please skip cleaning today."
    assert decided.interpreted_data == ai_payload
    assert decided.reviewed_at is not None
    assert decided.reviewed_at.tzinfo is not None
    assert decided.updated_at > original_updated_at
    request_repository.get_by_id_for_update.assert_called_once_with(1)
    request_repository.save.assert_called_once_with(guest_request)
    request_repository.commit.assert_called_once_with()


def test_reject_pending_request_sets_rejected():
    service, request_repository = build_service()
    guest_request = build_guest_request()
    request_repository.get_by_id_for_update.return_value = guest_request

    decided = service.decide_guest_request(
        request_id=1,
        decision=ReviewDecision.REJECT,
        staff_notes="Requested item is unavailable.",
    )

    assert decided.status == GuestRequestStatus.REJECTED
    assert decided.review_decision == ReviewDecision.REJECT
    assert decided.staff_notes == "Requested item is unavailable."
    assert decided.reviewed_at is not None


def test_needs_clarification_sets_status_and_question():
    service, request_repository = build_service()
    guest_request = build_guest_request()
    request_repository.get_by_id_for_update.return_value = guest_request

    decided = service.decide_guest_request(
        request_id=1,
        decision=ReviewDecision.NEEDS_CLARIFICATION,
        clarification_question="Would you like two extra towels or more?",
        staff_notes="Quantity was not specified.",
    )

    assert decided.status == GuestRequestStatus.NEEDS_CLARIFICATION
    assert decided.review_decision == ReviewDecision.NEEDS_CLARIFICATION
    assert decided.clarification_question == "Would you like two extra towels or more?"
    assert decided.staff_notes == "Quantity was not specified."
    assert decided.reviewed_at is not None


@pytest.mark.parametrize(
    ("next_decision", "expected_status"),
    [
        (ReviewDecision.APPROVE, GuestRequestStatus.APPROVED),
        (ReviewDecision.REJECT, GuestRequestStatus.REJECTED),
    ],
)
def test_needs_clarification_can_transition_to_approve_or_reject(
    next_decision: ReviewDecision,
    expected_status: GuestRequestStatus,
):
    service, request_repository = build_service()
    guest_request = build_guest_request(
        status=GuestRequestStatus.NEEDS_CLARIFICATION,
        review_decision=ReviewDecision.NEEDS_CLARIFICATION,
        clarification_question="Would you like two extra towels or more?",
    )
    request_repository.get_by_id_for_update.return_value = guest_request

    decided = service.decide_guest_request(
        request_id=1,
        decision=next_decision,
        staff_notes="Guest confirmed.",
    )

    assert decided.status == expected_status
    assert decided.review_decision == next_decision
    assert decided.clarification_question == "Would you like two extra towels or more?"


@pytest.mark.parametrize("bad_question", [None, "", "   "])
def test_needs_clarification_rejects_missing_or_blank_question(
    bad_question: str | None,
):
    service, request_repository = build_service()
    guest_request = build_guest_request()
    request_repository.get_by_id_for_update.return_value = guest_request

    with pytest.raises(InvalidClarificationQuestionError) as exc_info:
        service.decide_guest_request(
            request_id=1,
            decision=ReviewDecision.NEEDS_CLARIFICATION,
            clarification_question=bad_question,
        )

    assert exc_info.value.code == "VALIDATION_ERROR"
    assert exc_info.value.status_code == 422
    request_repository.rollback.assert_called_once_with()
    request_repository.save.assert_not_called()


@pytest.mark.parametrize(
    ("current_status", "decision"),
    [
        (GuestRequestStatus.NEEDS_CLARIFICATION, ReviewDecision.NEEDS_CLARIFICATION),
        (GuestRequestStatus.APPROVED, ReviewDecision.APPROVE),
        (GuestRequestStatus.APPROVED, ReviewDecision.REJECT),
        (GuestRequestStatus.APPROVED, ReviewDecision.NEEDS_CLARIFICATION),
        (GuestRequestStatus.REJECTED, ReviewDecision.APPROVE),
        (GuestRequestStatus.REJECTED, ReviewDecision.REJECT),
        (GuestRequestStatus.REJECTED, ReviewDecision.NEEDS_CLARIFICATION),
        (GuestRequestStatus.REVIEWED, ReviewDecision.APPROVE),
        (GuestRequestStatus.REVIEWED, ReviewDecision.REJECT),
        (GuestRequestStatus.REVIEWED, ReviewDecision.NEEDS_CLARIFICATION),
    ],
)
def test_invalid_state_transitions_raise_409_and_rollback(
    current_status: GuestRequestStatus,
    decision: ReviewDecision,
):
    service, request_repository = build_service()
    guest_request = build_guest_request(status=current_status)
    request_repository.get_by_id_for_update.return_value = guest_request

    with pytest.raises(InvalidGuestRequestTransitionError) as exc_info:
        service.decide_guest_request(
            request_id=1,
            decision=decision,
            clarification_question=(
                "Question?" if decision == ReviewDecision.NEEDS_CLARIFICATION else None
            ),
        )

    assert exc_info.value.code == "INVALID_GUEST_REQUEST_TRANSITION"
    assert exc_info.value.status_code == 409
    request_repository.rollback.assert_called_once_with()
    request_repository.save.assert_not_called()
    request_repository.commit.assert_not_called()


def test_decide_missing_request_raises_404_and_rolls_back():
    service, request_repository = build_service()
    request_repository.get_by_id_for_update.return_value = None

    with pytest.raises(GuestRequestNotFoundError) as exc_info:
        service.decide_guest_request(request_id=999, decision=ReviewDecision.APPROVE)

    assert exc_info.value.code == "GUEST_REQUEST_NOT_FOUND"
    assert exc_info.value.status_code == 404
    request_repository.rollback.assert_called_once_with()
    request_repository.save.assert_not_called()


def test_decide_rolls_back_when_persistence_fails():
    service, request_repository = build_service()
    guest_request = build_guest_request()
    request_repository.get_by_id_for_update.return_value = guest_request
    request_repository.commit.side_effect = RuntimeError("db failure")

    with pytest.raises(RuntimeError):
        service.decide_guest_request(request_id=1, decision=ReviewDecision.APPROVE)

    request_repository.save.assert_called_once_with(guest_request)
    request_repository.rollback.assert_called_once_with()
