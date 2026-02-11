"""System status tools - uptime, memory, disk, CPU."""
import asyncio

from .registry import ToolRegistry, ToolDefinition


async def _run_cmd(*args: str) -> str:
    """Run a command and return its stdout."""
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    output = stdout.decode(errors="replace")
    if proc.returncode != 0 and stderr:
        output += f"\nSTDERR: {stderr.decode(errors='replace')}"
    return output


async def system_status() -> str:
    """Full system overview: uptime, load, memory, disk, CPU count."""
    parts = await asyncio.gather(
        _run_cmd("uptime"),
        _run_cmd("free", "-h"),
        _run_cmd("df", "-h"),
        _run_cmd("nproc"),
    )
    return (
        f"=== UPTIME ===\n{parts[0]}\n"
        f"=== MEMORY ===\n{parts[1]}\n"
        f"=== DISK ===\n{parts[2]}\n"
        f"=== CPU CORES ===\n{parts[3]}"
    )


async def uptime() -> str:
    """System uptime and load averages."""
    return await _run_cmd("uptime")


async def memory() -> str:
    """Detailed memory usage."""
    return await _run_cmd("free", "-h")


async def disk() -> str:
    """Disk usage for all mounted filesystems."""
    return await _run_cmd("df", "-h")


async def cpu_info() -> str:
    """CPU model and core count."""
    model = await _run_cmd("bash", "-c", "grep 'model name' /proc/cpuinfo | head -1")
    cores = await _run_cmd("nproc")
    load = await _run_cmd("bash", "-c", "cat /proc/loadavg")
    return f"Model: {model}Cores: {cores}Load: {load}"


def register(registry: ToolRegistry) -> None:
    """Register all system tools."""
    registry.register(ToolDefinition(
        name="system_status",
        description="Full system overview: uptime, load, memory, disk, CPU count",
        parameters={"type": "object", "properties": {}},
        function=system_status,
        category="system",
    ))
    registry.register(ToolDefinition(
        name="uptime",
        description="System uptime and load averages",
        parameters={"type": "object", "properties": {}},
        function=uptime,
        category="system",
    ))
    registry.register(ToolDefinition(
        name="memory",
        description="Detailed memory usage (free -h)",
        parameters={"type": "object", "properties": {}},
        function=memory,
        category="system",
    ))
    registry.register(ToolDefinition(
        name="disk",
        description="Disk usage for all mounted filesystems (df -h)",
        parameters={"type": "object", "properties": {}},
        function=disk,
        category="system",
    ))
    registry.register(ToolDefinition(
        name="cpu_info",
        description="CPU model, core count, and current load averages",
        parameters={"type": "object", "properties": {}},
        function=cpu_info,
        category="system",
    ))
