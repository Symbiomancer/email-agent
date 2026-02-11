"""Tests for the email interpreter."""
import pytest

from email_agent.interpreter import EmailInterpreter
from email_agent.toolkit.registry import ToolRegistry
from email_agent.toolkit import system
from tests.conftest import MockLLMProvider


@pytest.fixture
def interpreter():
    registry = ToolRegistry()
    system.register(registry)
    llm = MockLLMProvider('{"tool": "disk", "args": {}, "reasoning": "disk check"}')
    return EmailInterpreter(llm, registry)


@pytest.mark.asyncio
async def test_basic_interpretation(interpreter):
    result = await interpreter.interpret("user@test.com", "Check disk", "What's the disk usage?")
    assert result.tool_name == "disk"
    assert result.reasoning == "disk check"


@pytest.mark.asyncio
async def test_unknown_tool_falls_back_to_help():
    registry = ToolRegistry()
    system.register(registry)
    llm = MockLLMProvider('{"tool": "nonexistent_tool", "args": {}, "reasoning": "test"}')
    interp = EmailInterpreter(llm, registry)
    result = await interp.interpret("user@test.com", "Test", "test")
    assert result.tool_name == "help"


@pytest.mark.asyncio
async def test_malformed_json_falls_back_to_help():
    registry = ToolRegistry()
    system.register(registry)
    llm = MockLLMProvider("this is not json at all")
    interp = EmailInterpreter(llm, registry)
    result = await interp.interpret("user@test.com", "Test", "test")
    assert result.tool_name == "help"


@pytest.mark.asyncio
async def test_markdown_fences_stripped():
    registry = ToolRegistry()
    system.register(registry)
    llm = MockLLMProvider('```json\n{"tool": "uptime", "args": {}, "reasoning": "test"}\n```')
    interp = EmailInterpreter(llm, registry)
    result = await interp.interpret("user@test.com", "Test", "test")
    assert result.tool_name == "uptime"
