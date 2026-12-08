import datetime
from enum import Enum
from typing import List, Optional

from sqlalchemy import Enum as SqlEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.orm import relationship

from app.core.database import Base


class SubscriptionStatusEnum(Enum):
    INCOMPLETE = "INCOMPLETE"
    INCOMPLETE_EXPIRED = "INCOMPLETE_EXPIRED"
    TRIAL = "TRIAL"
    PAST_DUE = "PAST_DUE"
    UNPAID = "UNPAID"
    ACTIVE = "ACTIVE"
    CANCELED = "CANCELED"
    PAUSED = "PAUSED"


class InvoiceStatusEnum(Enum):
    DRAFT = "DRAFT"
    OPEN = "OPEN"
    PAID = "PAID"
    UNCOLLECTIBLE = "UNCOLLECTIBLE"
    VOID = "VOID"


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, index=True)
    stripe_subscription_id: Mapped[str] = mapped_column(
        nullable=False, unique=True, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    origin_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    status: Mapped[SubscriptionStatusEnum] = mapped_column(
        SqlEnum(SubscriptionStatusEnum, name="subscription_status"), nullable=False
    )
    start_date: Mapped[Optional[datetime.datetime]] = mapped_column(nullable=True)
    current_period_start: Mapped[Optional[datetime.datetime]] = mapped_column(
        nullable=True
    )
    current_period_end: Mapped[Optional[datetime.datetime]] = mapped_column(
        nullable=True
    )
    cancel_at_period_end: Mapped[Optional[bool]] = mapped_column(
        default=False, nullable=True
    )
    canceled_at: Mapped[Optional[datetime.datetime]] = mapped_column(nullable=True)
    plan_id: Mapped[Optional[str]] = mapped_column(nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.now, nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.now, nullable=False, onupdate=datetime.datetime.now
    )

    user: Mapped["User"] = relationship(
        "User", back_populates="subscriptions", foreign_keys=[user_id]
    )
    origin_user: Mapped["User"] = relationship(
        "User", back_populates="origin_subscriptions", foreign_keys=[origin_user_id]
    )
    invoices: Mapped[List["Invoice"]] = relationship(
        "Invoice", back_populates="subscription"
    )


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, index=True)
    stripe_invoice_id: Mapped[str] = mapped_column(
        nullable=False, unique=True, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    subscription_id: Mapped[int] = mapped_column(
        ForeignKey("subscriptions.id"), nullable=False, index=True
    )
    amount_due: Mapped[Optional[float]] = mapped_column(nullable=True)
    amount_paid: Mapped[Optional[float]] = mapped_column(nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(nullable=True)
    status: Mapped[InvoiceStatusEnum] = mapped_column(
        SqlEnum(InvoiceStatusEnum, name="invoice_status"), nullable=False
    )
    paid_at: Mapped[Optional[datetime.datetime]] = mapped_column(nullable=True)
    invoice_pdf: Mapped[Optional[str]] = mapped_column(nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.now, nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.now, nullable=False, onupdate=datetime.datetime.now
    )

    user: Mapped["User"] = relationship("User", back_populates="invoices")
    subscription: Mapped["Subscription"] = relationship(
        "Subscription", back_populates="invoices"
    )


class PaymentEvent(Base):
    __tablename__ = "payment_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True, index=True)
    stripe_event_id: Mapped[str] = mapped_column(
        nullable=False, unique=True, index=True
    )
    event_type: Mapped[str] = mapped_column(nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    event_data: Mapped[str] = mapped_column(nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.now, nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.now, nullable=False, onupdate=datetime.datetime.now
    )
    user: Mapped["User"] = relationship("User", back_populates="payment_events")
