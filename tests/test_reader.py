"""Tests for email reader (IMAP parsing)."""
import email
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from unittest.mock import MagicMock, patch

import pytest

from email_agent.email.reader import EmailReader, IncomingEmail


def _make_simple_email(body="test body", sender="user@test.com", subject="Test"):
    """Create a raw email bytes for testing."""
    msg = MIMEText(body)
    msg["From"] = sender
    msg["To"] = "agent@test.com"
    msg["Subject"] = subject
    msg["Message-ID"] = "<test-123@test.com>"
    msg["Date"] = "Sat, 07 Feb 2026 12:00:00 -0500"
    return msg.as_bytes()


def _make_multipart_email(text_body="plain text", html_body="<b>html</b>"):
    """Create a multipart email with text and HTML."""
    msg = MIMEMultipart("alternative")
    msg["From"] = "user@test.com"
    msg["To"] = "agent@test.com"
    msg["Subject"] = "Multipart Test"
    msg["Message-ID"] = "<test-456@test.com>"
    msg["Date"] = "Sat, 07 Feb 2026 12:00:00 -0500"
    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))
    return msg.as_bytes()


class TestEmailParsing:
    def test_simple_email_parsing(self):
        """Test that we can parse a simple text email."""
        raw = _make_simple_email("Check disk usage please")
        msg = email.message_from_bytes(raw)
        assert msg["From"] == "user@test.com"
        assert msg["Subject"] == "Test"
        payload = msg.get_payload(decode=True)
        assert b"Check disk usage" in payload

    def test_multipart_email_parsing(self):
        """Test that multipart emails extract text/plain correctly."""
        raw = _make_multipart_email("plain body", "<b>html body</b>")
        msg = email.message_from_bytes(raw)
        assert msg.is_multipart()

        text_body = None
        html_body = None
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                text_body = part.get_payload(decode=True).decode()
            elif part.get_content_type() == "text/html":
                html_body = part.get_payload(decode=True).decode()

        assert text_body == "plain body"
        assert html_body == "<b>html body</b>"
