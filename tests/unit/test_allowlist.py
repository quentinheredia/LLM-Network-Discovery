"""Unit tests for the strictly read-only command allow-list."""

from __future__ import annotations

import pytest

from sinapse.safety.allowlist import CommandAllowList, DisallowedCommandError


@pytest.mark.parametrize(
    "command",
    [
        'vtysh -c "show version"',
        'vtysh -c "show interface json"',
        'vtysh -c "show ip route json"',
        'vtysh -c "show ip ospf neighbor json"',
        "lldpctl -f json",
        "hostname",
    ],
)
def test_default_allowlist_permits_frr_readonly_commands(command: str) -> None:
    allowlist = CommandAllowList.default()
    assert allowlist.validate("linux", command) == command


def test_normalizes_extra_whitespace() -> None:
    allowlist = CommandAllowList.default()
    assert allowlist.validate("linux", "  lldpctl   -f\tjson  ") == "lldpctl -f json"


@pytest.mark.parametrize(
    "bad_command",
    [
        "",
        "   ",
        'vtysh -c "configure terminal"',
        'vtysh -c "write memory"',
        "reboot",
        "lldpctl -f json; rm -rf /",
        "lldpctl -f json && id",
        "lldpctl -f json || whoami",
        "lldpctl -f json > /tmp/out",
        "lldpctl -f json >> /tmp/out",
        "lldpctl -f json < /etc/passwd",
        "lldpctl -f json | tee /tmp/out",
        "lldpctl -f json\nid",
        "lldpctl -f json\rid",
        "$(whoami)",
        "`id`",
    ],
)
def test_blocks_config_and_injection_attempts(bad_command: str) -> None:
    allowlist = CommandAllowList.default()
    with pytest.raises(DisallowedCommandError):
        allowlist.validate("linux", bad_command)


def test_blocks_unknown_platform() -> None:
    allowlist = CommandAllowList.default()
    with pytest.raises(DisallowedCommandError):
        allowlist.validate("unknown_os", "show version")
