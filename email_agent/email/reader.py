"""IMAP inbox monitor - polls Gmail for new emails."""
import asyncio
import email
import imaplib
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Optional

from ..safety import COMMAND_SUBJECT_TAG

logger = logging.getLogger(__name__)


@dataclass
class IncomingEmail:
    """Parsed incoming email."""
    message_id: str
    uid: str
    sender: str
    to: str
    subject: str
    body_text: str
    body_html: Optional[str]
    received_at: datetime


class EmailReader:
    """Monitors a Gmail inbox via IMAP for new (UNSEEN) emails."""

    def __init__(
        self,
        address: str,
        password: str,
        imap_server: str = "imap.gmail.com",
        whitelisted_senders: list[str] | None = None,
        direct_addresses: list[str] | None = None,
    ) -> None:
        self._address = address
        self._password = password
        self._imap_server = imap_server
        self._whitelisted_senders = whitelisted_senders or []
        self._direct_addresses = direct_addresses or []
        self._conn: Optional[imaplib.IMAP4_SSL] = None

    async def connect(self) -> None:
        """Establish IMAP connection."""
        def _connect():
            conn = imaplib.IMAP4_SSL(self._imap_server)
            conn.login(self._address, self._password)
            conn.select("INBOX")
            return conn

        self._conn = await asyncio.to_thread(_connect)
        logger.info(f"Connected to IMAP: {self._imap_server} as {self._address}")

    async def disconnect(self) -> None:
        """Close IMAP connection."""
        if self._conn:
            try:
                await asyncio.to_thread(self._conn.logout)
            except Exception:
                pass
            self._conn = None
            logger.info("Disconnected from IMAP")

    async def poll_new_emails(self) -> list[IncomingEmail]:
        """Fetch UNSEEN command emails from whitelisted senders."""
        if self._conn is None:
            raise RuntimeError("Not connected to IMAP")

        def _fetch():
            self._conn.select("INBOX")

            uid_set = set()

            # Search 1: Standard mode — UNSEEN + FROM whitelist + SUBJECT tag
            if self._whitelisted_senders:
                if len(self._whitelisted_senders) == 1:
                    from_filter = f'FROM "{self._whitelisted_senders[0]}"'
                else:
                    parts = [f'FROM "{s}"' for s in self._whitelisted_senders]
                    from_filter = parts[0]
                    for part in parts[1:]:
                        from_filter = f"OR {from_filter} {part}"
                search_criteria = f'(UNSEEN {from_filter} SUBJECT "{COMMAND_SUBJECT_TAG}")'
            else:
                search_criteria = f'(UNSEEN SUBJECT "{COMMAND_SUBJECT_TAG}")'

            _, data = self._conn.uid("SEARCH", None, search_criteria)
            uid_set.update(data[0].split())

            # Search 2: Direct address mode — UNSEEN + TO <direct_address>
            for addr in self._direct_addresses:
                _, data = self._conn.uid("SEARCH", None, f'(UNSEEN TO "{addr}")')
                uid_set.update(data[0].split())

            # Remove empty bytes from set
            uids = [u for u in uid_set if u]

            if uids:
                logger.info(f"IMAP poll: {len(uids)} command email(s) found")

            results = []
            for uid in uids:
                _, msg_data = self._conn.uid("FETCH", uid, "(RFC822)")
                if msg_data[0] is None:
                    continue

                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)

                # Extract body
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

                # Parse date
                date_str = msg.get("Date", "")
                try:
                    received_at = parsedate_to_datetime(date_str)
                except Exception:
                    received_at = datetime.now(timezone.utc)

                results.append(IncomingEmail(
                    message_id=msg.get("Message-ID", ""),
                    uid=uid.decode(),
                    sender=msg.get("From", ""),
                    to=msg.get("To", ""),
                    subject=msg.get("Subject", "(no subject)"),
                    body_text=body_text,
                    body_html=body_html,
                    received_at=received_at,
                ))

            return results

        try:
            return await asyncio.to_thread(_fetch)
        except (imaplib.IMAP4.abort, imaplib.IMAP4.error, OSError) as e:
            logger.error(f"IMAP fetch error: {e}")
            self._conn = None
            raise

    async def mark_as_seen(self, uid: str) -> None:
        """Mark an email as seen by UID."""
        if self._conn is None:
            raise RuntimeError("Not connected to IMAP")

        def _mark():
            self._conn.uid("STORE", uid.encode() if isinstance(uid, str) else uid, "+FLAGS", "\\Seen")

        await asyncio.to_thread(_mark)
        logger.debug(f"Marked UID {uid} as seen")
