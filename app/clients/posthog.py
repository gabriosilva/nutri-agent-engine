from posthog import Posthog
from app.core.config import settings, logger

client = Posthog(
  project_api_key=settings.POSTHOG_API_KEY,
  host=settings.POSTHOG_HOST,
)

if settings.POSTHOG_ENABLED is not True:
    logger.warning("[POSTHOG] PostHog is disabled. No events will be sent.")
    client.disabled = True