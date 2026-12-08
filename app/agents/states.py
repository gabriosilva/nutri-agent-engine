from typing import Annotated

from langgraph.graph.message import add_messages
from sqlalchemy.ext.asyncio import AsyncSession
from typing_extensions import TypedDict


class NutriAssistantState(TypedDict):
    messages: Annotated[list, add_messages]
    patient_id: int
    phone_number: str
    image_url: str | None
    audio_url: str | None
    db_session: AsyncSession
    summary: str
    tool_retry_count: int
    message_id: str | None
