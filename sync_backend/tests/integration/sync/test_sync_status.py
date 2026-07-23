from __future__ import annotations

from tests.integration.sync.conftest import FakeERPReader, ServiceFactory, dt, standard_pages

from odoo_sync.application.ports import UnitOfWorkFactory
from odoo_sync.application.services.sync_status_service import SyncStatusService
from odoo_sync.domain.sync import SyncRequest, SyncType


def test_sync_status_service_returns_latest(
    uow_factory: UnitOfWorkFactory,
    service_factory: ServiceFactory,
) -> None:
    result = service_factory(FakeERPReader(standard_pages()), [dt(10)]).run(
        SyncRequest(SyncType.FULL, 2)
    )

    status = SyncStatusService(uow_factory).get_latest()

    assert status is not None
    assert status.id == result.sync_run_id
    assert status.fetched == result.counters.fetched
