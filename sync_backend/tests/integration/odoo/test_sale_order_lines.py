from __future__ import annotations

import pytest

from odoo_sync.infrastructure.odoo import OdooERPAdapter
from tests.integration.odoo.conftest import SALE_ORDER_LINES, by_seed_id, fetch_all_pages

pytestmark = pytest.mark.odoo_integration


def test_seeded_sale_order_lines_are_readable(
    odoo_adapter: OdooERPAdapter,
    seed_ids: dict[str, int],
) -> None:
    seeded = by_seed_id(
        fetch_all_pages(odoo_adapter.fetch_sale_order_lines_page),
        seed_ids,
        SALE_ORDER_LINES,
    )

    assert set(SALE_ORDER_LINES).issubset(seeded)
    for external_name in SALE_ORDER_LINES:
        line = seeded[external_name]
        assert line.odoo_id == seed_ids[external_name]
        assert line.sale_order_odoo_id in seed_ids.values()
        assert line.product_odoo_id in seed_ids.values()
        assert line.quantity > 0
        assert line.unit_price >= 0
        assert line.subtotal >= 0
        assert line.odoo_write_date is not None
