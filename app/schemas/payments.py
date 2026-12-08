import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.payments import SubscriptionStatusEnum, InvoiceStatusEnum


class Subscription(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    stripe_subscription_id: str
    user_id: int
    status: SubscriptionStatusEnum
    start_date: Optional[datetime.datetime]
    current_period_start: Optional[datetime.datetime]
    current_period_end: Optional[datetime.datetime]
    cancel_at_period_end: Optional[bool]
    canceled_at: Optional[datetime.datetime]
    plan_id: Optional[str]
    created_at: datetime.datetime
    updated_at: datetime.datetime


class Invoice(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    stripe_invoice_id: str
    user_id: int
    subscription_id: int
    amount_due: Optional[float]
    amount_paid: Optional[float]
    currency: Optional[str]
    status: InvoiceStatusEnum
    paid_at: Optional[datetime.datetime]
    invoice_pdf: Optional[str]
    created_at: datetime.datetime
    updated_at: datetime.datetime


class PaymentEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    stripe_event_id: str
    event_type: str
    user_id: Optional[int]
    event_data: dict
    created_at: datetime.datetime
    updated_at: datetime.datetime
