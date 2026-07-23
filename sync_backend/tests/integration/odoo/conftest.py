from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

import pytest

from odoo_sync.config import Settings
from odoo_sync.domain.pagination import FetchPageRequest
from odoo_sync.domain.read_outcome import ReadPage
from odoo_sync.infrastructure.odoo import OdooERPAdapter, OdooXmlRpcClient

SEED_MODULE = "odoonix_sync_seed"

CONTACTS = {
    "contact_001": {
        "name": "Phoenix University",
        "email": "info@phoenix-university.test",
        "phone": "+98-21-88000001",
        "mobile": "+98-912-1000001",
    },
    "contact_002": {
        "name": "Ali Rahimi",
        "email": "ali.rahimi@example.test",
        "phone": "+98-21-88000002",
        "mobile": "+98-912-1000002",
    },
    "contact_003": {
        "name": "Sara Mohammadi",
        "email": "sara.mohammadi@example.test",
        "phone": "+98-21-88000003",
        "mobile": "+98-912-1000003",
    },
    "contact_004": {
        "name": "Reza Karimi",
        "email": "reza.karimi@example.test",
        "phone": "+98-21-88000004",
        "mobile": "+98-912-1000004",
    },
    "contact_005": {
        "name": "Neda Ahmadi",
        "email": "neda.ahmadi@example.test",
        "phone": "+98-21-88000005",
        "mobile": "+98-912-1000005",
    },
}

PRODUCTS = {
    "product_001": ("Python Backend Fundamentals", "PHX-PY-001"),
    "product_002": ("Advanced Odoo Integration", "PHX-ODOO-002"),
    "product_003": ("PostgreSQL Data Modeling", "PHX-PG-003"),
    "product_004": ("Backend Architecture Workshop", "PHX-ARCH-004"),
    "product_005": ("ERP Integration Consulting", "PHX-ERP-005"),
}

SALE_ORDERS = ["sale_order_001", "sale_order_002", "sale_order_003"]
SALE_ORDER_LINES = [f"sale_order_line_{index:03d}" for index in range(1, 7)]


@pytest.fixture(scope="session")
def odoo_settings() -> Settings:
    return Settings()


@pytest.fixture(scope="session")
def odoo_client(odoo_settings: Settings) -> OdooXmlRpcClient:
    return OdooXmlRpcClient(odoo_settings)


@pytest.fixture(scope="session")
def odoo_adapter(odoo_settings: Settings, odoo_client: OdooXmlRpcClient) -> OdooERPAdapter:
    return OdooERPAdapter(odoo_client, odoo_settings)


@pytest.fixture(scope="session")
def seed_ids(odoo_client: OdooXmlRpcClient) -> dict[str, int]:
    names = [*CONTACTS, *PRODUCTS, *SALE_ORDERS, *SALE_ORDER_LINES]
    rows = odoo_client.execute_kw(
        "ir.model.data",
        "search_read",
        [[["module", "=", SEED_MODULE], ["name", "in", names]]],
        {"fields": ["name", "model", "res_id"], "limit": 100, "order": "name asc"},
    )
    assert isinstance(rows, list)
    result = {row["name"]: row["res_id"] for row in rows}
    assert set(result) == set(names)
    return result


def fetch_all_pages(
    fetcher: Callable[[FetchPageRequest], ReadPage[Any]],
    *,
    page_size: int = 20,
    updated_after: Any = None,
    updated_until: Any = None,
) -> tuple[Any, ...]:
    after_id: int | None = None
    items: list[Any] = []
    while True:
        page = fetcher(
            FetchPageRequest(
                page_size=page_size,
                after_id=after_id,
                updated_after=updated_after,
                updated_until=updated_until,
            )
        )
        for outcome in page.items:
            assert outcome.error is None
            assert outcome.data is not None
            items.append(outcome.data)
        if not page.has_more:
            break
        after_id = page.next_after_id
    ids = [item.odoo_id for item in items]
    assert ids == sorted(ids)
    assert len(ids) == len(set(ids))
    return tuple(items)


def by_seed_id(
    items: Iterable[Any],
    seed_ids: dict[str, int],
    external_names: Iterable[str],
) -> dict[str, Any]:
    reverse = {seed_ids[name]: name for name in external_names}
    return {reverse[item.odoo_id]: item for item in items if item.odoo_id in reverse}
