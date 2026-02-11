"""Network tools - interfaces, ports, ping, DNS."""
import asyncio

from ..safety import validate_hostname, SecurityError
from .registry import ToolRegistry, ToolDefinition


async def network_info() -> str:
    """Show IP addresses and network interfaces."""
    proc = await asyncio.create_subprocess_exec(
        "ip", "addr", "show",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return stdout.decode(errors="replace") or stderr.decode(errors="replace")


async def listening_ports() -> str:
    """Show listening ports and associated services."""
    proc = await asyncio.create_subprocess_exec(
        "ss", "-tlnp",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return stdout.decode(errors="replace") or stderr.decode(errors="replace")


async def ping(host: str, count: int = 4) -> str:
    """Ping a host."""
    try:
        host = validate_hostname(host)
    except SecurityError as e:
        return str(e)

    count = min(count, 10)  # Cap at 10 pings
    proc = await asyncio.create_subprocess_exec(
        "ping", "-c", str(count), host,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return stdout.decode(errors="replace") or stderr.decode(errors="replace")


async def dns_lookup(domain: str) -> str:
    """DNS resolution for a domain."""
    try:
        domain = validate_hostname(domain)
    except SecurityError as e:
        return str(e)

    proc = await asyncio.create_subprocess_exec(
        "dig", "+short", domain,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    output = stdout.decode(errors="replace")
    if not output.strip():
        return f"No DNS records found for {domain}"
    return f"DNS records for {domain}:\n{output}"


def register(registry: ToolRegistry) -> None:
    """Register all network tools."""
    registry.register(ToolDefinition(
        name="network_info",
        description="Show IP addresses and network interfaces",
        parameters={"type": "object", "properties": {}},
        function=network_info,
        category="network",
    ))
    registry.register(ToolDefinition(
        name="listening_ports",
        description="Show listening ports and associated services",
        parameters={"type": "object", "properties": {}},
        function=listening_ports,
        category="network",
    ))
    registry.register(ToolDefinition(
        name="ping",
        description="Ping a host (max 10 pings)",
        parameters={
            "type": "object",
            "properties": {
                "host": {"type": "string", "description": "Hostname or IP to ping"},
                "count": {"type": "integer", "description": "Number of pings", "default": 4},
            },
            "required": ["host"],
        },
        function=ping,
        category="network",
    ))
    registry.register(ToolDefinition(
        name="dns_lookup",
        description="DNS resolution for a domain",
        parameters={
            "type": "object",
            "properties": {
                "domain": {"type": "string", "description": "Domain name to look up"},
            },
            "required": ["domain"],
        },
        function=dns_lookup,
        category="network",
    ))
