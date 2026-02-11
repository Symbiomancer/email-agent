"""Entry point for the email agent daemon."""
import argparse
import asyncio
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .config import load_config
from .daemon import EmailAgentDaemon


def setup_logging(config) -> None:
    """Configure logging with rotation and console output."""
    log_dir = Path(config.log_file).parent
    log_dir.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(getattr(logging, config.log_level.upper(), logging.INFO))

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(fmt)
    root.addHandler(console)

    # Rotating file handler
    file_handler = RotatingFileHandler(
        config.log_file,
        maxBytes=config.log_max_bytes,
        backupCount=config.log_backup_count,
    )
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)


def print_banner() -> None:
    """Print startup banner."""
    print(
        "\n"
        "  ╔══════════════════════════════════════╗\n"
        "  ║         EMAIL AGENT v0.1.0           ║\n"
        "  ║  LLM-powered email command daemon    ║\n"
        "  ╚══════════════════════════════════════╝\n"
    )


async def _run(config_dir: str | None = None) -> None:
    """Async entry point."""
    config = load_config(config_dir)
    setup_logging(config)

    logger = logging.getLogger(__name__)

    # Validate: at least one input mode must be configured
    imap_mode = bool(config.gmail_address and config.gmail_password)
    smtp_mode = config.smtp_listener_enabled

    if not imap_mode and not smtp_mode:
        logger.critical(
            "No input mode configured. Set Gmail credentials (IMAP mode) "
            "or enable smtp_listener (SMTP mode) in settings.yaml"
        )
        sys.exit(1)

    if imap_mode and not config.whitelisted_senders:
        logger.critical("IMAP mode requires whitelisted_senders in settings.yaml")
        sys.exit(1)

    if smtp_mode and not config.smtp_listener_token:
        logger.critical("SMTP listener mode requires smtp_listener.token in settings.yaml")
        sys.exit(1)

    daemon = EmailAgentDaemon(config)

    try:
        await daemon.run()
    except KeyboardInterrupt:
        pass
    finally:
        await daemon.shutdown()


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Email Agent - LLM-powered email command daemon")
    parser.add_argument(
        "--config",
        default=None,
        help="Path to config directory (default: ./config)",
    )
    args = parser.parse_args()

    print_banner()
    try:
        asyncio.run(_run(args.config))
    except KeyboardInterrupt:
        sys.exit(0)
