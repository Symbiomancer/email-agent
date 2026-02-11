"""Process tools - list and tree."""
import asyncio

from .registry import ToolRegistry, ToolDefinition


async def process_list(sort_by: str = "cpu") -> str:
    """List running processes sorted by CPU or memory."""
    sort_flag = f"-{sort_by}" if sort_by in ("cpu", "mem") else "-cpu"
    proc = await asyncio.create_subprocess_exec(
        "ps", "aux", f"--sort={sort_flag}",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    lines = stdout.decode(errors="replace").splitlines()
    # Header + top 30 processes
    output = "\n".join(lines[:31])
    if len(lines) > 31:
        output += f"\n\n[... showing top 30 of {len(lines) - 1} processes]"
    return output


async def process_tree() -> str:
    """Show process tree."""
    proc = await asyncio.create_subprocess_exec(
        "pstree", "-p",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return stdout.decode(errors="replace") or stderr.decode(errors="replace")


def register(registry: ToolRegistry) -> None:
    """Register all process tools."""
    registry.register(ToolDefinition(
        name="process_list",
        description="List running processes (top 30, sorted by CPU or memory)",
        parameters={
            "type": "object",
            "properties": {
                "sort_by": {
                    "type": "string",
                    "description": "Sort by 'cpu' or 'mem'",
                    "default": "cpu",
                },
            },
        },
        function=process_list,
        category="process",
    ))
    registry.register(ToolDefinition(
        name="process_tree",
        description="Show process tree (pstree)",
        parameters={"type": "object", "properties": {}},
        function=process_tree,
        category="process",
    ))
