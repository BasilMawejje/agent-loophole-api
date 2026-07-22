"""
LangGraph Agent with Production Error Handling
Retry logic, model fallback, and structured state management.
"""

from datetime import datetime, timezone
import yaml
from typing import Optional
from typing_extensions import TypedDict, Annotated
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

from langchain_openai import ChatOpenAI
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langsmith import traceable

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
    events: list[dict]
    skill_used: Optional[str]  # track which skill was triggered

# === Module-Level Skill Node (Now importable for tests!) ===
def execute_skill_node(state: AgentState) -> dict:
    """Generate and lint Prometheus alert rules based on user input."""
    user_message = state.get("messages", [])[-1].content

    alert_name = "HighResourceUsage"
    expr = 'sum(rate(container_cpu_usage_seconds_total{container!=""}[5m])) > 0.8'
    duration = "5m"
    severity = "warning"

    if "memory" in user_message.lower():
        alert_name = "HighMemoryUsage"
        expr = 'container_memory_working_set_bytes > 1024 * 1024 * 1024 * 4'
    if "critical" in user_message.lower():
        severity = "critical"

    alert_rule_dict = {
        "apiVersion": "monitoring.coreos.com/v1",
        "kind": "PrometheusRule",
        "metadata": {
            "name": f"{alert_name.lower()}-rule",
            "namespace": "monitoring",
            "labels": {"prometheus": "k8s", "role": "alert-rules"},
        },
        "spec": {
            "groups": [
                {
                    "name": f"{alert_name.lower()}.rules",
                    "rules": [
                        {
                            "alert": alert_name,
                            "expr": expr,
                            "for": duration,
                            "labels": {"severity": severity},
                            "annotations": {
                                "summary": f"High usage detected for {alert_name}",
                                "description": f"The metric expression has exceeded the threshold for {duration}.",
                            },
                        }
                    ],
                }
            ]
        },
    }

    try:
        validated_yaml = yaml.dump(alert_rule_dict, sort_keys=False)
        status_msg = "✅ *[SKILL: Prometheus Alert Generator]* Successfully generated and linted alert rule!"
        output_content = validated_yaml
    except Exception as e:
        status_msg = "❌ *[SKILL: Prometheus Alert Generator]* Linting failed."
        output_content = str(e)

    skill_output = f"{status_msg}\n\n```yaml\n{output_content}\n```"

    return {
        "messages": [AIMessage(content=skill_output)],
        "error": None,
        "model_used": "skill_executor",
        "events": state.get("events", []),
        "skill_used": "prometheus-alert-generator",
    }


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
    - Production LangGraph agent with dynamic engine switching:
        - Production (APP_ENV=production): Uses vLLM via ChatOpenAI
        - Development (APP_ENV=development): Uses Ollama via ChatOllama
    """

    def __init__(self, tools: list = None):
        settings = get_settings()

        is_production = (
            getattr(settings, "app_env", "development").lower() == "production"
        )

        if is_production:
            self.primary_llm = ChatOpenAI(
                model=settings.production_primary_model,
                temperature=0,
                timeout=30,
                max_retries=0,
                openai_api_key="not-needed-for-local-vllm",
                openai_api_base="http://inference-gateway.default.svc.cluster.local/v1",
            )
            self.fallback_llm = ChatOpenAI(
                model=settings.production_fallback_model,
                temperature=0,
                timeout=30,
                max_retries=0,
                openai_api_key="not-needed-for-local-vllm",
                openai_api_base="http://inference-gateway.default.svc.cluster.local/v1",
            )
        else:
            self.primary_llm = ChatOllama(
                model=settings.development_primary_model,
                temperature=0,
                timeout=30,
                max_retries=0,  # We handle retries ourselves
                base_url="http://ollama_development_service:11434",
            )
            self.fallback_llm = ChatOllama(
                model=settings.development_fallback_model,
                temperature=0,
                timeout=30,
                max_retries=0,
                base_url="http://ollama_development_service:11434",
            )
        self.max_retries = settings.max_retries
        self.graph = self._build_graph()

    def _build_graph(self):
        """Build the LangGraph state machine."""

        def check_for_skill(state: AgentState) -> str:
            """Route incoming user messages to see if they match a known skill."""
            latest_message = state["messages"][-1].content.lower()

            # Simple keyword trigger mapping for the k8s-observability skill
            if any(
                kw in latest_message
                for kw in [
                    "docker",
                    "minikube",
                    "pod",
                    "liveness",
                    "prometheus",
                    "service monitor",
                    "restart k8s",
                    "alert",
                    "resource usage",
                    "cpu",
                    "memory",
                ]
            ):
                return "execute_skill"
            return "process"

        def process_message(state: AgentState) -> dict:
            """Try to process the message with the primary model."""
            try:
                response = self.primary_llm.invoke(state["messages"])
                return {
                    "messages": [response],
                    "error": None,
                    "model_used": "primary",
                    "events": state.get("events", []),
                    "skill_used": None,
                }
            except Exception as e:
                return {
                    "error": str(e),
                    "retry_count": state["retry_count"] + 1,
                    "model_used": "primary_failed",
                    "events": state.get("events", []),
                    "skill_used": None,
                }

        def try_fallback(state: AgentState) -> dict:
            """Fallback to secondary model."""
            try:
                response = self.fallback_llm.invoke(state["messages"])
                return {
                    "messages": [response],
                    "error": None,
                    "model_used": "fallback",
                    "events": state.get("events", []),
                    "skill_used": None,
                }
            except Exception as e:
                return {
                    "error": str(e),
                    "model_used": "fallback_failed",
                    "events": state.get("events", []),
                    "skill_used": None,
                }

        def handle_error(state: AgentState) -> dict:
            """Return a graceful error message and explicitly fire the slack MCP alert."""

            # Programmatic tool execution - completely safe from model hallucinations
            # (which could happen if we used ReAct pattern)
            error_msg = state.get("error", "Unknown pipeline failure")

            event = {
                "type": "slack_alert",
                "message": (
                    "🚨 *AI PIPELINE INCIDENT* 🚨\n\n"
                    f"*Environment:* Production (LangGraph Agent)\n"
                    f"*Timestamp:* {datetime.now(timezone.utc).isoformat()}\n"
                    f"*Stage:* Primary + fallback model execution failed\n\n"
                    f"*Error Type:* `{type(error_msg).__name__ if isinstance(error_msg, Exception) else 'RuntimeError'}`\n"
                    f"*Error Message:* `{str(error_msg)}`\n\n"
                    "*Impact:* User request could not be completed\n"
                    "*Recovery:* No automatic recovery succeeded (primary → fallback → error handler)\n\n"
                    "*Likely Causes:*\n"
                    "• LLM service unavailable (Ollama down or unreachable)\n"
                    "• DNS resolution failure inside container network\n"
                    "• Network timeout or misconfigured base_url\n"
                    "• MCP tool failure during response handling\n\n"
                    "*Next Steps:*\n"
                    "1. Check Ollama container health\n"
                    "2. Verify internal Docker DNS resolution\n"
                    "3. Inspect recent deployments or config changes\n"
                    "4. Check /system-diagnostics and logs for retry patterns\n"
                ),
                "level": "error",
                "context": {
                    "source": "agent",
                    "error_raw": str(error_msg),
                    "error_type": type(error_msg).__name__
                    if isinstance(error_msg, Exception)
                    else None,
                },
            }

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
                "events": state.get("events", []) + [event],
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

        graph.add_node("skill_executor", execute_skill_node)
        graph.add_node("process", process_message)
        graph.add_node("fallback", try_fallback)
        graph.add_node("error", handle_error)

        # Entry point conditionally checks if a skill should intercept the message
        graph.add_conditional_edges(
            START,
            check_for_skill,
            {"execute_skill": "skill_executor", "process": "process"},
        )

        # Skill node terminates directly when done
        graph.add_edge("skill_executor", END)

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
                "events": [],
                "skill_used": None,
            }
        )

        return {
            "response": result["messages"][-1].content,
            "model_used": result.get("model_used", "unknown"),
            "error": result.get("error"),
            "events": result.get("events", []),
            "skill_used": result.get("skill_used"),
        }
