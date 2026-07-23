from __future__ import annotations

from collections.abc import Iterable

import pytest

from odoo_sync.infrastructure.odoo import OdooERPAdapter
from tests.integration.odoo.conftest import (
    CONTACTS,
    PRODUCTS,
    SALE_ORDER_LINES,
    SALE_ORDERS,
    by_seed_id,
    fetch_all_pages,
)

pytestmark = pytest.mark.odoo_integration


@pytest.mark.parametrize(
    ("external_names", "fetcher_name"),
    [
        (CONTACTS.keys(), "fetch_contacts_page"),
        (PRODUCTS.keys(), "fetch_products_page"),
        (SALE_ORDERS, "fetch_sale_orders_page"),
        (SALE_ORDER_LINES, "fetch_sale_order_lines_page"),
    ],
)
def test_keyset_pagination_returns_seeded_records_without_duplicates(
    odoo_adapter: OdooERPAdapter,
    seed_ids: dict[str, int],
    external_names: Iterable[str],
    fetcher_name: str,
) -> None:
    items = fetch_all_pages(getattr(odoo_adapter, fetcher_name), page_size=2)
    seeded = by_seed_id(items, seed_ids, external_names)

    assert set(external_names).issubset(seeded)
