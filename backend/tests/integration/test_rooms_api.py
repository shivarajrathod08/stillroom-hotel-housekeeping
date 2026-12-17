from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db, get_session_factory
from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.main import app
from app.models.cleaning_task import CleaningTask
from app.models.room import Room
from app.repositories.cleaning_task_repository import CleaningTaskRepository


def reset_rooms(db_session: Session) -> None:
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


def test_list_rooms_returns_empty_list_when_database_has_no_rooms(
    api_client: TestClient,
    db_session: Session,
):
    reset_rooms(db_session)

    response = api_client.get("/api/v1/rooms")

    assert response.status_code == 200
    assert response.json() == []


def test_list_rooms_returns_all_statuses_sorted_by_room_number(
    api_client: TestClient,
    db_session: Session,
):
    reset_rooms(db_session)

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
    reset_rooms(db_session)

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


def test_checkout_occupied_room_updates_status_to_dirty_and_creates_one_task(
    api_client: TestClient,
    db_session: Session,
):
    reset_rooms(db_session)

    initial_timestamp = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    room = Room(
        room_number="101",
        status=RoomStatus.OCCUPIED,
        created_at=initial_timestamp,
        updated_at=initial_timestamp,
    )
    db_session.add(room)
    db_session.flush()

    response = api_client.post(f"/api/v1/rooms/{room.id}/checkout")

    assert response.status_code == 200
    body = response.json()
    assert body["room"]["id"] == room.id
    assert body["room"]["room_number"] == "101"
    assert body["room"]["status"] == "DIRTY"
    assert datetime.fromisoformat(body["room"]["updated_at"]) > initial_timestamp
    assert isinstance(body["task"]["id"], int)
    assert body["task"]["room_id"] == room.id
    assert body["task"]["task_type"] == "CHECKOUT_CLEAN"
    assert body["task"]["status"] == "PENDING"
    assert body["task"]["completed_at"] is None

    db_session.expire_all()
    tasks = db_session.query(CleaningTask).filter_by(room_id=room.id).all()
    assert len(tasks) == 1
    assert tasks[0].status == TaskStatus.PENDING
    assert tasks[0].task_type == TaskType.CHECKOUT_CLEAN
    fresh_response = api_client.get(f"/api/v1/rooms/{room.id}")
    assert fresh_response.status_code == 200
    assert fresh_response.json()["status"] == "DIRTY"


def test_checkout_nonexistent_room_returns_404(api_client: TestClient):
    response = api_client.post("/api/v1/rooms/999999/checkout")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "ROOM_NOT_FOUND",
            "message": "Room 999999 was not found.",
            "details": [],
        }
    }


@pytest.mark.parametrize("initial_status", [RoomStatus.DIRTY, RoomStatus.READY])
def test_checkout_invalid_status_returns_409_without_creating_task(
    api_client: TestClient,
    db_session: Session,
    initial_status: RoomStatus,
):
    reset_rooms(db_session)

    initial_timestamp = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    room = Room(
        room_number="102",
        status=initial_status,
        created_at=initial_timestamp,
        updated_at=initial_timestamp,
    )
    db_session.add(room)
    db_session.flush()

    response = api_client.post(f"/api/v1/rooms/{room.id}/checkout")

    assert response.status_code == 409
    body = response.json()
    assert body["error"]["code"] == "INVALID_ROOM_TRANSITION"
    assert body["error"]["details"] == []

    db_session.expire_all()
    refreshed = db_session.query(Room).filter_by(id=room.id).one()
    assert refreshed.status == initial_status
    assert refreshed.updated_at == initial_timestamp
    assert db_session.query(CleaningTask).filter_by(room_id=room.id).count() == 0


def test_checkout_rolls_back_room_status_when_task_creation_fails(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    reset_rooms(db_session)

    room = Room(room_number="104", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.commit()
    room_id = room.id

    def failing_save(self: CleaningTaskRepository, task: CleaningTask) -> CleaningTask:
        raise SQLAlchemyError("simulated task failure")

    monkeypatch.setattr(CleaningTaskRepository, "save", failing_save)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(f"/api/v1/rooms/{room_id}/checkout")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    db_session.expire_all()
    refreshed = db_session.query(Room).filter_by(id=room_id).one()
    assert refreshed.status == RoomStatus.OCCUPIED
    assert db_session.query(CleaningTask).filter_by(room_id=room_id).count() == 0


def test_concurrent_checkout_requests_return_200_and_409_with_single_task():
    app.dependency_overrides.clear()
    session_factory = get_session_factory()
    with session_factory() as setup_db:
        room = Room(room_number="988", status=RoomStatus.OCCUPIED)
        setup_db.add(room)
        setup_db.commit()
        room_id = room.id

    def post_checkout():
        client = TestClient(app, raise_server_exceptions=False)
        return client.post(f"/api/v1/rooms/{room_id}/checkout")

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_one = executor.submit(post_checkout)
            future_two = executor.submit(post_checkout)
            res_one = future_one.result()
            res_two = future_two.result()

        statuses = sorted([res_one.status_code, res_two.status_code])
        assert statuses == [200, 409]

        conflict = res_one if res_one.status_code == 409 else res_two
        assert conflict.json()["error"]["code"] == "INVALID_ROOM_TRANSITION"

        with session_factory() as verify_db:
            persisted_room = verify_db.query(Room).filter_by(id=room_id).one()
            tasks = verify_db.query(CleaningTask).filter_by(room_id=room_id).all()
            assert persisted_room.status == RoomStatus.DIRTY
            assert len(tasks) == 1
    finally:
        with session_factory() as cleanup_db:
            cleanup_db.query(CleaningTask).filter_by(room_id=room_id).delete()
            cleanup_db.query(Room).filter_by(id=room_id).delete()
            cleanup_db.commit()
