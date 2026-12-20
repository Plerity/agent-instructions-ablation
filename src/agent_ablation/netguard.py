"""A pytest plugin that refuses network connections to anything but this machine.

The harness loads it with `-p agent_ablation.netguard` when it runs a copy of the target repository's
tests, so an agent (or a test it wrote) cannot reach the outside world. Loopback and Unix sockets still
work, because the target's tests start a local HTTP server.
"""

from __future__ import annotations

import socket
from typing import Any

_ALLOWED_HOSTS = {"localhost", "::1", ""}
_original_connect = socket.socket.connect
_original_connect_ex = socket.socket.connect_ex


def _allowed(address: Any) -> bool:
    if isinstance(address, (str, bytes)):  # a Unix socket path
        return True
    host = str(address[0])
    return host in _ALLOWED_HOSTS or host.startswith("127.")


def _guarded_connect(self: socket.socket, address: Any) -> None:
    if not _allowed(address):
        raise OSError(f"network access is blocked in this environment: {address[0]!r}")
    return _original_connect(self, address)


def _guarded_connect_ex(self: socket.socket, address: Any) -> int:
    if not _allowed(address):
        raise OSError(f"network access is blocked in this environment: {address[0]!r}")
    return _original_connect_ex(self, address)


def pytest_configure(config: Any) -> None:
    socket.socket.connect = _guarded_connect  # type: ignore
    socket.socket.connect_ex = _guarded_connect_ex  # type: ignore
