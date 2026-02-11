"""Git tools - read-only repository operations (plus pull)."""
import asyncio

from ..safety import validate_path, SecurityError
from .registry import ToolRegistry, ToolDefinition


def _make_git_tools(allowed_paths: list[str]):
    """Create git tools bound to the allowed paths."""

    async def _git_cmd(repo_path: str, *args: str) -> str:
        """Run a git command in a validated repo path."""
        try:
            validated = validate_path(repo_path, allowed_paths)
        except SecurityError as e:
            return str(e)

        proc = await asyncio.create_subprocess_exec(
            "git", "-C", str(validated), *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        output = stdout.decode(errors="replace")
        if proc.returncode != 0:
            output += f"\n{stderr.decode(errors='replace')}"
        return output or "(no output)"

    async def git_status(repo_path: str) -> str:
        """Git status of a repository."""
        return await _git_cmd(repo_path, "status")

    async def git_log(repo_path: str, count: int = 10) -> str:
        """Recent git commits."""
        return await _git_cmd(repo_path, "log", "--oneline", "-n", str(count))

    async def git_diff(repo_path: str) -> str:
        """Show uncommitted changes (stat)."""
        return await _git_cmd(repo_path, "diff", "--stat")

    async def git_branch(repo_path: str) -> str:
        """List all branches."""
        return await _git_cmd(repo_path, "branch", "-a")

    async def git_pull(repo_path: str) -> str:
        """Pull latest changes from remote."""
        return await _git_cmd(repo_path, "pull")

    return git_status, git_log, git_diff, git_branch, git_pull


def register(registry: ToolRegistry, allowed_paths: list[str]) -> None:
    """Register all git tools."""
    git_status, git_log, git_diff, git_branch, git_pull = _make_git_tools(allowed_paths)

    repo_param = {
        "type": "object",
        "properties": {
            "repo_path": {"type": "string", "description": "Path to the git repository"},
        },
        "required": ["repo_path"],
    }

    registry.register(ToolDefinition(
        name="git_status",
        description="Git status of a repository",
        parameters=repo_param,
        function=git_status,
        category="git",
    ))
    registry.register(ToolDefinition(
        name="git_log",
        description="Recent git commits (oneline format)",
        parameters={
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Path to the git repository"},
                "count": {"type": "integer", "description": "Number of commits to show", "default": 10},
            },
            "required": ["repo_path"],
        },
        function=git_log,
        category="git",
    ))
    registry.register(ToolDefinition(
        name="git_diff",
        description="Show uncommitted changes (diff stat)",
        parameters=repo_param,
        function=git_diff,
        category="git",
    ))
    registry.register(ToolDefinition(
        name="git_branch",
        description="List all branches (local and remote)",
        parameters=repo_param,
        function=git_branch,
        category="git",
    ))
    registry.register(ToolDefinition(
        name="git_pull",
        description="Pull latest changes from the remote",
        parameters=repo_param,
        function=git_pull,
        category="git",
    ))
