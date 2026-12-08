"""
Event system for handling application-wide events like meal recordings.
"""
import asyncio
from typing import Dict, List, Callable, Any
from dataclasses import dataclass
from app.core.config import logger


@dataclass
class MealRecordedEvent:
    """Event triggered when a meal is successfully recorded."""
    patient_id: int
    meal_id: int
    phone_number: str
    meal_data: Any  # The actual meal object


@dataclass
class MealUpdatedEvent:
    """Event triggered when a meal is successfully updated."""
    patient_id: int
    meal_id: int
    phone_number: str
    meal_data: Any  # The updated meal object


@dataclass
class MealDeletedEvent:
    """Event triggered when a meal is successfully deleted."""
    patient_id: int
    meal_id: int
    phone_number: str
    meal_name: str  # The name of the deleted meal


class EventBus:
    """Simple event bus for handling application events."""
    
    def __init__(self):
        self._handlers: Dict[str, List[Callable]] = {}
    
    def subscribe(self, event_type: str, handler: Callable):
        """Subscribe a handler to an event type."""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)
        logger.debug(f"Subscribed handler {handler.__name__} to event {event_type}")
    
    async def publish(self, event_type: str, event_data: Any):
        """Publish an event to all subscribers."""
        if event_type not in self._handlers:
            logger.debug(f"No handlers registered for event type: {event_type}")
            return
        
        handlers = self._handlers[event_type]
        logger.debug(f"Publishing event {event_type} to {len(handlers)} handlers")
        
        # Run all handlers concurrently, but don't let failures in one affect others
        tasks = []
        for handler in handlers:
            try:
                task = asyncio.create_task(handler(event_data))
                tasks.append(task)
            except Exception as e:
                logger.error(f"Error creating task for handler {handler.__name__}: {e}")
        
        # Wait for all handlers to complete, but don't fail if some handlers fail
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    handler_name = handlers[i].__name__ if i < len(handlers) else "unknown"
                    logger.error(f"Handler {handler_name} failed: {result}")


# Global event bus instance
event_bus = EventBus()