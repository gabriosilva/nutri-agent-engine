from fastapi import HTTPException

from app.core.config import logger
from app.repository.payments_repository import SubscriptionRepository


class PaymentService:
    def __init__(self, db):
        self.db = db
        self.subscription_repository = SubscriptionRepository(db)

    async def get_invoices_by_nutritionist(self, nutritionist_id: int):
        try:
            invoices = await self.subscription_repository.get_incoming_invoices_by_nutri_id(nutritionist_id)
            return invoices
        except Exception as e:
            logger.error(e, exc_info=True)
            raise HTTPException(status_code=500, detail="Erro ao carrgar faturas")

    async def get_invoices_by_nutritionist_and_month_year(self, nutritionist_id: int, month: int, year: int):
        try:
            invoices = await self.subscription_repository.get_incoming_invoices_by_nutri_id_and_month_year(
                nutritionist_id, month, year)
            return invoices
        except Exception as e:
            logger.error(e, exc_info=True)
            raise HTTPException(status_code=500, detail="Erro ao carrgar faturas")
