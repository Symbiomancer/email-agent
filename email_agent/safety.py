"""Security layer - sender whitelist, passphrase auth, structured format, path sandboxing, output sanitization."""
import hmac
import logging
import re
from dataclasses import dataclass
from email.utils import parseaddr
from pathlib import Path

logger = logging.getLogger(__name__)

# Required subject tag for incoming commands
COMMAND_SUBJECT_TAG = "[COMMAND: EMAIL]"
# Subject tag used for daemon replies (must NOT contain COMMAND_SUBJECT_TAG)
RESPONSE_SUBJECT_TAG = "[RESPONSE]"

# Patterns that look like credentials/secrets in command output
_CREDENTIAL_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[=:]\s*\S+"),
    re.compile(r"sk-[a-zA-Z0-9]{20,}"),
    re.compile(r"ghp_[a-zA-Z0-9]{36}"),
    re.compile(r"AKIA[A-Z0-9]{16}"),
]

# ANSI escape code pattern
_ANSI_PATTERN = re.compile(r"\x1b\[[0-9;]*m")


class SecurityError(Exception):
    """Raised when a security check fails."""


@dataclass
class ParsedCommand:
    """Result of parsing a structured command email."""
    passphrase: str
    command: str


def extract_email_address(sender: str) -> str:
    """Extract bare email address from 'Name <email>' format."""
    _, addr = parseaddr(sender)
    return addr.lower()


def is_sender_whitelisted(sender: str, whitelist: list[str]) -> bool:
    """Check if the sender email is in the whitelist (case-insensitive)."""
    addr = extract_email_address(sender)
    return addr in [w.lower() for w in whitelist]


def has_command_subject(subject: str) -> bool:
    """Check if the email subject contains the required [COMMAND: EMAIL] tag."""
    return COMMAND_SUBJECT_TAG in subject.upper()


def parse_command_body(body: str) -> ParsedCommand | None:
    """
    Parse structured command email body.

    Expected format:
        passphrase: <secret phrase>
        command: <natural language command>

    Returns ParsedCommand if format is valid, None otherwise.
    """
    passphrase = None
    command = None

    for line in body.splitlines():
        stripped = line.strip()
        lower = stripped.lower()

        if lower.startswith("passphrase:"):
            passphrase = stripped[len("passphrase:"):].strip()
        elif lower.startswith("command:"):
            command = stripped[len("command:"):].strip()

    if passphrase is not None and command is not None:
        return ParsedCommand(passphrase=passphrase, command=command)
    return None


def load_passphrase(path: str = "~/.email_agent_secret") -> str | None:
    """Load the authentication passphrase from a file."""
    expanded = Path(path).expanduser()
    if not expanded.exists():
        return None
    return expanded.read_text().strip()


def verify_passphrase(candidate: str, passphrase: str) -> bool:
    """
    Verify a passphrase using constant-time comparison.

    Args:
        candidate: The passphrase extracted from the email body
        passphrase: The expected passphrase loaded from file
    """
    if not passphrase or not candidate:
        return False
    return hmac.compare_digest(
        candidate.lower().encode(),
        passphrase.lower().encode(),
    )


def validate_path(path: str, allowed_roots: list[str]) -> Path:
    """
    Validate that a path is within allowed directories.

    Resolves symlinks and prevents directory traversal.
    Raises SecurityError if the path escapes the sandbox.
    """
    resolved = Path(path).expanduser().resolve()

    for root in allowed_roots:
        root_resolved = Path(root).expanduser().resolve()
        try:
            resolved.relative_to(root_resolved)
            return resolved
        except ValueError:
            continue

    raise SecurityError(
        f"Path '{path}' is outside allowed directories: {allowed_roots}"
    )


def validate_script_name(script_name: str, scripts_dir: str) -> Path:
    """
    Validate a script name contains no path traversal.

    Returns the full resolved path to the script.
    Raises SecurityError if the name is suspicious or script doesn't exist.
    """
    if "/" in script_name or "\\" in script_name or ".." in script_name:
        raise SecurityError(f"Invalid script name: {script_name}")

    scripts_path = Path(scripts_dir).resolve()
    script_path = (scripts_path / script_name).resolve()

    # Ensure it's still inside the scripts directory
    try:
        script_path.relative_to(scripts_path)
    except ValueError:
        raise SecurityError(f"Script path escapes scripts directory: {script_name}")

    if not script_path.exists():
        raise SecurityError(f"Script not found: {script_name}")

    if not script_path.stat().st_mode & 0o111:
        raise SecurityError(f"Script is not executable: {script_name}")

    return script_path


def sanitize_output(output: str, max_chars: int = 50000) -> str:
    """
    Sanitize command output before including in email reply.

    - Strips ANSI escape codes
    - Redacts credential-like patterns
    - Truncates to max_chars
    """
    # Strip ANSI escape codes
    output = _ANSI_PATTERN.sub("", output)

    # Redact credential patterns
    for pattern in _CREDENTIAL_PATTERNS:
        output = pattern.sub("[REDACTED]", output)

    # Truncate
    if len(output) > max_chars:
        output = output[:max_chars] + f"\n\n[... truncated at {max_chars} chars]"

    return output


def validate_hostname(host: str) -> str:
    """Validate a hostname/IP to prevent shell injection in network tools."""
    if not re.match(r"^[a-zA-Z0-9.\-:]+$", host):
        raise SecurityError(f"Invalid hostname: {host}")
    if len(host) > 253:
        raise SecurityError(f"Hostname too long: {host}")
    return host
