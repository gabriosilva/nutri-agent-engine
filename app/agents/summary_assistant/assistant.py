from typing import Annotated

from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from app.agents.summary_assistant.templates.prompt import PROMPT
from app.core.config import settings, logger


class SummaryAssistantState(TypedDict):
    messages: Annotated[list, add_messages]


class SummaryAssistant:
    """Nutrition agent that handles conversation with patients using LLM."""

    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-4.1-nano",
            temperature=0,
            api_key=settings.WHATSAPP_ASSISTANT_OPENAI_KEY,
            max_retries=2,
            max_tokens=2000,
        )

        self.graph = self._build_graph()

    async def _context_discriminator_chatbot(self, state: SummaryAssistantState) -> SummaryAssistantState:
        """Analyze conversation to determine if there are pending items to remember."""
        messages = state["messages"] + [{"role": "system", "content": PROMPT}]
        return {"messages": [await self.llm.ainvoke(messages)]}

    def _build_graph(self):
        """Build the langgraph summary flow."""
        graph_builder = StateGraph(SummaryAssistantState)
        graph_builder.add_node("assistant", self._context_discriminator_chatbot)
        graph_builder.add_edge(START, "assistant")
        graph_builder.add_edge("assistant", END)
        return graph_builder.compile()

    async def process_input(
            self,
            messages: Annotated[list, add_messages],
    ) -> list:
        """Process user input and return agent response."""
        logger.debug("Calling Summary Assistant")
        result = await self.graph.ainvoke(
            {
                "messages": messages,
            },
        )
        logger.debug("Summary Assistant Executed")
        return result["messages"]


summary_assistant = SummaryAssistant()
