from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '4cd8fb8a45b8'
down_revision: Union[str, None] = 'b6dac8f851ba'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'cleaning_tasks',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('room_id', sa.Integer(), nullable=False),
        sa.Column(
            'task_type',
            sa.Enum(
                'CHECKOUT_CLEAN',
                'STAYOVER_CLEAN',
                'INSPECTION',
                name='task_type',
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            'status',
            sa.Enum(
                'PENDING',
                'IN_PROGRESS',
                'COMPLETED',
                name='task_status',
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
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
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED')",
            name='ck_cleaning_tasks_status_valid',
        ),
        sa.CheckConstraint(
            "task_type IN ('CHECKOUT_CLEAN', 'STAYOVER_CLEAN', 'INSPECTION')",
            name='ck_cleaning_tasks_task_type_valid',
        ),
        sa.ForeignKeyConstraint(['room_id'], ['rooms.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_cleaning_tasks_room_id'), 'cleaning_tasks', ['room_id'], unique=False)
    op.create_index(op.f('ix_cleaning_tasks_status'), 'cleaning_tasks', ['status'], unique=False)
    op.create_index(
        'uq_cleaning_tasks_active_room',
        'cleaning_tasks',
        ['room_id'],
        unique=True,
        postgresql_where=sa.text("status <> 'COMPLETED'"),
    )


def downgrade() -> None:
    op.drop_index(
        'uq_cleaning_tasks_active_room',
        table_name='cleaning_tasks',
        postgresql_where=sa.text("status <> 'COMPLETED'"),
    )
    op.drop_index(op.f('ix_cleaning_tasks_status'), table_name='cleaning_tasks')
    op.drop_index(op.f('ix_cleaning_tasks_room_id'), table_name='cleaning_tasks')
    op.drop_table('cleaning_tasks')
