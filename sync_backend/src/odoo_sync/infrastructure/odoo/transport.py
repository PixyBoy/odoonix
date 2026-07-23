from __future__ import annotations

import http.client
import xmlrpc.client
from typing import Any

Host = str | tuple[str, dict[str, str]]


class TimeoutTransport(xmlrpc.client.Transport):
    def __init__(self, timeout_seconds: float) -> None:
        super().__init__()
        self.timeout_seconds = timeout_seconds

    def make_connection(self, host: Host) -> http.client.HTTPConnection:
        connection = super().make_connection(host)
        connection.timeout = self.timeout_seconds
        return connection


class TimeoutSafeTransport(xmlrpc.client.SafeTransport):
    def __init__(self, timeout_seconds: float) -> None:
        super().__init__()
        self.timeout_seconds = timeout_seconds

    def make_connection(self, host: Host) -> Any:
        connection = super().make_connection(host)
        connection.timeout = self.timeout_seconds
        return connection


def create_transport(url: str, timeout_seconds: float) -> xmlrpc.client.Transport:
    if url.startswith("https://"):
        return TimeoutSafeTransport(timeout_seconds)
    return TimeoutTransport(timeout_seconds)
