"""add meal_plan table

Revision ID: 831d7c2d1dcc
Revises: d773d1d91478
Create Date: 2024-11-06 23:21:16.292242

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '831d7c2d1dcc'
down_revision: Union[str, None] = 'd773d1d91478'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "meal_plans",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("nutritionist_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("raw_data", sa.JSON, nullable=True),
        sa.Column("user_input", sa.JSON, nullable=True),
        sa.Column("status", sa.Enum("QUEUED", "PROCESSING", "READY", "ERROR", name="meal_plan_status"), nullable=False),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.Column("generation_elapsed_seconds", sa.Integer, nullable=True),
        sa.Column("generation_error", sa.String(255), nullable=True),
        sa.Column("retry_count", sa.Integer, default=0),
    )

    op.create_index("idx_meal_plan_status", "meal_plans", ["status"])
    op.create_index("idx_meal_plan_nutritionist_id", "meal_plans", ["nutritionist_id"])


def downgrade() -> None:
    op.drop_index("idx_meal_plan_nutritionist_id", table_name="meal_plan")
    op.drop_index("idx_meal_plan_status", table_name="meal_plan")
    op.drop_table("meal_plans")
    op.execute("DROP TYPE meal_plan_status")
