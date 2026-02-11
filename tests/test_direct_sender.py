"""Tests for direct SMTP sender."""
import pytest
from unittest.mock import patch, MagicMock

from email_agent.email.direct_sender import DirectSender, _resolve_mx


class TestMxResolution:
    """Tests for MX record resolution."""

    def test_resolve_mx(self):
        mock_answer = MagicMock()
        mock_answer.preference = 10
        mock_answer.exchange = "mx.example.com."

        with patch("email_agent.email.direct_sender.dns.resolver.resolve") as mock_resolve:
            mock_resolve.return_value = [mock_answer]
            result = _resolve_mx("example.com")
            assert result == "mx.example.com"
            mock_resolve.assert_called_once_with("example.com", "MX")

    def test_resolve_mx_picks_lowest_preference(self):
        mx1 = MagicMock()
        mx1.preference = 20
        mx1.exchange = "backup.example.com."

        mx2 = MagicMock()
        mx2.preference = 5
        mx2.exchange = "primary.example.com."

        with patch("email_agent.email.direct_sender.dns.resolver.resolve") as mock_resolve:
            mock_resolve.return_value = [mx1, mx2]
            result = _resolve_mx("example.com")
            assert result == "primary.example.com"


class TestDirectSender:
    """Tests for DirectSender message construction."""

    async def test_send_reply_constructs_message(self):
        sender = DirectSender(from_address="agent@example.com", domain="example.com")

        with patch("email_agent.email.direct_sender.asyncio.to_thread") as mock_thread:
            mock_thread.return_value = None
            result = await sender.send_reply(
                to="user@example.com",
                subject="Re: test",
                body_text="disk usage: 50%",
                in_reply_to="<orig@example.com>",
            )
            assert result is True
            mock_thread.assert_called_once()

    async def test_send_reply_handles_failure(self):
        sender = DirectSender(from_address="agent@example.com", domain="example.com")

        with patch("email_agent.email.direct_sender.asyncio.to_thread") as mock_thread:
            mock_thread.side_effect = Exception("Connection refused")
            result = await sender.send_reply(
                to="user@example.com",
                subject="Re: test",
                body_text="output",
            )
            assert result is False
