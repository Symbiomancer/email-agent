"""SMTP email sender - replies to command emails with output."""
import asyncio
import html
import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)


class EmailSender:
    """Sends email replies via SMTP (Gmail)."""

    def __init__(
        self,
        address: str,
        password: str,
        smtp_server: str = "smtp.gmail.com",
        smtp_port: int = 587,
    ) -> None:
        self._address = address
        self._password = password
        self._smtp_server = smtp_server
        self._smtp_port = smtp_port

    async def send_reply(
        self,
        to: str,
        subject: str,
        body_text: str,
        in_reply_to: str = "",
        include_html: bool = True,
    ) -> bool:
        """
        Send an email reply with command output.

        Sets In-Reply-To and References headers for proper threading.
        """
        def _send():
            msg = MIMEMultipart("alternative")
            msg["From"] = self._address
            msg["To"] = to
            msg["Subject"] = subject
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

            with smtplib.SMTP(self._smtp_server, self._smtp_port) as server:
                server.starttls()
                server.login(self._address, self._password)
                server.send_message(msg)

        try:
            await asyncio.to_thread(_send)
            logger.info(f"Reply sent to {to}: {subject}")
            return True
        except Exception as e:
            logger.error(f"Failed to send reply to {to}: {e}", exc_info=True)
            return False
