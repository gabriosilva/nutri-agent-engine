"""add thread status to thread component

Revision ID: 5ca1d06596f5
Revises: 3d264db3f848
Create Date: 2024-11-17 18:04:17.352675

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '5ca1d06596f5'
down_revision: Union[str, None] = '3d264db3f848'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    thread_status = sa.Enum("READY", "BUSY", "ERROR", name='thread_status')
    thread_status.create(op.get_bind(), checkfirst=True)
    op.add_column('threads',
                  sa.Column('status', thread_status, nullable=False, server_default='READY'))


def downgrade() -> None:
    thread_status = sa.Enum("READY", "BUSY", "ERROR", name='thread_status')
    op.drop_column('threads', 'status')
    thread_status.drop(op.get_bind())
