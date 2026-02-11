"""Shared test fixtures."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from email_agent.config import EmailAgentConfig
from email_agent.llm.base import LLMProvider, LLMResponse
from email_agent.toolkit.registry import ToolRegistry


class MockLLMProvider(LLMProvider):
    """LLM provider that returns configurable canned responses."""

    def __init__(self, response: str = '{"tool": "help", "args": {}, "reasoning": "test"}'):
        super().__init__(api_key="test-key", model="test-model")
        self._response = response

    async def run(self, query, **kwargs):
        return LLMResponse(content=self._response, model="test", usage={})

    async def run_stream(self, query, **kwargs):
        yield self._response


@pytest.fixture
def mock_llm():
    """Default mock LLM provider."""
    return MockLLMProvider()


@pytest.fixture
def sample_config():
    """Test configuration."""
    return EmailAgentConfig(
        gmail_address="test@gmail.com",
        gmail_password="test-password",
        whitelisted_senders=["trusted@example.com"],
        poll_interval_seconds=1,
        allowed_browse_paths=["/tmp"],
        scripts_dir="/tmp/test-scripts",
    )


@pytest.fixture
def registry():
    """Tool registry with system tools registered."""
    from email_agent.toolkit import system
    reg = ToolRegistry()
    system.register(reg)
    return reg
