from langchain.tools import tool
from langgraph.prebuilt import InjectedState
from typing_extensions import Annotated

from app.agents.states import NutriAssistantState
from app.core.config import logger
from app.repository.threads_repository import ThreadsRepository


@tool
async def save_session_summary(
        summary: str,
        state: Annotated[NutriAssistantState, InjectedState],
) -> str:
    """Saves the current conversation summary_assistant."""
    patient_id = state["patient_id"]
    db_session = state["db_session"]
    thread = state["thread"]
    logger.debug(f"Marking context intention as started for patient {patient_id}")
    threads_repo = ThreadsRepository(db_session)
    thread.thread_id = summary
    await threads_repo.update(thread)
    return "Conversation Context Saved."


@tool
async def clear_session_summary(
        state: Annotated[NutriAssistantState, InjectedState],
) -> str:
    """Clears the current conversation summary_assistant."""
    patient_id = state["patient_id"]
    db_session = state["db_session"]
    thread = state["thread"]
    logger.debug(f"Cleaning thread context for patient {patient_id}")
    threads_repo = ThreadsRepository(db_session)
    thread.thread_id = ""
    await threads_repo.update(thread)
    return "Conversation Context Cleared."
