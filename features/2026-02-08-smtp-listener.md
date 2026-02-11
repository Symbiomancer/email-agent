# SMTP Listener Mode - Direct Email via Custom Domain

**Date:** 2026-02-08

## Summary

Added a second input mode: direct SMTP reception on a custom domain. Emails sent to
`<token>@yourdomain.com` are authenticated by the recipient address itself (no passphrase,
no subject tags). Runs concurrently with existing IMAP/Gmail mode.

## Changes

### New Files
- `email_agent/email/smtp_listener.py` - aiosmtpd handler with token auth at SMTP protocol level
- `email_agent/email/direct_sender.py` - Direct MX delivery for replies (no Gmail relay)
- `tests/test_smtp_listener.py` - Token validation, body extraction, queue integration tests
- `tests/test_direct_sender.py` - MX resolution, message construction tests

### Modified Files
- `email_agent/daemon.py` - Refactored for dual mode: extracted `_process_command` shared pipeline, added `_run_smtp_listener` loop, `run()` uses `asyncio.gather`
- `email_agent/config.py` - Added `smtp_listener_*` fields to EmailAgentConfig
- `email_agent/main.py` - Relaxed validation: Gmail not required if SMTP listener enabled
- `pyproject.toml` - Added `aiosmtpd>=1.4.0`, `dnspython>=2.4.0`
- `config/settings.yaml.example` - Added smtp_listener section
- `systemd/email-agent.service` - Documented iptables redirect for port 25

## Architecture

```
IMAP mode (Gmail):     IMAP poll -> 4 security gates -> _process_command -> Gmail SMTP reply
SMTP mode (custom):    aiosmtpd -> token auth -> queue -> _process_command -> direct MX reply
```

Both paths share the same interpreter -> tool dispatch -> sanitize -> reply pipeline.

## DNS Requirements

- A record: `mail.yourdomain.com` -> server IP
- MX record: `yourdomain.com` -> `mail.yourdomain.com`
- SPF TXT: `v=spf1 ip4:<server-ip> -all`

## Security Model

- SMTP mode: token in recipient address (constant-time comparison in `handle_RCPT`)
- Token validated before email body is even transferred (550 rejection at RCPT stage)
- No sender whitelist needed (token IS the auth)
