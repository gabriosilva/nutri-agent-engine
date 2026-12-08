from openai import AsyncOpenAI

from app.core.config import settings

client = AsyncOpenAI(
    api_key=settings.WHATSAPP_ASSISTANT_OPENAI_KEY
)
