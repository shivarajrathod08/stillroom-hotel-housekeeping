from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '5e066d4feb27'
down_revision: Union[str, None] = '81d6dda672b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('booking_events',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('event_id', sa.String(length=128), nullable=False),
    sa.Column('room_id', sa.Integer(), nullable=False),
    sa.Column('event_type', sa.Enum('CHECK_IN', 'CHECK_OUT', name='booking_event_type', native_enum=False, length=20), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('processing_status', sa.Enum('APPLIED', 'IGNORED_STALE', name='booking_event_status', native_enum=False, length=32), nullable=False),
    sa.Column('received_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("event_type IN ('CHECK_IN', 'CHECK_OUT')", name='ck_booking_events_event_type_valid'),
    sa.CheckConstraint("processing_status IN ('APPLIED', 'IGNORED_STALE')", name='ck_booking_events_processing_status_valid'),
    sa.CheckConstraint('char_length(event_id) <= 128', name='ck_booking_events_event_id_max_length'),
    sa.CheckConstraint('length(trim(event_id)) > 0', name='ck_booking_events_event_id_not_empty'),
    sa.ForeignKeyConstraint(['room_id'], ['rooms.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_booking_events_event_id'), 'booking_events', ['event_id'], unique=True)
    op.create_index(op.f('ix_booking_events_occurred_at'), 'booking_events', ['occurred_at'], unique=False)
    op.create_index(op.f('ix_booking_events_processing_status'), 'booking_events', ['processing_status'], unique=False)
    op.create_index(op.f('ix_booking_events_room_id'), 'booking_events', ['room_id'], unique=False)
    op.create_index('ix_booking_events_room_occurred_at', 'booking_events', ['room_id', 'occurred_at'], unique=False)
    op.add_column('rooms', sa.Column('last_booking_event_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('rooms', 'last_booking_event_at')
    op.drop_index('ix_booking_events_room_occurred_at', table_name='booking_events')
    op.drop_index(op.f('ix_booking_events_room_id'), table_name='booking_events')
    op.drop_index(op.f('ix_booking_events_processing_status'), table_name='booking_events')
    op.drop_index(op.f('ix_booking_events_occurred_at'), table_name='booking_events')
    op.drop_index(op.f('ix_booking_events_event_id'), table_name='booking_events')
    op.drop_table('booking_events')
