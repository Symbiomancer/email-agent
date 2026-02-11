"""LLM interpreter - maps email content to tool invocations using DeepSeek."""
import json
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .llm.base import LLMProvider
from .toolkit.registry import ToolRegistry

logger = logging.getLogger(__name__)

SYSTEM_PROMPT_TEMPLATE = """You are an email-controlled system administration agent. You receive emails from \
authorized users and map their requests to one of the available tools.

{tool_descriptions}

RESPONSE FORMAT (JSON only, no markdown fences, no explanation outside the JSON):
{{"tool": "<tool_name>", "args": {{<arguments>}}, "reasoning": "<one-line why>"}}

SYSTEM CONTEXT:
- Home directory: {home_dir}
- Projects are typically at {home_dir}/<project-name>
- When a user references a directory or project by name, resolve it relative to the home directory, NOT the current working directory.

RULES:
1. You MUST select exactly ONE tool from the list above.
2. If the request is ambiguous, choose the most likely tool and explain in "reasoning".
3. If the request cannot be mapped to any tool, use "help" with no arguments.
4. For path arguments, resolve relative to {home_dir} unless an absolute path is given.
5. NEVER fabricate output. ONLY select a tool -- the system will execute it.
6. Be generous in interpretation. "how's the server" -> system_status. "what's running" -> process_list.

EXAMPLES:

Email: "What's the disk usage?"
{{"tool": "disk", "args": {{}}, "reasoning": "User wants disk space info"}}

Email: "Show me the last 20 commits in the email-agent repo"
{{"tool": "git_log", "args": {{"repo_path": "{home_dir}/email-agent", "count": 20}}, "reasoning": "User wants recent git history"}}

Email: "Is nginx running?"
{{"tool": "service_status", "args": {{"service": "nginx"}}, "reasoning": "User asking about specific service status"}}

Email: "What containers are up?"
{{"tool": "docker_ps", "args": {{"all": false}}, "reasoning": "User wants running Docker containers"}}

Email: "Run the backup script"
{{"tool": "run_script", "args": {{"script": "backup.sh"}}, "reasoning": "User wants to execute the backup custom script"}}

Email: "list files in myproject"
{{"tool": "list_directory", "args": {{"path": "{home_dir}/myproject"}}, "reasoning": "User wants to see files in the myproject directory"}}

Email: "Hey what can you do?"
{{"tool": "help", "args": {{}}, "reasoning": "User asking about capabilities"}}
"""


@dataclass
class ToolInvocation:
    """Parsed tool invocation from LLM interpretation."""
    tool_name: str
    arguments: dict[str, Any]
    reasoning: str


class EmailInterpreter:
    """Interprets email content and maps it to tool invocations using an LLM."""

    def __init__(self, llm: LLMProvider, registry: ToolRegistry) -> None:
        self._llm = llm
        self._registry = registry
        self._home_dir = str(Path.home())

    def _build_system_prompt(self) -> str:
        """Build the system prompt with current tool descriptions and system context."""
        return SYSTEM_PROMPT_TEMPLATE.format(
            tool_descriptions=self._registry.get_prompt_description(),
            home_dir=self._home_dir,
        )

    def _parse_response(self, response: str) -> ToolInvocation:
        """Parse LLM JSON response into a ToolInvocation."""
        # Strip markdown fences if present
        cleaned = response.strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM response as JSON: {e}")
            logger.debug(f"Raw response: {response}")
            return ToolInvocation(tool_name="help", arguments={}, reasoning="Could not parse LLM response")

        tool_name = data.get("tool", "help")
        arguments = data.get("args", {})
        reasoning = data.get("reasoning", "")

        # Validate tool exists
        if self._registry.get(tool_name) is None and tool_name != "help":
            logger.warning(f"LLM selected unknown tool: {tool_name}")
            return ToolInvocation(
                tool_name="help",
                arguments={},
                reasoning=f"Unknown tool '{tool_name}' - showing help instead",
            )

        return ToolInvocation(
            tool_name=tool_name,
            arguments=arguments,
            reasoning=reasoning,
        )

    async def interpret(self, sender: str, subject: str, body: str) -> ToolInvocation:
        """
        Interpret an email and return a tool invocation.

        Args:
            sender: Email sender address
            subject: Email subject line
            body: Email body text (passphrase already stripped)

        Returns:
            ToolInvocation with tool name, arguments, and reasoning
        """
        user_prompt = f"Email from: {sender}\nSubject: {subject}\n\n{body}"

        try:
            response = await self._llm.run(
                user_prompt,
                system=self._build_system_prompt(),
                max_tokens=1024,
            )
            logger.info(f"LLM interpretation: {response.content[:200]}")
            return self._parse_response(response.content)
        except Exception as e:
            logger.error(f"LLM interpretation failed: {e}", exc_info=True)
            return ToolInvocation(
                tool_name="help",
                arguments={},
                reasoning=f"LLM error: {e}",
            )
