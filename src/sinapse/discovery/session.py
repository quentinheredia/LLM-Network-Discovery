"""Read-only Netmiko SSH session wrapper.

Hard constraints:
- This is the ONLY module in the codebase that imports ``netmiko``.
- Every command MUST pass through ``self.allowlist.validate(self.device_type, command)``
  before being sent via ``send_command()``.
- Never expose ``send_config_set()`` or ``config_mode()``.
"""

from __future__ import annotations

from types import TracebackType
from typing import Any, Protocol

from netmiko import ConnectHandler

from sinapse.safety.allowlist import CommandAllowList


class ReadOnlySession(Protocol):
    """Minimal protocol so the crawler can be unit-tested with fake sessions."""

    host: str
    device_type: str

    def __enter__(self) -> ReadOnlySession:
        """Enter the session context."""
        ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Exit the session context."""
        ...

    def run_readonly(self, command: str) -> str:
        """Validate and execute a single read-only command, returning raw stdout."""
        ...


class NetmikoReadOnlySession:
    """Context-managed Netmiko session gated by ``CommandAllowList``."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        device_type: str = "linux",
        port: int = 22,
        timeout: int = 15,
        allowlist: CommandAllowList | None = None,
    ) -> None:
        self.host = host
        self.device_type = device_type
        self._username = username
        self._password = password
        self._port = port
        self._timeout = timeout
        self.allowlist = allowlist or CommandAllowList.default()
        self._conn: Any | None = None

    def __enter__(self) -> NetmikoReadOnlySession:
        """Open the SSH connection via ``netmiko.ConnectHandler``."""
        self._conn = ConnectHandler(
            device_type=self.device_type,
            host=self.host,
            username=self._username,
            password=self._password,
            port=self._port,
            conn_timeout=self._timeout,
        )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Close the SSH connection cleanly."""
        if self._conn is not None:
            try:
                self._conn.disconnect()
            finally:
                self._conn = None

    def run_readonly(self, command: str) -> str:
        """Validate ``command`` against ``self.allowlist`` and execute via ``send_command``."""
        normalized = self.allowlist.validate(self.device_type, command)
        if self._conn is None:
            raise RuntimeError(
                "NetmikoReadOnlySession is not connected; use it as a context manager."
            )
        return str(self._conn.send_command(normalized))
