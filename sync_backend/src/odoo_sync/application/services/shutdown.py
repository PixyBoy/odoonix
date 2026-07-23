from __future__ import annotations

import signal
from types import FrameType
from typing import Any


class ShutdownSignal:
    def __init__(self) -> None:
        self.requested = False
        self.forced = False
        self.signum: int | None = None
        self._previous: dict[int, Any] = {}

    def install(self) -> None:
        for signum in (signal.SIGINT, signal.SIGTERM):
            self._previous[signum] = signal.getsignal(signum)
            signal.signal(signum, self._handle)

    def restore(self) -> None:
        for signum, handler in self._previous.items():
            signal.signal(signum, handler)
        self._previous.clear()

    def request(self, signum: int | None = None) -> None:
        if self.requested:
            self.forced = True
            return
        self.requested = True
        self.signum = signum

    def _handle(self, signum: int, frame: FrameType | None) -> None:
        del frame
        self.request(signum)
