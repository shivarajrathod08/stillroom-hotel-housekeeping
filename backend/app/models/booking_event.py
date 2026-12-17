from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.domain.enums import BookingEventStatus, BookingEventType
from app.models.room import utc_now

MAX_BOOKING_EVENT_ID_LENGTH = 128


class BookingEvent(Base):
    __tablename__ = "booking_events"
    __table_args__ = (
        CheckConstraint(
            "length(trim(event_id)) > 0",
            name="ck_booking_events_event_id_not_empty",
        ),
        CheckConstraint(
            f"char_length(event_id) <= {MAX_BOOKING_EVENT_ID_LENGTH}",
            name="ck_booking_events_event_id_max_length",
        ),
        CheckConstraint(
            "event_type IN ('CHECK_IN', 'CHECK_OUT')",
            name="ck_booking_events_event_type_valid",
        ),
        CheckConstraint(
            "processing_status IN ('APPLIED', 'IGNORED_STALE', 'REJECTED_INVALID_STATE')",
            name="ck_booking_events_processing_status_valid",
        ),
        Index(
            "ix_booking_events_room_occurred_at",
            "room_id",
            "occurred_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(
        String(MAX_BOOKING_EVENT_ID_LENGTH),
        nullable=False,
        unique=True,
        index=True,
    )
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[BookingEventType] = mapped_column(
        Enum(
            BookingEventType,
            name="booking_event_type",
            native_enum=False,
            length=20,
            validate_strings=True,
        ),
        nullable=False,
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    processing_status: Mapped[BookingEventStatus] = mapped_column(
        Enum(
            BookingEventStatus,
            name="booking_event_status",
            native_enum=False,
            length=32,
            validate_strings=True,
        ),
        nullable=False,
        index=True,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
