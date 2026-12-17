from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.booking_event import BookingEvent


class BookingEventRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_event_id(self, event_id: str) -> BookingEvent | None:
        statement = select(BookingEvent).where(BookingEvent.event_id == event_id)
        return self.db.scalar(statement)

    def save(self, booking_event: BookingEvent) -> BookingEvent:
        self.db.add(booking_event)
        self.db.flush()
        self.db.refresh(booking_event)
        return booking_event

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
