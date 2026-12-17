from collections.abc import Generator
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domain.enums import GuestRequestStatus, RoomStatus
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
