"""Systemd service tools - status, list, journal."""
import asyncio

from .registry import ToolRegistry, ToolDefinition


async def service_status(service: str) -> str:
    """Get status of a systemd service."""
    proc = await asyncio.create_subprocess_exec(
        "systemctl", "status", service,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return stdout.decode(errors="replace") or stderr.decode(errors="replace")


async def service_list() -> str:
    """List running systemd services."""
    proc = await asyncio.create_subprocess_exec(
        "systemctl", "list-units", "--type=service", "--state=running", "--no-pager",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return stdout.decode(errors="replace") or stderr.decode(errors="replace")


async def journal(service: str, lines: int = 50) -> str:
    """Recent journal entries for a service."""
    proc = await asyncio.create_subprocess_exec(
        "journalctl", "-u", service, "-n", str(lines), "--no-pager",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return stdout.decode(errors="replace") or stderr.decode(errors="replace")


def register(registry: ToolRegistry) -> None:
    """Register all service tools."""
    registry.register(ToolDefinition(
        name="service_status",
        description="Status of a systemd service",
        parameters={
            "type": "object",
            "properties": {
                "service": {"type": "string", "description": "Service name (e.g., nginx, docker)"},
            },
            "required": ["service"],
        },
        function=service_status,
        category="services",
    ))
    registry.register(ToolDefinition(
        name="service_list",
        description="List all running systemd services",
        parameters={"type": "object", "properties": {}},
        function=service_list,
        category="services",
    ))
    registry.register(ToolDefinition(
        name="journal",
        description="Recent journal/log entries for a systemd service",
        parameters={
            "type": "object",
            "properties": {
                "service": {"type": "string", "description": "Service name"},
                "lines": {"type": "integer", "description": "Number of log lines", "default": 50},
            },
            "required": ["service"],
        },
        function=journal,
        category="services",
    ))
