from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_session_factory
from app.domain.enums import RoomStatus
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


def seed_rooms(db: Session) -> list[Room]:
    existing_numbers = set(db.scalars(select(Room.room_number)).all())
    created: list[Room] = []
    for room_number, status in INITIAL_ROOMS:
        if room_number in existing_numbers:
            continue
        room = Room(room_number=room_number, status=status)
        db.add(room)
        created.append(room)
    if created:
        db.flush()
    return created


def run_seed() -> None:
    session_factory = get_session_factory()
    with session_factory() as db:
        seed_rooms(db)
        db.commit()


if __name__ == "__main__":
    run_seed()
