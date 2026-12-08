"""add missing DRINK to meal type enum

Revision ID: 3d264db3f848
Revises: 831d7c2d1dcc
Create Date: 2024-11-13 10:50:23.865285

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3d264db3f848'
down_revision: Union[str, None] = '831d7c2d1dcc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Define old and new enum options
old_options = ('BREAKFAST', 'LUNCH', 'DINNER', 'SNACK')
new_options = ('BREAKFAST', 'LUNCH', 'DINNER', 'SNACK', 'WATER', 'DRINK')

# Create old and new enum types
old_type = sa.Enum(*old_options, name='meal_type')
new_type = sa.Enum(*new_options, name='meal_type')
tmp_type = sa.Enum(*new_options, name='_meal_type')

# Reference to the meals table
meals_table = sa.sql.table(
    'meals',
    sa.Column('type', sa.String(), nullable=False)
)

def upgrade() -> None:
    # Create temporary enum type with new options
    tmp_type.create(op.get_bind(), checkfirst=False)

    # Alter the 'type' column to use the temporary enum type
    op.execute(
        'ALTER TABLE meals ALTER COLUMN type TYPE _meal_type USING type::text::_meal_type'
    )

    # Drop the old enum type
    old_type.drop(op.get_bind(), checkfirst=False)

    # Create the new enum type with additional options
    new_type.create(op.get_bind(), checkfirst=False)

    # Alter the 'type' column to use the new enum type
    op.execute(
        'ALTER TABLE meals ALTER COLUMN type TYPE meal_type USING type::text::meal_type'
    )

    # Drop the temporary enum type
    tmp_type.drop(op.get_bind(), checkfirst=False)


def downgrade() -> None:
    # Update rows with 'WATER' or 'DRINK' to 'SNACK' before downgrading
    op.execute(
        meals_table.update()
        .where(meals_table.c.type.in_(['WATER', 'DRINK']))
        .values(type='SNACK')
    )

    # Create temporary enum type with old options
    tmp_type.create(op.get_bind(), checkfirst=False)

    # Alter the 'type' column to use the temporary enum type
    op.execute(
        'ALTER TABLE meals ALTER COLUMN type TYPE _meal_type USING type::text::_meal_type'
    )

    # Drop the new enum type
    new_type.drop(op.get_bind(), checkfirst=False)

    # Re-create the old enum type
    old_type.create(op.get_bind(), checkfirst=False)

    # Alter the 'type' column to use the old enum type
    op.execute(
        'ALTER TABLE meals ALTER COLUMN type TYPE meal_type USING type::text::meal_type'
    )

    # Drop the temporary enum type
    tmp_type.drop(op.get_bind(), checkfirst=False)