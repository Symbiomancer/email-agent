"""Tool registry - central registration and dispatch for all tools."""
import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable

logger = logging.getLogger(__name__)

ToolFunction = Callable[..., Awaitable[str]]


@dataclass
class ToolDefinition:
    """Definition of a tool available to the email agent."""
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema for arguments
    function: ToolFunction
    category: str = "general"


class ToolRegistry:
    """Central registry for all available tools."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        """Register a tool definition."""
        self._tools[tool.name] = tool
        logger.debug(f"Registered tool: {tool.name} ({tool.category})")

    def get(self, name: str) -> ToolDefinition | None:
        """Look up a tool by name."""
        return self._tools.get(name)

    def list_tools(self) -> list[ToolDefinition]:
        """List all registered tools, sorted by category then name."""
        return sorted(self._tools.values(), key=lambda t: (t.category, t.name))

    def get_prompt_description(self) -> str:
        """Format all tools for inclusion in the LLM system prompt."""
        lines = []
        current_category = ""
        for tool in self.list_tools():
            if tool.category != current_category:
                current_category = tool.category
                lines.append(f"\n## {current_category.upper()}")
            params = tool.parameters.get("properties", {})
            param_str = ""
            if params:
                parts = []
                required = tool.parameters.get("required", [])
                for pname, pinfo in params.items():
                    ptype = pinfo.get("type", "string")
                    default = pinfo.get("default", "")
                    req = " (required)" if pname in required else f" (default: {default})"
                    parts.append(f"    - {pname}: {ptype}{req} - {pinfo.get('description', '')}")
                param_str = "\n" + "\n".join(parts)
            lines.append(f"- **{tool.name}**: {tool.description}{param_str}")
        return "\n".join(lines)

    async def execute(
        self,
        name: str,
        arguments: dict[str, Any],
        timeout: float = 30.0,
    ) -> str:
        """
        Execute a tool by name with the given arguments.

        Returns the tool's string output, or an error message.
        """
        tool = self.get(name)
        if tool is None:
            available = ", ".join(sorted(self._tools.keys()))
            return f"Unknown tool: {name}\nAvailable tools: {available}"

        try:
            result = await asyncio.wait_for(
                tool.function(**arguments),
                timeout=timeout,
            )
            return result
        except asyncio.TimeoutError:
            return f"Tool '{name}' timed out after {timeout}s"
        except Exception as e:
            logger.error(f"Tool '{name}' failed: {e}", exc_info=True)
            return f"Tool '{name}' failed: {e}"

    def get_help_text(self) -> str:
        """Generate human-readable help text for email replies."""
        lines = ["Available commands:\n"]
        current_category = ""
        for tool in self.list_tools():
            if tool.category != current_category:
                current_category = tool.category
                lines.append(f"\n[{current_category.upper()}]")
            lines.append(f"  {tool.name} - {tool.description}")
        return "\n".join(lines)
