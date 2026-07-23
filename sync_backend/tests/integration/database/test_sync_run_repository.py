from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.domain.persistence import SyncCounters
from odoo_sync.infrastructure.database.exceptions import TransactionStateError
from odoo_sync.infrastructure.database.models.sync_run import SyncRun

from .conftest import UowFactory


def test_sync_run_lifecycle_counters_watermarks_and_latest(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
) -> None:
    watermark_from = datetime(2026, 7, 23, 10, tzinfo=UTC)
    watermark_to = datetime(2026, 7, 23, 11, tzinfo=UTC)

    with uow_factory() as uow:
        run = uow.sync_runs.create("incremental", watermark_from, watermark_to)
        assert run.status == "pending"
        assert run.fetched_count == 0
        uow.sync_runs.mark_running(run)
        uow.sync_runs.finish(
            run,
            "completed_with_errors",
            SyncCounters(fetched=5, inserted=1, updated=1, unchanged=2, failed=1),
            "one failed",
        )
        uow.commit()
        run_id = run.id

    with session_factory() as session:
        persisted = session.get(type(run), run_id)
        assert persisted is not None
        assert persisted.status == "completed_with_errors"
        assert persisted.failed_count == 1
        assert persisted.watermark_from == watermark_from
        assert persisted.watermark_to == watermark_to
        assert persisted.error_summary == "one failed"

    with uow_factory() as uow:
        by_id = uow.sync_runs.get_by_id(run_id)
        latest = uow.sync_runs.get_latest()
        assert by_id is not None
        assert latest is not None
        assert by_id.id == run_id
        assert latest.id == run_id


@pytest.mark.parametrize("status", ["completed", "failed", "cancelled"])
def test_sync_run_terminal_statuses(uow_factory: UowFactory, status: str) -> None:
    with uow_factory() as uow:
        run = uow.sync_runs.create("full", None, None)
        uow.sync_runs.mark_running(run)
        uow.sync_runs.finish(run, status, SyncCounters(), None)
        uow.commit()

    assert run.status == status
    assert run.finished_at is not None


def test_sync_run_rejects_invalid_terminal_status_and_finish_time(
    uow_factory: UowFactory,
) -> None:
    with uow_factory() as uow:
        run = uow.sync_runs.create("full", None, None)
        with pytest.raises(TransactionStateError):
            uow.sync_runs.finish(run, "running", SyncCounters(), None)

    with uow_factory() as uow:
        run = uow.sync_runs.create("full", None, None)
        run.started_at = datetime.now(UTC) + timedelta(days=1)
        with pytest.raises(TransactionStateError):
            uow.sync_runs.finish(run, "completed", SyncCounters(), None)


def test_fail_stale_running_runs_only_updates_old_running_runs(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
) -> None:
    now = datetime(2026, 7, 23, 12, tzinfo=UTC)
    cutoff = now - timedelta(minutes=15)

    with uow_factory() as uow:
        stale = uow.sync_runs.create("full", None, now)
        stale.started_at = now - timedelta(hours=1)
        uow.sync_runs.mark_running(stale)
        fresh = uow.sync_runs.create("full", None, now)
        fresh.started_at = now - timedelta(minutes=1)
        uow.sync_runs.mark_running(fresh)
        completed = uow.sync_runs.create("full", None, now)
        completed.started_at = now - timedelta(hours=1)
        uow.sync_runs.mark_running(completed)
        uow.sync_runs.finish(completed, "completed", SyncCounters(), None)
        uow.commit()
        stale_id = stale.id
        fresh_id = fresh.id
        completed_id = completed.id

    with uow_factory() as uow:
        assert (
            uow.sync_runs.fail_stale_running_runs(
                started_before=cutoff,
                finished_at=now,
                reason="stale running sync run reconciled before new sync",
            )
            == 1
        )
        uow.commit()

    with session_factory() as session:
        stale_run = session.get(SyncRun, stale_id)
        fresh_run = session.get(SyncRun, fresh_id)
        completed_run = session.get(SyncRun, completed_id)
        assert stale_run is not None
        assert fresh_run is not None
        assert completed_run is not None
        assert stale_run.status == "failed"
        assert stale_run.finished_at == now
        assert stale_run.error_summary == "stale running sync run reconciled before new sync"
        assert fresh_run.status == "running"
        assert completed_run.status == "completed"
