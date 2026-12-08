from typing import List

from sqlalchemy import select, func, and_, DECIMAL
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlmodel import cast

import app.models.payments as payment_models
from app.models import User
from app.models.payments import SubscriptionStatusEnum


class SubscriptionRepository:
    def __init__(self, db: AsyncSession):
        self.db: AsyncSession = db

    async def get(self, subscription_id: int) -> payment_models.Subscription | None:
        return await self.db.get(payment_models.Subscription, subscription_id)

    async def get_by_stripe_subscription_id(
        self, stripe_subscription_id: str
    ) -> payment_models.Subscription | None:
        stmt = select(payment_models.Subscription).where(
            payment_models.Subscription.stripe_subscription_id == stripe_subscription_id
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self, subscription: payment_models.Subscription
    ) -> payment_models.Subscription:
        self.db.add(subscription)
        await self.db.commit()
        await self.db.refresh(subscription)
        return subscription

    async def update(
        self, subscription: payment_models.Subscription
    ) -> payment_models.Subscription:
        await self.db.commit()
        await self.db.refresh(subscription)
        return subscription

    async def get_active_subscription_by_user_id(
        self, user_id: int
    ) -> payment_models.Subscription | None:
        stmt = select(payment_models.Subscription).where(
            payment_models.Subscription.user_id == user_id,
            payment_models.Subscription.status == SubscriptionStatusEnum.ACTIVE,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def user_has_active_subscription(self, user_id: int) -> bool:
        subscription = await self.get_active_subscription_by_user_id(user_id)
        return subscription is not None

    async def user_has_active_subscription_by_phone_number(self, phone_number: str):
        result = await self.db.execute(
            select(payment_models.Subscription)
            .join(User, payment_models.Subscription.user_id == User.id)
            .where(User.phone_number == phone_number)
            .where(payment_models.Subscription.status == SubscriptionStatusEnum.ACTIVE)
        )
        subscription = result.scalars().first()
        return subscription is not None

    async def get_incoming_invoices_by_nutri_id(self, nutritionist_id: int):
        # Aliases for models
        subscriptions = aliased(payment_models.Subscription, name="subscriptions")
        patients = aliased(User, name="patients")
        invoices = aliased(payment_models.Invoice)

        # Subquery to get the latest paid invoice per subscription
        latest_invoice_subquery = (
            select(
                invoices.subscription_id,
                func.max(invoices.created_at).label("latest_invoice_date"),
            )
            .where(invoices.status == payment_models.InvoiceStatusEnum.PAID)
            .group_by(invoices.subscription_id)
            .subquery()
        )

        # Join the latest paid invoice back to the invoices table
        latest_invoices = (
            select(
                invoices.subscription_id,
                invoices.amount_paid,
                invoices.created_at,
                invoices.paid_at,
            )
            .join(
                latest_invoice_subquery,
                and_(
                    invoices.subscription_id
                    == latest_invoice_subquery.c.subscription_id,
                    invoices.created_at
                    == latest_invoice_subquery.c.latest_invoice_date,
                ),
            )
            .subquery()
        )

        # Main query
        stmt = (
            select(
                subscriptions.id.label("subscription_id"),
                patients.id.label("patient_id"),
                patients.first_name,
                patients.last_name,
                patients.email,
                patients.phone_number,
                # Convert amount_paid to decimal (e.g., divide by 100)
                ((cast(latest_invoices.c.amount_paid, DECIMAL) / 100) * 0.25).label(
                    "share_amount"
                ),
                latest_invoices.c.paid_at,
            )
            .select_from(subscriptions)
            .join(patients, subscriptions.user_id == patients.id)
            .outerjoin(
                latest_invoices, subscriptions.id == latest_invoices.c.subscription_id
            )
            .where(
                subscriptions.origin_user_id == nutritionist_id,
                subscriptions.status == SubscriptionStatusEnum.ACTIVE,
            )
        )

        result = await self.db.execute(stmt)
        patient_info_list = [dict(row._mapping) for row in result.fetchall()]
        return patient_info_list

    async def get_incoming_invoices_by_nutri_id_and_month_year(
        self, nutritionist_id: int, month: int, year: int
    ):
        # Aliases for models
        subscriptions = aliased(payment_models.Subscription, name="subscriptions")
        patients = aliased(User, name="patients")
        invoices = aliased(payment_models.Invoice)

        # Subquery to get the latest paid invoice per subscription
        latest_invoice_subquery = (
            select(
                invoices.subscription_id,
                func.max(invoices.created_at).label("latest_invoice_date"),
            )
            .where(invoices.status == payment_models.InvoiceStatusEnum.PAID)
            .group_by(invoices.subscription_id)
            .subquery()
        )

        # Join the latest paid invoice back to the invoices table
        latest_invoices = (
            select(
                invoices.subscription_id,
                invoices.amount_paid,
                invoices.created_at,
                invoices.paid_at,
            )
            .join(
                latest_invoice_subquery,
                and_(
                    invoices.subscription_id
                    == latest_invoice_subquery.c.subscription_id,
                    invoices.created_at
                    == latest_invoice_subquery.c.latest_invoice_date,
                ),
            )
            .subquery()
        )

        # Main query
        stmt = (
            select(
                subscriptions.id.label("subscription_id"),
                patients.id.label("patient_id"),
                patients.first_name,
                patients.last_name,
                patients.email,
                patients.phone_number,
                # Convert amount_paid to decimal (e.g., divide by 100)
                ((cast(latest_invoices.c.amount_paid, DECIMAL) / 100) * 0.25).label(
                    "share_amount"
                ),
                latest_invoices.c.paid_at,
            )
            .select_from(subscriptions)
            .join(patients, subscriptions.user_id == patients.id)
            .outerjoin(
                latest_invoices, subscriptions.id == latest_invoices.c.subscription_id
            )
            .where(
                subscriptions.origin_user_id == nutritionist_id,
                subscriptions.status == SubscriptionStatusEnum.ACTIVE,
                func.extract("month", latest_invoices.c.paid_at) == month,
                func.extract("year", latest_invoices.c.paid_at) == year,
            )
        )

        result = await self.db.execute(stmt)
        patient_info_list = [dict(row._mapping) for row in result.fetchall()]
        return patient_info_list


class InvoiceRepository:
    def __init__(self, db: AsyncSession):
        self.db: AsyncSession = db

    async def get(self, invoice_id: int) -> payment_models.Invoice | None:
        return await self.db.get(payment_models.Invoice, invoice_id)

    async def get_by_stripe_invoice_id(
        self, stripe_invoice_id: str
    ) -> payment_models.Invoice | None:
        stmt = select(payment_models.Invoice).where(
            payment_models.Invoice.stripe_invoice_id == stripe_invoice_id
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, invoice: payment_models.Invoice) -> payment_models.Invoice:
        self.db.add(invoice)
        await self.db.commit()
        await self.db.refresh(invoice)
        return invoice

    async def update(self, invoice: payment_models.Invoice) -> payment_models.Invoice:
        await self.db.commit()
        await self.db.refresh(invoice)
        return invoice

    async def get_invoices_by_user_id(
        self, user_id: int
    ) -> List[payment_models.Invoice]:
        stmt = select(payment_models.Invoice).where(
            payment_models.Invoice.user_id == user_id
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()


class PaymentEventRepository:
    def __init__(self, db: AsyncSession):
        self.db: AsyncSession = db

    async def get(self, event_id: int) -> payment_models.PaymentEvent | None:
        return await self.db.get(payment_models.PaymentEvent, event_id)

    async def get_by_stripe_event_id(
        self, stripe_event_id: str
    ) -> payment_models.PaymentEvent | None:
        stmt = select(payment_models.PaymentEvent).where(
            payment_models.PaymentEvent.stripe_event_id == stripe_event_id
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self, event: payment_models.PaymentEvent
    ) -> payment_models.PaymentEvent:
        self.db.add(event)
        await self.db.commit()
        await self.db.refresh(event)
        return event

    async def update(
        self, event: payment_models.PaymentEvent
    ) -> payment_models.PaymentEvent:
        await self.db.commit()
        await self.db.refresh(event)
        return event

    async def get_events_by_user_id(
        self, user_id: int
    ) -> List[payment_models.PaymentEvent]:
        stmt = select(payment_models.PaymentEvent).where(
            payment_models.PaymentEvent.user_id == user_id
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()
