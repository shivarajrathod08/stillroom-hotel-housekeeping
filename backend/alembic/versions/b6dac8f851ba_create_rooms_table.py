from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b6dac8f851ba'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'rooms',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('room_number', sa.String(length=16), nullable=False),
        sa.Column(
            'status',
            sa.Enum(
                'OCCUPIED',
                'DIRTY',
                'READY',
                name='room_status',
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column('arrival_date', sa.Date(), nullable=True),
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
            'length(trim(room_number)) > 0',
            name='ck_rooms_room_number_not_empty',
        ),
        sa.CheckConstraint(
            "status IN ('OCCUPIED', 'DIRTY', 'READY')",
            name='ck_rooms_status_valid',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_rooms_room_number'), 'rooms', ['room_number'], unique=True)
    op.create_index(op.f('ix_rooms_status'), 'rooms', ['status'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_rooms_status'), table_name='rooms')
    op.drop_index(op.f('ix_rooms_room_number'), table_name='rooms')
    op.drop_table('rooms')
