"""Tests for the toolkit registry and system tools."""
import pytest

from email_agent.toolkit.registry import ToolRegistry, ToolDefinition
from email_agent.toolkit import system


@pytest.fixture
def registry():
    reg = ToolRegistry()
    system.register(reg)
    return reg


class TestRegistry:
    def test_register_and_get(self):
        reg = ToolRegistry()

        async def dummy():
            return "ok"

        tool = ToolDefinition(
            name="test_tool",
            description="A test",
            parameters={"type": "object", "properties": {}},
            function=dummy,
        )
        reg.register(tool)
        assert reg.get("test_tool") is not None
        assert reg.get("nonexistent") is None

    def test_list_tools(self, registry):
        tools = registry.list_tools()
        names = [t.name for t in tools]
        assert "system_status" in names
        assert "uptime" in names
        assert "memory" in names
        assert "disk" in names
        assert "cpu_info" in names

    def test_prompt_description(self, registry):
        desc = registry.get_prompt_description()
        assert "system_status" in desc
        assert "SYSTEM" in desc

    def test_help_text(self, registry):
        help_text = registry.get_help_text()
        assert "system_status" in help_text

    @pytest.mark.asyncio
    async def test_execute_unknown_tool(self, registry):
        result = await registry.execute("nonexistent", {})
        assert "Unknown tool" in result

    @pytest.mark.asyncio
    async def test_execute_timeout(self):
        import asyncio

        async def slow_tool():
            await asyncio.sleep(10)
            return "done"

        reg = ToolRegistry()
        reg.register(ToolDefinition(
            name="slow",
            description="slow",
            parameters={"type": "object", "properties": {}},
            function=slow_tool,
        ))
        result = await reg.execute("slow", {}, timeout=0.1)
        assert "timed out" in result


class TestSystemTools:
    @pytest.mark.asyncio
    async def test_uptime(self):
        result = await system.uptime()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_memory(self):
        result = await system.memory()
        assert "Mem" in result or "total" in result.lower()

    @pytest.mark.asyncio
    async def test_disk(self):
        result = await system.disk()
        assert "Filesystem" in result or "filesystem" in result.lower()

    @pytest.mark.asyncio
    async def test_system_status(self):
        result = await system.system_status()
        assert "UPTIME" in result
        assert "MEMORY" in result
        assert "DISK" in result
