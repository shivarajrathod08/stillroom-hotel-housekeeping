from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.domain.enums import GuestRequestStatus, ReviewDecision
from app.models.guest_request import GuestRequest
from app.schemas.guest_request import (
    GuestRequestDecisionRequest,
    GuestRequestResponse,
)


def test_review_decision_and_extended_status_enums():
    assert [decision.value for decision in ReviewDecision] == [
        "APPROVE",
        "REJECT",
        "NEEDS_CLARIFICATION",
    ]
    assert [status.value for status in GuestRequestStatus] == [
        "PENDING_REVIEW",
        "NEEDS_CLARIFICATION",
        "APPROVED",
        "REJECTED",
        "REVIEWED",
    ]


def test_guest_request_entity_holds_decision_and_clarification_fields():
    now = datetime.now(timezone.utc)
    request = GuestRequest(
        room_id=1,
        original_text="Extra towels please.",
        status=GuestRequestStatus.NEEDS_CLARIFICATION,
        review_decision=ReviewDecision.NEEDS_CLARIFICATION,
        clarification_question="How many towels would you like?",
        staff_notes="Quantity unspecified.",
        reviewed_at=now,
        created_at=now,
        updated_at=now,
    )

    assert request.review_decision == ReviewDecision.NEEDS_CLARIFICATION
    assert request.clarification_question == "How many towels would you like?"


def test_decision_schema_accepts_valid_approve_reject_and_clarification():
    approve = GuestRequestDecisionRequest(
        decision=ReviewDecision.APPROVE,
        staff_notes="Delivered towels.",
    )
    reject = GuestRequestDecisionRequest(
        decision=ReviewDecision.REJECT,
        staff_notes="Item unavailable.",
    )
    clarify = GuestRequestDecisionRequest(
        decision=ReviewDecision.NEEDS_CLARIFICATION,
        clarification_question="Would you like two extra towels or more?",
        staff_notes="Quantity was not specified.",
    )

    assert approve.decision == ReviewDecision.APPROVE
    assert reject.decision == ReviewDecision.REJECT
    assert clarify.clarification_question == "Would you like two extra towels or more?"


@pytest.mark.parametrize(
    "payload",
    [
        {"decision": "INVALID"},
        {"decision": "NEEDS_CLARIFICATION"},
        {"decision": "NEEDS_CLARIFICATION", "clarification_question": "   "},
        {"decision": "NEEDS_CLARIFICATION", "clarification_question": "q" * 501},
        {
            "decision": "APPROVE",
            "clarification_question": "Should not be accepted on approve",
        },
        {"decision": "APPROVE", "staff_notes": "n" * 1001},
    ],
)
def test_decision_schema_rejects_invalid_decision_and_clarification_inputs(
    payload: dict,
):
    with pytest.raises(ValidationError):
        GuestRequestDecisionRequest.model_validate(payload)


def test_guest_request_response_exposes_review_decision_and_clarification_question():
    now = datetime.now(timezone.utc)
    request = GuestRequest(
        id=1,
        room_id=37,
        original_text="Extra towels please.",
        status=GuestRequestStatus.NEEDS_CLARIFICATION,
        review_decision=ReviewDecision.NEEDS_CLARIFICATION,
        clarification_question="How many towels?",
        interpreted_data=None,
        staff_notes="Waiting on count.",
        reviewed_at=now,
        created_at=now,
        updated_at=now,
    )

    serialized = GuestRequestResponse.model_validate(request)

    assert serialized.review_decision == ReviewDecision.NEEDS_CLARIFICATION
    assert serialized.clarification_question == "How many towels?"
