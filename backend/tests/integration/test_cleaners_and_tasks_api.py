from collections.abc import Generator
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.main import app
from app.models.cleaner import Cleaner
from app.models.cleaning_task import CleaningTask
from app.models.room import Room


def reset_operational_tables(db_session: Session) -> None:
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


def test_list_cleaners_returns_empty_list_when_none_active(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    db_session.add(Cleaner(name="Inactive Staff", active=False))
    db_session.flush()

    response = api_client.get("/api/v1/cleaners")

    assert response.status_code == 200
    assert response.json() == []


def test_list_cleaners_returns_only_active_cleaners_sorted_by_name(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    db_session.add_all(
        [
            Cleaner(name="Priya Nair", active=True),
            Cleaner(name="Inactive Cleaner", active=False),
            Cleaner(name="Elena Navarro", active=True),
        ]
    )
    db_session.flush()

    response = api_client.get("/api/v1/cleaners")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    assert [item["name"] for item in body] == ["Elena Navarro", "Priya Nair"]
    assert all(item["active"] is True for item in body)


def test_assign_active_cleaner_to_pending_task_persists(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    old_timestamp = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    room = Room(room_number="101", status=RoomStatus.DIRTY)
    cleaner = Cleaner(name="Elena Navarro", active=True)
    db_session.add_all([room, cleaner])
    db_session.flush()

    task = CleaningTask(
        room_id=room.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
        created_at=old_timestamp,
        updated_at=old_timestamp,
    )
    db_session.add(task)
    db_session.flush()

    response = api_client.patch(
        f"/api/v1/tasks/{task.id}/assign",
        json={"cleaner_id": cleaner.id},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == task.id
    assert body["room_id"] == room.id
    assert body["cleaner_id"] == cleaner.id
    assert body["status"] == "PENDING"
    assert datetime.fromisoformat(body["updated_at"]) > old_timestamp

    db_session.expire_all()
    refreshed_task = db_session.query(CleaningTask).filter_by(id=task.id).one()
    refreshed_room = db_session.query(Room).filter_by(id=room.id).one()
    assert refreshed_task.cleaner_id == cleaner.id
    assert refreshed_task.updated_at > old_timestamp
    assert refreshed_room.status == RoomStatus.DIRTY


def test_assign_cleaner_returns_404_for_missing_task(api_client: TestClient):
    response = api_client.patch(
        "/api/v1/tasks/999999/assign",
        json={"cleaner_id": 1},
    )

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "TASK_NOT_FOUND",
            "message": "Cleaning task 999999 was not found.",
            "details": [],
        }
    }


def test_assign_cleaner_returns_404_for_missing_cleaner(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.DIRTY)
    db_session.add(room)
    db_session.flush()
    task = CleaningTask(
        room_id=room.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(task)
    db_session.flush()

    response = api_client.patch(
        f"/api/v1/tasks/{task.id}/assign",
        json={"cleaner_id": 999999},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CLEANER_NOT_FOUND"
    db_session.expire_all()
    assert db_session.query(CleaningTask).filter_by(id=task.id).one().cleaner_id is None


def test_assign_cleaner_returns_409_for_inactive_cleaner(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.DIRTY)
    cleaner = Cleaner(name="Inactive Cleaner", active=False)
    db_session.add_all([room, cleaner])
    db_session.flush()
    task = CleaningTask(
        room_id=room.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(task)
    db_session.flush()

    response = api_client.patch(
        f"/api/v1/tasks/{task.id}/assign",
        json={"cleaner_id": cleaner.id},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CLEANER_INACTIVE"
    db_session.expire_all()
    assert db_session.query(CleaningTask).filter_by(id=task.id).one().cleaner_id is None


@pytest.mark.parametrize("status", [TaskStatus.IN_PROGRESS, TaskStatus.COMPLETED])
def test_assign_cleaner_returns_409_for_non_pending_task(
    api_client: TestClient,
    db_session: Session,
    status: TaskStatus,
):
    reset_operational_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.DIRTY)
    cleaner = Cleaner(name="Elena Navarro", active=True)
    db_session.add_all([room, cleaner])
    db_session.flush()
    task = CleaningTask(
        room_id=room.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=status,
    )
    db_session.add(task)
    db_session.flush()

    response = api_client.patch(
        f"/api/v1/tasks/{task.id}/assign",
        json={"cleaner_id": cleaner.id},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_TASK_TRANSITION"
    db_session.expire_all()
    assert db_session.query(CleaningTask).filter_by(id=task.id).one().cleaner_id is None


def test_assign_cleaner_returns_409_for_already_assigned_task(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.DIRTY)
    first = Cleaner(name="Elena Navarro", active=True)
    second = Cleaner(name="Marcus Vance", active=True)
    db_session.add_all([room, first, second])
    db_session.flush()
    task = CleaningTask(
        room_id=room.id,
        cleaner_id=first.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(task)
    db_session.flush()

    response = api_client.patch(
        f"/api/v1/tasks/{task.id}/assign",
        json={"cleaner_id": second.id},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "TASK_ALREADY_ASSIGNED"
    db_session.expire_all()
    assert db_session.query(CleaningTask).filter_by(id=task.id).one().cleaner_id == first.id


def test_assign_cleaner_rejects_invalid_payload_with_422(api_client: TestClient):
    response = api_client.patch(
        "/api/v1/tasks/1/assign",
        json={"cleaner_id": 0},
    )

    assert response.status_code == 422
