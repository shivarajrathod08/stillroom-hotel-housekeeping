import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.seed import seed_cleaners
from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.models.cleaner import Cleaner
from app.models.cleaning_task import CleaningTask
from app.models.room import Room


def test_persist_cleaner_with_utc_timestamps(db_session: Session):
    db_session.query(CleaningTask).delete()
    db_session.query(Cleaner).delete()
    db_session.flush()

    cleaner = Cleaner(name="Elena Navarro", active=True)
    db_session.add(cleaner)
    db_session.flush()

    assert cleaner.id is not None
    assert cleaner.name == "Elena Navarro"
    assert cleaner.active is True
    assert cleaner.created_at.tzinfo is not None
    assert cleaner.updated_at.tzinfo is not None


def test_reject_duplicate_and_blank_cleaner_name(db_session: Session):
    db_session.query(CleaningTask).delete()
    db_session.query(Cleaner).delete()
    db_session.flush()

    first = Cleaner(name="Marcus Vance", active=True)
    db_session.add(first)
    db_session.flush()

    duplicate = Cleaner(name="Marcus Vance", active=True)
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    blank = Cleaner(name="   ", active=True)
    db_session.add(blank)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_reject_cleaning_task_with_nonexistent_cleaner_id(db_session: Session):
    room = Room(room_number="961", status=RoomStatus.DIRTY)
    db_session.add(room)
    db_session.flush()

    task = CleaningTask(
        room_id=room.id,
        cleaner_id=999999,
        task_type=TaskType.CHECKOUT_CLEAN,
        status=TaskStatus.PENDING,
    )
    db_session.add(task)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_seed_cleaners_creates_four_active_cleaners_idempotently(
    db_session: Session,
):
    db_session.query(CleaningTask).delete()
    db_session.query(Cleaner).delete()
    db_session.flush()

    seed_cleaners(db_session)

    cleaners = db_session.query(Cleaner).order_by(Cleaner.name).all()
    assert len(cleaners) == 4
    assert all(cleaner.active for cleaner in cleaners)

    first_cleaner = cleaners[0]
    first_cleaner.active = False
    db_session.flush()

    seed_cleaners(db_session)

    refetched = db_session.query(Cleaner).order_by(Cleaner.name).all()
    assert len(refetched) == 4
    assert db_session.query(Cleaner).filter_by(id=first_cleaner.id).one().active is False
