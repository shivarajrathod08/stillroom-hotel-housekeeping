import json
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import (
    AIInterpretationInvalidError,
    AIProviderRateLimitedError,
    AIProviderUnavailableError,
    GuestRequestAlreadyInterpretedError,
    GuestRequestNotFoundError,
)
from app.domain.enums import CleaningPreference, GuestRequestStatus
from app.integrations.llm_provider import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from app.models.guest_request import GuestRequest
from app.repositories.guest_request_repository import GuestRequestRepository
from app.repositories.room_repository import RoomRepository
from app.services.guest_request_service import GuestRequestService


def build_guest_request(
    request_id: int = 1,
    original_text: str = "Can I have extra towels, and please skip cleaning today.",
    status: GuestRequestStatus = GuestRequestStatus.PENDING_REVIEW,
    interpreted_data: dict | None = None,
) -> GuestRequest:
    old = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    return GuestRequest(
        id=request_id,
        room_id=37,
        original_text=original_text,
        status=status,
        interpreted_data=interpreted_data,
        staff_notes=None,
        reviewed_at=None,
        created_at=old,
        updated_at=old,
    )


def build_service(llm_provider: MagicMock | None = None) -> tuple[GuestRequestService, MagicMock, MagicMock]:
    request_repository = MagicMock(spec=GuestRequestRepository)
    room_repository = MagicMock(spec=RoomRepository)
    provider = llm_provider if llm_provider is not None else MagicMock()
    request_repository.save.side_effect = lambda item: item
    service = GuestRequestService(
        request_repository,
        room_repository,
        llm_provider=provider,
        confidence_threshold=0.7,
    )
    return service, request_repository, provider


def test_interpret_valid_request_persists_structured_data_and_preserves_status():
    service, request_repository, provider = build_service()
    guest_request = build_guest_request()
    original_updated_at = guest_request.updated_at
    request_repository.get_by_id.return_value = guest_request
    request_repository.get_by_id_for_update.return_value = guest_request
    provider.interpret_guest_request.return_value = json.dumps(
        {
            "summary": "Guest requested extra towels and asked to skip cleaning today.",
            "requested_items": [
                {"item_name": "extra towels", "quantity": None, "notes": None}
            ],
            "cleaning_preference": "SKIP_CLEANING",
            "special_instructions": "Skip cleaning today.",
            "confidence": 0.94,
            "needs_clarification": False,
            "clarification_reason": None,
        }
    )

    result = service.interpret_guest_request(1)

    assert result.original_text == "Can I have extra towels, and please skip cleaning today."
    assert result.status == GuestRequestStatus.PENDING_REVIEW
    assert result.updated_at > original_updated_at
    assert result.interpreted_data == {
        "summary": "Guest requested extra towels and asked to skip cleaning today.",
        "requested_items": [
            {"item_name": "extra towels", "quantity": None, "notes": None}
        ],
        "cleaning_preference": "SKIP_CLEANING",
        "special_instructions": "Skip cleaning today.",
        "confidence": 0.94,
        "needs_clarification": False,
        "clarification_reason": None,
    }
    request_repository.save.assert_called_once_with(guest_request)
    request_repository.commit.assert_called_once_with()


def test_interpret_low_confidence_forces_clarification_needed():
    service, request_repository, provider = build_service()
    guest_request = build_guest_request(original_text="Maybe later if possible.")
    request_repository.get_by_id.return_value = guest_request
    request_repository.get_by_id_for_update.return_value = guest_request
    provider.interpret_guest_request.return_value = json.dumps(
        {
            "summary": "Guest mentioned a vague timing preference.",
            "requested_items": [],
            "cleaning_preference": "NO_PREFERENCE",
            "special_instructions": None,
            "confidence": 0.42,
            "needs_clarification": False,
            "clarification_reason": None,
        }
    )

    result = service.interpret_guest_request(1)

    assert result.interpreted_data is not None
    assert result.interpreted_data["needs_clarification"] is True
    assert result.interpreted_data["clarification_reason"] is not None
    assert len(result.interpreted_data["clarification_reason"]) > 0


def test_interpret_unclear_cleaning_preference_forces_clarification_needed():
    service, request_repository, provider = build_service()
    guest_request = build_guest_request(original_text="Do not clean unless needed.")
    request_repository.get_by_id.return_value = guest_request
    request_repository.get_by_id_for_update.return_value = guest_request
    provider.interpret_guest_request.return_value = json.dumps(
        {
            "summary": "Conditional cleaning preference.",
            "requested_items": [],
            "cleaning_preference": CleaningPreference.UNCLEAR.value,
            "special_instructions": None,
            "confidence": 0.85,
            "needs_clarification": False,
            "clarification_reason": None,
        }
    )

    result = service.interpret_guest_request(1)

    assert result.interpreted_data is not None
    assert result.interpreted_data["needs_clarification"] is True
    assert result.interpreted_data["clarification_reason"] is not None


@pytest.mark.parametrize(
    "raw_output",
    [
        "{not valid json",
        json.dumps({"summary": "Missing required fields"}),
        json.dumps(
            {
                "summary": "Unknown preference",
                "requested_items": [],
                "cleaning_preference": "INVALID_ENUM",
                "confidence": 0.9,
                "needs_clarification": False,
            }
        ),
        json.dumps(
            {
                "summary": "Hallucinated extra key",
                "requested_items": [],
                "cleaning_preference": "NO_PREFERENCE",
                "confidence": 0.9,
                "needs_clarification": False,
                "room_number": "101",
            }
        ),
    ],
)
def test_interpret_invalid_llm_output_raises_502_and_preserves_request(
    raw_output: str,
):
    service, request_repository, provider = build_service()
    guest_request = build_guest_request()
    request_repository.get_by_id.return_value = guest_request
    provider.interpret_guest_request.return_value = raw_output

    with pytest.raises(AIInterpretationInvalidError) as exc_info:
        service.interpret_guest_request(1)

    assert exc_info.value.code == "AI_INTERPRETATION_INVALID"
    assert exc_info.value.status_code == 502
    assert guest_request.interpreted_data is None
    request_repository.save.assert_not_called()
    request_repository.commit.assert_not_called()


@pytest.mark.parametrize(
    ("provider_error", "expected_exception", "expected_code"),
    [
        (
            LLMConfigurationError("missing api key"),
            AIProviderUnavailableError,
            "AI_PROVIDER_UNAVAILABLE",
        ),
        (
            LLMTimeoutError("timed out"),
            AIProviderUnavailableError,
            "AI_PROVIDER_UNAVAILABLE",
        ),
        (
            LLMAuthenticationError("invalid key AIzaSecret123"),
            AIProviderUnavailableError,
            "AI_PROVIDER_UNAVAILABLE",
        ),
        (
            LLMUnavailableError("network error"),
            AIProviderUnavailableError,
            "AI_PROVIDER_UNAVAILABLE",
        ),
        (
            LLMRateLimitError("429"),
            AIProviderRateLimitedError,
            "AI_PROVIDER_RATE_LIMITED",
        ),
        (
            RuntimeError("unexpected secret error"),
            AIProviderUnavailableError,
            "AI_PROVIDER_UNAVAILABLE",
        ),
    ],
)
def test_interpret_provider_failures_return_safe_503_without_leaking_details(
    provider_error: Exception,
    expected_exception: type[Exception],
    expected_code: str,
):
    service, request_repository, provider = build_service()
    guest_request = build_guest_request()
    request_repository.get_by_id.return_value = guest_request
    provider.interpret_guest_request.side_effect = provider_error

    with pytest.raises(expected_exception) as exc_info:
        service.interpret_guest_request(1)

    assert exc_info.value.code == expected_code
    assert exc_info.value.status_code == 503
    assert "AIzaSecret123" not in exc_info.value.message
    assert "unexpected secret error" not in exc_info.value.message
    assert guest_request.interpreted_data is None
    request_repository.save.assert_not_called()


def test_interpret_missing_request_raises_404():
    service, request_repository, provider = build_service()
    request_repository.get_by_id.return_value = None

    with pytest.raises(GuestRequestNotFoundError) as exc_info:
        service.interpret_guest_request(999)

    assert exc_info.value.code == "GUEST_REQUEST_NOT_FOUND"
    assert exc_info.value.status_code == 404
    provider.interpret_guest_request.assert_not_called()


def test_interpret_already_interpreted_request_raises_409_without_calling_llm():
    service, request_repository, provider = build_service()
    guest_request = build_guest_request(
        interpreted_data={
            "summary": "Existing interpretation",
            "requested_items": [],
            "cleaning_preference": "NO_PREFERENCE",
            "special_instructions": None,
            "confidence": 0.9,
            "needs_clarification": False,
            "clarification_reason": None,
        }
    )
    request_repository.get_by_id.return_value = guest_request

    with pytest.raises(GuestRequestAlreadyInterpretedError) as exc_info:
        service.interpret_guest_request(1)

    assert exc_info.value.code == "GUEST_REQUEST_ALREADY_INTERPRETED"
    assert exc_info.value.status_code == 409
    provider.interpret_guest_request.assert_not_called()


def test_interpret_concurrent_update_detected_on_lock_raises_409():
    service, request_repository, provider = build_service()
    initial_request = build_guest_request(interpreted_data=None)
    locked_request = build_guest_request(
        interpreted_data={
            "summary": "Written by concurrent worker",
            "requested_items": [],
            "cleaning_preference": "NO_PREFERENCE",
            "special_instructions": None,
            "confidence": 0.9,
            "needs_clarification": False,
            "clarification_reason": None,
        }
    )
    request_repository.get_by_id.return_value = initial_request
    request_repository.get_by_id_for_update.return_value = locked_request
    provider.interpret_guest_request.return_value = json.dumps(
        {
            "summary": "Second interpretation",
            "requested_items": [],
            "cleaning_preference": "NO_PREFERENCE",
            "special_instructions": None,
            "confidence": 0.9,
            "needs_clarification": False,
            "clarification_reason": None,
        }
    )

    with pytest.raises(GuestRequestAlreadyInterpretedError):
        service.interpret_guest_request(1)

    request_repository.rollback.assert_called_once_with()
    request_repository.save.assert_not_called()
    request_repository.commit.assert_not_called()
