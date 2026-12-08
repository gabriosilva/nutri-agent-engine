import datetime
from enum import Enum
from typing import List

from sqlalchemy import Enum as SqlEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.orm import relationship

from app.core.database import Base


class VerificationTypeEnum(Enum):
    EMAIL = "email"
    PHONE = "phone"


class InvitationStatusEnum(Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    EXPIRED = "expired"


class RoleEnum(Enum):
    NUTRITIONIST = "nutritionist"
    PATIENT = "patient"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, index=True)
    stripe_customer_id: Mapped[str] = mapped_column(
        nullable=False, unique=True, index=True
    )
    first_name: Mapped[str] = mapped_column(nullable=False)
    last_name: Mapped[str] = mapped_column(nullable=False)
    email: Mapped[str] = mapped_column(nullable=False)
    email_verified: Mapped[bool] = mapped_column(default=False, nullable=False)
    password: Mapped[str] = mapped_column(nullable=False, name="hashed_password")
    phone_number: Mapped[str] = mapped_column(nullable=False)
    phone_number_verified: Mapped[bool] = mapped_column(default=False, nullable=False)
    document_number: Mapped[str] = mapped_column(nullable=False)
    is_verified: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    gender: Mapped[int] = mapped_column(nullable=False)
    birth_date: Mapped[datetime.date] = mapped_column(nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.now, nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.now, nullable=False
    )
    roles: Mapped[List["Role"]] = relationship(
        "Role", secondary="user_roles", lazy="joined"
    )
    verification_tokens: Mapped[List["VerificationToken"]] = relationship()
    password_reset_tokens: Mapped[List["PasswordResetToken"]] = relationship()
    threads: Mapped[List["Thread"]] = relationship()
    meals: Mapped[List["Meal"]] = relationship(back_populates="user")

    subscriptions: Mapped[List["Subscription"]] = relationship(
        "Subscription", back_populates="user", foreign_keys="[Subscription.user_id]"
    )
    origin_subscriptions: Mapped[List["Subscription"]] = relationship(
        "Subscription",
        back_populates="origin_user",
        foreign_keys="[Subscription.origin_user_id]",
    )
    invoices: Mapped[List["Invoice"]] = relationship("Invoice", back_populates="user")
    payment_events: Mapped[List["PaymentEvent"]] = relationship(
        "PaymentEvent", back_populates="user"
    )
