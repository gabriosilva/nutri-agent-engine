from fastapi import APIRouter, Depends
from app.clients.stripe import stripe_client
from app.core.config import logger, settings
from app.dependencies.database import DBSessionDep
from app.repository.payments_repository import SubscriptionRepository
from app.schemas.auth import TokenData
from app.services.auth_service import AuthService, AuthUtils
from app.services.patient_service import PatientService

logger.debug("Importing payments routes")

router = APIRouter(
    prefix="/payments",
    tags=["payments"],
)

@router.post("/create_session")
async def create_session(price_id: str, db_session: DBSessionDep, token_data: TokenData = Depends(
    AuthUtils.get_token_dt)):
    try:
        auth_svc = AuthService(db_session)
        patient_svc = PatientService(db_session)
        user = await auth_svc.get_user_by_id(token_data.sub)
        nutritionist = await patient_svc.get_active_nutritionists_by_patient_or_none(user.id)
        nutritionist_id = None
        if len(nutritionist) > 0:
            nutritionist_id = nutritionist[0].id
        metadata = {"user_id": user.id, "nutritionist_id": nutritionist_id}
        customer_id = user.stripe_customer_id
        session = stripe_client.checkout.Session.create(
            payment_method_types=['card'],
            client_reference_id=user.id,
            customer=customer_id,
            line_items=[{
                'price': price_id,
                'quantity': 1,
            }],
            mode='subscription',
            success_url=f'{settings.FRONTEND_URL}/checkout/success?session_id={{CHECKOUT_SESSION_ID}}',
            cancel_url=f'{settings.FRONTEND_URL}/',
            metadata=metadata,
            allow_promotion_codes=True  # Habilita o campo para códigos promocionais
        )
        return {"session_id": session.id, "url": session.url}
    except Exception as e:
        logger.error(e)
        return {"error": str(e)}
