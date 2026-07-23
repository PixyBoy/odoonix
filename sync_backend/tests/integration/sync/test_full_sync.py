from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from tests.integration.sync.conftest import (
    FakeERPReader,
    RecordingLogger,
    ServiceFactory,
    dt,
    standard_pages,
)

from odoo_sync.domain.sync import SyncRequest, SyncStatus, SyncType
from odoo_sync.infrastructure.database.models import Contact, Product, SaleOrder, SaleOrderLine
from odoo_sync.infrastructure.database.models.sync_run import SyncRun


def test_full_sync_inserts_all_entities_in_dependency_order(
    session_factory: sessionmaker[Session],
    service_factory: ServiceFactory,
) -> None:
    reader = FakeERPReader(standard_pages())
    service = service_factory(reader, [dt(10)])

    result = service.run(SyncRequest(SyncType.FULL, 2))

    assert result.status == SyncStatus.COMPLETED
    assert result.counters.fetched == 4
    assert result.counters.inserted == 4
    assert [call[0].value for call in reader.calls] == [
        "contact",
        "product",
        "sale_order",
        "sale_order_line",
    ]
    with session_factory() as session:
        assert session.scalar(select(Contact).where(Contact.odoo_id == 101)) is not None
        assert session.scalar(select(Product).where(Product.odoo_id == 201)) is not None
        assert session.scalar(select(SaleOrder).where(SaleOrder.odoo_id == 301)) is not None
        assert session.scalar(select(SaleOrderLine).where(SaleOrderLine.odoo_id == 401)) is not None
        run = session.scalar(select(SyncRun))
        assert run is not None
        assert run.status == "completed"


def test_full_sync_reconciles_stale_running_runs_before_creating_new_run(
    session_factory: sessionmaker[Session],
    service_factory: ServiceFactory,
) -> None:
    now = datetime(2026, 7, 23, 12, 30, tzinfo=UTC)
    with session_factory() as session:
        stale = SyncRun(
            sync_type="full",
            status="running",
            started_at=now - timedelta(hours=1),
            watermark_from=None,
            watermark_to=now,
            fetched_count=0,
            inserted_count=0,
            updated_count=0,
            unchanged_count=0,
            failed_count=0,
        )
        session.add(stale)
        session.commit()
        stale_id = stale.id

    logger = RecordingLogger()
    service = service_factory(FakeERPReader(standard_pages()), [now], logger=logger)

    result = service.run(SyncRequest(SyncType.FULL, 2))

    assert result.status == SyncStatus.COMPLETED
    with session_factory() as session:
        stale_run = session.get(SyncRun, stale_id)
        assert stale_run is not None
        assert stale_run.status == "failed"
        assert stale_run.finished_at == now
        assert session.scalars(select(SyncRun).order_by(SyncRun.id)).all()[-1].status == "completed"
    assert any(event == "stale_sync_runs_reconciled" for event, _ in logger.events)
