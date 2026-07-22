import pytest
from unittest.mock import MagicMock, patch
from langchain_core.messages import AIMessage
from app.agent import ProductionAgent, AgentState


@pytest.fixture
def mock_settings():
    with patch("app.agent.get_settings") as mock_get:
        settings = MagicMock()
        settings.app_env = "production"
        settings.production_primary_model = "meta-llama/Llama-3-8B-Instruct"
        settings.production_fallback_model = "meta-llama/Llama-3-70B-Instruct"
        settings.openai_api_key = "test-key"
        settings.max_retries = 2
        mock_get.return_value = settings
        yield settings


def test_primary_vllm_success(mock_settings):
    # Patch ChatOpenAI invoke method
    with patch("app.agent.ChatOpenAI.invoke") as mock_invoke:
        # Mock successful response from the primary vLLM
        mock_invoke.return_value = AIMessage(content="Hello from primary vLLM!")

        agent = ProductionAgent()
        result = agent.invoke("Hi there")

        # Assertions
        assert result["response"] == "Hello from primary vLLM!"
        assert result["model_used"] == "primary"
        assert result["error"] is None
        assert len(result["events"]) == 0
        assert mock_invoke.call_count == 1


def test_primary_fails_fallback_succeeds(mock_settings):
    with patch("app.agent.ChatOpenAI.invoke") as mock_invoke:
        # Side effect: 1st call (primary) raises error, 2nd call (fallback) succeeds
        mock_invoke.side_effect = [
            Exception("vLLM primary engine disconnected"),
            AIMessage(
                content="I'm sorry, I'm having trouble processing your request right now. Please try again in a moment."
            ),
        ]

        agent = ProductionAgent()
        result = agent.invoke("Hi there")

        # Assertions
        assert (
            result["response"]
            == "I'm sorry, I'm having trouble processing your request right now. Please try again in a moment."
        )
        assert result["model_used"] == "fallback"
        assert result["error"] is None
        assert mock_invoke.call_count == 2


def test_all_vllms_fail_triggers_slack_alert(mock_settings):
    with patch("app.agent.ChatOpenAI.invoke") as mock_invoke:
        # Both primary and fallback calls throw exceptions
        mock_invoke.side_effect = [
            Exception("Primary vLLM Crashed"),
            Exception("Fallback vLLM Crashed"),
        ]

        agent = ProductionAgent()
        result = agent.invoke("Hi there")

        # Assertions
        assert "trouble processing your request" in result["response"]
        assert result["model_used"] == "error_handler"

        # Ensure the fallback failed event payload was constructed for Slack
        assert len(result["events"]) == 1
        event = result["events"][0]
        assert event["type"] == "slack_alert"
        assert "AI PIPELINE INCIDENT" in event["message"]
        assert event["context"]["error_raw"] == "Fallback vLLM Crashed"


def test_prometheus_alert_generator_skill(mock_settings):
    """Test the Prometheus alert generator and linter skill node."""
    from app.agent import execute_skill_node

    # Simulate state input requesting a critical memory alert
    state = {
        "messages": [AIMessage(content="Generate a critical memory alert rule")],
        "events": [],
    }

    result = execute_skill_node(state)

    # Assertions to verify correct skill execution and output structure
    assert result["skill_used"] == "prometheus-alert-generator"
    assert result["error"] is None
    assert "apiVersion: monitoring.coreos.com/v1" in result["messages"][0].content
    assert "kind: PrometheusRule" in result["messages"][0].content
    assert "HighMemoryUsage" in result["messages"][0].content
    assert "severity: critical" in result["messages"][0].content
