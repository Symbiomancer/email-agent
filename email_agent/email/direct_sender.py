"""Direct SMTP sender - delivers replies via MX lookup (no relay)."""
import asyncio
import html
import logging
import smtplib
import uuid
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate, parseaddr

import dns.resolver

logger = logging.getLogger(__name__)


def _resolve_mx(domain: str) -> str:
    """Resolve the lowest-preference MX host for a domain."""
    answers = dns.resolver.resolve(domain, "MX")
    # Sort by preference (lowest = highest priority)
    mx_records = sorted(answers, key=lambda r: r.preference)
    # Return the exchange hostname (strip trailing dot)
    return str(mx_records[0].exchange).rstrip(".")


class DirectSender:
    """Sends email replies directly to the recipient's MX server."""

    def __init__(self, from_address: str, domain: str) -> None:
        self._from_address = from_address
        self._domain = domain

    async def send_reply(
        self,
        to: str,
        subject: str,
        body_text: str,
        in_reply_to: str = "",
        include_html: bool = True,
    ) -> bool:
        """
        Send an email reply by delivering directly to the recipient's MX.

        Same interface as EmailSender.send_reply for polymorphic use.
        """
        def _send():
            msg = MIMEMultipart("alternative")
            msg["From"] = self._from_address
            msg["To"] = to
            msg["Subject"] = subject
            msg["Date"] = formatdate(localtime=True)
            msg["Message-ID"] = f"<{uuid.uuid4()}@{self._domain}>"
            if in_reply_to:
                msg["In-Reply-To"] = in_reply_to
                msg["References"] = in_reply_to

            # Plain text version
            msg.attach(MIMEText(body_text, "plain"))

            # HTML version with monospace formatting
            if include_html:
                escaped = html.escape(body_text)
                html_body = (
                    '<div style="font-family: monospace; white-space: pre-wrap; '
                    'background: #1e1e1e; color: #d4d4d4; padding: 16px; '
                    'border-radius: 8px; font-size: 13px;">'
                    f"{escaped}</div>"
                )
                msg.attach(MIMEText(html_body, "html"))

            # Resolve recipient's MX
            _, recipient_addr = parseaddr(to)
            recipient_domain = recipient_addr.split("@")[1]
            mx_host = _resolve_mx(recipient_domain)
            logger.info(f"Resolved MX for {recipient_domain}: {mx_host}")

            # Deliver directly to MX server (server-to-server, no auth)
            with smtplib.SMTP(mx_host, 25, timeout=30) as server:
                server.ehlo(self._domain)
                # Try STARTTLS if the server supports it
                if server.has_extn("STARTTLS"):
                    server.starttls()
                    server.ehlo(self._domain)
                server.send_message(msg)

        try:
            await asyncio.to_thread(_send)
            logger.info(f"Direct reply sent to {to}: {subject}")
            return True
        except Exception as e:
            logger.error(f"Failed to send direct reply to {to}: {e}", exc_info=True)
            return False
