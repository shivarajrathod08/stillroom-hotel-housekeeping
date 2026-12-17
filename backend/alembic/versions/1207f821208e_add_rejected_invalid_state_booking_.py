from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '1207f821208e'
down_revision: Union[str, None] = '5e066d4feb27'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_booking_events_processing_status_valid",
        "booking_events",
        type_="check",
    )
    op.create_check_constraint(
        "ck_booking_events_processing_status_valid",
        "booking_events",
        "processing_status IN ('APPLIED', 'IGNORED_STALE', 'REJECTED_INVALID_STATE')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_booking_events_processing_status_valid",
        "booking_events",
        type_="check",
    )
    op.create_check_constraint(
        "ck_booking_events_processing_status_valid",
        "booking_events",
        "processing_status IN ('APPLIED', 'IGNORED_STALE')",
    )
