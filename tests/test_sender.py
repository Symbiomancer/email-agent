"""Tests for email sender (SMTP reply construction)."""
import pytest
from email.mime.multipart import MIMEMultipart
from unittest.mock import patch, MagicMock

from email_agent.email.sender import EmailSender


class TestEmailConstruction:
    @pytest.mark.asyncio
    async def test_reply_has_threading_headers(self):
        """Test that replies set In-Reply-To and References."""
        sender = EmailSender("test@gmail.com", "password")
        captured_msg = None

        def mock_send(self_smtp, msg):
            nonlocal captured_msg
            captured_msg = msg

        with patch("smtplib.SMTP") as mock_smtp:
            instance = mock_smtp.return_value.__enter__.return_value
            instance.send_message = lambda msg: mock_send(instance, msg)

            await sender.send_reply(
                to="user@test.com",
                subject="Re: Test",
                body_text="output here",
                in_reply_to="<original-123@test.com>",
            )

        assert captured_msg is not None
        assert captured_msg["In-Reply-To"] == "<original-123@test.com>"
        assert captured_msg["References"] == "<original-123@test.com>"

    @pytest.mark.asyncio
    async def test_reply_has_html(self):
        """Test that HTML version is included with monospace formatting."""
        sender = EmailSender("test@gmail.com", "password")
        captured_msg = None

        def mock_send(self_smtp, msg):
            nonlocal captured_msg
            captured_msg = msg

        with patch("smtplib.SMTP") as mock_smtp:
            instance = mock_smtp.return_value.__enter__.return_value
            instance.send_message = lambda msg: mock_send(instance, msg)

            await sender.send_reply(
                to="user@test.com",
                subject="Re: Test",
                body_text="df -h output",
                include_html=True,
            )

        assert captured_msg is not None
        payloads = captured_msg.get_payload()
        assert len(payloads) == 2  # text + html
        html_part = payloads[1].get_payload()
        assert "monospace" in html_part
