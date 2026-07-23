from __future__ import annotations

from tests.integration.sync.conftest import (
    FakeERPReader,
    ServiceFactory,
    contact,
    dt,
    ok,
    page,
    standard_pages,
)

from odoo_sync.domain.sync import SyncEntity, SyncRequest, SyncStatus, SyncType


def test_incremental_sync_uses_latest_successful_baseline(
    service_factory: ServiceFactory,
) -> None:
    service_factory(FakeERPReader(standard_pages()), [dt(10)]).run(SyncRequest(SyncType.FULL, 2))
    pages = standard_pages()
    pages[SyncEntity.CONTACT] = [page(ok(contact(101, "Updated Contact")))]
    reader = FakeERPReader(pages)

    result = service_factory(reader, [dt(20)]).run(SyncRequest(SyncType.INCREMENTAL, 2))

    assert result.status == SyncStatus.COMPLETED
    assert result.watermark_from == dt(10)
    assert all(call[1].updated_after == dt(10) for call in reader.calls)
    assert all(call[1].updated_until == dt(20) for call in reader.calls)


def test_incremental_without_baseline_fails_audibly(
    service_factory: ServiceFactory,
) -> None:
    result = service_factory(FakeERPReader({}), [dt(20), dt(21)]).run(
        SyncRequest(SyncType.INCREMENTAL, 2)
    )

    assert result.status == SyncStatus.FAILED
    assert result.counters.fetched == 0
