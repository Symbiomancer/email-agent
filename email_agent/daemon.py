"""Core daemon - dual mode: IMAP polling (Gmail) + SMTP listener (custom domain)."""
import asyncio
import logging
from typing import Callable, Awaitable

from .config import EmailAgentConfig
from .email.reader import EmailReader
from .email.sender import EmailSender
from .email.direct_sender import DirectSender
from .email.smtp_listener import SmtpListenerHandler, start_smtp_listener
from .interpreter import EmailInterpreter
from .llm import get_provider
from .safety import (
    COMMAND_SUBJECT_TAG,
    RESPONSE_SUBJECT_TAG,
    extract_email_address,
    has_command_subject,
    is_sender_whitelisted,
    load_passphrase,
    parse_command_body,
    sanitize_output,
    verify_passphrase,
)
from .toolkit.registry import ToolRegistry

# Import all toolkit modules for registration
from .toolkit import system as toolkit_system
from .toolkit import files as toolkit_files
from .toolkit import git as toolkit_git
from .toolkit import services as toolkit_services
from .toolkit import process as toolkit_process
from .toolkit import network as toolkit_network
from .toolkit import docker as toolkit_docker
from .toolkit import packages as toolkit_packages
from .toolkit import custom_scripts as toolkit_custom_scripts

logger = logging.getLogger(__name__)

# Type alias for reply functions used by _process_command
ReplyFunc = Callable[[str, str], Awaitable[bool]]


class EmailAgentDaemon:
    """Main daemon: IMAP poll + SMTP listener -> interpret -> execute -> reply."""

    def __init__(self, config: EmailAgentConfig) -> None:
        self.config = config
        self.llm = get_provider(model=config.llm_model)
        self.registry = ToolRegistry()
        self.interpreter = EmailInterpreter(self.llm, self.registry)
        self.passphrase = load_passphrase()
        self.running = False

        # IMAP mode (Gmail)
        self._imap_enabled = bool(config.gmail_address and config.gmail_password)
        if self._imap_enabled:
            self.reader = EmailReader(
                address=config.gmail_address,
                password=config.gmail_password,
                imap_server=config.imap_server,
                whitelisted_senders=config.whitelisted_senders,
                direct_addresses=config.direct_addresses,
            )
            self.sender = EmailSender(
                address=config.gmail_address,
                password=config.gmail_password,
                smtp_server=config.smtp_server,
                smtp_port=config.smtp_port,
            )

        # SMTP listener mode (custom domain)
        self._smtp_enabled = config.smtp_listener_enabled
        if self._smtp_enabled:
            self._smtp_queue: asyncio.Queue = asyncio.Queue()
            self._smtp_handler = SmtpListenerHandler(
                token=config.smtp_listener_token,
                domain=config.smtp_listener_domain,
                queue=self._smtp_queue,
            )
            self.direct_sender = DirectSender(
                from_address=config.smtp_listener_from_address,
                domain=config.smtp_listener_domain,
            )

        self._register_tools()

    def _register_tools(self) -> None:
        """Register all toolkit modules."""
        toolkit_system.register(self.registry)
        toolkit_files.register(self.registry, self.config.allowed_browse_paths)
        toolkit_git.register(self.registry, self.config.allowed_browse_paths)
        toolkit_services.register(self.registry)
        toolkit_process.register(self.registry)
        toolkit_network.register(self.registry)
        toolkit_docker.register(self.registry)
        toolkit_packages.register(self.registry)
        toolkit_custom_scripts.register(self.registry, self.config.scripts_dir)
        logger.info(f"Registered {len(self.registry.list_tools())} tools")

    @staticmethod
    def _reply_subject(original_subject: str) -> str:
        """Build a reply subject that won't be picked up as a new command."""
        return "Re: " + original_subject.replace(COMMAND_SUBJECT_TAG, RESPONSE_SUBJECT_TAG)

    # ── Shared processing pipeline ──────────────────────────────────

    async def _process_command(
        self,
        sender: str,
        subject: str,
        command_text: str,
        reply_func: ReplyFunc,
    ) -> bool:
        """Shared pipeline: interpret -> execute -> sanitize -> reply.

        Args:
            reply_func: async callable(subject, body_text) -> bool
        """
        if not command_text.strip():
            await reply_func(
                self._reply_subject(subject),
                "Empty command.\n\n" + self.registry.get_help_text(),
            )
            return True

        logger.info(f"Processing command from {sender}: {command_text}")
        invocation = await self.interpreter.interpret(sender, subject, command_text)
        logger.info(f"Tool: {invocation.tool_name}, Reason: {invocation.reasoning}")

        if invocation.tool_name == "help":
            result = self.registry.get_help_text()
        else:
            result = await self.registry.execute(
                invocation.tool_name,
                invocation.arguments,
                timeout=self.config.execution_timeout_seconds,
            )

        result = sanitize_output(result, self.config.max_output_chars)
        reply_body = (
            f"Command: {invocation.tool_name}\n"
            f"Reasoning: {invocation.reasoning}\n"
            f"{'=' * 60}\n\n"
            f"{result}"
        )

        return await reply_func(self._reply_subject(subject), reply_body)

    # ── IMAP mode (Gmail) ───────────────────────────────────────────

    async def _reject(self, email_msg, reason: str, reply: bool = False) -> None:
        """Mark email as seen and optionally reply with rejection."""
        if reply:
            await self.sender.send_reply(
                to=email_msg.sender,
                subject=self._reply_subject(email_msg.subject),
                body_text=reason,
                in_reply_to=email_msg.message_id,
                include_html=self.config.include_html,
            )
        await self.reader.mark_as_seen(email_msg.uid)

    def _is_direct_address(self, email_msg) -> bool:
        """Check if the email was sent to a configured direct address."""
        if not self.config.direct_addresses:
            return False
        to_addr = extract_email_address(email_msg.to).lower()
        return to_addr in self.config.direct_addresses

    async def _handle_email(self, email_msg) -> None:
        """Process a single IMAP email through security gates + shared pipeline."""
        sender = email_msg.sender
        subject = email_msg.subject
        body = email_msg.body_text

        # Build reply function for IMAP mode (Gmail SMTP)
        async def gmail_reply(subj: str, body_text: str) -> bool:
            return await self.sender.send_reply(
                to=sender,
                subject=subj,
                body_text=body_text,
                in_reply_to=email_msg.message_id,
                include_html=self.config.include_html,
            )

        # Direct address mode: token in recipient IS the auth, body IS the command
        if self._is_direct_address(email_msg):
            command_text = body.strip()
            logger.info(f"Direct address command from {sender}: {command_text[:100]}")
            sent = await self._process_command(sender, subject, command_text, gmail_reply)
            if sent:
                await self.reader.mark_as_seen(email_msg.uid)
            return

        # ── Standard Gmail mode: 4 security gates ──

        # Security gate 1: sender whitelist
        if not is_sender_whitelisted(sender, self.config.whitelisted_senders):
            logger.warning(f"Rejected email from non-whitelisted sender: {sender}")
            await self._reject(email_msg, "")
            return

        # Security gate 2: subject must contain [COMMAND: EMAIL]
        if not has_command_subject(subject):
            logger.info(f"Ignoring email without [COMMAND: EMAIL] tag from {sender}: {subject}")
            await self.reader.mark_as_seen(email_msg.uid)
            return

        # Security gate 3: parse structured body format
        parsed = parse_command_body(body)
        if parsed is None:
            logger.warning(f"Rejected email from {sender}: invalid body format")
            await self._reject(
                email_msg,
                "Invalid email format. Expected:\n\n"
                "passphrase: <your passphrase>\n"
                "command: <your command>\n",
                reply=True,
            )
            return

        # Security gate 4: passphrase verification
        if self.passphrase:
            if not verify_passphrase(parsed.passphrase, self.passphrase):
                logger.warning(f"Rejected email from {sender}: invalid passphrase")
                await self._reject(email_msg, "Authentication failed. Invalid passphrase.", reply=True)
                return

        sent = await self._process_command(sender, subject, parsed.command, gmail_reply)

        if sent:
            await self.reader.mark_as_seen(email_msg.uid)
        else:
            logger.warning(f"Reply failed - email UID {email_msg.uid} left UNSEEN for retry")

    async def _run_imap_loop(self) -> None:
        """IMAP polling loop (existing Gmail mode)."""
        reconnect_attempts = 0

        logger.info("IMAP mode: ENABLED")
        logger.info(f"Whitelisted senders: {self.config.whitelisted_senders}")
        if self.config.direct_addresses:
            logger.info(f"Direct addresses: {self.config.direct_addresses}")
        logger.info(f"Poll interval: {self.config.poll_interval_seconds}s")

        while self.running:
            if self.reader._conn is None:
                try:
                    await self.reader.connect()
                    reconnect_attempts = 0
                except Exception as e:
                    reconnect_attempts += 1
                    if reconnect_attempts >= self.config.max_reconnect_attempts:
                        logger.critical(f"Max reconnect attempts reached: {e}")
                        break
                    delay = min(
                        self.config.reconnect_delay * (2 ** (reconnect_attempts - 1)),
                        300,
                    )
                    logger.error(f"IMAP connection failed (attempt {reconnect_attempts}): {e}")
                    logger.info(f"Retrying in {delay}s...")
                    await asyncio.sleep(delay)
                    continue

            try:
                emails = await self.reader.poll_new_emails()
                if emails:
                    logger.info(f"Found {len(emails)} new email(s)")
                for email_msg in emails:
                    try:
                        await self._handle_email(email_msg)
                    except Exception as e:
                        logger.error(f"Error handling email {email_msg.uid}: {e}", exc_info=True)
            except Exception as e:
                logger.error(f"Polling error: {e}", exc_info=True)

            await asyncio.sleep(self.config.poll_interval_seconds)

        if hasattr(self, 'reader'):
            await self.reader.disconnect()

    # ── SMTP listener mode (custom domain) ──────────────────────────

    async def _handle_smtp_message(self, email_msg) -> None:
        """Process a message from the SMTP listener queue."""
        sender = email_msg.sender
        subject = email_msg.subject
        command_text = email_msg.body_text.strip()

        # Build reply function for SMTP mode (direct MX delivery)
        async def direct_reply(subj: str, body_text: str) -> bool:
            return await self.direct_sender.send_reply(
                to=sender,
                subject=subj,
                body_text=body_text,
                in_reply_to=email_msg.message_id,
                include_html=self.config.include_html,
            )

        await self._process_command(sender, subject, command_text, direct_reply)

    async def _run_smtp_listener(self) -> None:
        """SMTP listener loop (custom domain mode)."""
        logger.info("SMTP listener mode: ENABLED")
        logger.info(
            f"Listening on {self.config.smtp_listener_hostname}:"
            f"{self.config.smtp_listener_port} for "
            f"*@{self.config.smtp_listener_domain}"
        )

        server = await start_smtp_listener(
            handler=self._smtp_handler,
            hostname=self.config.smtp_listener_hostname,
            port=self.config.smtp_listener_port,
        )

        try:
            while self.running:
                try:
                    email_msg = await asyncio.wait_for(
                        self._smtp_queue.get(), timeout=1.0,
                    )
                    try:
                        await self._handle_smtp_message(email_msg)
                    except Exception as e:
                        logger.error(f"Error handling SMTP message: {e}", exc_info=True)
                except asyncio.TimeoutError:
                    continue
        finally:
            server.close()
            await server.wait_closed()
            logger.info("SMTP listener stopped.")

    # ── Main entry ──────────────────────────────────────────────────

    async def run(self) -> None:
        """Main daemon loop - runs enabled modes concurrently."""
        self.running = True

        logger.info("Email Agent daemon starting...")
        if self.passphrase:
            logger.info("Passphrase authentication: ENABLED (IMAP mode)")
        else:
            logger.warning("Passphrase authentication: DISABLED (no ~/.email_agent_secret found)")

        tasks = []
        if self._imap_enabled:
            tasks.append(self._run_imap_loop())
        if self._smtp_enabled:
            tasks.append(self._run_smtp_listener())

        if not tasks:
            logger.critical("No input mode enabled. Configure Gmail or SMTP listener.")
            return

        await asyncio.gather(*tasks)
        logger.info("Email Agent daemon stopped.")

    async def shutdown(self) -> None:
        """Gracefully shut down the daemon."""
        logger.info("Shutdown requested...")
        self.running = False
