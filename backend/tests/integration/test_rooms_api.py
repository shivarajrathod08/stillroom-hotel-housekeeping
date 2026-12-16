from collections.abc import Generator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domain.enums import RoomStatus
from app.main import app
from app.models.room import Room


@pytest.fixture
def api_client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_list_rooms_returns_empty_list_when_database_has_no_rooms(
    api_client: TestClient,
    db_session: Session,
):
    db_session.query(Room).delete()
    db_session.flush()

    response = api_client.get("/api/v1/rooms")

    assert response.status_code == 200
    assert response.json() == []


def test_list_rooms_returns_all_statuses_sorted_by_room_number(
    api_client: TestClient,
    db_session: Session,
):
    db_session.query(Room).delete()
    db_session.flush()

    rooms = [
        Room(room_number="103", status=RoomStatus.READY),
        Room(
            room_number="101",
            status=RoomStatus.OCCUPIED,
            arrival_date=date(2027, 1, 15),
        ),
        Room(room_number="102", status=RoomStatus.DIRTY),
    ]
    db_session.add_all(rooms)
    db_session.flush()

    response = api_client.get("/api/v1/rooms")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 3
    assert [item["room_number"] for item in body] == ["101", "102", "103"]
    assert [item["status"] for item in body] == ["OCCUPIED", "DIRTY", "READY"]
    assert body[0]["arrival_date"] == "2027-01-15"
    assert body[1]["arrival_date"] is None
    assert body[2]["arrival_date"] is None
    for item in body:
        assert isinstance(item["id"], int)
        assert isinstance(item["created_at"], str)
        assert isinstance(item["updated_at"], str)


def test_get_room_by_id_returns_serialized_room(
    api_client: TestClient,
    db_session: Session,
):
    db_session.query(Room).delete()
    db_session.flush()

    room = Room(
        room_number="205",
        status=RoomStatus.DIRTY,
        arrival_date=date(2027, 3, 2),
    )
    db_session.add(room)
    db_session.flush()

    response = api_client.get(f"/api/v1/rooms/{room.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == room.id
    assert body["room_number"] == "205"
    assert body["status"] == "DIRTY"
    assert body["arrival_date"] == "2027-03-02"
    assert body["created_at"] is not None
    assert body["updated_at"] is not None


def test_get_room_by_id_returns_404_when_room_does_not_exist(
    api_client: TestClient,
):
    response = api_client.get("/api/v1/rooms/999999")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "ROOM_NOT_FOUND",
            "message": "Room 999999 was not found.",
            "details": [],
        }
    }
