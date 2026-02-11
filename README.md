# email-agent

An LLM-powered email daemon that lets you control your Linux server by sending emails. Natural language in, structured command output back.

Uses DeepSeek v3.2 via OpenRouter to interpret requests and map them to a safe, defined toolkit of 27 system operations.

## How It Works

Two input modes, both feeding into the same LLM interpretation pipeline:

### Mode 1: Gmail (IMAP)

```
Email In (IMAP) → Sender Whitelist → Subject Tag → Body Parse → Passphrase → LLM → Tool → Email Reply
```

1. Daemon polls your Gmail inbox via IMAP for new (unread) emails
2. **Gate 1**: Checks the sender against a configurable whitelist
3. **Gate 2**: Verifies the subject contains `[COMMAND: EMAIL]`
4. **Gate 3**: Parses the structured body format (`passphrase:` / `command:` fields)
5. **Gate 4**: Verifies the passphrase (constant-time comparison)
6. Sends the command to DeepSeek v3.2 to select the appropriate tool
7. Executes the tool and captures output
8. Replies via email with the formatted results

### Mode 2: Custom Domain (SMTP)

```
Email to <token>@yourdomain.com → Token Auth → LLM → Tool → Direct MX Reply
```

1. Built-in SMTP server (aiosmtpd) receives incoming mail
2. Recipient address acts as authentication — the local part must match a configured token
3. Email body is the command (no structured format needed)
4. Replies delivered directly to sender's mail server via MX lookup

Both modes can run simultaneously.

## Quick Start

### Prerequisites
- Python 3.11+
- Gmail account with [App Password](https://support.google.com/accounts/answer/185833) enabled
- [OpenRouter API key](https://openrouter.ai/keys) (free tier works with DeepSeek)

### Installation

```bash
git clone https://github.com/Symbiomancer/email-agent
cd email-agent
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

### Configuration

```bash
# Store Gmail app password (not your real password)
echo "your-app-password" > ~/.gmail_pw && chmod 600 ~/.gmail_pw

# Store authentication passphrase (include this in your emails)
echo "your-secret-phrase" > ~/.email_agent_secret && chmod 600 ~/.email_agent_secret

# Set up credentials
cp config/credentials.env.example config/credentials.env
# Edit credentials.env with your OpenRouter API key

# Copy and edit settings
cp config/settings.yaml.example config/settings.yaml
#   - Set your Gmail address
#   - Add whitelisted sender addresses
#   - Customize enabled tools, allowed paths, etc.
```

### Run

```bash
# Foreground (for testing)
python -m email_agent

# As a systemd service (for production)
sudo cp systemd/email-agent.service /etc/systemd/system/
sudo systemctl enable --now email-agent

# Check logs
journalctl -u email-agent -f
```

## Available Tools (27)

### System
| Tool | Description |
|------|-------------|
| `system_status` | Full system overview: uptime, memory, disk, CPU |
| `uptime` | System uptime and load averages |
| `memory` | Detailed memory usage |
| `disk` | Disk usage for all filesystems |
| `cpu_info` | CPU model, cores, and load |

### Files (read-only, sandboxed)
| Tool | Description |
|------|-------------|
| `list_directory` | List files in a directory |
| `read_file` | Read file contents (with line limit) |
| `find_files` | Search for files by name pattern |
| `file_info` | File metadata (size, permissions) |

### Git
| Tool | Description |
|------|-------------|
| `git_status` | Repository status |
| `git_log` | Recent commits |
| `git_diff` | Uncommitted changes |
| `git_branch` | List all branches |
| `git_pull` | Pull latest changes |

### Services
| Tool | Description |
|------|-------------|
| `service_status` | Status of a systemd service |
| `service_list` | List running services |
| `journal` | Recent log entries for a service |

### Process
| Tool | Description |
|------|-------------|
| `process_list` | Top processes by CPU/memory |
| `process_tree` | Process tree |

### Network
| Tool | Description |
|------|-------------|
| `network_info` | IP addresses and interfaces |
| `listening_ports` | Listening ports and services |
| `ping` | Ping a host |
| `dns_lookup` | DNS resolution |

### Docker
| Tool | Description |
|------|-------------|
| `docker_ps` | List containers |
| `docker_logs` | Container logs |
| `docker_stats` | Container resource usage |

### Packages
| Tool | Description |
|------|-------------|
| `pip_list` | Installed Python packages |
| `apt_list` | Installed apt packages |

### Custom Scripts
| Tool | Description |
|------|-------------|
| `run_script` | Execute a script from scripts/ |
| `list_scripts` | List available scripts |

## Example Usage

Send an email to your configured Gmail address:

**Subject:** `[COMMAND: EMAIL] check disk`

**Body:**
```
passphrase: your-secret-passphrase-here
command: what's the disk usage?
```

Reply arrives in ~30 seconds:

```
Command: disk
Reasoning: User wants disk space info
============================================================

Filesystem      Size  Used Avail Use% Mounted on
/dev/sda1       458G  234G  201G  54% /
tmpfs           7.8G   42M  7.8G   1% /dev/shm
```

More example commands:
- `command: show me the git log for email-agent`
- `command: what containers are running?`
- `command: is the nginx service up?`
- `command: list files in /var/log`
- `command: run the backup script`
- `command: what can you do?`

## Security

### Gmail Mode (IMAP)
- **Sender whitelist**: Only processes emails from configured addresses
- **Subject tag required**: Email subject must contain `[COMMAND: EMAIL]`
- **Structured body format**: Body must use `passphrase:` / `command:` fields - freeform text is rejected
- **Passphrase authentication**: Passphrase field verified via constant-time comparison (stored in `~/.email_agent_secret`)

### Custom Domain Mode (SMTP)
- **Token authentication**: Recipient address contains a secret token validated at the SMTP protocol level
- **Early rejection**: Invalid tokens are rejected with `550` before the email body is even transferred

### Both Modes
- **Defined toolkit**: No arbitrary shell execution - LLM selects from 27 fixed operations
- **Path sandboxing**: File browsing restricted to configured directories with symlink resolution
- **No shell interpolation**: All commands use `exec()`, never `shell=True`
- **Output sanitization**: ANSI stripping, credential redaction, size truncation
- **Execution timeouts**: Per-tool timeout (default 30s) with process kill
- **Credentials isolated**: Passwords, API keys, and tokens stored outside the repo

## Architecture

```
email_agent/
├── main.py          # Entry point, CLI, logging setup
├── daemon.py        # Dual-mode daemon (IMAP poll + SMTP listener)
├── config.py        # YAML config loader
├── interpreter.py   # LLM prompt + JSON response parsing
├── safety.py        # Whitelist, passphrase, path sandbox, output sanitization
├── llm/             # OpenRouter provider (DeepSeek v3.2)
├── email/
│   ├── reader.py        # IMAP polling (Gmail mode)
│   ├── sender.py        # SMTP replies via Gmail
│   ├── smtp_listener.py # aiosmtpd receiver (custom domain mode)
│   └── direct_sender.py # Direct MX delivery (custom domain replies)
└── toolkit/         # 27 tools across 9 categories
```

## Development

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

## License

MIT
