from __future__ import annotations

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker
from tests.integration.sync.conftest import (
    FakeERPReader,
    RecordingLogger,
    ServiceFactory,
    contact,
    dt,
    ok,
    page,
)

from odoo_sync.application.exceptions import SyncFatalError
from odoo_sync.application.services import ShutdownSignal
from odoo_sync.domain.sync import SyncEntity, SyncRequest, SyncStatus, SyncType
from odoo_sync.infrastructure.database.models import Contact


def test_fatal_page_failure_preserves_previous_commits(
    session_factory: sessionmaker[Session],
    service_factory: ServiceFactory,
) -> None:
    reader = FakeERPReader(
        {SyncEntity.CONTACT: [page(ok(contact(101)), has_more=True), page(ok(contact(102)))]}
    )
    reader.fail_after_contact_page = True

    with pytest.raises(SyncFatalError):
        service_factory(reader, [dt(10)]).run(SyncRequest(SyncType.FULL, 1))

    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Contact)) == 1


def test_graceful_cancel_stops_after_current_record(
    session_factory: sessionmaker[Session],
    service_factory: ServiceFactory,
) -> None:
    shutdown = ShutdownSignal()
    logger = RecordingLogger(shutdown, cancel_after_insert=True)
    reader = FakeERPReader({SyncEntity.CONTACT: [page(ok(contact(101)), ok(contact(102)))]})

    result = service_factory(reader, [dt(10)], shutdown, logger).run(SyncRequest(SyncType.FULL, 2))

    assert result.status == SyncStatus.CANCELLED
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Contact)) == 1
