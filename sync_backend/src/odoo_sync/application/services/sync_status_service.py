from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from odoo_sync.application.ports import UnitOfWorkFactory
from odoo_sync.domain.validation import validate_positive_int
from odoo_sync.infrastructure.database.models.sync_run import SyncRun


class SyncRunNotFoundError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class SyncStatusView:
    id: int
    sync_type: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    watermark_from: datetime | None
    watermark_to: datetime | None
    fetched: int
    inserted: int
    updated: int
    unchanged: int
    failed: int
    error_summary: str | None


class SyncStatusService:
    def __init__(self, unit_of_work_factory: UnitOfWorkFactory) -> None:
        self.unit_of_work_factory = unit_of_work_factory

    def get_latest(self) -> SyncStatusView | None:
        with self.unit_of_work_factory() as uow:
            sync_run = uow.sync_runs.get_latest()
            view = None if sync_run is None else _to_view(sync_run)
            uow.commit()
        return view

    def get_by_id(self, sync_run_id: int) -> SyncStatusView:
        validate_positive_int(sync_run_id, "sync_run_id")
        with self.unit_of_work_factory() as uow:
            sync_run = uow.sync_runs.get_by_id(sync_run_id)
            if sync_run is None:
                raise SyncRunNotFoundError(f"sync run {sync_run_id} was not found")
            view = _to_view(sync_run)
            uow.commit()
        return view


def _normalize(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _to_view(sync_run: SyncRun) -> SyncStatusView:
    return SyncStatusView(
        id=sync_run.id,
        sync_type=sync_run.sync_type,
        status=sync_run.status,
        started_at=_normalize(sync_run.started_at) or sync_run.started_at,
        finished_at=_normalize(sync_run.finished_at),
        watermark_from=_normalize(sync_run.watermark_from),
        watermark_to=_normalize(sync_run.watermark_to),
        fetched=sync_run.fetched_count,
        inserted=sync_run.inserted_count,
        updated=sync_run.updated_count,
        unchanged=sync_run.unchanged_count,
        failed=sync_run.failed_count,
        error_summary=sync_run.error_summary,
    )
