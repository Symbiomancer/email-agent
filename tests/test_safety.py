"""Tests for the security/safety module."""
import pytest
import tempfile
import os
from pathlib import Path

from email_agent.safety import (
    extract_email_address,
    has_command_subject,
    is_sender_whitelisted,
    parse_command_body,
    verify_passphrase,
    validate_path,
    validate_script_name,
    sanitize_output,
    validate_hostname,
    SecurityError,
)


class TestSenderWhitelist:
    def test_bare_email(self):
        assert is_sender_whitelisted("user@example.com", ["user@example.com"])

    def test_named_email(self):
        assert is_sender_whitelisted("John Doe <user@example.com>", ["user@example.com"])

    def test_case_insensitive(self):
        assert is_sender_whitelisted("USER@EXAMPLE.COM", ["user@example.com"])

    def test_not_whitelisted(self):
        assert not is_sender_whitelisted("hacker@evil.com", ["user@example.com"])

    def test_extract_address(self):
        assert extract_email_address("John <john@test.com>") == "john@test.com"
        assert extract_email_address("plain@test.com") == "plain@test.com"


class TestCommandSubject:
    def test_valid_subject(self):
        assert has_command_subject("[COMMAND: EMAIL] check disk")

    def test_subject_case_insensitive(self):
        assert has_command_subject("[command: email] check disk")

    def test_tag_anywhere_in_subject(self):
        assert has_command_subject("Fwd: [COMMAND: EMAIL] do something")

    def test_missing_tag(self):
        assert not has_command_subject("Just a normal email")

    def test_partial_tag(self):
        assert not has_command_subject("[COMMAND] check disk")

    def test_empty_subject(self):
        assert not has_command_subject("")


class TestCommandBodyParsing:
    def test_valid_format(self):
        body = "passphrase: my secret\ncommand: check disk usage"
        parsed = parse_command_body(body)
        assert parsed is not None
        assert parsed.passphrase == "my secret"
        assert parsed.command == "check disk usage"

    def test_extra_whitespace(self):
        body = "  passphrase:  my secret  \n  command:  check disk  "
        parsed = parse_command_body(body)
        assert parsed is not None
        assert parsed.passphrase == "my secret"
        assert parsed.command == "check disk"

    def test_missing_passphrase(self):
        body = "command: check disk"
        assert parse_command_body(body) is None

    def test_missing_command(self):
        body = "passphrase: my secret"
        assert parse_command_body(body) is None

    def test_completely_wrong_format(self):
        body = "Hey can you check the disk usage for me?"
        assert parse_command_body(body) is None

    def test_empty_body(self):
        assert parse_command_body("") is None

    def test_case_insensitive_labels(self):
        body = "Passphrase: secret\nCommand: do stuff"
        parsed = parse_command_body(body)
        assert parsed is not None
        assert parsed.passphrase == "secret"
        assert parsed.command == "do stuff"

    def test_extra_lines_ignored(self):
        body = "some junk\npassphrase: secret\nmore junk\ncommand: do stuff\ntrailing"
        parsed = parse_command_body(body)
        assert parsed is not None
        assert parsed.passphrase == "secret"
        assert parsed.command == "do stuff"


class TestPassphrase:
    def test_verify_match(self):
        assert verify_passphrase("the quick brown fox jumps over", "the quick brown fox jumps over")

    def test_verify_mismatch(self):
        assert not verify_passphrase("wrong passphrase", "the quick brown fox jumps over")

    def test_verify_case_insensitive(self):
        assert verify_passphrase("THE QUICK BROWN FOX JUMPS OVER", "the quick brown fox jumps over")

    def test_empty_candidate(self):
        assert not verify_passphrase("", "secret")

    def test_empty_passphrase(self):
        assert not verify_passphrase("anything", "")


class TestPathValidation:
    def test_valid_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            result = validate_path(tmpdir, [tmpdir])
            assert result == Path(tmpdir).resolve()

    def test_path_outside_allowed(self):
        with pytest.raises(SecurityError):
            validate_path("/etc/passwd", ["/tmp"])

    def test_traversal_blocked(self):
        with pytest.raises(SecurityError):
            validate_path("/tmp/../etc/passwd", ["/tmp"])


class TestScriptValidation:
    def test_valid_script(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            script = Path(tmpdir) / "test.sh"
            script.write_text("#!/bin/bash\necho hi")
            script.chmod(0o755)
            result = validate_script_name("test.sh", tmpdir)
            assert result == script.resolve()

    def test_path_traversal(self):
        with pytest.raises(SecurityError, match="Invalid script name"):
            validate_script_name("../etc/passwd", "/tmp")

    def test_slash_in_name(self):
        with pytest.raises(SecurityError, match="Invalid script name"):
            validate_script_name("foo/bar.sh", "/tmp")

    def test_nonexistent_script(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with pytest.raises(SecurityError, match="not found"):
                validate_script_name("nope.sh", tmpdir)


class TestOutputSanitization:
    def test_truncation(self):
        result = sanitize_output("x" * 100, max_chars=50)
        assert len(result) < 100
        assert "truncated" in result

    def test_ansi_stripping(self):
        result = sanitize_output("\x1b[31mRED\x1b[0m normal")
        assert "\x1b" not in result
        assert "RED" in result

    def test_credential_redaction(self):
        result = sanitize_output("api_key=sk-1234567890abcdef1234567890")
        assert "REDACTED" in result


class TestHostnameValidation:
    def test_valid_hostname(self):
        assert validate_hostname("google.com") == "google.com"

    def test_valid_ip(self):
        assert validate_hostname("192.168.1.1") == "192.168.1.1"

    def test_shell_injection(self):
        with pytest.raises(SecurityError):
            validate_hostname("google.com; rm -rf /")

    def test_spaces(self):
        with pytest.raises(SecurityError):
            validate_hostname("google.com && echo pwned")
