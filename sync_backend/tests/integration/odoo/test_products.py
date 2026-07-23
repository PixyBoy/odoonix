from __future__ import annotations

import pytest

from odoo_sync.infrastructure.odoo import OdooERPAdapter
from tests.integration.odoo.conftest import PRODUCTS, by_seed_id, fetch_all_pages

pytestmark = pytest.mark.odoo_integration


def test_seeded_products_are_readable(
    odoo_adapter: OdooERPAdapter,
    seed_ids: dict[str, int],
) -> None:
    seeded = by_seed_id(fetch_all_pages(odoo_adapter.fetch_products_page), seed_ids, PRODUCTS)

    assert set(PRODUCTS).issubset(seeded)
    for external_name, (name, reference) in PRODUCTS.items():
        product = seeded[external_name]
        assert product.odoo_id == seed_ids[external_name]
        assert product.name == name
        assert product.internal_reference == reference
        assert product.sale_price >= 0
        assert product.product_type in {"consu", "service"}
        assert product.active is True
        assert product.odoo_write_date is not None
