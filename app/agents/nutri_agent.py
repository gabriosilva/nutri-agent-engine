from datetime import datetime
from typing import (
    Any,
    Literal,
    Union,
)

from langchain_core.messages import AnyMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

import app.agents.nutritionist_assistant.templates.prompt as nutri_assistant
from app.agents.shared.error_handling import error_handler
from app.agents.shared.tools.food_tools import (
    delete_meal_tool,
    find_nutritional_info_tool,
    get_daily_summary_tool,
    get_meal_details_tool,
    list_meals_tool,
    record_consumption_tool,
    send_reaction_tool,
    update_meal_tool,
)
from app.agents.states import NutriAssistantState
from app.core.config import logger, settings
from app.core.timezone_utils import TimezoneUtils


def continue_tool_router(
    state: Union[list[AnyMessage], dict[str, Any], BaseModel],
    messages_key: str = "messages",
) -> Literal["final", "continue", "end"]:
    if isinstance(state, list):
        ai_message = state[-1]
    elif isinstance(state, dict) and (messages := state.get(messages_key, [])):
        ai_message = messages[-1]
    elif messages := getattr(state, messages_key, []):
        ai_message = messages[-1]
    else:
        raise ValueError(f"No messages found in input state to tool_edge: {state}")
    if hasattr(ai_message, "tool_calls") and len(ai_message.tool_calls) > 0:
        arguments = ai_message.tool_calls[0]["args"]
        if arguments.get("should_return_result_to_user"):
            logger.debug("Tool should return result directly to user")
            return "final"
        return "continue"
    return "end"


def error_aware_tool_router(
    state: Union[list[AnyMessage], dict[str, Any], BaseModel],
    messages_key: str = "messages",
) -> Literal["final", "continue", "retry", "end"]:
    """
    Enhanced router that handles tool execution results with error awareness.

    Returns:
    - "final": Send result directly to user (successful execution with should_return_result_to_user=True)
    - "continue": Send result back to assistant (successful execution with should_return_result_to_user=False)
    - "retry": Send back to assistant for retry (validation error or tool failure)
    - "end": End conversation
    """
    if isinstance(state, list):
        messages = state
    elif isinstance(state, dict) and (messages := state.get(messages_key, [])):
        pass
    elif messages := getattr(state, messages_key, []):
        pass
    else:
        raise ValueError(f"No messages found in input state to tool_edge: {state}")

    if not messages:
        return "end"

    last_message = messages[-1]

    # Check if this is a tool message (result from tool execution)
    if hasattr(last_message, "type") and last_message.type == "tool":
        tool_content = str(last_message.content)

        # Check for validation errors or common error patterns
        validation_error_indicators = [
            "ValidationError",
            "validation error",
            "pydantic",
            "field required",
            "invalid value",
            "Input should be",
            "ensure this value",
            "🚨 Não consegui",
            "🔄 Não consegui",
            "⚠️ Preciso de mais informações",
            "fallback_result",
        ]

        is_validation_error = any(
            indicator.lower() in tool_content.lower()
            for indicator in validation_error_indicators
        )

        if is_validation_error:
            # Get retry count from state or initialize
            retry_count = (
                state.get("tool_retry_count", 0) if isinstance(state, dict) else 0
            )

            if retry_count < 2:  # Allow up to 2 retries
                logger.debug(
                    f"Validation error detected, retry attempt {retry_count + 1}"
                )
                # Update retry count in state
                if isinstance(state, dict):
                    state["tool_retry_count"] = retry_count + 1
                return "retry"
            else:
                logger.debug("Max retries reached, sending error to user")
                return "final"  # Send error to user after max retries
        else:
            # Reset retry count on successful execution
            if isinstance(state, dict):
                state["tool_retry_count"] = 0

    # Check if this was originally intended to go to user (from assistant's tool call)
    if len(messages) >= 2:
        # Look for the assistant message that triggered the tool call
        for i in range(len(messages) - 2, -1, -1):
            msg = messages[i]
            if hasattr(msg, "tool_calls") and len(msg.tool_calls) > 0:
                arguments = msg.tool_calls[0]["args"]
                if arguments.get("should_return_result_to_user"):
                    logger.debug("Successful tool execution, sending result to user")
                    return "final"
                else:
                    logger.debug(
                        "Successful tool execution, sending result back to assistant"
                    )
                    return "continue"
                break

    # Default behavior
    return "end"


class NutriAgent:
    """Nutrition agent that handles conversation with patients using LLM."""

    def __init__(self):
        self.tools = [
            find_nutritional_info_tool,
            record_consumption_tool,
            get_daily_summary_tool,
            list_meals_tool,
            update_meal_tool,
            get_meal_details_tool,
            delete_meal_tool,
            send_reaction_tool,
        ]

        self.llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0,
            api_key=settings.WHATSAPP_ASSISTANT_OPENAI_KEY,
            max_retries=2,
        )

        # Build and compile the graph
        self.graph = self._build_graph()

    async def _assistant_chatbot(
        self, state: NutriAssistantState
    ) -> NutriAssistantState:
        """Process user input and generate assistant response."""
        try:
            # Check if user is experiencing repeated issues
            patient_id = state.get("patient_id")

            # Add retry context if this is a retry attempt
            retry_count = state.get("tool_retry_count", 0)
            additional_context = ""

            if retry_count > 0:
                additional_context = f"\n\nNOTA IMPORTANTE: Esta é uma tentativa {retry_count + 1} após um erro de validação. Seja mais cuidadoso com os parâmetros e tipos de dados. Revise os dados fornecidos pelo usuário e tente uma abordagem mais simples se necessário."

            if patient_id and error_handler.is_user_experiencing_issues(patient_id):
                # Add a supportive message to the system prompt
                support_message = "\n\nNOTA IMPORTANTE: Este usuário está enfrentando dificuldades técnicas repetidas. Seja extra empático e ofereça alternativas simples para ajudá-lo. Evite usar ferramentas complexas e priorize respostas diretas e úteis."
                messages = [
                    {
                        "role": "assistant",
                        "content": nutri_assistant.PROMPT
                        + support_message
                        + additional_context,
                    }
                ] + state["messages"]
            else:
                messages = [
                    {
                        "role": "assistant",
                        "content": nutri_assistant.PROMPT + additional_context,
                    }
                ] + state["messages"]

            result = await self.llm.bind_tools(self.tools).ainvoke(messages)
            return {"messages": result}
        except Exception as e:
            logger.error(f"Error in assistant chatbot: {e}", exc_info=True)
            # Return a graceful fallback response
            fallback_message = "🤖 Desculpe, estou com algumas dificuldades técnicas no momento. Pode tentar me contar de forma mais simples o que você precisa?"
            return {"messages": [{"role": "assistant", "content": fallback_message}]}

    def _build_graph(self):
        """Build the langgraph conversation flow."""
        graph_builder = StateGraph(NutriAssistantState)

        # Add nodes
        graph_builder.add_node("assistant_chatbot", self._assistant_chatbot)
        graph_builder.add_node("tools", ToolNode(self.tools))
        graph_builder.add_node("final_tool", ToolNode(self.tools))

        # Add edges with enhanced routing
        graph_builder.add_edge(START, "assistant_chatbot")

        # Initial routing from assistant
        graph_builder.add_conditional_edges(
            "assistant_chatbot",
            continue_tool_router,
            {
                "continue": "tools",
                "final": "final_tool",
                "end": END,
            },
        )

        # Enhanced routing after tool execution
        graph_builder.add_conditional_edges(
            "tools",
            error_aware_tool_router,
            {
                "continue": "assistant_chatbot",  # Back to assistant for internal processing
                "retry": "assistant_chatbot",  # Back to assistant for retry
                "final": END,  # Direct to user (shouldn't happen from tools node)
                "end": END,
            },
        )

        # Final tool always goes to end
        graph_builder.add_edge("final_tool", END)
        graph_builder.add_edge("assistant_chatbot", END)

        return graph_builder.compile()

    def _prepare_messages(
        self,
        user_input: str,
        additional_info: str,
        image_caption: str,
        image_url: str,
        summary: str,
    ) -> list:
        """Prepare the message history for the conversation."""
        msgs = []
        if additional_info:
            msgs.append(
                {
                    "role": "system",
                    "content": "Dados Adicionais para a conversa: " + additional_info,
                }
            )
        if summary:
            msgs.append(
                {
                    "role": "system",
                    "content": "Você recebe um resumo do estado emocional e comportamental do paciente antes de cada nova mensagem. Use esse resumo para ajustar seu tom, evitar repetições e oferecer respostas que respeitem o que já foi dito ou vivido pelo paciente. O resumo é curto e atualizado após cada troca relevante. Continue a conversa a partir do resumo. Se já houver uma saudação como Oi, tudo bem? ou Oi, como você está?, não a repita. Apenas continue a conversa com o paciente.",
                }
            )
            msgs.append({"role": "system", "content": summary})

        if user_input:
            msgs.append({"role": "user", "content": user_input})

        if image_url:
            if image_caption:
                msgs.append({"role": "user", "content": image_caption})

            # Validate that the image URL is either base64 or a valid URL
            if image_url.startswith("data:image/") or image_url.startswith("http"):
                logger.debug(
                    f"Adding image to message (base64: {image_url.startswith('data:image/')})"
                )
                msgs.append(
                    HumanMessage(
                        content=[
                            {
                                "type": "image_url",
                                "image_url": {"url": image_url, "detail": "low"},
                            }
                        ]
                    )
                )
            else:
                logger.warning(f"Invalid image URL format: {image_url[:50]}...")

        return msgs

    async def process_input(
        self,
        user_input: str,
        image_caption: str,
        patient_id: int,
        patient_first_name: str,
        phone_number: str,
        image_url: str,
        audio_url: str,
        db_session: AsyncSession,
        summary: str,
        message_id: str = None,
    ) -> list:
        """Process user input and return agent response with comprehensive error handling."""
        try:
            logger.debug("Calling Nutrition Assistant")

            # Log if processing an image
            if image_url:
                logger.info(f"Processing message with image for patient {patient_id}")

            # Get current time in user's timezone (defaults to America/Sao_Paulo)
            current_datetime = TimezoneUtils.now_in_user_tz()
            current_time_formatted = current_datetime.strftime("%d/%m/%Y às %H:%M")
            timezone_name = TimezoneUtils.get_user_timezone().zone

            additional_info = f"Nome do Paciente: {patient_first_name}.\nData e Hora: {current_time_formatted}.\nFuso Horário: {timezone_name}.\n"
            msgs = self._prepare_messages(
                user_input, additional_info, image_caption, image_url, summary
            )

            result = await self.graph.ainvoke(
                {
                    "messages": msgs,
                    "patient_id": patient_id,
                    "phone_number": phone_number,
                    "image_url": image_url,
                    "audio_url": audio_url,
                    "db_session": db_session,
                    "summary": summary,
                    "tool_retry_count": 0,  # Initialize retry count
                    "message_id": message_id,  # Pass the actual message ID
                },
            )
            logger.debug("Nutrition Assistant Executed")
            return result["messages"]

        except Exception as e:
            logger.error(f"Critical error in nutrition assistant: {e}", exc_info=True)

            # Record critical error
            from app.agents.shared.error_handling import (
                ErrorCategory,
                ErrorContext,
                ErrorSeverity,
            )

            error_context = ErrorContext(
                user_id=patient_id,
                action="processar mensagem",
                tool_name="nutri_agent",
                attempt=1,
                max_attempts=1,
                error_message=str(e),
                error_category=ErrorCategory.BUSINESS_LOGIC,
                severity=ErrorSeverity.CRITICAL,
                timestamp=datetime.now(),
                user_input=user_input,
            )
            error_handler.record_error(patient_id, error_context)

            # Return graceful fallback
            fallback_message = {
                "role": "assistant",
                "content": f"😔 Desculpe, {patient_first_name}, estou enfrentando dificuldades técnicas no momento. Que tal tentar me enviar uma mensagem mais simples? Por exemplo: 'Comi arroz e feijão no almoço' ou 'Quero ver minhas refeições de hoje'.",
            }
            return [fallback_message]


nutri_agent = NutriAgent()


async def stream_graph_updates(
    user_input: str,
    image_caption: str,
    patient_id: int,
    patient_first_name: str,
    phone_number: str,
    image_url: str,
    audio_url: str,
    db_session: AsyncSession,
    summary: str,
    message_id: str = None,
) -> list:
    return await nutri_agent.process_input(
        user_input,
        image_caption,
        patient_id,
        patient_first_name,
        phone_number,
        image_url,
        audio_url,
        db_session,
        summary,
        message_id,
    )
