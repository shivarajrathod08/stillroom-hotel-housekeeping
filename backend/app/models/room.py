from datetime import date, datetime, timezone

from sqlalchemy import CheckConstraint, Date, DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.domain.enums import RoomStatus


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        CheckConstraint(
            "length(trim(room_number)) > 0",
            name="ck_rooms_room_number_not_empty",
        ),
        CheckConstraint(
            "status IN ('OCCUPIED', 'DIRTY', 'READY')",
            name="ck_rooms_status_valid",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    room_number: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        unique=True,
        index=True,
    )
    status: Mapped[RoomStatus] = mapped_column(
        Enum(
            RoomStatus,
            name="room_status",
            native_enum=False,
            length=20,
            validate_strings=True,
        ),
        nullable=False,
        index=True,
    )
    arrival_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_booking_event_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
