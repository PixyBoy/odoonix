from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from tests.integration.sync.conftest import FakeERPReader, ServiceFactory, dt, standard_pages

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
