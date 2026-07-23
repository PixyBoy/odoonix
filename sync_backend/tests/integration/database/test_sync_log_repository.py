from __future__ import annotations

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.infrastructure.database.exceptions import (
    EntityNotFoundError,
    PersistenceSerializationError,
)
from odoo_sync.infrastructure.database.models.sync_log import SyncLog
from odoo_sync.infrastructure.database.models.sync_run import SyncRun

from .conftest import UowFactory


def test_sync_log_insert_list_nullable_odoo_id_and_payload(
    uow_factory: UowFactory,
) -> None:
    with uow_factory() as uow:
        run = uow.sync_runs.create("full", None, None)
        error_log = uow.sync_logs.add(
            run.id,
            "contact",
            101,
            "map",
            "error",
            "MappingError",
            "bad field",
            {"field": "name"},
        )
        skipped_log = uow.sync_logs.add(
            run.id,
            "product",
            None,
            "skip",
            "skipped",
            None,
            None,
            {"reason": "inactive"},
        )
        logs = uow.sync_logs.list_for_run(run.id)
        uow.commit()

    assert [log.id for log in logs] == [error_log.id, skipped_log.id]
    assert skipped_log.odoo_id is None
    assert error_log.payload_snapshot == {"field": "name"}


def test_sync_log_invalid_payload_and_missing_run(uow_factory: UowFactory) -> None:
    with pytest.raises(EntityNotFoundError), uow_factory() as uow:
        uow.sync_logs.add(999, "contact", 1, "fetch", "success", None, None, None)

    with pytest.raises(PersistenceSerializationError), uow_factory() as uow:
        run = uow.sync_runs.create("full", None, None)
        uow.sync_logs.add(
            run.id,
            "contact",
            1,
            "fetch",
            "success",
            None,
            None,
            {"bad": object()},
        )


def test_sync_log_cascades_with_sync_run(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
) -> None:
    with uow_factory() as uow:
        run = uow.sync_runs.create("full", None, None)
        uow.sync_logs.add(run.id, "contact", 1, "fetch", "success", None, None, None)
        uow.commit()
        run_id = run.id

    with session_factory() as session:
        session.execute(delete(SyncRun).where(SyncRun.id == run_id))
        session.commit()

    with session_factory() as session:
        assert session.scalars(select(SyncLog).where(SyncLog.sync_run_id == run_id)).all() == []
