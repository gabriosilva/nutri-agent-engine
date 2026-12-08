"""remove thread_id index and unique constraint

Revision ID: 50e7049707e5
Revises: 5ae4e07aff23
Create Date: 2025-04-12 14:42:17.072546

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '50e7049707e5'
down_revision: Union[str, None] = '5ae4e07aff23'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        'CREATE TABLE food_references (id bigserial PRIMARY KEY, content jsonb, embedding vector(1536), created_at timestamp with time zone DEFAULT now(), updated_at timestamp with time zone DEFAULT now())')
    op.execute('CREATE INDEX ON food_references USING hnsw (embedding vector_l2_ops)')


def downgrade() -> None:
    op.drop_table('food_references')
