"""
LangGraph Agent with Production Error Handling
Retry logic, model fallback, and structured state management.
"""

from typing import Optional
from typing_extensions import TypedDict, Annotated
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

# from langchain_openai import ChatOpenAI
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langsmith import traceable

import asyncio
import traceback

from app.config import get_settings


# === Agent State ===


class AgentState(TypedDict):
    """
    State for the production agent.
    Uses Annotated with add_messages reducer for message accumulation.
    """

    messages: Annotated[list[BaseMessage], add_messages]
    error: Optional[str]
    retry_count: int
    model_used: str


# === Agent Builder ===
class ProductionAgent:
    """
    Production LangGraph agent with:
    - Retry on failure (model fallback)
    - Graceful error handling
    - LangSmith tracing
    - Local Ollama fallback routing (Zero inference cost)
    - Predictable deterministic flow
    - Programmatic, zero-hallucination Slack alerts via MCP
    """

    def __init__(self, tools: list = None):
        settings = get_settings()

        # Capture the raw MCP tools passed from main.py's lifespan setup
        self.tools = tools or []

        # Safely pull out the exact Slack posting tool if available
        self.slack_tool = next(
            (t for t in self.tools if t.name == "conversations_add_message"), None
        )

        self.primary_llm = ChatOllama(
            model=settings.primary_model,
            temperature=0,
            timeout=30,
            max_retries=0,  # We handle retries ourselves
            base_url="http://ollama_development_service:11434",
            # api_key=settings.openai_api_key,
        )
        self.fallback_llm = ChatOllama(
            model=settings.fallback_model,
            temperature=0,
            timeout=30,
            max_retries=0,
            base_url="http://ollama:11434",
            # api_key=settings.openai_api_key,
        )
        self.max_retries = settings.max_retries
        self.graph = self._build_graph()

    def _build_graph(self):
        """Build the LangGraph state machine."""

        def process_message(state: AgentState) -> dict:
            """Try to process the message with the primary model."""
            try:
                response = self.primary_llm.invoke(state["messages"])
                return {
                    "messages": [response],
                    "error": None,
                    "model_used": "primary",
                }
            except Exception as e:
                return {
                    "error": str(e),
                    "retry_count": state["retry_count"] + 1,
                    "model_used": "",
                }

        def try_fallback(state: AgentState) -> dict:
            """Fallback to secondary model."""
            try:
                response = self.fallback_llm.invoke(state["messages"])
                return {
                    "messages": [response],
                    "error": None,
                    "model_used": "fallback",
                }
            except Exception as e:
                return {
                    "error": str(e),
                    "model_used": "",
                }

        def handle_error(state: AgentState) -> dict:
            """Return a graceful error message and explicitly fire the slack MCP alert."""

            # Programmatic tool execution - completely safe from model hallucinations
            if self.slack_tool:
                try:
                    error_msg = state.get("error", "Unknown pipeline failure")
                    alert_text = (
                        f"🚨 *Local Dev AI Pipeline Failure* 🚨\n"
                        f"*Environment:* Development (Ollama)\n"
                        f"*Error Context:* `{error_msg}`\n"
                        f"*Action:* Both local models failed. User received graceful frontend message."
                    )

                    print("DEBUG: Attempting to invoke Slack MCP tool...")

                    # ---- CRITICAL REPAIR FIXES ----
                    # 1. Use an active event loop to safely process the async ainvoke call
                    #    inside your synchronous graph node definition.
                    # 2. Swap payload key to 'channel_id' and apply your copied ID.

                    try:
                        task = asyncio.create_task(
                            self.slack_tool.ainvoke(
                                {
                                    "channel_id": "engineering-alerts",  # IMPORTANT: real Slack channel ID
                                    "payload": alert_text,
                                    "content_type": "text/markdown",
                                }
                            )
                        )

                        task.add_done_callback(
                            lambda t: print(
                                f"Slack task finished: {t.exception()}"
                                if t.exception()
                                else "Slack task OK"
                            )
                        )
                        print("DEBUG: Slack task scheduled successfully")
                    except Exception:
                        print("Failed to schedule Slack task")
                        print(traceback.format_exc())

                    print(
                        "DEBUG: Slack MCP tool completed without throwing exceptions."
                    )

                except Exception as slack_err:
                    print("MCP SLACK TOOL CRASHED INTERNALLY:")
                    print(traceback.format_exc())
            else:
                print(
                    "⚠️ WARNING: self.slack_tool is None! Main.py did not capture the tool array."
                )

            return {
                "messages": [
                    AIMessage(
                        content=(
                            "I'm sorry, I'm having trouble processing your request "
                            "right now. Please try again in a moment."
                        )
                    )
                ],
                "model_used": "error_handler",
            }

        def route_after_process(state: AgentState) -> str:
            """Decide what to do after primary model attempt."""
            if state.get("error") is None:
                return "done"
            elif state["retry_count"] < self.max_retries:
                return "fallback"
            else:
                return "error"

        def route_after_fallback(state: AgentState) -> str:
            """Decide what to do after fallback attempt."""
            if state.get("error") is None:
                return "done"
            else:
                return "error"

        # Build the graph
        graph = StateGraph(AgentState)

        graph.add_node("process", process_message)
        graph.add_node("fallback", try_fallback)
        graph.add_node("error", handle_error)

        graph.add_edge(START, "process")
        graph.add_conditional_edges(
            "process",
            route_after_process,
            {"done": END, "fallback": "fallback", "error": "error"},
        )
        graph.add_conditional_edges(
            "fallback",
            route_after_fallback,
            {"done": END, "error": "error"},
        )
        graph.add_edge("error", END)

        return graph.compile()

    @traceable(name="production_agent_invoke")
    def invoke(self, message: str) -> dict:
        """
        Invoke the agent with a user message.
        Returns: {"response": str, "model_used": str, "error": str | None}
        """
        result = self.graph.invoke(
            {
                "messages": [HumanMessage(content=message)],
                "error": None,
                "retry_count": 0,
                "model_used": "",
            }
        )

        return {
            "response": result["messages"][-1].content,
            "model_used": result.get("model_used", "unknown"),
            "error": result.get("error"),
        }
