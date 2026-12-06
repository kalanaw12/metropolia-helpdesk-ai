"""staff request transcript

Revision ID: d8e2b4c6a1f3
Revises: c3a7e1d2f4b5
Create Date: 2026-12-06 07:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd8e2b4c6a1f3'
down_revision = 'c3a7e1d2f4b5'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('staff_request', schema=None) as batch_op:
        batch_op.add_column(sa.Column('transcript', sa.Text(), server_default='', nullable=False))


def downgrade():
    with op.batch_alter_table('staff_request', schema=None) as batch_op:
        batch_op.drop_column('transcript')
