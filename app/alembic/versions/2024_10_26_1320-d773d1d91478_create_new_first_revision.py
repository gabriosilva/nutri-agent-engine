"""create new first revision

Revision ID: d773d1d91478
Revises: 
Create Date: 2024-10-26 13:20:50.620959

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'd773d1d91478'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("stripe_customer_id", sa.String, unique=True),
        sa.Column("first_name", sa.String, nullable=False),
        sa.Column("last_name", sa.String, nullable=False),
        sa.Column("email", sa.String, unique=True, index=True),
        sa.Column("email_verified", sa.Boolean, default=False),
        sa.Column("hashed_password", sa.String, nullable=False),
        sa.Column("phone_number", sa.String, unique=True, index=True),
        sa.Column("phone_number_verified", sa.Boolean, default=False),
        sa.Column("document_number", sa.String, unique=True),
        sa.Column("is_verified", sa.Boolean, default=False),
        sa.Column("is_active", sa.Boolean, default=True, nullable=False),
        sa.Column("gender", sa.CHAR(1)),
        sa.Column("birth_date", sa.Date),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    op.create_table(
        "roles",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String, unique=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    op.create_table(
        "user_roles",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role_id", sa.Integer, sa.ForeignKey("roles.id"), nullable=False),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    op.create_table(
        "verification_tokens",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token", sa.String, unique=True, index=True, nullable=False),
        sa.Column("type", sa.Enum("EMAIL", "PHONE", name="verification_type")),
        sa.Column("expires_at", sa.DateTime),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token", sa.String, unique=True),
        sa.Column("expires_at", sa.DateTime),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    op.create_table(
        "invitation_links",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("nutritionist_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token", sa.String, unique=True, index=True),
        sa.Column("expires_at", sa.DateTime),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.Column("accepted_by", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("accepted_at", sa.DateTime, nullable=True),
        sa.Column("status", sa.Enum("PENDING", "ACCEPTED", "EXPIRED", name="invitation_status"), nullable=False,
                  default="PENDING"),
    )

    op.create_table("nutritionists_patients",
                    sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("nutritionist_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
                    sa.Column("patient_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
                    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
                    sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
                    sa.Column("invite_id", sa.Integer, sa.ForeignKey("invitation_links.id"), nullable=True,
                              unique=True),
                    sa.Column("active", sa.Boolean, default=True),
                    )

    op.create_table(
        "meals",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String),
        sa.Column("type", sa.Enum("BREAKFAST", "LUNCH", "DINNER", "SNACK", name="meal_type"), nullable=False),
        sa.Column("description", sa.String),
        sa.Column("image_url", sa.String),
        sa.Column("calories", sa.FLOAT),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "meal_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("meal_id", sa.Integer, sa.ForeignKey("meals.id"), nullable=False),
        sa.Column("name", sa.String),
        sa.Column("type",
                  sa.Enum("PROTEIN", "VEGETABLE", "FRUIT", "DAIRY", "GRAIN", "FAT", "DRINK", "WATER", "SWEET", "OTHER",
                          name="meal_item_type"), nullable=False),
        sa.Column("quantity", sa.FLOAT, default=0, nullable=False),
        sa.Column("unit", sa.Enum("GRAMS", "MILLILITERS", "UNITS", "SLICES", "CUPS", "TABLESPOONS", "TEASPOONS",
                                  "OUNCES", "POUNDS", name="unit_type"), nullable=False),
        sa.Column("calories", sa.FLOAT, default=0, nullable=False),
        sa.Column("protein", sa.FLOAT, default=0, nullable=False),
        sa.Column("carbs", sa.FLOAT, default=0, nullable=False),
        sa.Column("fats", sa.FLOAT, default=0, nullable=False),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    op.create_table(
        "threads",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("thread_id", sa.String, unique=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    op.create_table(
        "terms_of_use",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("version", sa.String, unique=True),
        sa.Column("content", sa.Text),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    op.create_table(
        "terms_acceptance",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("terms_of_use_id", sa.Integer, sa.ForeignKey("terms_of_use.id"), nullable=False),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )

    op.create_table(
        "subscriptions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("stripe_subscription_id", sa.String, unique=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("origin_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True, default=None),
        sa.Column("status",
                  sa.Enum("INCOMPLETE", "INCOMPLETE_EXPIRED", "TRIAL", "PAST_DUE", "UNPAID", "ACTIVE", "CANCELED",
                          "PAUSED",
                          name="subscription_status"), nullable=False),
        sa.Column("start_date", sa.DateTime),
        sa.Column("current_period_start", sa.DateTime),
        sa.Column("current_period_end", sa.DateTime),
        sa.Column("cancel_at_period_end", sa.Boolean),
        sa.Column("canceled_at", sa.DateTime),
        sa.Column("plan_id", sa.String),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    op.create_table(
        "invoices",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("stripe_invoice_id", sa.String, unique=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("subscription_id", sa.Integer, sa.ForeignKey("subscriptions.id"), nullable=False),
        sa.Column("amount_due", sa.Float),
        sa.Column("amount_paid", sa.Float),
        sa.Column("currency", sa.String),
        sa.Column("status",
                  sa.Enum("DRAFT", "OPEN", "PAID", "UNCOLLECTIBLE", "VOID", name="invoice_status", nullable=False)),
        sa.Column("paid_at", sa.DateTime),
        sa.Column("invoice_pdf", sa.String),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    op.create_table(
        "payment_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("stripe_event_id", sa.String, unique=True),
        sa.Column("event_type", sa.String),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("event_data", sa.JSON),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    goal_type_enum = sa.Enum(
        'CALORIES',
        'WATER_INTAKE',
        'PROTEIN',
        'CARBS',
        'FATS',
        'WEIGHT',
        name='goal_type'
    )
    goal_status_enum = sa.Enum(
        'ACTIVE',
        'COMPLETED',
        'EXPIRED',
        name='goal_status'
    )

    # ### Create Goals Table ###
    op.create_table(
        'goals',
        sa.Column('id', sa.Integer, primary_key=True, autoincrement=True),
        sa.Column('patient_id', sa.Integer, sa.ForeignKey('users.id'), nullable=False),
        sa.Column('nutritionist_id', sa.Integer, sa.ForeignKey('users.id'), nullable=False),
        sa.Column('type', goal_type_enum, nullable=False),
        sa.Column('target_value', sa.Float, nullable=False),
        sa.Column('unit', sa.String, nullable=False),
        sa.Column('start_date', sa.Date, nullable=False),
        sa.Column('end_date', sa.Date, nullable=True),
        sa.Column('status', goal_status_enum, nullable=False, server_default='ACTIVE'),
        sa.Column('description', sa.String, nullable=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime, server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    op.execute("INSERT INTO TERMS_OF_USE (version, content) VALUES ('1.0', 'Terms of use content')")
    op.execute("INSERT INTO roles (name) VALUES ('superuser')")
    op.execute("INSERT INTO roles (name) VALUES ('admin')")
    op.execute("INSERT INTO roles (name) VALUES ('patient')")
    op.execute("INSERT INTO roles (name) VALUES ('nutritionist')")


def downgrade() -> None:
    op.drop_table("threads")
    op.drop_table("meal_items")
    op.drop_table("meals")
    op.drop_table("invitation_links")
    op.drop_table("nutritionists_patients")
    op.drop_table("password_reset_tokens")
    op.drop_table("verification_tokens")
    op.drop_table("user_roles")
    op.drop_table("roles")
    op.drop_table("users")
    op.drop_table("terms_acceptance")
    op.drop_table("terms_of_use")
    op.drop_table("subscriptions")
    op.drop_table("invoices")
    op.drop_table("payment_events")
    op.execute("DROP TYPE verification_type")

    op.drop_table('goals')

    # ### Drop Enums ###
    goal_type_enum = sa.Enum(
        'CALORIES',
        'WATER_INTAKE',
        'PROTEIN',
        'CARBS',
        'FATS',
        'WEIGHT',
        name='goal_type'
    )
    goal_status_enum = sa.Enum(
        'ACTIVE',
        'COMPLETED',
        'EXPIRED',
        name='goal_status'
    )

    goal_type_enum.drop(op.get_bind())
    goal_status_enum.drop(op.get_bind())
