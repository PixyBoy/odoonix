from __future__ import annotations

from contextlib import AbstractContextManager
from types import TracebackType
from typing import Any

from sqlalchemy import Engine, text
from sqlalchemy.engine import Connection

from odoo_sync.application.ports import SyncAlreadyRunningError


class PostgresSyncExecutionLock:
    def __init__(self, engine: Engine, lock_key: int, logger: Any) -> None:
        self.engine = engine
        self.lock_key = lock_key
        self.logger = logger

    def acquire(self) -> AbstractContextManager[None]:
        return _PostgresLockContext(self.engine, self.lock_key, self.logger)


class _PostgresLockContext:
    def __init__(self, engine: Engine, lock_key: int, logger: Any) -> None:
        self.engine = engine
        self.lock_key = lock_key
        self.logger = logger
        self.connection: Connection | None = None

    def __enter__(self) -> None:
        connection = self.engine.connect()
        try:
            acquired = connection.scalar(
                text("select pg_try_advisory_lock(:lock_key)"),
                {"lock_key": self.lock_key},
            )
            if acquired is not True:
                raise SyncAlreadyRunningError("another sync process is already running")
            self.connection = connection
            self.logger.info("sync_lock_acquired")
        except Exception:
            connection.close()
            raise

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        del exc_type, exc, traceback
        connection = self.connection
        self.connection = None
        if connection is None:
            return
        try:
            unlocked = connection.scalar(
                text("select pg_advisory_unlock(:lock_key)"),
                {"lock_key": self.lock_key},
            )
            self.logger.info("sync_lock_released", released=bool(unlocked))
        except Exception as unlock_error:
            self.logger.error(
                "sync_lock_release_failed",
                error_type=type(unlock_error).__name__,
            )
        finally:
            connection.close()
