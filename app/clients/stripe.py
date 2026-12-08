import stripe

from app.core.config import settings

stripe.api_version = '2022-08-01'
stripe.api_key = settings.STRIPE_API_KEY

stripe_client = stripe
