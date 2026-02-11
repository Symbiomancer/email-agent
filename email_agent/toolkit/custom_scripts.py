"""Custom scripts tools - execute user-defined scripts from a safe directory."""
import asyncio
from pathlib import Path

from ..safety import validate_script_name, SecurityError
from .registry import ToolRegistry, ToolDefinition


def _make_script_tools(scripts_dir: str):
    """Create script tools bound to the scripts directory."""

    async def run_script(script: str, args: list[str] | None = None) -> str:
        """Execute a script from the safe scripts directory."""
        if args is None:
            args = []

        try:
            script_path = validate_script_name(script, scripts_dir)
        except SecurityError as e:
            return str(e)

        cmd = [str(script_path)] + [str(a) for a in args]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=scripts_dir,
        )
        stdout, stderr = await proc.communicate()
        output = stdout.decode(errors="replace")
        if stderr:
            output += f"\nSTDERR:\n{stderr.decode(errors='replace')}"
        if proc.returncode != 0:
            output += f"\n(exit code: {proc.returncode})"
        return output

    async def list_scripts() -> str:
        """List available scripts in the scripts directory."""
        scripts_path = Path(scripts_dir).resolve()
        if not scripts_path.exists():
            return f"Scripts directory not found: {scripts_dir}"

        scripts = sorted(scripts_path.iterdir())
        if not scripts:
            return "No scripts available. Place executable scripts in the scripts/ directory."

        lines = ["Available scripts:"]
        for s in scripts:
            if s.is_file():
                executable = "x" if s.stat().st_mode & 0o111 else "-"
                size = s.stat().st_size
                lines.append(f"  [{executable}] {s.name} ({size} bytes)")
        return "\n".join(lines)

    return run_script, list_scripts


def register(registry: ToolRegistry, scripts_dir: str) -> None:
    """Register all custom script tools."""
    run_script, list_scripts = _make_script_tools(scripts_dir)

    registry.register(ToolDefinition(
        name="run_script",
        description="Execute a script from the safe scripts/ directory",
        parameters={
            "type": "object",
            "properties": {
                "script": {"type": "string", "description": "Script filename (e.g., 'backup.sh')"},
                "args": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Arguments to pass to the script",
                    "default": [],
                },
            },
            "required": ["script"],
        },
        function=run_script,
        category="scripts",
    ))
    registry.register(ToolDefinition(
        name="list_scripts",
        description="List available scripts in the scripts/ directory",
        parameters={"type": "object", "properties": {}},
        function=list_scripts,
        category="scripts",
    ))
