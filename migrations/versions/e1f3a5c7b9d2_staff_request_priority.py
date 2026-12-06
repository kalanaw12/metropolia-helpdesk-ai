"""staff request priority

Revision ID: e1f3a5c7b9d2
Revises: d8e2b4c6a1f3
Create Date: 2026-12-06 08:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e1f3a5c7b9d2'
down_revision = 'd8e2b4c6a1f3'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('staff_request', schema=None) as batch_op:
        batch_op.add_column(sa.Column('priority', sa.String(length=10), server_default='normal', nullable=False))
        batch_op.create_index(batch_op.f('ix_staff_request_priority'), ['priority'], unique=False)


def downgrade():
    with op.batch_alter_table('staff_request', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_staff_request_priority'))
        batch_op.drop_column('priority')
