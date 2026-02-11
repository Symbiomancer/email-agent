# 2026-02-07: Initial Build

## What
Email-agent v0.1.0 - LLM-powered email daemon for remote server administration.

## Features
- Gmail IMAP polling daemon with systemd service support
- DeepSeek v3.2 via OpenRouter for natural language interpretation
- 27 tools across 9 categories (system, files, git, services, process, network, docker, packages, scripts)
- Two-layer security: sender whitelist + passphrase authentication
- Path sandboxing, output sanitization, execution timeouts
- Threaded email replies with monospace HTML formatting
- Exponential backoff IMAP reconnection
- Configurable via YAML + environment variables

## Architecture
Custom async agent loop (no frameworks). IMAP polling -> security gates -> LLM interpretation -> tool dispatch -> SMTP reply. All subprocess calls use exec() (no shell=True).

## Patterns Reused
- LLM provider from job-application-agent (OpenRouter + model shortcuts)
- IMAP reading pattern from kimi_skills.py
- SMTP sending pattern from email_service MCP server
