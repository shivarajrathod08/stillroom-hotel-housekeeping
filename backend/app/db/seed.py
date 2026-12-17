from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.domain.enums import RoomStatus
from app.models.cleaner import Cleaner
from app.models.room import Room

INITIAL_ROOMS: tuple[tuple[str, RoomStatus], ...] = (
    ("101", RoomStatus.OCCUPIED),
    ("102", RoomStatus.DIRTY),
    ("103", RoomStatus.READY),
    ("104", RoomStatus.OCCUPIED),
    ("105", RoomStatus.DIRTY),
    ("106", RoomStatus.READY),
    ("107", RoomStatus.OCCUPIED),
    ("108", RoomStatus.DIRTY),
    ("109", RoomStatus.READY),
    ("110", RoomStatus.READY),
)

INITIAL_ROOM_ARRIVAL_OFFSETS: dict[str, int] = {
    "102": 0,
    "104": 2,
    "105": 1,
    "106": 1,
}

INITIAL_CLEANERS: tuple[tuple[str, bool], ...] = (
    ("Elena Navarro", True),
    ("Marcus Vance", True),
    ("Priya Nair", True),
    ("Tomasz Kowalski", True),
)


def _current_hotel_date() -> date:
    timezone_name = get_settings().hotel_timezone
    return datetime.now(ZoneInfo(timezone_name)).date()


def seed_rooms(db: Session) -> list[Room]:
    existing_numbers = set(db.scalars(select(Room.room_number)).all())
    hotel_today = _current_hotel_date()
    created: list[Room] = []
    for room_number, status in INITIAL_ROOMS:
        if room_number in existing_numbers:
            continue
        offset = INITIAL_ROOM_ARRIVAL_OFFSETS.get(room_number)
        arrival_date = (
            hotel_today + timedelta(days=offset) if offset is not None else None
        )
        room = Room(
            room_number=room_number,
            status=status,
            arrival_date=arrival_date,
        )
        db.add(room)
        created.append(room)
    if created:
        db.flush()
    return created


def seed_cleaners(db: Session) -> list[Cleaner]:
    existing_names = set(db.scalars(select(Cleaner.name)).all())
    created: list[Cleaner] = []
    for name, active in INITIAL_CLEANERS:
        if name in existing_names:
            continue
        cleaner = Cleaner(name=name, active=active)
        db.add(cleaner)
        created.append(cleaner)
    if created:
        db.flush()
    return created


def run_seed() -> None:
    session_factory = get_session_factory()
    with session_factory() as db:
        seed_rooms(db)
        seed_cleaners(db)
        db.commit()


if __name__ == "__main__":
    run_seed()
