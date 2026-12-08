"""update consumed_at to be timezone aware

Revision ID: f4af4e726ff0
Revises: 5ca1d06596f5
Create Date: 2024-11-17 23:31:20.030055

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f4af4e726ff0'
down_revision: Union[str, None] = '5ca1d06596f5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('meals', 'consumed_at', type_=sa.DateTime(timezone=True), existing_type=sa.DateTime, nullable=False)

def downgrade() -> None:
    op.alter_column('meals', 'consumed_at', type_=sa.DateTime, existing_type=sa.DateTime(timezone=True), nullable=False)
