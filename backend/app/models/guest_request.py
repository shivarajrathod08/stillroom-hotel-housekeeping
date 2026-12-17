from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.domain.enums import GuestRequestStatus
from app.models.room import utc_now

MAX_GUEST_REQUEST_LENGTH = 2000


class GuestRequest(Base):
    __tablename__ = "guest_requests"
    __table_args__ = (
        CheckConstraint(
            "length(trim(original_text)) > 0",
            name="ck_guest_requests_original_text_not_empty",
        ),
        CheckConstraint(
            f"char_length(original_text) <= {MAX_GUEST_REQUEST_LENGTH}",
            name="ck_guest_requests_original_text_max_length",
        ),
        CheckConstraint(
            "status IN ('PENDING_REVIEW', 'REVIEWED')",
            name="ck_guest_requests_status_valid",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[GuestRequestStatus] = mapped_column(
        Enum(
            GuestRequestStatus,
            name="guest_request_status",
            native_enum=False,
            length=32,
            validate_strings=True,
        ),
        nullable=False,
        index=True,
    )
    interpreted_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    staff_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
