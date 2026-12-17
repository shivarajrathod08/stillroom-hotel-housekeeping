from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.v1.booking_events import get_booking_event_service
from app.core.database import get_db, get_session_factory
from app.domain.enums import (
    BookingEventStatus,
    BookingEventType,
    RoomStatus,
    TaskStatus,
    TaskType,
)
from app.main import app
from app.models.booking_event import BookingEvent
from app.models.cleaner import Cleaner
from app.models.cleaning_task import CleaningTask
from app.models.guest_request import GuestRequest
from app.models.room import Room
from app.repositories.booking_event_repository import BookingEventRepository
from app.repositories.cleaning_task_repository import CleaningTaskRepository
from app.repositories.room_repository import RoomRepository
from app.services.booking_event_service import BookingEventService
from app.services.room_service import RoomService
from tests.integration.test_api_error_handling import FailingDatabaseSession


def reset_tables(db_session: Session) -> None:
    db_session.query(BookingEvent).delete()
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


def test_scenario_a_duplicate_checkout_is_idempotent(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room_101 = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room_101)
    db_session.flush()

    payload = {
        "event_id": "e1",
        "event_type": "CHECK_OUT",
        "room_id": room_101.id,
        "occurred_at": "2027-01-10T10:00:00Z",
    }

    first = api_client.post("/api/v1/booking-events", json=payload)
    second = api_client.post("/api/v1/booking-events", json=payload)

    assert first.status_code == 201
    assert first.json()["outcome"] == "APPLIED"
    assert first.json()["duplicate"] is False
    assert first.json()["room"]["status"] == "DIRTY"
    assert first.json()["task"]["task_type"] == "CHECKOUT_CLEAN"
    assert first.json()["task"]["status"] == "PENDING"

    assert second.status_code == 200
    assert second.json()["outcome"] == "DUPLICATE"
    assert second.json()["duplicate"] is True
    assert second.json()["room"]["status"] == "DIRTY"
    assert second.json()["task"] is None

    db_session.expire_all()
    assert db_session.query(BookingEvent).count() == 1
    assert db_session.query(CleaningTask).filter_by(room_id=room_101.id).count() == 1


def test_scenario_b_out_of_order_and_equal_timestamp_checkouts_do_not_overwrite_checkin(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room_102 = Room(room_number="102", status=RoomStatus.DIRTY)
    db_session.add(room_102)
    db_session.flush()

    checkin = api_client.post(
        "/api/v1/booking-events",
        json={
            "event_id": "e2-ci",
            "event_type": "CHECK_IN",
            "room_id": room_102.id,
            "occurred_at": "2027-01-10T14:00:00Z",
        },
    )
    stale_checkout = api_client.post(
        "/api/v1/booking-events",
        json={
            "event_id": "e2-co-late",
            "event_type": "CHECK_OUT",
            "room_id": room_102.id,
            "occurred_at": "2027-01-10T09:00:00Z",
        },
    )
    tie_checkout = api_client.post(
        "/api/v1/booking-events",
        json={
            "event_id": "e2-co-tie",
            "event_type": "CHECK_OUT",
            "room_id": room_102.id,
            "occurred_at": "2027-01-10T14:00:00Z",
        },
    )

    assert checkin.status_code == 201
    assert checkin.json()["outcome"] == "APPLIED"
    assert checkin.json()["room"]["status"] == "OCCUPIED"
    assert checkin.json()["task"] is None

    assert stale_checkout.status_code == 201
    assert stale_checkout.json()["outcome"] == "IGNORED_STALE"
    assert stale_checkout.json()["processing_status"] == "IGNORED_STALE"
    assert stale_checkout.json()["room"]["status"] == "OCCUPIED"
    assert stale_checkout.json()["task"] is None

    assert tie_checkout.status_code == 201
    assert tie_checkout.json()["outcome"] == "IGNORED_STALE"
    assert tie_checkout.json()["room"]["status"] == "OCCUPIED"

    db_session.expire_all()
    persisted_room = db_session.query(Room).filter_by(id=room_102.id).one()
    assert persisted_room.status == RoomStatus.OCCUPIED
    assert db_session.query(CleaningTask).filter_by(room_id=room_102.id).count() == 0


def test_scenario_c_newer_checkout_after_checkin_creates_task(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room_103 = Room(room_number="103", status=RoomStatus.READY)
    db_session.add(room_103)
    db_session.flush()

    checkin = api_client.post(
        "/api/v1/booking-events",
        json={
            "event_id": "e3-ci",
            "event_type": "CHECK_IN",
            "room_id": room_103.id,
            "occurred_at": "2027-01-10T09:00:00Z",
        },
    )
    checkout = api_client.post(
        "/api/v1/booking-events",
        json={
            "event_id": "e3-co",
            "event_type": "CHECK_OUT",
            "room_id": room_103.id,
            "occurred_at": "2027-01-10T14:00:00Z",
        },
    )

    assert checkin.status_code == 201
    assert checkin.json()["room"]["status"] == "OCCUPIED"

    assert checkout.status_code == 201
    assert checkout.json()["outcome"] == "APPLIED"
    assert checkout.json()["room"]["status"] == "DIRTY"
    assert checkout.json()["task"]["task_type"] == "CHECKOUT_CLEAN"
    assert checkout.json()["task"]["status"] == "PENDING"
    assert db_session.query(CleaningTask).filter_by(room_id=room_103.id).count() == 1


def test_scenario_d_duplicate_event_id_with_changed_payload_returns_409(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room_101 = Room(room_number="101", status=RoomStatus.OCCUPIED)
    room_102 = Room(room_number="102", status=RoomStatus.READY)
    db_session.add_all([room_101, room_102])
    db_session.flush()

    first = api_client.post(
        "/api/v1/booking-events",
        json={
            "event_id": "e4-shared",
            "event_type": "CHECK_OUT",
            "room_id": room_101.id,
            "occurred_at": "2027-01-10T10:00:00Z",
        },
    )
    assert first.status_code == 201

    for changed_payload in (
        {
            "event_id": "e4-shared",
            "event_type": "CHECK_IN",
            "room_id": room_101.id,
            "occurred_at": "2027-01-10T10:00:00Z",
        },
        {
            "event_id": "e4-shared",
            "event_type": "CHECK_OUT",
            "room_id": room_102.id,
            "occurred_at": "2027-01-10T10:00:00Z",
        },
        {
            "event_id": "e4-shared",
            "event_type": "CHECK_OUT",
            "room_id": room_101.id,
            "occurred_at": "2027-01-10T11:00:00Z",
        },
    ):
        conflict = api_client.post("/api/v1/booking-events", json=changed_payload)
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "BOOKING_EVENT_CONFLICT"

    assert db_session.query(BookingEvent).count() == 1
    assert db_session.query(Room).filter_by(id=room_102.id).one().status == RoomStatus.READY


def test_scenario_e_unknown_room_returns_404_without_persistence(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)

    response = api_client.post(
        "/api/v1/booking-events",
        json={
            "event_id": "e5-missing",
            "event_type": "CHECK_OUT",
            "room_id": 999999,
            "occurred_at": "2027-01-10T10:00:00Z",
        },
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ROOM_NOT_FOUND"
    assert db_session.query(BookingEvent).count() == 0
    assert db_session.query(CleaningTask).count() == 0


def test_scenario_f_invalid_input_returns_standardized_validation_errors(
    api_client: TestClient,
    db_session: Session,
):
    reset_tables(db_session)
    room = Room(room_number="101", status=RoomStatus.OCCUPIED)
    db_session.add(room)
    db_session.flush()

    bad_payloads = [
        {},
        {
            "event_id": "   ",
            "event_type": "CHECK_OUT",
            "room_id": room.id,
            "occurred_at": "2027-01-10T10:00:00Z",
        },
        {
            "event_id": "e6-type",
            "event_type": "NO_SHOW",
            "room_id": room.id,
            "occurred_at": "2027-01-10T10:00:00Z",
        },
        {
            "event_id": "e6-naive",
            "event_type": "CHECK_OUT",
            "room_id": room.id,
            "occurred_at": "2027-01-10T10:00:00",
        },
        {
            "event_id": "e6-bad-ts",
            "event_type": "CHECK_OUT",
            "room_id": room.id,
            "occurred_at": "invalid",
        },
        {
            "event_id": "e6-bad-id",
            "event_type": "CHECK_OUT",
            "room_id": 0,
            "occurred_at": "2027-01-10T10:00:00Z",
        },
    ]

    for payload in bad_payloads:
        res = api_client.post("/api/v1/booking-events", json=payload)
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "VALIDATION_ERROR"

    assert db_session.query(BookingEvent).count() == 0
    assert db_session.query(CleaningTask).count() == 0


def test_scenario_g_atomic_rollback_on_task_persistence_failure():
    app.dependency_overrides.clear()
    session_factory = get_session_factory()
    with session_factory() as setup_db:
        room = Room(room_number="981", status=RoomStatus.OCCUPIED)
        setup_db.add(room)
        setup_db.commit()
        room_id = room.id

    class FailingTaskRepository(CleaningTaskRepository):
        def save(self, task: CleaningTask) -> CleaningTask:
            raise RuntimeError("Simulated task persistence failure")

    def override_service() -> Generator[BookingEventService, None, None]:
        with session_factory() as db:
            room_repo = RoomRepository(db)
            task_repo = FailingTaskRepository(db)
            event_repo = BookingEventRepository(db)
            yield BookingEventService(
                booking_event_repository=event_repo,
                room_repository=room_repo,
                room_service=RoomService(room_repo, task_repo),
            )

    app.dependency_overrides[get_booking_event_service] = override_service
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(
            "/api/v1/booking-events",
            json={
                "event_id": "e7-rollback",
                "event_type": "CHECK_OUT",
                "room_id": room_id,
                "occurred_at": "2027-01-10T10:00:00Z",
            },
        )
        assert response.status_code == 500
        assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"

        with session_factory() as verify_db:
            persisted_room = verify_db.query(Room).filter_by(id=room_id).one()
            assert persisted_room.status == RoomStatus.OCCUPIED
            assert persisted_room.last_booking_event_at is None
            assert (
                verify_db.query(BookingEvent).filter_by(event_id="e7-rollback").count()
                == 0
            )
            assert (
                verify_db.query(CleaningTask).filter_by(room_id=room_id).count() == 0
            )
    finally:
        app.dependency_overrides.clear()
        with session_factory() as cleanup_db:
            cleanup_db.query(BookingEvent).filter_by(room_id=room_id).delete()
            cleanup_db.query(CleaningTask).filter_by(room_id=room_id).delete()
            cleanup_db.query(Room).filter_by(id=room_id).delete()
            cleanup_db.commit()


def test_scenario_h_concurrent_duplicate_events_against_postgresql():
    app.dependency_overrides.clear()
    session_factory = get_session_factory()
    with session_factory() as setup_db:
        room = Room(room_number="982", status=RoomStatus.OCCUPIED)
        setup_db.add(room)
        setup_db.commit()
        room_id = room.id

    payload = {
        "event_id": "e8-concurrent-dup",
        "event_type": "CHECK_OUT",
        "room_id": room_id,
        "occurred_at": "2027-01-10T10:00:00Z",
    }

    def post_event():
        client = TestClient(app)
        return client.post("/api/v1/booking-events", json=payload)

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_one = executor.submit(post_event)
            future_two = executor.submit(post_event)
            res_one = future_one.result()
            res_two = future_two.result()

        statuses = sorted([res_one.status_code, res_two.status_code])
        assert statuses == [200, 201]
        outcomes = sorted([res_one.json()["outcome"], res_two.json()["outcome"]])
        assert outcomes == ["APPLIED", "DUPLICATE"]

        with session_factory() as verify_db:
            persisted_room = verify_db.query(Room).filter_by(id=room_id).one()
            assert persisted_room.status == RoomStatus.DIRTY
            assert (
                verify_db.query(BookingEvent)
                .filter_by(event_id="e8-concurrent-dup")
                .count()
                == 1
            )
            assert (
                verify_db.query(CleaningTask).filter_by(room_id=room_id).count() == 1
            )
    finally:
        with session_factory() as cleanup_db:
            cleanup_db.query(BookingEvent).filter_by(room_id=room_id).delete()
            cleanup_db.query(CleaningTask).filter_by(room_id=room_id).delete()
            cleanup_db.query(Room).filter_by(id=room_id).delete()
            cleanup_db.commit()


def test_scenario_i_concurrent_out_of_order_events_against_postgresql():
    app.dependency_overrides.clear()
    session_factory = get_session_factory()
    with session_factory() as setup_db:
        room = Room(room_number="983", status=RoomStatus.OCCUPIED)
        setup_db.add(room)
        setup_db.commit()
        room_id = room.id

    def post_event(event_id: str, event_type: str, occurred_at: str):
        client = TestClient(app)
        return client.post(
            "/api/v1/booking-events",
            json={
                "event_id": event_id,
                "event_type": event_type,
                "room_id": room_id,
                "occurred_at": occurred_at,
            },
        )

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_new = executor.submit(
                post_event,
                "e9-newer-ci",
                "CHECK_IN",
                "2027-01-10T14:00:00Z",
            )
            future_old = executor.submit(
                post_event,
                "e9-older-co",
                "CHECK_OUT",
                "2027-01-10T09:00:00Z",
            )
            res_new = future_new.result()
            res_old = future_old.result()

        assert res_new.status_code == 201
        assert res_new.json()["outcome"] == "APPLIED"
        assert res_old.status_code == 201
        assert res_old.json()["outcome"] in ("APPLIED", "IGNORED_STALE")

        with session_factory() as verify_db:
            persisted_room = verify_db.query(Room).filter_by(id=room_id).one()
            assert persisted_room.status == RoomStatus.OCCUPIED
            assert persisted_room.last_booking_event_at == datetime(
                2027, 1, 10, 14, 0, tzinfo=timezone.utc
            )
            assert verify_db.query(BookingEvent).filter_by(room_id=room_id).count() == 2
    finally:
        with session_factory() as cleanup_db:
            cleanup_db.query(BookingEvent).filter_by(room_id=room_id).delete()
            cleanup_db.query(CleaningTask).filter_by(room_id=room_id).delete()
            cleanup_db.query(Room).filter_by(id=room_id).delete()
            cleanup_db.commit()


def test_booking_events_database_error_returns_standardized_503():
    failing_session = FailingDatabaseSession()

    def override_service() -> BookingEventService:
        room_repo = RoomRepository(failing_session)
        task_repo = CleaningTaskRepository(failing_session)
        event_repo = BookingEventRepository(failing_session)
        return BookingEventService(
            booking_event_repository=event_repo,
            room_repository=room_repo,
            room_service=RoomService(room_repo, task_repo),
        )

    app.dependency_overrides[get_booking_event_service] = override_service
    try:
        client = TestClient(app)
        response = client.post(
            "/api/v1/booking-events",
            json={
                "event_id": "e10-db-down",
                "event_type": "CHECK_OUT",
                "room_id": 1,
                "occurred_at": "2027-01-10T10:00:00Z",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "DATABASE_UNAVAILABLE",
            "message": "Database service is temporarily unavailable.",
            "details": [],
        }
    }


def test_openapi_documents_booking_events_endpoint():
    client = TestClient(app)
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/booking-events" in paths
    assert "post" in paths["/api/v1/booking-events"]


@pytest.mark.parametrize(
    ("room_number", "initial_status"),
    [("102", RoomStatus.DIRTY), ("103", RoomStatus.READY)],
)
def test_invalid_checkout_for_non_occupied_room_persists_rejected_and_is_idempotent(
    api_client: TestClient,
    db_session: Session,
    room_number: str,
    initial_status: RoomStatus,
):
    reset_tables(db_session)
    prior_event_ts = datetime(2027, 1, 9, 12, 0, tzinfo=timezone.utc)
    room = Room(
        room_number=room_number,
        status=initial_status,
        last_booking_event_at=prior_event_ts,
    )
    db_session.add(room)
    db_session.flush()

    payload = {
        "event_id": f"e-invalid-co-{room_number}",
        "event_type": "CHECK_OUT",
        "room_id": room.id,
        "occurred_at": "2027-01-10T10:00:00Z",
    }

    first = api_client.post("/api/v1/booking-events", json=payload)
    assert first.status_code == 201
    assert first.json()["processing_status"] == "REJECTED_INVALID_STATE"
    assert first.json()["outcome"] == "REJECTED_INVALID_STATE"
    assert first.json()["duplicate"] is False
    assert first.json()["room"]["status"] == initial_status.value
    assert first.json()["task"] is None

    replay = api_client.post("/api/v1/booking-events", json=payload)
    assert replay.status_code == 200
    assert replay.json()["processing_status"] == "REJECTED_INVALID_STATE"
    assert replay.json()["outcome"] == "DUPLICATE"
    assert replay.json()["duplicate"] is True
    assert replay.json()["room"]["status"] == initial_status.value
    assert replay.json()["task"] is None

    conflict = api_client.post(
        "/api/v1/booking-events",
        json={
            **payload,
            "event_type": "CHECK_IN",
        },
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "BOOKING_EVENT_CONFLICT"

    db_session.expire_all()
    persisted_room = db_session.query(Room).filter_by(id=room.id).one()
    assert persisted_room.status == initial_status
    assert persisted_room.last_booking_event_at == prior_event_ts
    assert (
        db_session.query(BookingEvent)
        .filter_by(event_id=f"e-invalid-co-{room_number}")
        .count()
        == 1
    )
    assert db_session.query(CleaningTask).filter_by(room_id=room.id).count() == 0


def test_concurrent_invalid_checkout_events_persist_one_rejected_record():
    app.dependency_overrides.clear()
    session_factory = get_session_factory()
    with session_factory() as setup_db:
        room = Room(room_number="984", status=RoomStatus.READY)
        setup_db.add(room)
        setup_db.commit()
        room_id = room.id

    payload = {
        "event_id": "e-concurrent-invalid-co",
        "event_type": "CHECK_OUT",
        "room_id": room_id,
        "occurred_at": "2027-01-10T10:00:00Z",
    }

    def post_event():
        client = TestClient(app)
        return client.post("/api/v1/booking-events", json=payload)

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_one = executor.submit(post_event)
            future_two = executor.submit(post_event)
            res_one = future_one.result()
            res_two = future_two.result()

        statuses = sorted([res_one.status_code, res_two.status_code])
        assert statuses == [200, 201]
        outcomes = sorted([res_one.json()["outcome"], res_two.json()["outcome"]])
        assert outcomes == ["DUPLICATE", "REJECTED_INVALID_STATE"]

        with session_factory() as verify_db:
            persisted_room = verify_db.query(Room).filter_by(id=room_id).one()
            assert persisted_room.status == RoomStatus.READY
            assert persisted_room.last_booking_event_at is None
            persisted_event = (
                verify_db.query(BookingEvent)
                .filter_by(event_id="e-concurrent-invalid-co")
                .one()
            )
            assert (
                persisted_event.processing_status
                == BookingEventStatus.REJECTED_INVALID_STATE
            )
            assert verify_db.query(CleaningTask).filter_by(room_id=room_id).count() == 0
    finally:
        with session_factory() as cleanup_db:
            cleanup_db.query(BookingEvent).filter_by(room_id=room_id).delete()
            cleanup_db.query(CleaningTask).filter_by(room_id=room_id).delete()
            cleanup_db.query(Room).filter_by(id=room_id).delete()
            cleanup_db.commit()
