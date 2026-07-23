from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import Engine

from odoo_sync.application.ports import SyncAlreadyRunningError
from odoo_sync.infrastructure.database.sync_execution_lock import PostgresSyncExecutionLock

pytestmark = pytest.mark.integration


class RecordingLogger:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any]]] = []

    def info(self, event: str, **kwargs: Any) -> None:
        self.events.append((event, kwargs))

    def warning(self, event: str, **kwargs: Any) -> None:
        self.events.append((event, kwargs))

    def error(self, event: str, **kwargs: Any) -> None:
        self.events.append((event, kwargs))


def test_postgres_sync_execution_lock_excludes_concurrent_owner(
    migrated_engine: Engine,
) -> None:
    logger = RecordingLogger()
    first = PostgresSyncExecutionLock(migrated_engine, 42_777, logger)
    second = PostgresSyncExecutionLock(migrated_engine, 42_777, logger)

    with first.acquire(), pytest.raises(SyncAlreadyRunningError), second.acquire():
        pass

    with second.acquire():
        pass

    assert ("sync_lock_acquired", {}) in logger.events
