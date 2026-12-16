from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'ce0cec9a66d9'
down_revision: Union[str, None] = '4cd8fb8a45b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'cleaners',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column(
            'active',
            sa.Boolean(),
            server_default=sa.text('true'),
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
        sa.CheckConstraint(
            'length(trim(name)) > 0',
            name='ck_cleaners_name_not_empty',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_cleaners_active'), 'cleaners', ['active'], unique=False)
    op.create_index(op.f('ix_cleaners_name'), 'cleaners', ['name'], unique=True)
    op.add_column('cleaning_tasks', sa.Column('cleaner_id', sa.Integer(), nullable=True))
    op.create_index(
        op.f('ix_cleaning_tasks_cleaner_id'),
        'cleaning_tasks',
        ['cleaner_id'],
        unique=False,
    )
    op.create_foreign_key(
        'fk_cleaning_tasks_cleaner_id_cleaners',
        'cleaning_tasks',
        'cleaners',
        ['cleaner_id'],
        ['id'],
        ondelete='RESTRICT',
    )


def downgrade() -> None:
    op.drop_constraint(
        'fk_cleaning_tasks_cleaner_id_cleaners',
        'cleaning_tasks',
        type_='foreignkey',
    )
    op.drop_index(op.f('ix_cleaning_tasks_cleaner_id'), table_name='cleaning_tasks')
    op.drop_column('cleaning_tasks', 'cleaner_id')
    op.drop_index(op.f('ix_cleaners_name'), table_name='cleaners')
    op.drop_index(op.f('ix_cleaners_active'), table_name='cleaners')
    op.drop_table('cleaners')
