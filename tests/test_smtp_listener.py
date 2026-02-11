"""Tests for SMTP listener handler."""
import asyncio
import email
import pytest
from unittest.mock import MagicMock

from email_agent.email.smtp_listener import SmtpListenerHandler, _extract_body


class TestTokenValidation:
    """Tests for handle_RCPT token validation."""

    @pytest.fixture
    def handler(self):
        queue = asyncio.Queue()
        return SmtpListenerHandler(token="mytoken123", domain="example.com", queue=queue)

    async def test_valid_token_accepted(self, handler):
        server = MagicMock()
        session = MagicMock()
        envelope = MagicMock()
        envelope.rcpt_tos = []
        result = await handler.handle_RCPT(
            server, session, envelope, "mytoken123@example.com", []
        )
        assert result == "250 OK"
        assert "mytoken123@example.com" in envelope.rcpt_tos

    async def test_wrong_token_rejected(self, handler):
        server = MagicMock()
        session = MagicMock()
        session.peer = ("127.0.0.1", 12345)
        envelope = MagicMock()
        envelope.rcpt_tos = []
        result = await handler.handle_RCPT(
            server, session, envelope, "wrongtoken@example.com", []
        )
        assert "550" in result

    async def test_wrong_domain_rejected(self, handler):
        server = MagicMock()
        session = MagicMock()
        envelope = MagicMock()
        result = await handler.handle_RCPT(
            server, session, envelope, "mytoken123@otherdomain.com", []
        )
        assert "550" in result

    async def test_no_at_sign_rejected(self, handler):
        server = MagicMock()
        session = MagicMock()
        envelope = MagicMock()
        result = await handler.handle_RCPT(
            server, session, envelope, "invalidaddress", []
        )
        assert "550" in result

    async def test_token_case_insensitive(self, handler):
        server = MagicMock()
        session = MagicMock()
        envelope = MagicMock()
        envelope.rcpt_tos = []
        result = await handler.handle_RCPT(
            server, session, envelope, "MYTOKEN123@EXAMPLE.COM", []
        )
        assert result == "250 OK"


class TestHandleData:
    """Tests for handle_DATA message parsing."""

    async def test_plain_text_email(self):
        queue = asyncio.Queue()
        handler = SmtpListenerHandler(token="test", domain="test.com", queue=queue)

        server = MagicMock()
        session = MagicMock()
        envelope = MagicMock()
        envelope.mail_from = "user@example.com"
        envelope.content = (
            b"From: user@example.com\r\n"
            b"Subject: check disk\r\n"
            b"Message-ID: <test123@example.com>\r\n"
            b"\r\n"
            b"what's the disk usage?"
        )

        result = await handler.handle_DATA(server, session, envelope)
        assert result == "250 Message accepted"
        assert not queue.empty()

        msg = await queue.get()
        assert msg.body_text == "what's the disk usage?"
        assert msg.sender == "user@example.com"
        assert msg.subject == "check disk"

    async def test_multipart_email(self):
        queue = asyncio.Queue()
        handler = SmtpListenerHandler(token="test", domain="test.com", queue=queue)

        # Build a multipart message
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        msg = MIMEMultipart("alternative")
        msg["From"] = "user@example.com"
        msg["Subject"] = "test"
        msg["Message-ID"] = "<test@example.com>"
        msg.attach(MIMEText("show memory usage", "plain"))
        msg.attach(MIMEText("<b>show memory usage</b>", "html"))

        server = MagicMock()
        session = MagicMock()
        envelope = MagicMock()
        envelope.mail_from = "user@example.com"
        envelope.content = msg.as_bytes()

        await handler.handle_DATA(server, session, envelope)
        incoming = await queue.get()
        assert incoming.body_text == "show memory usage"


class TestBodyExtraction:
    """Tests for the _extract_body helper."""

    def test_plain_text(self):
        msg = email.message_from_string("Content-Type: text/plain\n\nhello world")
        text, html = _extract_body(msg)
        assert text == "hello world"
        assert html is None

    def test_empty_body(self):
        msg = email.message_from_string("Content-Type: text/plain\n\n")
        text, html = _extract_body(msg)
        assert text == ""
