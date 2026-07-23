from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker
from tests.integration.sync.conftest import FakeERPReader, ServiceFactory, dt, standard_pages

from odoo_sync.domain.sync import SyncRequest, SyncStatus, SyncType
from odoo_sync.infrastructure.database.models import Contact


def test_full_sync_rerun_is_unchanged_without_duplicates(
    session_factory: sessionmaker[Session],
    service_factory: ServiceFactory,
) -> None:
    service_factory(FakeERPReader(standard_pages()), [dt(10)]).run(SyncRequest(SyncType.FULL, 2))
    with session_factory() as session:
        first_updated_at = session.scalar(select(Contact.updated_at).where(Contact.odoo_id == 101))

    result = service_factory(FakeERPReader(standard_pages()), [dt(11)]).run(
        SyncRequest(SyncType.FULL, 2)
    )

    assert result.status == SyncStatus.COMPLETED
    assert result.counters.unchanged == 4
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Contact)) == 1
        assert (
            session.scalar(select(Contact.updated_at).where(Contact.odoo_id == 101))
            == first_updated_at
        )
