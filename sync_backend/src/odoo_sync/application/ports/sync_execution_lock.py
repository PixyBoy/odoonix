from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Protocol


class SyncAlreadyRunningError(RuntimeError):
    """Raised when another process already owns the sync execution lock."""


class SyncExecutionLock(Protocol):
    def acquire(self) -> AbstractContextManager[None]:
        """Acquire the exclusive sync lock for the context lifetime."""
        ...
