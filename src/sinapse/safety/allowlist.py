"""Code-enforced read-only command allow-list.

Hard constraints enforced:
1. Only explicitly allowed read-only commands may pass (default-deny).
2. Normalize whitespace before matching, while rejecting newlines, command chaining
   (``;``, ``&&``, ``||``), subshells (``$(...)``, backticks), and redirects/pipes
   (``>``, ``>>``, ``<``, ``|``).
3. No configuration commands (``conf t``, ``configure``, ``write``, ``reload``, etc.)
   may ever be permitted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_WHITESPACE_RE = re.compile(r"[ \t]+")

_FORBIDDEN_TOKENS: tuple[tuple[str, str], ...] = (
    ("\n", "newline characters are forbidden"),
    ("\r", "carriage return characters are forbidden"),
    (";", "command chaining is forbidden"),
    ("&&", "command chaining is forbidden"),
    ("||", "command chaining is forbidden"),
    ("$(", "subshell execution is forbidden"),
    ("`", "subshell execution is forbidden"),
    (">>", "output redirection is forbidden"),
    (">", "output redirection is forbidden"),
    ("<", "input redirection is forbidden"),
    ("|", "pipes are forbidden"),
)

_DEFAULT_LINUX_COMMANDS: frozenset[str] = frozenset(
    {
        'vtysh -c "show version"',
        'vtysh -c "show interface json"',
        'vtysh -c "show ip route json"',
        'vtysh -c "show ip ospf neighbor json"',
        "lldpctl -f json",
        "hostname",
    }
)


class DisallowedCommandError(ValueError):
    """Raised when a command violates the read-only allow-list."""

    def __init__(self, command: str, reason: str) -> None:
        self.command = command
        self.reason = reason
        super().__init__(f"Command blocked by read-only policy ({reason}): {command!r}")


@dataclass(frozen=True)
class CommandAllowList:
    """Strictly read-only command validator keyed by platform/device_type."""

    platform_commands: dict[str, frozenset[str]] = field(default_factory=dict)

    @classmethod
    def default(cls) -> CommandAllowList:
        """Build the default allow-list for supported platforms (starting with FRR/linux)."""
        return cls(platform_commands={"linux": _DEFAULT_LINUX_COMMANDS})

    def normalize(self, command: str) -> str:
        """Strip outer whitespace and collapse internal runs of spaces/tabs."""
        return _WHITESPACE_RE.sub(" ", command.strip())

    def validate(self, platform: str, command: str) -> str:
        """Validate ``command`` for ``platform`` and return the normalized command.

        Raises:
            DisallowedCommandError: If the platform is unknown, the command contains
                forbidden shell/pipe/chaining tokens, or it is not in the allow-list.
        """
        for token, reason in _FORBIDDEN_TOKENS:
            if token in command:
                raise DisallowedCommandError(command, reason)

        normalized = self.normalize(command)
        if not normalized:
            raise DisallowedCommandError(command, "empty command")

        allowed = self.platform_commands.get(platform)
        if allowed is None:
            raise DisallowedCommandError(command, f"unsupported platform {platform!r}")

        normalized_allowed = {self.normalize(item) for item in allowed}
        if normalized not in normalized_allowed:
            raise DisallowedCommandError(command, "command not in read-only allow-list")

        return normalized
