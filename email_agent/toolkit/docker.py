"""Docker tools - container listing, logs, stats."""
import asyncio

from .registry import ToolRegistry, ToolDefinition


async def docker_ps(all: bool = False) -> str:
    """List Docker containers."""
    args = ["docker", "ps", "--format", "table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"]
    if all:
        args.insert(2, "-a")

    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    output = stdout.decode(errors="replace")
    if proc.returncode != 0:
        return stderr.decode(errors="replace") or "Docker is not available or not running"
    return output or "No containers found"


async def docker_logs(container: str, lines: int = 50) -> str:
    """Get container logs."""
    proc = await asyncio.create_subprocess_exec(
        "docker", "logs", "--tail", str(lines), container,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    # Docker logs can go to stderr
    return stdout.decode(errors="replace") + stderr.decode(errors="replace")


async def docker_stats() -> str:
    """Container resource usage (snapshot)."""
    proc = await asyncio.create_subprocess_exec(
        "docker", "stats", "--no-stream",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    output = stdout.decode(errors="replace")
    if proc.returncode != 0:
        return stderr.decode(errors="replace") or "Docker is not available or not running"
    return output or "No running containers"


def register(registry: ToolRegistry) -> None:
    """Register all Docker tools."""
    registry.register(ToolDefinition(
        name="docker_ps",
        description="List Docker containers",
        parameters={
            "type": "object",
            "properties": {
                "all": {"type": "boolean", "description": "Include stopped containers", "default": False},
            },
        },
        function=docker_ps,
        category="docker",
    ))
    registry.register(ToolDefinition(
        name="docker_logs",
        description="Get logs from a Docker container",
        parameters={
            "type": "object",
            "properties": {
                "container": {"type": "string", "description": "Container name or ID"},
                "lines": {"type": "integer", "description": "Number of log lines", "default": 50},
            },
            "required": ["container"],
        },
        function=docker_logs,
        category="docker",
    ))
    registry.register(ToolDefinition(
        name="docker_stats",
        description="Container resource usage (CPU, memory, network I/O)",
        parameters={"type": "object", "properties": {}},
        function=docker_stats,
        category="docker",
    ))
