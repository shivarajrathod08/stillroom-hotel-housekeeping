from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db, get_session_factory
from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.main import app
from app.models.cleaner import Cleaner
from app.models.cleaning_task import CleaningTask
from app.models.room import Room
from app.repositories.room_repository import RoomRepository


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


def test_complete_assigned_pending_task_updates_task_and_room_atomically(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    old_timestamp = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    room = Room(
        room_number="101",
        status=RoomStatus.DIRTY,
        created_at=old_timestamp,
        updated_at=old_timestamp,
    )
    cleaner = Cleaner(name="Elena Navarro", active=True)
    db_session.add_all([room, cleaner])
    db_session.flush()
    task = CleaningTask(
        room_id=room.id,
        cleaner_id=cleaner.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
        created_at=old_timestamp,
        updated_at=old_timestamp,
    )
    db_session.add(task)
    db_session.flush()

    response = api_client.post(f"/api/v1/tasks/{task.id}/complete")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["id"] == task.id
    assert body["task"]["status"] == "COMPLETED"
    assert body["task"]["cleaner_id"] == cleaner.id
    completed_at = datetime.fromisoformat(body["task"]["completed_at"])
    task_updated_at = datetime.fromisoformat(body["task"]["updated_at"])
    assert completed_at.tzinfo is not None
    assert task_updated_at > old_timestamp
    assert task_updated_at.tzinfo is not None
    assert body["room"]["id"] == room.id
    assert body["room"]["status"] == "READY"
    room_updated_at = datetime.fromisoformat(body["room"]["updated_at"])
    assert room_updated_at > old_timestamp
    assert room_updated_at.tzinfo is not None

    db_session.expire_all()
    refreshed_task = db_session.query(CleaningTask).filter_by(id=task.id).one()
    refreshed_room = db_session.query(Room).filter_by(id=room.id).one()
    assert refreshed_task.status == TaskStatus.COMPLETED
    assert refreshed_task.completed_at is not None
    assert refreshed_task.completed_at.tzinfo is not None
    assert refreshed_task.updated_at.tzinfo is not None
    assert refreshed_room.status == RoomStatus.READY


def test_complete_task_returns_404_for_missing_task(api_client: TestClient):
    response = api_client.post("/api/v1/tasks/999999/complete")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "TASK_NOT_FOUND",
            "message": "Cleaning task 999999 was not found.",
            "details": [],
        }
    }


def test_complete_task_returns_409_for_unassigned_task(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.DIRTY)
    db_session.add(room)
    db_session.flush()
    task = CleaningTask(
        room_id=room.id,
        cleaner_id=None,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(task)
    db_session.flush()

    response = api_client.post(f"/api/v1/tasks/{task.id}/complete")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "TASK_NOT_ASSIGNED"
    db_session.expire_all()
    assert db_session.query(CleaningTask).filter_by(id=task.id).one().status == TaskStatus.PENDING
    assert db_session.query(Room).filter_by(id=room.id).one().status == RoomStatus.DIRTY


def test_complete_task_returns_409_when_already_completed(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.DIRTY)
    cleaner = Cleaner(name="Elena Navarro", active=True)
    db_session.add_all([room, cleaner])
    db_session.flush()
    task = CleaningTask(
        room_id=room.id,
        cleaner_id=cleaner.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(task)
    db_session.flush()

    first_response = api_client.post(f"/api/v1/tasks/{task.id}/complete")
    second_response = api_client.post(f"/api/v1/tasks/{task.id}/complete")

    assert first_response.status_code == 200
    assert second_response.status_code == 409
    assert second_response.json()["error"]["code"] == "TASK_ALREADY_COMPLETED"


def test_complete_task_returns_409_for_in_progress_task(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.DIRTY)
    cleaner = Cleaner(name="Elena Navarro", active=True)
    db_session.add_all([room, cleaner])
    db_session.flush()
    task = CleaningTask(
        room_id=room.id,
        cleaner_id=cleaner.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.IN_PROGRESS,
    )
    db_session.add(task)
    db_session.flush()

    response = api_client.post(f"/api/v1/tasks/{task.id}/complete")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_TASK_TRANSITION"
    db_session.expire_all()
    assert db_session.query(Room).filter_by(id=room.id).one().status == RoomStatus.DIRTY


def test_complete_task_rolls_back_when_room_persistence_fails(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
):
    reset_operational_tables(db_session)
    room = Room(room_number="104", status=RoomStatus.DIRTY)
    cleaner = Cleaner(name="Elena Navarro", active=True)
    db_session.add_all([room, cleaner])
    db_session.flush()
    task = CleaningTask(
        room_id=room.id,
        cleaner_id=cleaner.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(task)
    db_session.commit()
    room_id = room.id
    task_id = task.id

    def failing_room_save(self: RoomRepository, item: Room) -> Room:
        raise SQLAlchemyError("simulated room save failure")

    monkeypatch.setattr(RoomRepository, "save", failing_room_save)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(f"/api/v1/tasks/{task_id}/complete")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    db_session.expire_all()
    refreshed_task = db_session.query(CleaningTask).filter_by(id=task_id).one()
    refreshed_room = db_session.query(Room).filter_by(id=room_id).one()
    assert refreshed_task.status == TaskStatus.PENDING
    assert refreshed_task.completed_at is None
    assert refreshed_room.status == RoomStatus.DIRTY


def test_completed_task_permits_new_active_task_for_room(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    room = Room(room_number="105", status=RoomStatus.OCCUPIED)
    cleaner = Cleaner(name="Elena Navarro", active=True)
    db_session.add_all([room, cleaner])
    db_session.flush()

    checkout_one = api_client.post(f"/api/v1/rooms/{room.id}/checkout")
    assert checkout_one.status_code == 200
    first_task_id = checkout_one.json()["task"]["id"]

    assign_one = api_client.patch(
        f"/api/v1/tasks/{first_task_id}/assign",
        json={"cleaner_id": cleaner.id},
    )
    assert assign_one.status_code == 200

    complete_one = api_client.post(f"/api/v1/tasks/{first_task_id}/complete")
    assert complete_one.status_code == 200
    assert complete_one.json()["room"]["status"] == "READY"

    refreshed_room = db_session.query(Room).filter_by(id=room.id).one()
    refreshed_room.status = RoomStatus.OCCUPIED
    db_session.flush()

    checkout_two = api_client.post(f"/api/v1/rooms/{room.id}/checkout")
    assert checkout_two.status_code == 200
    second_task_id = checkout_two.json()["task"]["id"]
    assert second_task_id != first_task_id
    assert (
        db_session.query(CleaningTask).filter_by(room_id=room.id).count() == 2
    )


def test_create_task_for_dirty_room_assign_and_complete_end_to_end(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    room = Room(room_number="102", status=RoomStatus.DIRTY)
    cleaner = Cleaner(name="Elena Navarro", active=True)
    db_session.add_all([room, cleaner])
    db_session.flush()

    created_response = api_client.post(
        "/api/v1/tasks",
        json={"room_id": room.id},
    )
    assert created_response.status_code == 201
    created_body = created_response.json()
    assert created_body["room_id"] == room.id
    assert created_body["cleaner_id"] is None
    assert created_body["task_type"] == "CHECKOUT_CLEAN"
    assert created_body["status"] == "PENDING"

    assign_response = api_client.patch(
        f"/api/v1/tasks/{created_body['id']}/assign",
        json={"cleaner_id": cleaner.id},
    )
    assert assign_response.status_code == 200
    assert assign_response.json()["cleaner_id"] == cleaner.id

    complete_response = api_client.post(
        f"/api/v1/tasks/{created_body['id']}/complete"
    )
    assert complete_response.status_code == 200
    assert complete_response.json()["task"]["status"] == "COMPLETED"
    assert complete_response.json()["room"]["status"] == "READY"


@pytest.mark.parametrize("task_type", ["CHECKOUT_CLEAN", "STAYOVER_CLEAN", "INSPECTION"])
def test_create_task_accepts_all_valid_task_types(
    api_client: TestClient,
    db_session: Session,
    task_type: str,
):
    reset_operational_tables(db_session)
    room = Room(room_number="105", status=RoomStatus.DIRTY)
    db_session.add(room)
    db_session.flush()

    response = api_client.post(
        "/api/v1/tasks",
        json={"room_id": room.id, "task_type": task_type},
    )
    assert response.status_code == 201
    assert response.json()["task_type"] == task_type


def test_create_task_rejects_duplicate_active_task_with_409(
    api_client: TestClient,
    db_session: Session,
):
    reset_operational_tables(db_session)
    room = Room(room_number="108", status=RoomStatus.DIRTY)
    db_session.add(room)
    db_session.flush()

    first = api_client.post("/api/v1/tasks", json={"room_id": room.id})
    assert first.status_code == 201

    duplicate = api_client.post("/api/v1/tasks", json={"room_id": room.id})
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "ACTIVE_TASK_ALREADY_EXISTS"
    assert db_session.query(CleaningTask).filter_by(room_id=room.id).count() == 1


@pytest.mark.parametrize("room_status", [RoomStatus.OCCUPIED, RoomStatus.READY])
def test_create_task_rejects_non_dirty_room_with_409(
    api_client: TestClient,
    db_session: Session,
    room_status: RoomStatus,
):
    reset_operational_tables(db_session)
    room = Room(room_number="104", status=room_status)
    db_session.add(room)
    db_session.flush()

    response = api_client.post("/api/v1/tasks", json={"room_id": room.id})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_ROOM_TRANSITION"
    assert db_session.query(CleaningTask).filter_by(room_id=room.id).count() == 0


def test_create_task_handles_missing_room_and_invalid_inputs(
    api_client: TestClient,
):
    missing_room = api_client.post("/api/v1/tasks", json={"room_id": 999999})
    assert missing_room.status_code == 404
    assert missing_room.json()["error"]["code"] == "ROOM_NOT_FOUND"

    bool_room = api_client.post("/api/v1/tasks", json={"room_id": True})
    assert bool_room.status_code == 422
    assert bool_room.json()["error"]["code"] == "VALIDATION_ERROR"

    invalid_type = api_client.post(
        "/api/v1/tasks",
        json={"room_id": 1, "task_type": "DEEP_CLEAN"},
    )
    assert invalid_type.status_code == 422
    assert invalid_type.json()["error"]["code"] == "VALIDATION_ERROR"


def test_concurrent_create_task_creates_single_active_task_and_returns_409():
    app.dependency_overrides.clear()
    session_factory = get_session_factory()
    with session_factory() as setup_db:
        room = Room(room_number="989", status=RoomStatus.DIRTY)
        setup_db.add(room)
        setup_db.commit()
        room_id = room.id

    def post_create():
        client = TestClient(app, raise_server_exceptions=False)
        return client.post(
            "/api/v1/tasks",
            json={"room_id": room_id, "task_type": "CHECKOUT_CLEAN"},
        )

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_one = executor.submit(post_create)
            future_two = executor.submit(post_create)
            res_one = future_one.result()
            res_two = future_two.result()

        statuses = sorted([res_one.status_code, res_two.status_code])
        assert statuses == [201, 409]
        conflict = res_one if res_one.status_code == 409 else res_two
        assert conflict.json()["error"]["code"] == "ACTIVE_TASK_ALREADY_EXISTS"

        with session_factory() as verify_db:
            tasks = verify_db.query(CleaningTask).filter_by(room_id=room_id).all()
            assert len(tasks) == 1
    finally:
        with session_factory() as cleanup_db:
            cleanup_db.query(CleaningTask).filter_by(room_id=room_id).delete()
            cleanup_db.query(Room).filter_by(id=room_id).delete()
            cleanup_db.commit()


def test_concurrent_assign_cleaner_requests_return_200_and_409():
    app.dependency_overrides.clear()
    session_factory = get_session_factory()
    with session_factory() as setup_db:
        room = Room(room_number="990", status=RoomStatus.DIRTY)
        cleaner_one = Cleaner(name="Concurrent Cleaner One", active=True)
        cleaner_two = Cleaner(name="Concurrent Cleaner Two", active=True)
        setup_db.add_all([room, cleaner_one, cleaner_two])
        setup_db.flush()
        task = CleaningTask(
            room_id=room.id,
            task_type=TaskType.CHECKOUT_CLEAN,
            status=TaskStatus.PENDING,
        )
        setup_db.add(task)
        setup_db.commit()
        room_id = room.id
        task_id = task.id
        c1_id = cleaner_one.id
        c2_id = cleaner_two.id

    barrier = Barrier(2)

    def patch_assign(target_cleaner_id: int):
        client = TestClient(app, raise_server_exceptions=False)
        barrier.wait(timeout=5)
        return client.patch(
            f"/api/v1/tasks/{task_id}/assign",
            json={"cleaner_id": target_cleaner_id},
        )

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_one = executor.submit(patch_assign, c1_id)
            future_two = executor.submit(patch_assign, c2_id)
            res_one = future_one.result()
            res_two = future_two.result()

        statuses = sorted([res_one.status_code, res_two.status_code])
        assert statuses == [200, 409]
        winner = res_one if res_one.status_code == 200 else res_two
        conflict = res_one if res_one.status_code == 409 else res_two
        assert conflict.json()["error"]["code"] == "TASK_ALREADY_ASSIGNED"

        with session_factory() as verify_db:
            persisted = verify_db.query(CleaningTask).filter_by(id=task_id).one()
            assert persisted.cleaner_id == winner.json()["cleaner_id"]
            assert persisted.status == TaskStatus.PENDING
    finally:
        with session_factory() as cleanup_db:
            cleanup_db.query(CleaningTask).filter_by(id=task_id).delete()
            cleanup_db.query(Cleaner).filter(Cleaner.id.in_([c1_id, c2_id])).delete()
            cleanup_db.query(Room).filter_by(id=room_id).delete()
            cleanup_db.commit()


def test_concurrent_complete_task_requests_return_200_and_409():
    app.dependency_overrides.clear()
    session_factory = get_session_factory()
    with session_factory() as setup_db:
        room = Room(room_number="991", status=RoomStatus.DIRTY)
        cleaner = Cleaner(name="Concurrent Completer", active=True)
        setup_db.add_all([room, cleaner])
        setup_db.flush()
        task = CleaningTask(
            room_id=room.id,
            cleaner_id=cleaner.id,
            task_type=TaskType.CHECKOUT_CLEAN,
            status=TaskStatus.PENDING,
        )
        setup_db.add(task)
        setup_db.commit()
        room_id = room.id
        cleaner_id = cleaner.id
        task_id = task.id

    barrier = Barrier(2)

    def post_complete():
        client = TestClient(app, raise_server_exceptions=False)
        barrier.wait(timeout=5)
        return client.post(f"/api/v1/tasks/{task_id}/complete")

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_one = executor.submit(post_complete)
            future_two = executor.submit(post_complete)
            res_one = future_one.result()
            res_two = future_two.result()

        statuses = sorted([res_one.status_code, res_two.status_code])
        assert statuses == [200, 409]
        winner = res_one if res_one.status_code == 200 else res_two
        conflict = res_one if res_one.status_code == 409 else res_two
        assert conflict.json()["error"]["code"] == "TASK_ALREADY_COMPLETED"

        with session_factory() as verify_db:
            persisted_task = verify_db.query(CleaningTask).filter_by(id=task_id).one()
            persisted_room = verify_db.query(Room).filter_by(id=room_id).one()
            assert persisted_task.status == TaskStatus.COMPLETED
            assert persisted_task.completed_at is not None
            assert (
                persisted_task.completed_at
                == datetime.fromisoformat(winner.json()["task"]["completed_at"])
            )
            assert persisted_room.status == RoomStatus.READY
    finally:
        with session_factory() as cleanup_db:
            cleanup_db.query(CleaningTask).filter_by(id=task_id).delete()
            cleanup_db.query(Cleaner).filter_by(id=cleaner_id).delete()
            cleanup_db.query(Room).filter_by(id=room_id).delete()
            cleanup_db.commit()

