"""Configuration loader for the email agent."""
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv


@dataclass
class EmailAgentConfig:
    """Typed configuration for the email agent."""

    # Email
    gmail_address: str = ""
    gmail_password: str = ""
    imap_server: str = "imap.gmail.com"
    smtp_server: str = "smtp.gmail.com"
    smtp_port: int = 587

    # Security
    whitelisted_senders: list[str] = field(default_factory=list)
    # Direct addresses: emails to these bypass passphrase/subject gates (body = command)
    direct_addresses: list[str] = field(default_factory=list)

    # Polling
    poll_interval_seconds: int = 30
    reconnect_delay: int = 60
    max_reconnect_attempts: int = 10

    # LLM
    llm_model: str = "deepseek-v3.2"
    llm_max_tokens: int = 1024
    llm_timeout_seconds: int = 15

    # Toolkit
    enabled_tools: list[str] = field(default_factory=lambda: ["all"])
    scripts_dir: str = "./scripts"
    execution_timeout_seconds: int = 30
    allowed_browse_paths: list[str] = field(default_factory=lambda: ["/home"])

    # Output
    max_output_chars: int = 50000
    include_html: bool = True

    # SMTP Listener (direct mode)
    smtp_listener_enabled: bool = False
    smtp_listener_port: int = 2525
    smtp_listener_domain: str = ""
    smtp_listener_token: str = ""
    smtp_listener_from_address: str = ""
    smtp_listener_hostname: str = "0.0.0.0"

    # Logging
    log_level: str = "INFO"
    log_file: str = "./logs/email-agent.log"
    log_max_bytes: int = 10485760
    log_backup_count: int = 5


def _read_password_file(path: str) -> str:
    """Read a password from a file, stripping whitespace."""
    expanded = Path(path).expanduser()
    if not expanded.exists():
        raise FileNotFoundError(f"Password file not found: {expanded}")
    return expanded.read_text().strip()


def load_config(config_dir: str | Path | None = None) -> EmailAgentConfig:
    """
    Load configuration from settings.yaml and environment.

    Priority: environment variables > credentials.env > settings.yaml > defaults
    """
    if config_dir is None:
        config_dir = Path(__file__).parent.parent / "config"
    config_dir = Path(config_dir)

    # Load credentials.env if it exists
    env_path = config_dir / "credentials.env"
    if env_path.exists():
        load_dotenv(env_path)

    # Load settings.yaml
    settings_path = config_dir / "settings.yaml"
    raw: dict[str, Any] = {}
    if settings_path.exists():
        with open(settings_path) as f:
            raw = yaml.safe_load(f) or {}

    email_cfg = raw.get("email", {})
    security_cfg = raw.get("security", {})
    polling_cfg = raw.get("polling", {})
    llm_cfg = raw.get("llm", {})
    toolkit_cfg = raw.get("toolkit", {})
    output_cfg = raw.get("output", {})
    logging_cfg = raw.get("logging", {})
    smtp_listener_cfg = raw.get("smtp_listener", {})

    # Resolve Gmail password: env var > password file
    gmail_password = os.environ.get("EMAIL_PASSWORD", "")
    if not gmail_password:
        pw_path = email_cfg.get("gmail_password_path", "~/.gmail_pw")
        try:
            gmail_password = _read_password_file(pw_path)
        except FileNotFoundError:
            pass  # Will fail at connection time with a clear error

    gmail_address = os.environ.get(
        "EMAIL_SENDER", email_cfg.get("gmail_address", "")
    )

    # Resolve SMTP listener token: env var > yaml
    smtp_listener_token = os.environ.get(
        "SMTP_LISTENER_TOKEN", smtp_listener_cfg.get("token", "")
    )

    return EmailAgentConfig(
        gmail_address=gmail_address,
        gmail_password=gmail_password,
        imap_server=email_cfg.get("imap_server", "imap.gmail.com"),
        smtp_server=email_cfg.get("smtp_server", "smtp.gmail.com"),
        smtp_port=email_cfg.get("smtp_port", 587),
        whitelisted_senders=[
            s.lower() for s in security_cfg.get("whitelisted_senders", [])
        ],
        direct_addresses=[
            a.lower() for a in security_cfg.get("direct_addresses", [])
        ],
        poll_interval_seconds=polling_cfg.get("interval_seconds", 30),
        reconnect_delay=polling_cfg.get("reconnect_delay", 60),
        max_reconnect_attempts=polling_cfg.get("max_reconnect_attempts", 10),
        llm_model=llm_cfg.get("model", "deepseek-v3.2"),
        llm_max_tokens=llm_cfg.get("max_tokens", 1024),
        llm_timeout_seconds=llm_cfg.get("timeout_seconds", 15),
        enabled_tools=toolkit_cfg.get("enabled_tools", ["all"]),
        scripts_dir=toolkit_cfg.get("scripts_dir", "./scripts"),
        execution_timeout_seconds=toolkit_cfg.get("execution_timeout_seconds", 30),
        allowed_browse_paths=toolkit_cfg.get("allowed_browse_paths", ["/home"]),
        max_output_chars=output_cfg.get("max_chars", 50000),
        include_html=output_cfg.get("include_html", True),
        smtp_listener_enabled=smtp_listener_cfg.get("enabled", False),
        smtp_listener_port=smtp_listener_cfg.get("port", 2525),
        smtp_listener_domain=smtp_listener_cfg.get("domain", ""),
        smtp_listener_token=smtp_listener_token,
        smtp_listener_from_address=smtp_listener_cfg.get("from_address", ""),
        smtp_listener_hostname=smtp_listener_cfg.get("hostname", "0.0.0.0"),
        log_level=logging_cfg.get("level", "INFO"),
        log_file=logging_cfg.get("file", "./logs/email-agent.log"),
        log_max_bytes=logging_cfg.get("max_bytes", 10485760),
        log_backup_count=logging_cfg.get("backup_count", 5),
    )
