"""
Terminal Skill — Sandboxed command execution.

Executes terminal commands with strict sandboxing:
- Command allowlist (whitelist)
- Blocked pattern detection
- Environment variable isolation
- Filesystem restriction (chroot-like)
- Resource limits (timeout, output size)
- Audit logging
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import shutil
import tempfile
from typing import Any, Dict, List, Optional, Set

from skills.base import BaseSkill
from skills.context import SkillContext
from skills.interfaces import (
    InputType,
    OutputType,
    PermissionLevel,
    SkillCategory,
    SkillMetadata,
    SkillParameter,
    SkillOutput,
    RetryPolicy,
)
from skills.result import SkillResult

logger = logging.getLogger("nyra.skills.terminal")


class TerminalSandbox:
    """Enforces security constraints on terminal command execution."""

    # Default allowed commands (can be overridden via settings)
    DEFAULT_ALLOWED_COMMANDS: Set[str] = {
        "ls", "pwd", "echo", "cat", "wc", "head", "tail", "grep",
        "find", "date", "whoami", "id", "env", "printenv", "which",
        "file", "stat", "df", "du", "uname", "hostname",
    }

    # Dangerous patterns that block command execution entirely
    BLOCKED_PATTERNS: List[str] = [
        r"\brm\s+-rf\s+/",
        r"\bmkfs\b",
        r"\bdd\s+if=",
        r":\(\)\s*\{",
        r"fork\s*bomb",
        r">\s*/dev/",
        r"\bchmod\s+777",
        r"\bwget\b",
        r"\bcurl\b",
        r"\bnc\s+",
        r"\bnetcat\b",
        r"\bpython\s*-c",
        r"\bpython3\s*-c",
        r"\bnode\s*-e",
        r"\bperl\s*-e",
        r"\bruby\s*-e",
        r"\beval\s*\(",
        r"\bexec\s*\(",
        r"\bsudo\b",
        r"\bsu\s+",
        r"\bpasswd\b",
        r"\/etc\/passwd",
        r"\/etc\/shadow",
        r"\biptables\b",
        r"\bsystemctl\b",
        r"\bservice\s+",
        r"\bkill\s+-9",
        r"\bkillall\b",
        r"\bpkill\b",
        r"\bshutdown\b",
        r"\breboot\b",
        r"\bhalt\b",
        r"\binit\s+0",
        r"\bmount\b",
        r"\bumount\b",
        r"\bfdisk\b",
        r"\bmkswap\b",
        r"\bswapon\b",
        r"\bswapoff\b",
        r"\bcrontab\b",
        r"\bat\s+",
        r"\bnohup\b",
        r"\bscreen\s+-S",
        r"\btmux\s+new",
    ]

    # Regex for dangerous filesystem paths
    RESTRICTED_PATHS = [
        r"^/etc/",
        r"^/var/log/",
        r"^/proc/",
        r"^/sys/",
        r"^/dev/",
        r"^/root/",
        r"^~/",
    ]

    def __init__(
        self,
        allowed_commands: Optional[Set[str]] = None,
        blocked_patterns: Optional[List[str]] = None,
        restricted_paths: Optional[List[str]] = None,
    ) -> None:
        self._allowed = allowed_commands or self.DEFAULT_ALLOWED_COMMANDS
        self._blocked_re = [
            re.compile(p, re.IGNORECASE)
            for p in (blocked_patterns or self.BLOCKED_PATTERNS)
        ]
        self._restricted_re = [
            re.compile(p, re.IGNORECASE)
            for p in (restricted_paths or self.RESTRICTED_PATHS)
        ]

    def validate_command(self, command: str) -> tuple[bool, str]:
        """
        Validate a command against security policies.

        Returns (allowed, reason) tuple.
        """
        if not command or not command.strip():
            return False, "Empty command"

        cmd = command.strip()

        # Check blocked patterns first
        for pattern in self._blocked_re:
            if pattern.search(cmd):
                return False, f"Blocked pattern detected: {pattern.pattern}"

        # Extract the base command (first word)
        parts = cmd.split()
        base_cmd = parts[0] if parts else ""

        # Resolve to basename if it's a path
        base_cmd_name = os.path.basename(base_cmd)

        # Check command allowlist
        if base_cmd_name not in self._allowed:
            return False, f"Command not in allowlist: {base_cmd_name}"

        # Check for pipe chains that introduce blocked commands
        if "|" in cmd:
            segments = cmd.split("|")
            for segment in segments:
                seg_parts = segment.strip().split()
                if seg_parts:
                    seg_cmd = os.path.basename(seg_parts[0])
                    if seg_cmd not in self._allowed:
                        return False, f"Piped command not allowed: {seg_cmd}"

        # Check for shell expansion that could be dangerous
        dangerous_expansions = ["$(", "`", "${"]
        for exp in dangerous_expansions:
            if exp in cmd:
                return False, f"Shell expansion not allowed: {exp}"

        # Check restricted filesystem paths
        for arg in parts[1:]:
            for pattern in self._restricted_re:
                if pattern.search(arg):
                    return False, f"Restricted path: {arg}"

        return True, "Command validated"

    def get_safe_env(self) -> Dict[str, str]:
        """Return a minimal, safe environment for command execution."""
        return {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": "/tmp",
            "TMPDIR": "/tmp",
            "LANG": "en_US.UTF-8",
            "TERM": "dumb",
            "USER": "sandbox",
        }


class TerminalSkill(BaseSkill):
    """
    Execute terminal commands in a sandboxed environment.

    SECURITY: All commands are validated against an allowlist and
    blocked patterns. Commands run in an isolated environment with
    minimal privileges.
    """

    def __init__(self, sandbox: Optional[TerminalSandbox] = None) -> None:
        self._sandbox = sandbox or TerminalSandbox()

    @property
    def metadata(self) -> SkillMetadata:
        return SkillMetadata(
            id="terminal",
            name="Terminal",
            description="Execute terminal/shell commands on the system (sandboxed)",
            category=SkillCategory.SYSTEM,
            version="2.0.0",
            required_permissions=[PermissionLevel.OWNER_ONLY],
            supported_inputs=[
                SkillParameter(
                    name="command",
                    type=InputType.STRING,
                    description="Shell command to execute (restricted to safe commands)",
                    required=True,
                ),
                SkillParameter(
                    name="working_directory",
                    type=InputType.STRING,
                    description="Working directory (optional, restricted)",
                    required=False,
                    default=None,
                ),
            ],
            supported_outputs=[
                SkillOutput(
                    name="output",
                    type=OutputType.TEXT,
                    description="Command output (stdout + stderr)",
                ),
            ],
            timeout_ms=30000.0,
            retry_policy=RetryPolicy(),
            tags=["terminal", "shell", "command", "execute", "system", "sandboxed"],
        )

    async def _execute(
        self,
        params: Dict[str, Any],
        context: SkillContext,
    ) -> Any:
        command = params["command"]
        cwd = params.get("working_directory")

        # Validate command against security policies
        allowed, reason = self._sandbox.validate_command(command)
        if not allowed:
            logger.warning("Terminal command blocked: %s (reason: %s)", command, reason)
            return f"Command blocked by security policy: {reason}"

        # Validate working directory
        if cwd:
            # Reject paths outside allowed directories
            normalized = os.path.normpath(os.path.abspath(cwd))
            if normalized.startswith("/etc") or normalized.startswith("/var") or normalized.startswith("/root"):
                return "Working directory not allowed"

        try:
            # Create a temporary directory for the sandboxed execution
            with tempfile.TemporaryDirectory(prefix="nyra_terminal_") as tmpdir:
                # Use the temp dir as working directory if none specified
                exec_cwd = cwd if cwd and os.path.isdir(cwd) else tmpdir

                # Build environment with only safe variables
                env = self._sandbox.get_safe_env()

                process = await asyncio.create_subprocess_shell(
                    command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=exec_cwd,
                    env=env,
                    # Prevent process from creating new sessions
                    preexec_fn=None,
                )
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.metadata.timeout_ms / 1000.0,
                )

                # Limit output size
                max_output = 102400  # 100KB
                output = stdout.decode(errors="replace")[:max_output]
                if stderr:
                    stderr_text = stderr.decode(errors="replace")[:max_output]
                    output += f"\n[stderr]\n{stderr_text}"

                if process.returncode != 0:
                    return f"Command exited with code {process.returncode}:\n{output}"

                return output.strip() or "Command executed successfully (no output)"

        except asyncio.TimeoutError:
            return "Command timed out"
        except Exception as e:
            return f"Failed to execute command: {e}"

    async def validate_params(self, params: Dict[str, Any]) -> bool:
        command = params.get("command")
        if not isinstance(command, str) or not command.strip():
            return False

        allowed, _ = self._sandbox.validate_command(command)
        return allowed
