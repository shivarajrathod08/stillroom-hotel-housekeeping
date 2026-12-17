from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '81d6dda672b8'
down_revision: Union[str, None] = '94e4ba8f2477'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'guest_requests',
        sa.Column(
            'review_decision',
            sa.Enum(
                'APPROVE',
                'REJECT',
                'NEEDS_CLARIFICATION',
                name='review_decision',
                native_enum=False,
                length=32,
            ),
            nullable=True,
        ),
    )
    op.add_column(
        'guest_requests',
        sa.Column('clarification_question', sa.Text(), nullable=True),
    )
    op.create_index(
        op.f('ix_guest_requests_review_decision'),
        'guest_requests',
        ['review_decision'],
        unique=False,
    )
    op.drop_constraint(
        'ck_guest_requests_status_valid',
        'guest_requests',
        type_='check',
    )
    op.create_check_constraint(
        'ck_guest_requests_status_valid',
        'guest_requests',
        "status IN ('PENDING_REVIEW', 'NEEDS_CLARIFICATION', 'APPROVED', 'REJECTED', 'REVIEWED')",
    )
    op.create_check_constraint(
        'ck_guest_requests_review_decision_valid',
        'guest_requests',
        "review_decision IS NULL OR review_decision IN ('APPROVE', 'REJECT', 'NEEDS_CLARIFICATION')",
    )
    op.create_check_constraint(
        'ck_guest_requests_clarification_question_valid',
        'guest_requests',
        'clarification_question IS NULL OR (length(trim(clarification_question)) > 0 AND char_length(clarification_question) <= 500)',
    )


def downgrade() -> None:
    op.drop_constraint(
        'ck_guest_requests_clarification_question_valid',
        'guest_requests',
        type_='check',
    )
    op.drop_constraint(
        'ck_guest_requests_review_decision_valid',
        'guest_requests',
        type_='check',
    )
    op.drop_constraint(
        'ck_guest_requests_status_valid',
        'guest_requests',
        type_='check',
    )
    op.create_check_constraint(
        'ck_guest_requests_status_valid',
        'guest_requests',
        "status IN ('PENDING_REVIEW', 'REVIEWED')",
    )
    op.drop_index(op.f('ix_guest_requests_review_decision'), table_name='guest_requests')
    op.drop_column('guest_requests', 'clarification_question')
    op.drop_column('guest_requests', 'review_decision')
