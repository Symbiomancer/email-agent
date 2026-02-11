"""Package info tools - pip and apt packages."""
import asyncio

from .registry import ToolRegistry, ToolDefinition


async def pip_list(filter: str = "") -> str:
    """List installed Python packages."""
    proc = await asyncio.create_subprocess_exec(
        "pip", "list",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    output = stdout.decode(errors="replace")
    if filter:
        lines = output.splitlines()
        header = lines[:2] if len(lines) >= 2 else lines
        filtered = [l for l in lines[2:] if filter.lower() in l.lower()]
        output = "\n".join(header + filtered)
        if not filtered:
            output += f"\nNo packages matching '{filter}'"
    return output


async def apt_list(filter: str = "") -> str:
    """List installed apt packages."""
    args = ["dpkg", "-l"]
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    output = stdout.decode(errors="replace")
    if filter:
        lines = output.splitlines()
        header = lines[:5] if len(lines) >= 5 else lines
        filtered = [l for l in lines[5:] if filter.lower() in l.lower()]
        output = "\n".join(header + filtered[:50])  # Cap at 50 matches
        if not filtered:
            output += f"\nNo packages matching '{filter}'"
        elif len(filtered) > 50:
            output += f"\n\n[... showing 50 of {len(filtered)} matches]"
    return output


def register(registry: ToolRegistry) -> None:
    """Register all package tools."""
    registry.register(ToolDefinition(
        name="pip_list",
        description="List installed Python packages (with optional filter)",
        parameters={
            "type": "object",
            "properties": {
                "filter": {"type": "string", "description": "Filter by package name", "default": ""},
            },
        },
        function=pip_list,
        category="packages",
    ))
    registry.register(ToolDefinition(
        name="apt_list",
        description="List installed apt/dpkg packages (with optional filter)",
        parameters={
            "type": "object",
            "properties": {
                "filter": {"type": "string", "description": "Filter by package name", "default": ""},
            },
        },
        function=apt_list,
        category="packages",
    ))
