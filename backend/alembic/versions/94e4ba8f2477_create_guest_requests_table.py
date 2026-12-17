from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = '94e4ba8f2477'
down_revision: Union[str, None] = 'ce0cec9a66d9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'guest_requests',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('room_id', sa.Integer(), nullable=False),
        sa.Column('original_text', sa.Text(), nullable=False),
        sa.Column(
            'status',
            sa.Enum(
                'PENDING_REVIEW',
                'REVIEWED',
                name='guest_request_status',
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            'interpreted_data',
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column('staff_notes', sa.Text(), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('PENDING_REVIEW', 'REVIEWED')",
            name='ck_guest_requests_status_valid',
        ),
        sa.CheckConstraint(
            'char_length(original_text) <= 2000',
            name='ck_guest_requests_original_text_max_length',
        ),
        sa.CheckConstraint(
            'length(trim(original_text)) > 0',
            name='ck_guest_requests_original_text_not_empty',
        ),
        sa.ForeignKeyConstraint(['room_id'], ['rooms.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_guest_requests_created_at'), 'guest_requests', ['created_at'], unique=False)
    op.create_index(op.f('ix_guest_requests_room_id'), 'guest_requests', ['room_id'], unique=False)
    op.create_index(op.f('ix_guest_requests_status'), 'guest_requests', ['status'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_guest_requests_status'), table_name='guest_requests')
    op.drop_index(op.f('ix_guest_requests_room_id'), table_name='guest_requests')
    op.drop_index(op.f('ix_guest_requests_created_at'), table_name='guest_requests')
    op.drop_table('guest_requests')
