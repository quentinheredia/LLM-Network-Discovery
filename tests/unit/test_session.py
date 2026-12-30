"""Unit tests for NetmikoReadOnlySession."""

from __future__ import annotations

from typing import Any

import pytest

from sinapse.discovery import session as session_module
from sinapse.discovery.session import NetmikoReadOnlySession
from sinapse.safety.allowlist import DisallowedCommandError


class _DummyConnection:
    def __init__(self) -> None:
        self.commands: list[str] = []
        self.disconnected = False

    def send_command(self, command: str) -> str:
        self.commands.append(command)
        return f"output:{command}"

    def disconnect(self) -> None:
        self.disconnected = True


def test_session_validates_and_sends_allowed_command(monkeypatch: pytest.MonkeyPatch) -> None:
    dummy_conn = _DummyConnection()
    connect_kwargs: dict[str, Any] = {}

    def fake_connect_handler(**kwargs: Any) -> _DummyConnection:
        connect_kwargs.update(kwargs)
        return dummy_conn

    monkeypatch.setattr(session_module, "ConnectHandler", fake_connect_handler)

    with NetmikoReadOnlySession(
        host="172.20.20.11",
        username="readonly",
        password="secret",  # noqa: S106
        device_type="linux",
        port=2222,
        timeout=10,
    ) as ssh:
        output = ssh.run_readonly("  lldpctl   -f   json  ")

    assert output == "output:lldpctl -f json"
    assert dummy_conn.commands == ["lldpctl -f json"]
    assert dummy_conn.disconnected is True
    assert connect_kwargs == {
        "device_type": "linux",
        "host": "172.20.20.11",
        "username": "readonly",
        "password": "secret",
        "port": 2222,
        "conn_timeout": 10,
    }


def test_session_blocks_disallowed_command_before_sending(monkeypatch: pytest.MonkeyPatch) -> None:
    dummy_conn = _DummyConnection()
    monkeypatch.setattr(session_module, "ConnectHandler", lambda **_kwargs: dummy_conn)

    with NetmikoReadOnlySession("172.20.20.11", "readonly", "secret") as ssh:  # noqa: S106
        with pytest.raises(DisallowedCommandError):
            ssh.run_readonly('vtysh -c "configure terminal"')

    assert dummy_conn.commands == []
    assert dummy_conn.disconnected is True


def test_session_raises_when_not_connected() -> None:
    ssh = NetmikoReadOnlySession("172.20.20.11", "readonly", "secret")  # noqa: S106
    with pytest.raises(RuntimeError, match="not connected"):
        ssh.run_readonly("hostname")


def test_session_does_not_expose_config_methods() -> None:
    ssh = NetmikoReadOnlySession("172.20.20.11", "readonly", "secret")  # noqa: S106
    assert not hasattr(ssh, "send_config_set")
    assert not hasattr(ssh, "config_mode")
