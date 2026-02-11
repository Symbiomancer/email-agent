# Working Log

## 2026-02-07

- **16:58 EST** - Project initialized: empty directory, began planning
- **17:05 EST** - Plan approved: email daemon with DeepSeek v3.2, 27 tools, whitelisted senders, passphrase auth, systemd service
- **17:10 EST** - Created project skeleton: pyproject.toml, .gitignore, config/, scripts/, __init__.py files
- **17:12 EST** - Implemented config.py (YAML loader with typed dataclass) and ported LLM provider from job-application-agent
- **17:15 EST** - Implemented toolkit registry + system tools (5 tools: system_status, uptime, memory, disk, cpu_info)
- **17:18 EST** - Implemented safety.py with passphrase auth (constant-time comparison), sender whitelist, path sandboxing, output sanitization
- **17:20 EST** - Implemented interpreter.py (DeepSeek prompt + JSON parsing), email reader (IMAP), email sender (SMTP)
- **17:22 EST** - Implemented daemon.py (core poll loop) and main.py entry point with signal handling
- **17:25 EST** - Implemented all remaining toolkit modules: files, git, services, process, network, docker, packages, custom_scripts
- **17:28 EST** - Created systemd service unit file, test suite (42 tests), README, feature log
- **17:30 EST** - All 42 tests passing, git repo initialized

## 2026-02-08

- **15:45 EST** - Configured credentials: Gmail app pw, passphrase, OpenRouter API key, whitelisted sender
- **15:50 EST** - Added structured email format: subject must contain [COMMAND: EMAIL], body requires passphrase:/command: fields (4 security gates total)
- **18:35 EST** - Debugged IMAP polling: inbox has 120K unread emails, daemon was stuck fetching all of them
- **18:45 EST** - Fixed Ctrl+C handling: removed signal handler trapping, let KeyboardInterrupt propagate naturally
- **18:55 EST** - Moved all filtering to IMAP server-side: UNSEEN + FROM whitelist + SUBJECT "[COMMAND: EMAIL]". Eliminated baseline UID approach entirely. 56 tests passing
- **19:00 EST** - First successful end-to-end run: email sent, DeepSeek interpreted, tool executed, reply received
- **19:15 EST** - Removed personal info from source: interpreter uses Path.home() at runtime, placeholders in systemd/README
- **19:25 EST** - Split settings.yaml into .example (tracked) + .yaml (gitignored). Restored working config. Ready for GitHub
- **19:41 EST** - Fixed daemon eating its own replies: reply subjects now use [RESPONSE] instead of [COMMAND: EMAIL], so IMAP search ignores them
- **19:50 EST** - Implemented SMTP listener mode: aiosmtpd on custom domain, token-based auth via recipient address, direct MX delivery for replies. Dual-mode daemon with asyncio.gather. 69 tests passing
- **20:15 EST** - Tested SMTP listener locally: token auth works, command pipeline works. Outbound port 25 blocked by ISP — can't do direct MX delivery from home
- **20:20 EST** - Pivoted to domain mail forwarding -> Gmail. Added direct_addresses config, IMAP search for TO direct addresses, body-as-command path bypassing 4 security gates. 69 tests passing
