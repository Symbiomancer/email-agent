"""File browsing tools - read-only, sandboxed to allowed paths."""
import asyncio
from pathlib import Path

from ..safety import validate_path, SecurityError
from .registry import ToolRegistry, ToolDefinition


def _make_file_tools(allowed_paths: list[str]):
    """Create file tools bound to the allowed paths."""

    async def list_directory(path: str = "~") -> str:
        """List files in a directory."""
        try:
            validated = validate_path(path, allowed_paths)
        except SecurityError as e:
            return str(e)

        proc = await asyncio.create_subprocess_exec(
            "ls", "-lah", str(validated),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        output = stdout.decode(errors="replace")
        if proc.returncode != 0:
            output += f"\n{stderr.decode(errors='replace')}"
        return output

    async def read_file(path: str, lines: int = 100) -> str:
        """Read contents of a file (limited lines)."""
        try:
            validated = validate_path(path, allowed_paths)
        except SecurityError as e:
            return str(e)

        if not validated.is_file():
            return f"Not a file: {path}"

        try:
            content = validated.read_text(errors="replace")
            file_lines = content.splitlines()
            if len(file_lines) > lines:
                return "\n".join(file_lines[:lines]) + f"\n\n[... truncated at {lines} lines, total: {len(file_lines)}]"
            return content
        except Exception as e:
            return f"Error reading file: {e}"

    async def find_files(path: str = "~", pattern: str = "*") -> str:
        """Search for files by name pattern."""
        try:
            validated = validate_path(path, allowed_paths)
        except SecurityError as e:
            return str(e)

        proc = await asyncio.create_subprocess_exec(
            "find", str(validated), "-maxdepth", "3", "-name", pattern, "-type", "f",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        output = stdout.decode(errors="replace")
        if not output.strip():
            return f"No files matching '{pattern}' found in {path}"
        return output

    async def file_info(path: str) -> str:
        """Get file metadata (size, permissions, timestamps)."""
        try:
            validated = validate_path(path, allowed_paths)
        except SecurityError as e:
            return str(e)

        proc = await asyncio.create_subprocess_exec(
            "stat", str(validated),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        return stdout.decode(errors="replace") or stderr.decode(errors="replace")

    return list_directory, read_file, find_files, file_info


def register(registry: ToolRegistry, allowed_paths: list[str]) -> None:
    """Register all file tools."""
    list_directory, read_file, find_files, file_info = _make_file_tools(allowed_paths)

    registry.register(ToolDefinition(
        name="list_directory",
        description="List files in a directory (ls -lah)",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path to list", "default": "~"},
            },
        },
        function=list_directory,
        category="files",
    ))
    registry.register(ToolDefinition(
        name="read_file",
        description="Read contents of a file (with line limit)",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path to read"},
                "lines": {"type": "integer", "description": "Max lines to read", "default": 100},
            },
            "required": ["path"],
        },
        function=read_file,
        category="files",
    ))
    registry.register(ToolDefinition(
        name="find_files",
        description="Search for files by name pattern (max depth 3)",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory to search in", "default": "~"},
                "pattern": {"type": "string", "description": "Filename pattern (e.g., '*.py')"},
            },
            "required": ["pattern"],
        },
        function=find_files,
        category="files",
    ))
    registry.register(ToolDefinition(
        name="file_info",
        description="Get file metadata (size, permissions, timestamps)",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path"},
            },
            "required": ["path"],
        },
        function=file_info,
        category="files",
    ))
