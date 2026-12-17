import pytest
from pydantic import ValidationError

from app.domain.enums import CleaningPreference
from app.schemas.guest_request import (
    GuestRequestInterpretation,
    RequestedItemInterpretation,
)


def test_cleaning_preference_defines_expected_values():
    assert [pref.value for pref in CleaningPreference] == [
        "CLEAN_ROOM",
        "SKIP_CLEANING",
        "NO_PREFERENCE",
        "UNCLEAR",
    ]


def test_interpretation_accepts_valid_structured_output_with_nullable_fields():
    interpretation = GuestRequestInterpretation(
        summary="Guest requested extra towels and wants to skip cleaning today.",
        requested_items=[
            RequestedItemInterpretation(
                item_name="extra towels",
                quantity=None,
                notes=None,
            ),
            RequestedItemInterpretation(
                item_name="pillows",
                quantity=2,
                notes="hypoallergenic if available",
            ),
        ],
        cleaning_preference=CleaningPreference.SKIP_CLEANING,
        special_instructions="Skip housekeeping service today.",
        confidence=0.92,
        needs_clarification=False,
        clarification_reason=None,
    )

    assert len(interpretation.requested_items) == 2
    assert interpretation.requested_items[0].quantity is None
    assert interpretation.requested_items[1].quantity == 2
    assert interpretation.cleaning_preference == CleaningPreference.SKIP_CLEANING
    assert interpretation.confidence == 0.92
    assert interpretation.needs_clarification is False


@pytest.mark.parametrize(
    "payload",
    [
        {
            "summary": "Missing cleaning preference",
            "requested_items": [],
            "confidence": 0.9,
            "needs_clarification": False,
        },
        {
            "summary": "   ",
            "requested_items": [],
            "cleaning_preference": "NO_PREFERENCE",
            "confidence": 0.9,
            "needs_clarification": False,
        },
        {
            "summary": "Invalid preference",
            "requested_items": [],
            "cleaning_preference": "DEEP_CLEAN",
            "confidence": 0.9,
            "needs_clarification": False,
        },
        {
            "summary": "Invalid confidence",
            "requested_items": [],
            "cleaning_preference": "NO_PREFERENCE",
            "confidence": 1.2,
            "needs_clarification": False,
        },
        {
            "summary": "Boolean confidence",
            "requested_items": [],
            "cleaning_preference": "NO_PREFERENCE",
            "confidence": True,
            "needs_clarification": False,
        },
        {
            "summary": "Extra hallucinated field",
            "requested_items": [],
            "cleaning_preference": "NO_PREFERENCE",
            "confidence": 0.9,
            "needs_clarification": False,
            "room_number": "101",
        },
        {
            "summary": "Invalid item quantity",
            "requested_items": [{"item_name": "towels", "quantity": True}],
            "cleaning_preference": "NO_PREFERENCE",
            "confidence": 0.9,
            "needs_clarification": False,
        },
        {
            "summary": "Blank item name",
            "requested_items": [{"item_name": "   ", "quantity": 1}],
            "cleaning_preference": "NO_PREFERENCE",
            "confidence": 0.9,
            "needs_clarification": False,
        },
    ],
)
def test_interpretation_rejects_invalid_or_unexpected_fields(payload: dict):
    with pytest.raises(ValidationError):
        GuestRequestInterpretation.model_validate(payload)
