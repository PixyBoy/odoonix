from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.domain.persistence import SyncCounters
from odoo_sync.infrastructure.database.exceptions import TransactionStateError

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
