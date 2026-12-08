"""
Event handlers for WhatsApp-related events.
"""

import asyncio
from datetime import datetime, timezone, timedelta
from app.core.events import (
    event_bus,
    MealRecordedEvent,
    MealUpdatedEvent,
    MealDeletedEvent,
)
from app.core.config import logger
from app.clients.whatsapp import client as whatsapp_client
from app.core.database import session_manager
from app.repository.meals import MealRepository
from app.schemas.meals import Meal
from collections import defaultdict
from time import time
from app.core.timezone_utils import TimezoneUtils


_last_summary_sent = defaultdict(float)
SUMMARY_COOLDOWN = 30


async def generate_daily_summary(patient_id: int, db_session, days: int = 0) -> str:
    """
    Generate daily summary directly without going through the tool system.
    This is used by event handlers to avoid tool framework complications.
    """
    try:
        logger.debug(f"Getting daily summary for patient {patient_id}")

        start_utc, end_utc = TimezoneUtils.days_ago_range_utc(days)
        logger.debug(f"Today's date range in UTC: {start_utc} to {end_utc}")
        meal_repo = MealRepository(db_session)
        daily_summary = await meal_repo.get_meals_by_user_id_greater_than_date(
            user_id=patient_id, date=start_utc, with_items=True
        )

        # Import here to avoid circular imports
        from app.agents.shared.tools.food_tools import OutputFormatter

        daily_validated = [Meal.model_validate(meal) for meal in daily_summary]
        formatted = OutputFormatter.format_daily_summary_message(
            "Resumo diário:", daily_validated, days
        )
        return formatted

    except Exception as e:
        logger.error(f"Error generating daily summary: {e}")
        return "📊 Resumo diário não disponível no momento."


async def send_daily_summary_after_meal(event: MealRecordedEvent):
    """
    Send daily summary as a separate WhatsApp message after a meal is recorded.
    """
    try:
        logger.debug(f"Handling meal recorded event for patient {event.patient_id}")

        # Create a new database session for this handler
        async with session_manager.session() as db_session:
            # Generate daily summary directly
            daily_summary = await generate_daily_summary(event.patient_id, db_session)

            # Send daily summary as separate message with a small delay
            await asyncio.sleep(2)  # 2 second delay to ensure proper message ordering
            await whatsapp_client.send_text(event.phone_number, daily_summary)

            logger.debug(f"Daily summary sent successfully to {event.phone_number}")

    except Exception as e:
        logger.error(f"Failed to send daily summary after meal recording: {e}")
        # Don't re-raise - we don't want this to break the main flow


async def send_daily_summary_with_rate_limit(event: MealRecordedEvent):
    """Rate-limited version to prevent spam for users who record many meals quickly."""
    current_time = time()
    last_sent = _last_summary_sent[event.patient_id]

    if current_time - last_sent < SUMMARY_COOLDOWN:
        logger.debug(
            f"Skipping daily summary for patient {event.patient_id} - rate limited"
        )
        return

    _last_summary_sent[event.patient_id] = current_time
    await send_daily_summary_after_meal(event)


async def send_daily_summary_after_meal_change(event):
    """
    Generic handler for meal changes (recorded, updated, deleted).
    Works with MealRecordedEvent, MealUpdatedEvent, and MealDeletedEvent.
    """
    try:
        logger.debug(f"Handling meal change event for patient {event.patient_id}")

        # Create a new database session for this handler
        async with session_manager.session() as db_session:
            # Generate daily summary directly
            daily_summary = await generate_daily_summary(event.patient_id, db_session)

            # Send daily summary as separate message with a small delay
            await asyncio.sleep(2)  # 2 second delay to ensure proper message ordering
            await whatsapp_client.send_text(event.phone_number, daily_summary)

            logger.debug(f"Daily summary sent successfully to {event.phone_number}")

    except Exception as e:
        logger.error(f"Failed to send daily summary after meal change: {e}")
        # Don't re-raise - we don't want this to break the main flow


async def send_daily_summary_with_rate_limit_generic(event):
    """Rate-limited version for any meal change event to prevent spam."""
    current_time = time()
    last_sent = _last_summary_sent[event.patient_id]

    if current_time - last_sent < SUMMARY_COOLDOWN:
        logger.debug(
            f"Skipping daily summary for patient {event.patient_id} - rate limited"
        )
        return

    _last_summary_sent[event.patient_id] = current_time
    await send_daily_summary_after_meal_change(event)


# Subscribe the handlers to all meal events
event_bus.subscribe("meal_recorded", send_daily_summary_with_rate_limit_generic)
event_bus.subscribe("meal_updated", send_daily_summary_with_rate_limit_generic)
event_bus.subscribe("meal_deleted", send_daily_summary_with_rate_limit_generic)
