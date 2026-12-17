from collections.abc import Generator
from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.api.v1.board import get_board_service
from app.core.database import get_db
from app.db.seed import INITIAL_ROOMS, seed_cleaners, seed_rooms
from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.main import app
from app.models.cleaner import Cleaner
from app.models.cleaning_task import CleaningTask
from app.models.guest_request import GuestRequest
from app.models.room import Room
from app.repositories.room_repository import RoomRepository
from app.services.board_service import BoardService
from tests.integration.test_api_error_handling import FailingDatabaseSession


def reset_board_tables(db_session: Session) -> None:
    db_session.query(GuestRequest).delete()
    db_session.query(CleaningTask).delete()
    db_session.query(Cleaner).delete()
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


def test_get_board_returns_empty_rooms_when_database_is_empty(
    api_client: TestClient,
    db_session: Session,
):
    reset_board_tables(db_session)

    response = api_client.get("/api/v1/board")

    assert response.status_code == 200
    assert response.json() == {"rooms": []}


def test_get_board_returns_all_seeded_rooms_in_deterministic_order(
    api_client: TestClient,
    db_session: Session,
):
    reset_board_tables(db_session)
    seed_rooms(db_session)
    seed_cleaners(db_session)
    db_session.flush()

    response = api_client.get("/api/v1/board")

    assert response.status_code == 200
    rooms = response.json()["rooms"]
    assert len(rooms) == len(INITIAL_ROOMS)
    dirty_numbers = [r["room_number"] for r in rooms if r["status"] == "DIRTY"]
    occupied_numbers = [r["room_number"] for r in rooms if r["status"] == "OCCUPIED"]
    ready_numbers = [r["room_number"] for r in rooms if r["status"] == "READY"]
    assert [r["room_number"] for r in rooms] == dirty_numbers + occupied_numbers + ready_numbers
    assert dirty_numbers == ["102", "105", "108"]
    assert occupied_numbers == ["104", "101", "107"]
    assert ready_numbers == ["106", "103", "109", "110"]
    for room in rooms:
        assert room["active_task"] is None


def test_get_board_sorts_out_of_order_rooms_and_includes_tasks_and_cleaners(
    api_client: TestClient,
    db_session: Session,
):
    reset_board_tables(db_session)
    now = datetime.now(timezone.utc)
    cleaner = Cleaner(name="Elena Navarro", active=True)
    room_104 = Room(room_number="104", status=RoomStatus.READY)
    room_101 = Room(
        room_number="101",
        status=RoomStatus.OCCUPIED,
        arrival_date=date(2027, 1, 12),
    )
    room_103 = Room(
        room_number="103",
        status=RoomStatus.DIRTY,
        arrival_date=date(2027, 1, 10),
    )
    room_102 = Room(room_number="102", status=RoomStatus.DIRTY)
    db_session.add_all([cleaner, room_104, room_101, room_103, room_102])
    db_session.flush()

    unassigned_task = CleaningTask(
        room_id=room_102.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
        created_at=now,
        updated_at=now,
    )
    assigned_task = CleaningTask(
        room_id=room_103.id,
        cleaner_id=cleaner.id,
        task_type=TaskType.STAYOVER_CLEAN,
        status=TaskStatus.PENDING,
        created_at=now,
        updated_at=now,
    )
    completed_task = CleaningTask(
        room_id=room_104.id,
        cleaner_id=cleaner.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.COMPLETED,
        created_at=now,
        updated_at=now,
        completed_at=now,
    )
    db_session.add_all([unassigned_task, assigned_task, completed_task])
    db_session.flush()

    query_count = 0

    def count_queries(*_args):
        nonlocal query_count
        query_count += 1

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", count_queries)
    try:
        response = api_client.get("/api/v1/board")
    finally:
        event.remove(engine, "before_cursor_execute", count_queries)

    assert response.status_code == 200
    assert query_count == 1
    rooms = response.json()["rooms"]
    assert [r["room_number"] for r in rooms] == ["103", "102", "101", "104"]

    assert rooms[0]["status"] == "DIRTY"
    assert rooms[0]["arrival_date"] == "2027-01-10"
    assert rooms[0]["arrival_priority"] == "UPCOMING_ARRIVAL"
    assert rooms[0]["active_task"] == {
        "id": assigned_task.id,
        "task_type": "STAYOVER_CLEAN",
        "status": "PENDING",
        "cleaner": {
            "id": cleaner.id,
            "name": "Elena Navarro",
        },
    }

    assert rooms[1]["status"] == "DIRTY"
    assert rooms[1]["arrival_date"] is None
    assert rooms[1]["arrival_priority"] == "NO_SCHEDULED_ARRIVAL"
    assert rooms[1]["active_task"] == {
        "id": unassigned_task.id,
        "task_type": "CHECKOUT_CLEAN",
        "status": "PENDING",
        "cleaner": None,
    }

    assert rooms[2]["status"] == "OCCUPIED"
    assert rooms[2]["arrival_date"] == "2027-01-12"
    assert rooms[2]["arrival_priority"] is None
    assert rooms[2]["active_task"] is None

    assert rooms[3]["status"] == "READY"
    assert rooms[3]["arrival_priority"] is None
    assert rooms[3]["active_task"] is None


def test_get_board_reflects_checkout_assign_complete_without_mutating_state(
    api_client: TestClient,
    db_session: Session,
):
    reset_board_tables(db_session)
    cleaner = Cleaner(name="Marcus Vance", active=True)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add_all([cleaner, room])
    db_session.flush()

    checkout_response = api_client.post(f"/api/v1/rooms/{room.id}/checkout")
    assert checkout_response.status_code == 200
    task_id = checkout_response.json()["task"]["id"]

    assign_response = api_client.patch(
        f"/api/v1/tasks/{task_id}/assign",
        json={"cleaner_id": cleaner.id},
    )
    assert assign_response.status_code == 200

    board_during_clean = api_client.get("/api/v1/board")
    assert board_during_clean.status_code == 200
    assert board_during_clean.json()["rooms"] == [
        {
            "id": room.id,
            "room_number": "101",
            "status": "DIRTY",
            "arrival_date": None,
            "arrival_priority": "NO_SCHEDULED_ARRIVAL",
            "active_task": {
                "id": task_id,
                "task_type": "CHECKOUT_CLEAN",
                "status": "PENDING",
                "cleaner": {"id": cleaner.id, "name": "Marcus Vance"},
            },
        }
    ]

    complete_response = api_client.post(f"/api/v1/tasks/{task_id}/complete")
    assert complete_response.status_code == 200

    board_after_complete = api_client.get("/api/v1/board")
    assert board_after_complete.status_code == 200
    assert board_after_complete.json()["rooms"] == [
        {
            "id": room.id,
            "room_number": "101",
            "status": "READY",
            "arrival_date": None,
            "arrival_priority": None,
            "active_task": None,
        }
    ]

    tasks_in_db = db_session.scalars(select(CleaningTask)).all()
    assert len(tasks_in_db) == 1
    assert tasks_in_db[0].status == TaskStatus.COMPLETED


def test_get_board_database_error_returns_standardized_503():
    failing_session = FailingDatabaseSession()

    def override_board_service() -> BoardService:
        return BoardService(RoomRepository(failing_session))

    app.dependency_overrides[get_board_service] = override_board_service
    try:
        client = TestClient(app)
        response = client.get("/api/v1/board")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    body = response.json()
    assert body == {
        "error": {
            "code": "DATABASE_UNAVAILABLE",
            "message": "Database service is temporarily unavailable.",
            "details": [],
        }
    }
    assert "stillroom_dev_password" not in response.text


def test_get_board_respects_hotel_timezone_over_database_records(
    api_client: TestClient,
    db_session: Session,
):
    reset_board_tables(db_session)
    room_jan_10 = Room(
        room_number="101",
        status=RoomStatus.DIRTY,
        arrival_date=date(2027, 1, 10),
    )
    room_jan_11 = Room(
        room_number="102",
        status=RoomStatus.DIRTY,
        arrival_date=date(2027, 1, 11),
    )
    db_session.add_all([room_jan_10, room_jan_11])
    db_session.flush()

    boundary_now = datetime(2027, 1, 11, 3, 0, tzinfo=timezone.utc)

    def override_ny_board() -> BoardService:
        return BoardService(
            RoomRepository(db_session),
            hotel_timezone="America/New_York",
            now_provider=lambda: boundary_now,
        )

    app.dependency_overrides[get_board_service] = override_ny_board
    response = api_client.get("/api/v1/board")
    assert response.status_code == 200
    rooms = response.json()["rooms"]
    assert [r["room_number"] for r in rooms] == ["101", "102"]
    assert [r["arrival_priority"] for r in rooms] == [
        "ARRIVING_TODAY",
        "UPCOMING_ARRIVAL",
    ]
