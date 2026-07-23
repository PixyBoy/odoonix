from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from odoo_sync.domain.contracts import ContactData, ProductData, SaleOrderData, SaleOrderLineData
from odoo_sync.domain.pagination import FetchPageRequest, Page


@dataclass(frozen=True, slots=True)
class ConnectionInfo:
    database: str
    user_id: int
    server_version: str


class ERPReader(Protocol):
    def check_connection(self) -> ConnectionInfo: ...

    def fetch_contacts_page(self, request: FetchPageRequest) -> Page[ContactData]: ...

    def fetch_products_page(self, request: FetchPageRequest) -> Page[ProductData]: ...

    def fetch_sale_orders_page(self, request: FetchPageRequest) -> Page[SaleOrderData]: ...

    def fetch_sale_order_lines_page(self, request: FetchPageRequest) -> Page[SaleOrderLineData]: ...
