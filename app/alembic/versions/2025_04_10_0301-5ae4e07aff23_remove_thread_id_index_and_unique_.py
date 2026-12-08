"""remove thread_id index and unique constraint

Revision ID: 5ae4e07aff23
Revises: f4af4e726ff0
Create Date: 2025-04-10 03:01:18.565017

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '5ae4e07aff23'
down_revision: Union[str, None] = 'f4af4e726ff0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint('threads_thread_id_key', table_name='threads', type_='unique')


def downgrade() -> None:
    op.create_unique_constraint('threads_thread_id_key', 'threads', ['thread_id'])