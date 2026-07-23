from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker
from tests.integration.sync.conftest import (
    FakeERPReader,
    ServiceFactory,
    bad,
    contact,
    dt,
    ok,
    order,
    page,
)

from odoo_sync.domain.sync import SyncEntity, SyncRequest, SyncStatus, SyncType
from odoo_sync.infrastructure.database.models import Contact
from odoo_sync.infrastructure.database.models.sync_log import SyncLog


def test_mapping_error_is_logged_and_processing_continues(
    session_factory: sessionmaker[Session],
    service_factory: ServiceFactory,
) -> None:
    reader = FakeERPReader(
        {
            SyncEntity.CONTACT: [
                page(ok(contact(101)), bad(SyncEntity.CONTACT, 102), ok(contact(103)))
            ]
        }
    )

    result = service_factory(reader, [dt(10)]).run(SyncRequest(SyncType.FULL, 3))

    assert result.status == SyncStatus.COMPLETED_WITH_ERRORS
    assert result.counters.fetched == 3
    assert result.counters.failed == 1
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Contact)) == 2
        log = session.scalar(select(SyncLog))
        assert log is not None
        assert log.operation == "map"
        assert log.odoo_id == 102


def test_missing_dependency_rolls_back_one_record_and_continues(
    session_factory: sessionmaker[Session],
    service_factory: ServiceFactory,
) -> None:
    reader = FakeERPReader({SyncEntity.SALE_ORDER: [page(ok(order(301, 999)))]})

    result = service_factory(reader, [dt(10)]).run(SyncRequest(SyncType.FULL, 2))

    assert result.status == SyncStatus.COMPLETED_WITH_ERRORS
    assert result.counters.failed == 1
    with session_factory() as session:
        log = session.scalar(select(SyncLog))
        assert log is not None
        assert log.operation == "insert"
