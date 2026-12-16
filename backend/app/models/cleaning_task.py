from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.domain.enums import TaskStatus, TaskType
from app.models.room import utc_now


class CleaningTask(Base):
    __tablename__ = "cleaning_tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED')",
            name="ck_cleaning_tasks_status_valid",
        ),
        CheckConstraint(
            "task_type IN ('CHECKOUT_CLEAN', 'STAYOVER_CLEAN', 'INSPECTION')",
            name="ck_cleaning_tasks_task_type_valid",
        ),
        Index(
            "uq_cleaning_tasks_active_room",
            "room_id",
            unique=True,
            postgresql_where=text("status <> 'COMPLETED'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    cleaner_id: Mapped[int | None] = mapped_column(
        ForeignKey("cleaners.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    task_type: Mapped[TaskType] = mapped_column(
        Enum(
            TaskType,
            name="task_type",
            native_enum=False,
            length=32,
            validate_strings=True,
        ),
        nullable=False,
    )
    status: Mapped[TaskStatus] = mapped_column(
        Enum(
            TaskStatus,
            name="task_status",
            native_enum=False,
            length=20,
            validate_strings=True,
        ),
        nullable=False,
        index=True,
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
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
