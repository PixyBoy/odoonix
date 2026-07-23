from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.orm import Session

from odoo_sync.domain.contracts import SaleOrderLineData
from odoo_sync.domain.persistence import PersistenceAction, PersistenceResult
from odoo_sync.infrastructure.database.exceptions import MissingDependencyError
from odoo_sync.infrastructure.database.models import Product, SaleOrder, SaleOrderLine
from odoo_sync.infrastructure.database.repositories.common import (
    assign_changed,
    flush_insert,
    flush_update,
    get_by_odoo_id,
    get_by_odoo_ids,
)


class SqlAlchemySaleOrderLineRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_odoo_id(self, odoo_id: int) -> SaleOrderLine | None:
        return get_by_odoo_id(self.session, SaleOrderLine, odoo_id)

    def get_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, SaleOrderLine]:
        return get_by_odoo_ids(self.session, SaleOrderLine, odoo_ids)

    def upsert(self, data: SaleOrderLineData) -> PersistenceResult[SaleOrderLine]:
        sale_order = get_by_odoo_id(self.session, SaleOrder, data.sale_order_odoo_id)
        if sale_order is None:
            raise MissingDependencyError(
                "sale order dependency is missing",
                context={
                    "entity_type": "sale_order_line",
                    "missing_odoo_id": data.sale_order_odoo_id,
                },
            )
        product = get_by_odoo_id(self.session, Product, data.product_odoo_id)
        if product is None:
            raise MissingDependencyError(
                "product dependency is missing",
                context={"entity_type": "sale_order_line", "missing_odoo_id": data.product_odoo_id},
            )
        return self.upsert_with_internal_ids(data, sale_order.id, product.id)

    def upsert_with_internal_ids(
        self,
        data: SaleOrderLineData,
        sale_order_id: int,
        product_id: int,
    ) -> PersistenceResult[SaleOrderLine]:
        existing = self.get_by_odoo_id(data.odoo_id)
        values = {
            "sale_order_id": sale_order_id,
            "product_id": product_id,
            "quantity": data.quantity,
            "unit_price": data.unit_price,
            "subtotal": data.subtotal,
            "odoo_write_date": data.odoo_write_date,
        }
        if existing is None:
            return flush_insert(
                self.session,
                SaleOrderLine(odoo_id=data.odoo_id, **values),
                entity_type="sale_order_line",
                odoo_id=data.odoo_id,
            )
        if not assign_changed(existing, values):
            return PersistenceResult(PersistenceAction.UNCHANGED, existing)
        return flush_update(
            self.session,
            existing,
            entity_type="sale_order_line",
            odoo_id=data.odoo_id,
        )
