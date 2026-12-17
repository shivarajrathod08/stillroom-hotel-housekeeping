from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.guest_requests import get_llm_provider
from app.core.database import get_db, get_session_factory
from app.domain.enums import GuestRequestStatus, ReviewDecision, RoomStatus
from app.integrations.llm_provider import (
    LLMAuthenticationError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.main import app
from app.models.cleaning_task import CleaningTask
from app.models.guest_request import MAX_GUEST_REQUEST_LENGTH, GuestRequest
from app.models.room import Room
from app.repositories.guest_request_repository import GuestRequestRepository


def reset_tables(db_session: Session) -> None:
    db_session.query(GuestRequest).delete()
    db_session.query(CleaningTask).delete()
    db_session.query(Room).delete()
    db_session.flush()


@pytest.fixture
def api_client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_create_guest_request_returns_201_and_persists_original_text(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    message = "Can I have extra towels, and please skip cleaning today."
    response = api_client.post(
        "/api/v1/guest-requests",
        json={"room_id": room.id, "original_text": message},
    )

    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["id"], int)
    assert body["room_id"] == room.id
    assert body["original_text"] == message
    assert body["status"] == "PENDING_REVIEW"
    assert body["interpreted_data"] is None
    assert body["staff_notes"] is None
    assert body["reviewed_at"] is None
    assert datetime.fromisoformat(body["created_at"]).tzinfo is not None
    assert datetime.fromisoformat(body["updated_at"]).tzinfo is not None

    db_session.expire_all()
    persisted = db_session.query(GuestRequest).filter_by(id=body["id"]).one()
    refreshed_room = db_session.query(Room).filter_by(id=room.id).one()
    assert persisted.original_text == message
    assert persisted.status == GuestRequestStatus.PENDING_REVIEW
    assert refreshed_room.status == RoomStatus.OCCUPIED
    assert db_session.query(CleaningTask).filter_by(room_id=room.id).count() == 0


def test_create_guest_request_returns_404_for_missing_room(api_client: TestClient):
    response = api_client.post(
        "/api/v1/guest-requests",
        json={"room_id": 999999, "original_text": "Extra towels please."},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ROOM_NOT_FOUND"


def test_create_guest_request_rejects_invalid_payloads(api_client: TestClient):
    malformed = api_client.post(
        "/api/v1/guest-requests",
        content=b"{bad json",
        headers={"Content-Type": "application/json"},
    )
    assert malformed.status_code == 400
    assert malformed.json()["error"]["code"] == "MALFORMED_JSON"

    invalid_payloads = [
        {"room_id": 0, "original_text": "Extra towels"},
        {"room_id": -1, "original_text": "Extra towels"},
        {"room_id": True, "original_text": "Extra towels"},
        {"room_id": 1, "original_text": ""},
        {"room_id": 1, "original_text": "   \n\t  "},
        {"room_id": 1, "original_text": "x" * (MAX_GUEST_REQUEST_LENGTH + 1)},
    ]
    for payload in invalid_payloads:
        response = api_client.post("/api/v1/guest-requests", json=payload)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_create_guest_request_rolls_back_on_database_error(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.commit()
    room_id = room.id

    def failing_commit(self: GuestRequestRepository) -> None:
        raise SQLAlchemyError("simulated commit failure")

    monkeypatch.setattr(GuestRequestRepository, "commit", failing_commit)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(
            "/api/v1/guest-requests",
            json={"room_id": room_id, "original_text": "Extra pillows"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "DATABASE_ERROR"
    db_session.expire_all()
    assert db_session.query(GuestRequest).filter_by(room_id=room_id).count() == 0


def test_list_guest_requests_supports_filtering_pagination_and_ordering(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    empty_response = api_client.get("/api/v1/guest-requests")
    assert empty_response.status_code == 200
    assert empty_response.json() == {
        "items": [],
        "total": 0,
        "limit": 20,
        "offset": 0,
    }

    room_a = Room(room_number="101", status=RoomStatus.OCCUPIED)
    room_b = Room(room_number="102", status=RoomStatus.OCCUPIED)
    db_session.add_all([room_a, room_b])
    db_session.flush()

    t1 = datetime(2026, 5, 1, 9, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(minutes=10)
    t3 = t1 + timedelta(minutes=20)
    first = GuestRequest(
        room_id=room_a.id,
        original_text="First request",
        status=GuestRequestStatus.PENDING_REVIEW,
        created_at=t1,
        updated_at=t1,
    )
    second = GuestRequest(
        room_id=room_b.id,
        original_text="Second request",
        status=GuestRequestStatus.REVIEWED,
        reviewed_at=t2,
        created_at=t2,
        updated_at=t2,
    )
    third = GuestRequest(
        room_id=room_a.id,
        original_text="Third request",
        status=GuestRequestStatus.REVIEWED,
        reviewed_at=t3,
        created_at=t3,
        updated_at=t3,
    )
    db_session.add_all([first, second, third])
    db_session.flush()

    all_response = api_client.get("/api/v1/guest-requests")
    assert all_response.status_code == 200
    all_body = all_response.json()
    assert all_body["total"] == 3
    assert [item["id"] for item in all_body["items"]] == [
        third.id,
        second.id,
        first.id,
    ]

    room_filtered = api_client.get(f"/api/v1/guest-requests?room_id={room_a.id}")
    assert room_filtered.status_code == 200
    assert room_filtered.json()["total"] == 2
    assert [item["id"] for item in room_filtered.json()["items"]] == [
        third.id,
        first.id,
    ]

    status_filtered = api_client.get("/api/v1/guest-requests?status=REVIEWED")
    assert status_filtered.status_code == 200
    assert status_filtered.json()["total"] == 2
    assert [item["id"] for item in status_filtered.json()["items"]] == [
        third.id,
        second.id,
    ]

    combined = api_client.get(
        f"/api/v1/guest-requests?room_id={room_a.id}&status=PENDING_REVIEW"
    )
    assert combined.status_code == 200
    assert combined.json()["total"] == 1
    assert [item["id"] for item in combined.json()["items"]] == [first.id]

    paginated = api_client.get("/api/v1/guest-requests?limit=1&offset=1")
    assert paginated.status_code == 200
    assert paginated.json()["total"] == 3
    assert paginated.json()["limit"] == 1
    assert paginated.json()["offset"] == 1
    assert [item["id"] for item in paginated.json()["items"]] == [second.id]


def test_list_guest_requests_rejects_invalid_query_parameters(
    api_client: TestClient,
):
    invalid_queries = [
        "/api/v1/guest-requests?status=UNKNOWN",
        "/api/v1/guest-requests?room_id=0",
        "/api/v1/guest-requests?limit=0",
        "/api/v1/guest-requests?limit=101",
        "/api/v1/guest-requests?offset=-1",
    ]
    for path in invalid_queries:
        response = api_client.get(path)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_get_guest_request_by_id_returns_200_and_404_when_missing(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()
    guest_request = GuestRequest(
        room_id=room.id,
        original_text="Need fresh bathrobes.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    db_session.flush()

    found = api_client.get(f"/api/v1/guest-requests/{guest_request.id}")
    missing = api_client.get("/api/v1/guest-requests/999999")
    invalid = api_client.get("/api/v1/guest-requests/0")

    assert found.status_code == 200
    assert found.json()["id"] == guest_request.id
    assert found.json()["original_text"] == "Need fresh bathrobes."
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "GUEST_REQUEST_NOT_FOUND"
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "VALIDATION_ERROR"


def test_review_guest_request_marks_reviewed_and_rejects_repeated_review(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    original_text = "Can I have extra towels, and please skip cleaning today."
    guest_request = GuestRequest(
        room_id=room.id,
        original_text=original_text,
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    db_session.flush()

    first_review = api_client.post(
        f"/api/v1/guest-requests/{guest_request.id}/review",
        json={"staff_notes": "Delivered towels; skip cleaning noted."},
    )

    assert first_review.status_code == 200
    body = first_review.json()
    assert body["status"] == "REVIEWED"
    assert body["original_text"] == original_text
    assert body["staff_notes"] == "Delivered towels; skip cleaning noted."
    reviewed_at = datetime.fromisoformat(body["reviewed_at"])
    assert reviewed_at.tzinfo is not None

    repeat_review = api_client.post(
        f"/api/v1/guest-requests/{guest_request.id}/review",
        json={"staff_notes": "Second review attempt"},
    )
    assert repeat_review.status_code == 409
    assert repeat_review.json()["error"]["code"] == "GUEST_REQUEST_ALREADY_REVIEWED"

    db_session.expire_all()
    persisted = db_session.query(GuestRequest).filter_by(id=guest_request.id).one()
    assert persisted.status == GuestRequestStatus.REVIEWED
    assert persisted.staff_notes == "Delivered towels; skip cleaning noted."
    assert persisted.reviewed_at == reviewed_at
    assert persisted.original_text == original_text


def test_review_guest_request_supports_optional_notes_and_validates_errors(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()
    guest_request = GuestRequest(
        room_id=room.id,
        original_text="Late checkout question",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    db_session.flush()

    missing = api_client.post("/api/v1/guest-requests/999999/review", json={})
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "GUEST_REQUEST_NOT_FOUND"

    oversized_notes = api_client.post(
        f"/api/v1/guest-requests/{guest_request.id}/review",
        json={"staff_notes": "n" * 1001},
    )
    assert oversized_notes.status_code == 422
    assert oversized_notes.json()["error"]["code"] == "VALIDATION_ERROR"

    no_notes_review = api_client.post(
        f"/api/v1/guest-requests/{guest_request.id}/review"
    )
    assert no_notes_review.status_code == 200
    assert no_notes_review.json()["status"] == "REVIEWED"
    assert no_notes_review.json()["staff_notes"] is None


def test_review_guest_request_rolls_back_on_database_error(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()
    guest_request = GuestRequest(
        room_id=room.id,
        original_text="Extra hangers please",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    db_session.commit()
    request_id = guest_request.id

    def failing_commit(self: GuestRequestRepository) -> None:
        raise SQLAlchemyError("simulated review commit error")

    monkeypatch.setattr(GuestRequestRepository, "commit", failing_commit)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(
            f"/api/v1/guest-requests/{request_id}/review",
            json={"staff_notes": "Attempted note"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    db_session.expire_all()
    persisted = db_session.query(GuestRequest).filter_by(id=request_id).one()
    assert persisted.status == GuestRequestStatus.PENDING_REVIEW
    assert persisted.reviewed_at is None
    assert persisted.staff_notes is None


def test_openapi_documents_guest_request_endpoints():
    client = TestClient(app)
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/guest-requests" in paths
    assert "/api/v1/guest-requests/{request_id}" in paths
    assert "/api/v1/guest-requests/{request_id}/review" in paths
    assert "201" in paths["/api/v1/guest-requests"]["post"]["responses"]
    assert "404" in paths["/api/v1/guest-requests/{request_id}"]["get"]["responses"]
    assert (
        "409"
        in paths["/api/v1/guest-requests/{request_id}/review"]["post"]["responses"]
    )


class StubLLMProvider:
    def __init__(self, response: str | Exception) -> None:
        self.response = response
        self.calls = 0

    def interpret_guest_request(self, original_text: str) -> str:
        self.calls += 1
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def test_interpret_guest_request_persists_structured_data_in_postgresql(
    db_session: Session,
):
    reset_tables(db_session)
    old = datetime(2026, 5, 1, 9, 0, tzinfo=timezone.utc)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()
    original_text = "Can I have extra towels, and please skip cleaning today."
    guest_request = GuestRequest(
        room_id=room.id,
        original_text=original_text,
        status=GuestRequestStatus.PENDING_REVIEW,
        created_at=old,
        updated_at=old,
    )
    db_session.add(guest_request)
    db_session.flush()

    stub = StubLLMProvider(
        json.dumps(
            {
                "summary": "Guest asked for extra towels and to skip cleaning today.",
                "requested_items": [
                    {"item_name": "extra towels", "quantity": None, "notes": None}
                ],
                "cleaning_preference": "SKIP_CLEANING",
                "special_instructions": "Skip housekeeping today.",
                "confidence": 0.93,
                "needs_clarification": False,
                "clarification_reason": None,
            }
        )
    )

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_provider] = lambda: stub
    try:
        client = TestClient(app)
        response = client.post(f"/api/v1/guest-requests/{guest_request.id}/interpret")
        repeat = client.post(f"/api/v1/guest-requests/{guest_request.id}/interpret")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["original_text"] == original_text
    assert body["status"] == "PENDING_REVIEW"
    assert body["interpreted_data"]["cleaning_preference"] == "SKIP_CLEANING"
    assert body["interpreted_data"]["requested_items"][0]["item_name"] == "extra towels"
    assert body["interpreted_data"]["requested_items"][0]["quantity"] is None
    assert datetime.fromisoformat(body["updated_at"]) > old
    assert repeat.status_code == 409
    assert repeat.json()["error"]["code"] == "GUEST_REQUEST_ALREADY_INTERPRETED"
    assert stub.calls == 1

    db_session.expire_all()
    persisted = db_session.query(GuestRequest).filter_by(id=guest_request.id).one()
    refreshed_room = db_session.query(Room).filter_by(id=room.id).one()
    assert persisted.interpreted_data is not None
    assert persisted.interpreted_data["cleaning_preference"] == "SKIP_CLEANING"
    assert persisted.status == GuestRequestStatus.PENDING_REVIEW
    assert refreshed_room.status == RoomStatus.OCCUPIED
    assert db_session.query(CleaningTask).filter_by(room_id=room.id).count() == 0


def test_interpret_low_confidence_persists_clarification_needed(
    db_session: Session,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()
    guest_request = GuestRequest(
        room_id=room.id,
        original_text="Maybe later if possible.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    db_session.flush()

    stub = StubLLMProvider(
        json.dumps(
            {
                "summary": "Ambiguous timing request.",
                "requested_items": [],
                "cleaning_preference": "NO_PREFERENCE",
                "special_instructions": None,
                "confidence": 0.4,
                "needs_clarification": False,
                "clarification_reason": None,
            }
        )
    )

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_provider] = lambda: stub
    try:
        client = TestClient(app)
        response = client.post(f"/api/v1/guest-requests/{guest_request.id}/interpret")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["interpreted_data"]["needs_clarification"] is True
    assert response.json()["interpreted_data"]["clarification_reason"] is not None


def test_interpret_unconfigured_provider_returns_503_and_allows_manual_review(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()
    guest_request = GuestRequest(
        room_id=room.id,
        original_text="Extra pillows please.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    db_session.flush()

    interpret_response = api_client.post(
        f"/api/v1/guest-requests/{guest_request.id}/interpret"
    )
    assert interpret_response.status_code == 503
    assert interpret_response.json()["error"]["code"] == "AI_PROVIDER_UNAVAILABLE"

    db_session.expire_all()
    persisted = db_session.query(GuestRequest).filter_by(id=guest_request.id).one()
    assert persisted.interpreted_data is None
    assert persisted.original_text == "Extra pillows please."

    review_response = api_client.post(
        f"/api/v1/guest-requests/{guest_request.id}/review",
        json={"staff_notes": "Manually reviewed while AI unavailable."},
    )
    assert review_response.status_code == 200
    assert review_response.json()["status"] == "REVIEWED"


def test_interpret_provider_failures_and_malformed_json_preserve_request(
    db_session: Session,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()
    guest_request = GuestRequest(
        room_id=room.id,
        original_text="Need fresh towels.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    db_session.flush()

    cases = [
        ("{bad json", 502, "AI_INTERPRETATION_INVALID"),
        (LLMTimeoutError("timed out"), 503, "AI_PROVIDER_UNAVAILABLE"),
        (LLMRateLimitError("429"), 503, "AI_PROVIDER_RATE_LIMITED"),
        (
            LLMAuthenticationError("secret-key-xyz"),
            503,
            "AI_PROVIDER_UNAVAILABLE",
        ),
    ]

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        for outcome, expected_status, expected_code in cases:
            app.dependency_overrides[get_llm_provider] = lambda o=outcome: StubLLMProvider(o)
            client = TestClient(app)
            response = client.post(
                f"/api/v1/guest-requests/{guest_request.id}/interpret"
            )
            assert response.status_code == expected_status
            assert response.json()["error"]["code"] == expected_code
            assert "secret-key-xyz" not in response.text
    finally:
        app.dependency_overrides.clear()

    db_session.expire_all()
    persisted = db_session.query(GuestRequest).filter_by(id=guest_request.id).one()
    assert persisted.interpreted_data is None


def test_interpret_missing_and_invalid_id_and_db_rollback(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()
    guest_request = GuestRequest(
        room_id=room.id,
        original_text="Extra blanket please.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    db_session.commit()
    request_id = guest_request.id

    stub = StubLLMProvider(
        json.dumps(
            {
                "summary": "Guest asked for an extra blanket.",
                "requested_items": [
                    {"item_name": "blanket", "quantity": 1, "notes": None}
                ],
                "cleaning_preference": "NO_PREFERENCE",
                "special_instructions": None,
                "confidence": 0.95,
                "needs_clarification": False,
                "clarification_reason": None,
            }
        )
    )

    def failing_commit(self: GuestRequestRepository) -> None:
        raise SQLAlchemyError("simulated interpret commit error")

    monkeypatch.setattr(GuestRequestRepository, "commit", failing_commit)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_provider] = lambda: stub
    try:
        client = TestClient(app, raise_server_exceptions=False)
        missing = client.post("/api/v1/guest-requests/999999/interpret")
        invalid = client.post("/api/v1/guest-requests/0/interpret")
        failed_db = client.post(f"/api/v1/guest-requests/{request_id}/interpret")
    finally:
        app.dependency_overrides.clear()

    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "GUEST_REQUEST_NOT_FOUND"
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "VALIDATION_ERROR"
    assert failed_db.status_code == 500
    assert failed_db.json()["error"]["code"] == "DATABASE_ERROR"

    db_session.expire_all()
    persisted = db_session.query(GuestRequest).filter_by(id=request_id).one()
    assert persisted.interpreted_data is None


def test_openapi_documents_interpret_endpoint_and_schema():
    client = TestClient(app)
    response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    paths = schema["paths"]
    assert "/api/v1/guest-requests/{request_id}/interpret" in paths
    interpret_responses = paths["/api/v1/guest-requests/{request_id}/interpret"][
        "post"
    ]["responses"]
    for code in ("200", "404", "409", "422", "502", "503"):
        assert code in interpret_responses
    assert "GuestRequestInterpretation" in schema["components"]["schemas"]


def test_decide_approve_and_reject_persist_and_protect_terminal_states(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    ai_data = {
        "summary": "Extra towels and skip cleaning.",
        "requested_items": [{"item_name": "extra towels", "quantity": None, "notes": None}],
        "cleaning_preference": "SKIP_CLEANING",
        "special_instructions": None,
        "confidence": 0.91,
        "needs_clarification": False,
        "clarification_reason": None,
    }
    approve_req = GuestRequest(
        room_id=room.id,
        original_text="Can I have extra towels, and please skip cleaning today.",
        status=GuestRequestStatus.PENDING_REVIEW,
        interpreted_data=ai_data,
    )
    reject_req = GuestRequest(
        room_id=room.id,
        original_text="Please provide an espresso machine.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add_all([approve_req, reject_req])
    db_session.flush()

    approve_res = api_client.post(
        f"/api/v1/guest-requests/{approve_req.id}/decision",
        json={
            "decision": "APPROVE",
            "staff_notes": "Extra towels delivered. Guest requested no cleaning today.",
        },
    )
    assert approve_res.status_code == 200
    approve_body = approve_res.json()
    assert approve_body["status"] == "APPROVED"
    assert approve_body["review_decision"] == "APPROVE"
    assert approve_body["clarification_question"] is None
    assert approve_body["interpreted_data"] == ai_data
    assert datetime.fromisoformat(approve_body["reviewed_at"]).tzinfo is not None

    get_res = api_client.get(f"/api/v1/guest-requests/{approve_req.id}")
    assert get_res.status_code == 200
    assert get_res.json()["review_decision"] == "APPROVE"
    assert get_res.json()["interpreted_data"] == ai_data

    repeat_approve = api_client.post(
        f"/api/v1/guest-requests/{approve_req.id}/decision",
        json={"decision": "REJECT", "staff_notes": "Changed mind"},
    )
    assert repeat_approve.status_code == 409
    assert repeat_approve.json()["error"]["code"] == "INVALID_GUEST_REQUEST_TRANSITION"

    reject_res = api_client.post(
        f"/api/v1/guest-requests/{reject_req.id}/decision",
        json={"decision": "REJECT", "staff_notes": "Requested item is unavailable."},
    )
    assert reject_res.status_code == 200
    assert reject_res.json()["status"] == "REJECTED"
    assert reject_res.json()["review_decision"] == "REJECT"

    repeat_reject = api_client.post(
        f"/api/v1/guest-requests/{reject_req.id}/decision",
        json={"decision": "APPROVE"},
    )
    assert repeat_reject.status_code == 409

    db_session.expire_all()
    assert db_session.query(Room).filter_by(id=room.id).one().status == RoomStatus.OCCUPIED
    assert db_session.query(CleaningTask).filter_by(room_id=room.id).count() == 0


def test_decide_needs_clarification_then_transitions_to_approve_or_reject(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()
    req_one = GuestRequest(
        room_id=room.id,
        original_text="Extra towels please.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    req_two = GuestRequest(
        room_id=room.id,
        original_text="Extra pillows please.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add_all([req_one, req_two])
    db_session.flush()

    clarify_one = api_client.post(
        f"/api/v1/guest-requests/{req_one.id}/decision",
        json={
            "decision": "NEEDS_CLARIFICATION",
            "clarification_question": "Would you like two extra towels or more?",
            "staff_notes": "Quantity was not specified.",
        },
    )
    assert clarify_one.status_code == 200
    assert clarify_one.json()["status"] == "NEEDS_CLARIFICATION"
    assert clarify_one.json()["review_decision"] == "NEEDS_CLARIFICATION"
    assert (
        clarify_one.json()["clarification_question"]
        == "Would you like two extra towels or more?"
    )

    repeat_clarify = api_client.post(
        f"/api/v1/guest-requests/{req_one.id}/decision",
        json={
            "decision": "NEEDS_CLARIFICATION",
            "clarification_question": "Another question?",
        },
    )
    assert repeat_clarify.status_code == 409

    final_approve = api_client.post(
        f"/api/v1/guest-requests/{req_one.id}/decision",
        json={"decision": "APPROVE", "staff_notes": "Guest asked for 3 towels."},
    )
    assert final_approve.status_code == 200
    assert final_approve.json()["status"] == "APPROVED"
    assert final_approve.json()["review_decision"] == "APPROVE"
    assert (
        final_approve.json()["clarification_question"]
        == "Would you like two extra towels or more?"
    )

    clarify_two = api_client.post(
        f"/api/v1/guest-requests/{req_two.id}/decision",
        json={
            "decision": "NEEDS_CLARIFICATION",
            "clarification_question": "Feather or foam pillows?",
        },
    )
    assert clarify_two.status_code == 200

    final_reject = api_client.post(
        f"/api/v1/guest-requests/{req_two.id}/decision",
        json={"decision": "REJECT", "staff_notes": "Foam pillows out of stock."},
    )
    assert final_reject.status_code == 200
    assert final_reject.json()["status"] == "REJECTED"
    assert final_reject.json()["review_decision"] == "REJECT"


def test_decide_validates_payload_missing_request_and_rollback(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()
    guest_request = GuestRequest(
        room_id=room.id,
        original_text="Extra towels please.",
        status=GuestRequestStatus.PENDING_REVIEW,
    )
    db_session.add(guest_request)
    db_session.commit()
    request_id = guest_request.id

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app, raise_server_exceptions=False)
        malformed = client.post(
            f"/api/v1/guest-requests/{request_id}/decision",
            content=b"{bad",
            headers={"Content-Type": "application/json"},
        )
        missing = client.post(
            "/api/v1/guest-requests/999999/decision",
            json={"decision": "APPROVE"},
        )
        invalid_id = client.post(
            "/api/v1/guest-requests/0/decision",
            json={"decision": "APPROVE"},
        )
        assert malformed.status_code == 400
        assert missing.status_code == 404
        assert invalid_id.status_code == 422

        for bad_payload in [
            {"decision": "UNKNOWN"},
            {"decision": "NEEDS_CLARIFICATION"},
            {"decision": "NEEDS_CLARIFICATION", "clarification_question": "   "},
            {"decision": "NEEDS_CLARIFICATION", "clarification_question": "q" * 501},
            {"decision": "APPROVE", "clarification_question": "Not allowed"},
            {"decision": "APPROVE", "staff_notes": "n" * 1001},
        ]:
            bad_res = client.post(
                f"/api/v1/guest-requests/{request_id}/decision",
                json=bad_payload,
            )
            assert bad_res.status_code == 422
            assert bad_res.json()["error"]["code"] == "VALIDATION_ERROR"

        def failing_commit(self: GuestRequestRepository) -> None:
            raise SQLAlchemyError("simulated decision commit error")

        monkeypatch.setattr(GuestRequestRepository, "commit", failing_commit)
        failed_db = client.post(
            f"/api/v1/guest-requests/{request_id}/decision",
            json={"decision": "APPROVE", "staff_notes": "Should roll back"},
        )
        assert failed_db.status_code == 500
    finally:
        app.dependency_overrides.clear()

    db_session.expire_all()
    persisted = db_session.query(GuestRequest).filter_by(id=request_id).one()
    assert persisted.status == GuestRequestStatus.PENDING_REVIEW
    assert persisted.review_decision is None
    assert persisted.reviewed_at is None


def test_concurrent_conflicting_decisions_against_postgresql_prevent_overwrite():
    app.dependency_overrides.clear()
    session_factory = get_session_factory()
    with session_factory() as setup_db:
        room = Room(room_number="988", status=RoomStatus.OCCUPIED)
        setup_db.add(room)
        setup_db.flush()
        guest_request = GuestRequest(
            room_id=room.id,
            original_text="Concurrent decision test request.",
            status=GuestRequestStatus.PENDING_REVIEW,
        )
        setup_db.add(guest_request)
        setup_db.commit()
        room_id = room.id
        request_id = guest_request.id

    def submit_decision(decision: str):
        client = TestClient(app)
        return client.post(
            f"/api/v1/guest-requests/{request_id}/decision",
            json={"decision": decision, "staff_notes": f"Concurrent {decision}"},
        )

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_one = executor.submit(submit_decision, "APPROVE")
            future_two = executor.submit(submit_decision, "REJECT")
            res_one = future_one.result()
            res_two = future_two.result()

        statuses = sorted([res_one.status_code, res_two.status_code])
        assert statuses == [200, 409]
        winner = res_one if res_one.status_code == 200 else res_two
        loser = res_two if res_one.status_code == 200 else res_one
        assert loser.json()["error"]["code"] == "INVALID_GUEST_REQUEST_TRANSITION"

        with session_factory() as verify_db:
            persisted = verify_db.query(GuestRequest).filter_by(id=request_id).one()
            assert persisted.review_decision == ReviewDecision(
                winner.json()["review_decision"]
            )
    finally:
        with session_factory() as cleanup_db:
            cleanup_db.query(GuestRequest).filter_by(id=request_id).delete()
            cleanup_db.query(Room).filter_by(id=room_id).delete()
            cleanup_db.commit()


def test_openapi_documents_decision_and_legacy_review_distinction():
    client = TestClient(app)
    response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    paths = schema["paths"]
    assert "/api/v1/guest-requests/{request_id}/decision" in paths
    decision_op = paths["/api/v1/guest-requests/{request_id}/decision"]["post"]
    review_op = paths["/api/v1/guest-requests/{request_id}/review"]["post"]
    for code in ("200", "400", "404", "409", "422", "500", "503"):
        assert code in decision_op["responses"]
    assert decision_op.get("summary") != review_op.get("summary")
    assert "legacy" in (review_op.get("description") or "").lower()
    assert "GuestRequestDecisionRequest" in schema["components"]["schemas"]


