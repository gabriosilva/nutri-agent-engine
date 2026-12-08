import logging
import sys

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    ENVIRONMENT: str
    # Legacy WhatsApp settings (for backward compatibility)
    WHATSAPP_URL: str = ""
    WHATSAPP_TOKEN: str = ""
    # WhatsApp Business API settings
    WHATSAPP_PHONE_ID: str
    WHATSAPP_ACCESS_TOKEN: str
    WHATSAPP_VERIFY_TOKEN: str
    WHATSAPP_API_VERSION: str = "v22.0"
    DATABASE_URL: str
    OPENAPI_URL: str = "/openapi.json"
    LOG_LEVEL: str = "INFO"
    JWT_SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int
    AWS_ACCESS_KEY_ID: str
    AWS_SECRET_ACCESS_KEY: str
    AWS_REGION: str = "us-west-2"
    SES_SENDER_EMAIL: str = "no-reply@example.com"
    CORS_ORIGINS: str = "http://localhost,http://localhost:3000,http://localhost:8080"
    EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES: int = 1440
    PHONE_VERIFICATION_TOKEN_EXPIRE_MINUTES: int = 1440
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 1440
    FRONTEND_URL: str = "http://localhost:3000"
    STRIPE_API_KEY: str
    POSTHOG_API_KEY: str
    POSTHOG_HOST: str = "https://us.i.posthog.com"
    POSTHOG_ENABLED: bool = False
    WHATSAPP_ASSISTANT_OPENAI_KEY: str
    MEAL_CALCULATOR_OPENAI_KEY: str
    DEFAULT_TIMEZONE: str = "America/Sao_Paulo"


settings = Settings()

logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)

logger = logging.getLogger(__name__)
