from __future__ import annotations

from collections.abc import Callable

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.application.services import SyncService
from odoo_sync.domain.sync import SyncRequest, SyncStatus, SyncType
from odoo_sync.infrastructure.database.models import Contact, Product, SaleOrder, SaleOrderLine
from odoo_sync.infrastructure.database.models.sync_log import SyncLog

pytestmark = pytest.mark.end_to_end


def test_seeded_odoo_full_sync_and_idempotent_rerun(
    live_sync_service: Callable[[], SyncService],
    session_factory: sessionmaker[Session],
    seed_ids: dict[str, int],
) -> None:
    first = live_sync_service().run(SyncRequest(SyncType.FULL, 3))

    assert first.status == SyncStatus.COMPLETED
    assert first.counters.inserted == first.counters.fetched
    with session_factory() as session:
        assert controlled_count(session, Contact, seed_ids, "contact") == 5
        assert controlled_count(session, Product, seed_ids, "product") == 5
        assert controlled_count(session, SaleOrder, seed_ids, "sale_order") == 3
        assert controlled_count(session, SaleOrderLine, seed_ids, "sale_order_line") == 6
        assert session.scalar(select(func.count()).select_from(SyncLog)) == 0

    second = live_sync_service().run(SyncRequest(SyncType.FULL, 4))

    assert second.status == SyncStatus.COMPLETED
    assert second.counters.unchanged == second.counters.fetched


def controlled_count(
    session: Session,
    model: type[Contact] | type[Product] | type[SaleOrder] | type[SaleOrderLine],
    seed_ids: dict[str, int],
    prefix: str,
) -> int:
    ids = [value for name, value in seed_ids.items() if name.startswith(prefix)]
    return (
        session.scalar(select(func.count()).select_from(model).where(model.odoo_id.in_(ids))) or 0
    )
