from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.models.cleaning_task import CleaningTask
from app.models.room import Room


def test_persist_cleaning_task_linked_to_room(db_session: Session):
    room = Room(room_number="951", status=RoomStatus.DIRTY)
    db_session.add(room)
    db_session.flush()

    task = CleaningTask(
        room_id=room.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(task)
    db_session.flush()

    assert task.id is not None
    assert task.room_id == room.id
    assert task.task_type == TaskType.CHECKOUT_CLEAN
    assert task.status == TaskStatus.PENDING
    assert task.completed_at is None
    assert task.created_at.tzinfo is not None
    assert task.updated_at.tzinfo is not None


def test_reject_cleaning_task_with_nonexistent_room_id(db_session: Session):
    task = CleaningTask(
        room_id=999999,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(task)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_reject_invalid_task_status_and_type_in_database(db_session: Session):
    room = Room(room_number="952", status=RoomStatus.DIRTY)
    db_session.add(room)
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO cleaning_tasks (room_id, task_type, status) "
                "VALUES (:room_id, 'CHECKOUT_CLEAN', 'INVALID')"
            ),
            {"room_id": room.id},
        )
    db_session.rollback()

    room = Room(room_number="953", status=RoomStatus.DIRTY)
    db_session.add(room)
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO cleaning_tasks (room_id, task_type, status) "
                "VALUES (:room_id, 'INVALID_TYPE', 'PENDING')"
            ),
            {"room_id": room.id},
        )
    db_session.rollback()


def test_enforce_at_most_one_active_task_per_room_in_database(db_session: Session):
    room = Room(room_number="954", status=RoomStatus.DIRTY)
    db_session.add(room)
    db_session.flush()

    first_task = CleaningTask(
        room_id=room.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(first_task)
    db_session.flush()

    duplicate_active = CleaningTask(
        room_id=room.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(duplicate_active)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    completed_room = Room(room_number="955", status=RoomStatus.DIRTY)
    db_session.add(completed_room)
    db_session.flush()

    completed_task = CleaningTask(
        room_id=completed_room.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.COMPLETED,
        completed_at=datetime.now(timezone.utc),
    )
    db_session.add(completed_task)
    db_session.flush()

    next_task = CleaningTask(
        room_id=completed_room.id,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(next_task)
    db_session.flush()

    assert next_task.id is not None
