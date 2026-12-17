import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.enums import GuestRequestStatus, ReviewDecision, RoomStatus
from app.models.guest_request import (
    MAX_CLARIFICATION_QUESTION_LENGTH,
    MAX_GUEST_REQUEST_LENGTH,
    GuestRequest,
)
from app.models.room import Room


def test_persist_guest_request_linked_to_room_with_utc_timestamps(
    db_session: Session,
):
    room = Room(room_number="971", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    guest_request = GuestRequest(
        room_id=room.id,
        original_text="Can I have extra towels, and please skip cleaning today.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    db_session.flush()

    assert guest_request.id is not None
    assert guest_request.room_id == room.id
    assert (
        guest_request.original_text
        == "Can I have extra towels, and please skip cleaning today."
    )
    assert guest_request.status == GuestRequestStatus.PENDING_REVIEW
    assert guest_request.interpreted_data is None
    assert guest_request.staff_notes is None
    assert guest_request.reviewed_at is None
    assert guest_request.created_at.tzinfo is not None
    assert guest_request.updated_at.tzinfo is not None


def test_reject_guest_request_with_nonexistent_room_id(db_session: Session):
    guest_request = GuestRequest(
        room_id=999999,
        original_text="Extra pillows please.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_reject_blank_and_oversized_guest_request_text_in_database(
    db_session: Session,
):
    room = Room(room_number="972", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    blank = GuestRequest(
        room_id=room.id,
        original_text="   ",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(blank)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    room = Room(room_number="973", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    oversized = GuestRequest(
        room_id=room.id,
        original_text="x" * (MAX_GUEST_REQUEST_LENGTH + 1),
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(oversized)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_reject_invalid_guest_request_status_in_database(db_session: Session):
    room = Room(room_number="974", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO guest_requests (room_id, original_text, status) "
                "VALUES (:room_id, 'Need fresh towels.', 'INVALID')"
            ),
            {"room_id": room.id},
        )
    db_session.rollback()


def test_persist_guest_request_decision_and_clarification_question(
    db_session: Session,
):
    room = Room(room_number="975", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    clarify = GuestRequest(
        room_id=room.id,
        original_text="Extra towels please.",
        status=GuestRequestStatus.NEEDS_CLARIFICATION,
        review_decision=ReviewDecision.NEEDS_CLARIFICATION,
        clarification_question="How many extra towels would you like?",
    )
    approved = GuestRequest(
        room_id=room.id,
        original_text="Extra pillows please.",
        status=GuestRequestStatus.APPROVED,
        review_decision=ReviewDecision.APPROVE,
    )
    rejected = GuestRequest(
        room_id=room.id,
        original_text="Upgrade room.",
        status=GuestRequestStatus.REJECTED,
        review_decision=ReviewDecision.REJECT,
    )
    db_session.add_all([clarify, approved, rejected])
    db_session.flush()

    assert clarify.review_decision == ReviewDecision.NEEDS_CLARIFICATION
    assert clarify.clarification_question == "How many extra towels would you like?"
    assert approved.status == GuestRequestStatus.APPROVED
    assert rejected.status == GuestRequestStatus.REJECTED


def test_reject_invalid_review_decision_and_clarification_question_in_database(
    db_session: Session,
):
    room = Room(room_number="976", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO guest_requests (room_id, original_text, status, review_decision) "
                "VALUES (:room_id, 'Need towels.', 'PENDING_REVIEW', 'MAYBE')"
            ),
            {"room_id": room.id},
        )
    db_session.rollback()

    room = Room(room_number="977", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.add(
            GuestRequest(
                room_id=room.id,
                original_text="Need towels.",
                status=GuestRequestStatus.NEEDS_CLARIFICATION,
                review_decision=ReviewDecision.NEEDS_CLARIFICATION,
                clarification_question="   ",
            )
        )
        db_session.flush()
    db_session.rollback()

    room = Room(room_number="978", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.add(
            GuestRequest(
                room_id=room.id,
                original_text="Need towels.",
                status=GuestRequestStatus.NEEDS_CLARIFICATION,
                review_decision=ReviewDecision.NEEDS_CLARIFICATION,
                clarification_question="q" * (MAX_CLARIFICATION_QUESTION_LENGTH + 1),
            )
        )
        db_session.flush()
    db_session.rollback()
