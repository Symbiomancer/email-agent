"""SMTP listener - receives emails via aiosmtpd with token-based auth."""
import asyncio
import email
import hmac
import logging
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from aiosmtpd.smtp import SMTP as SMTPServer

from .reader import IncomingEmail

logger = logging.getLogger(__name__)


def _extract_body(msg: email.message.Message) -> tuple[str, str | None]:
    """Extract plain text and HTML body from an email message."""
    body_text = ""
    body_html = None
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            if content_type == "text/plain" and not body_text:
                payload = part.get_payload(decode=True)
                if payload:
                    body_text = payload.decode(errors="replace")
            elif content_type == "text/html" and body_html is None:
                payload = part.get_payload(decode=True)
                if payload:
                    body_html = payload.decode(errors="replace")
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            body_text = payload.decode(errors="replace")
    return body_text, body_html


class SmtpListenerHandler:
    """aiosmtpd handler that validates recipient token and queues messages."""

    def __init__(self, token: str, domain: str, queue: asyncio.Queue) -> None:
        self._token = token.lower()
        self._domain = domain.lower()
        self._queue = queue

    async def handle_RCPT(self, server, session, envelope, address, rcpt_options):
        """Validate the recipient address token before accepting mail."""
        # Extract local part from recipient (e.g., "mytoken" from "mytoken@example.com")
        if "@" not in address:
            return "550 Invalid address"

        local_part, domain = address.rsplit("@", 1)

        # Validate domain
        if domain.lower() != self._domain:
            return f"550 Not accepting mail for {domain}"

        # Validate token (constant-time comparison)
        if not hmac.compare_digest(local_part.lower().encode(), self._token.encode()):
            logger.warning(f"SMTP rejected: bad token from {session.peer}")
            return "550 No such user"

        envelope.rcpt_tos.append(address)
        return "250 OK"

    async def handle_DATA(self, server, session, envelope):
        """Parse the accepted email and queue it for processing."""
        try:
            msg = email.message_from_bytes(envelope.content)
            body_text, body_html = _extract_body(msg)

            # Parse date
            date_str = msg.get("Date", "")
            try:
                received_at = parsedate_to_datetime(date_str)
            except Exception:
                received_at = datetime.now(timezone.utc)

            incoming = IncomingEmail(
                message_id=msg.get("Message-ID", ""),
                uid="",  # No UID in SMTP mode
                sender=msg.get("From", envelope.mail_from),
                to=msg.get("To", ""),
                subject=msg.get("Subject", "(no subject)"),
                body_text=body_text,
                body_html=body_html,
                received_at=received_at,
            )

            await self._queue.put(incoming)
            logger.info(f"SMTP received command from {incoming.sender}: {incoming.subject}")
            return "250 Message accepted"

        except Exception as e:
            logger.error(f"SMTP DATA handling error: {e}", exc_info=True)
            return "451 Internal error"


async def start_smtp_listener(
    handler: SmtpListenerHandler,
    hostname: str = "0.0.0.0",
    port: int = 2525,
) -> asyncio.AbstractServer:
    """Start the aiosmtpd SMTP server on the current event loop."""
    loop = asyncio.get_running_loop()
    server = await loop.create_server(
        lambda: SMTPServer(handler),
        host=hostname,
        port=port,
    )
    logger.info(f"SMTP listener started on {hostname}:{port}")
    return server
