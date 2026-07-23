from __future__ import annotations

import pytest

from odoo_sync.infrastructure.odoo import OdooERPAdapter
from tests.integration.odoo.conftest import SALE_ORDERS, by_seed_id, fetch_all_pages

pytestmark = pytest.mark.odoo_integration


def test_seeded_sale_orders_are_readable(
    odoo_adapter: OdooERPAdapter,
    seed_ids: dict[str, int],
) -> None:
    seeded = by_seed_id(fetch_all_pages(odoo_adapter.fetch_sale_orders_page), seed_ids, SALE_ORDERS)

    assert set(SALE_ORDERS).issubset(seeded)
    for external_name in SALE_ORDERS:
        order = seeded[external_name]
        assert order.odoo_id == seed_ids[external_name]
        assert order.order_number
        assert order.customer_odoo_id in seed_ids.values()
        assert order.state in {"draft", "sale", "cancel"}
        assert order.total_amount >= 0
        assert order.odoo_write_date is not None
