from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import desc, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from odoo_sync.domain.persistence import SyncCounters
from odoo_sync.infrastructure.database.exceptions import (
    PersistenceIntegrityError,
    TransactionStateError,
    translate_integrity_error,
)
from odoo_sync.infrastructure.database.models.sync_run import SyncRun

SYNC_TYPES = {"full", "incremental"}
TERMINAL_STATUSES = {"completed", "completed_with_errors", "failed", "cancelled"}


class SqlAlchemySyncRunRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(
        self,
        sync_type: str,
        watermark_from: datetime | None,
        watermark_to: datetime | None,
    ) -> SyncRun:
        if sync_type not in SYNC_TYPES:
            raise TransactionStateError("invalid sync type", context={"sync_type": sync_type})
        sync_run = SyncRun(
            sync_type=sync_type,
            status="pending",
            started_at=datetime.now(UTC),
            finished_at=None,
            watermark_from=watermark_from,
            watermark_to=watermark_to,
            fetched_count=0,
            inserted_count=0,
            updated_count=0,
            unchanged_count=0,
            failed_count=0,
            error_summary=None,
        )
        self.session.add(sync_run)
        self._flush(sync_run)
        return sync_run

    def get_by_id(self, sync_run_id: int) -> SyncRun | None:
        return self.session.get(SyncRun, sync_run_id)

    def get_latest(self) -> SyncRun | None:
        return self.session.scalar(
            select(SyncRun).order_by(desc(SyncRun.started_at), desc(SyncRun.id))
        )

    def get_latest_successful(self) -> SyncRun | None:
        return self.session.scalar(
            select(SyncRun)
            .where(
                SyncRun.status == "completed",
                SyncRun.failed_count == 0,
                SyncRun.watermark_to.is_not(None),
            )
            .order_by(desc(SyncRun.watermark_to), desc(SyncRun.id))
        )

    def fail_stale_running_runs(
        self,
        *,
        started_before: datetime,
        finished_at: datetime,
        reason: str,
    ) -> int:
        if started_before.tzinfo is None or started_before.utcoffset() is None:
            raise TransactionStateError("stale cutoff must be timezone-aware")
        if finished_at.tzinfo is None or finished_at.utcoffset() is None:
            raise TransactionStateError("stale finish time must be timezone-aware")
        result = self.session.execute(
            update(SyncRun)
            .where(SyncRun.status == "running", SyncRun.started_at < started_before)
            .values(
                status="failed",
                finished_at=finished_at,
                error_summary=reason[:1000],
            )
        )
        return cast(CursorResult[Any], result).rowcount or 0

    def mark_running(self, sync_run: SyncRun) -> SyncRun:
        sync_run.status = "running"
        self._flush(sync_run)
        return sync_run

    def finish(
        self,
        sync_run: SyncRun,
        status: str,
        counters: SyncCounters,
        error_summary: str | None,
    ) -> SyncRun:
        if status not in TERMINAL_STATUSES:
            raise TransactionStateError("invalid terminal sync status", context={"status": status})
        finished_at = datetime.now(UTC)
        started_at = sync_run.started_at
        if started_at.tzinfo is None or started_at.utcoffset() is None:
            started_at = started_at.replace(tzinfo=UTC)
        if finished_at < started_at:
            raise TransactionStateError("finish time is earlier than start time")
        sync_run.status = status
        sync_run.finished_at = finished_at
        sync_run.fetched_count = counters.fetched
        sync_run.inserted_count = counters.inserted
        sync_run.updated_count = counters.updated
        sync_run.unchanged_count = counters.unchanged
        sync_run.failed_count = counters.failed
        sync_run.error_summary = error_summary
        self._flush(sync_run)
        return sync_run

    def _flush(self, sync_run: SyncRun) -> None:
        try:
            self.session.flush()
        except IntegrityError as exc:
            raise translate_integrity_error(
                exc,
                entity_type="sync_run",
                odoo_id=sync_run.id,
            ) from exc
        except ValueError as exc:
            raise PersistenceIntegrityError("invalid sync run value") from exc
