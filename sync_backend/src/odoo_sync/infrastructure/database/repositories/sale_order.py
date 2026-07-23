from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.orm import Session

from odoo_sync.domain.contracts import SaleOrderData
from odoo_sync.domain.persistence import PersistenceAction, PersistenceResult
from odoo_sync.infrastructure.database.exceptions import MissingDependencyError
from odoo_sync.infrastructure.database.models import Contact, SaleOrder
from odoo_sync.infrastructure.database.repositories.common import (
    assign_changed,
    flush_insert,
    flush_update,
    get_by_odoo_id,
    get_by_odoo_ids,
    get_ids_by_odoo_ids,
)


class SqlAlchemySaleOrderRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_odoo_id(self, odoo_id: int) -> SaleOrder | None:
        return get_by_odoo_id(self.session, SaleOrder, odoo_id)

    def get_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, SaleOrder]:
        return get_by_odoo_ids(self.session, SaleOrder, odoo_ids)

    def get_ids_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, int]:
        return get_ids_by_odoo_ids(self.session, SaleOrder, odoo_ids)

    def upsert(self, data: SaleOrderData) -> PersistenceResult[SaleOrder]:
        customer = get_by_odoo_id(self.session, Contact, data.customer_odoo_id)
        if customer is None:
            raise MissingDependencyError(
                "contact dependency is missing",
                context={"entity_type": "sale_order", "missing_odoo_id": data.customer_odoo_id},
            )
        return self.upsert_with_customer_id(data, customer.id)

    def upsert_with_customer_id(
        self,
        data: SaleOrderData,
        customer_id: int,
    ) -> PersistenceResult[SaleOrder]:
        existing = self.get_by_odoo_id(data.odoo_id)
        values = {
            "order_number": data.order_number,
            "customer_id": customer_id,
            "order_date": data.order_date,
            "state": data.state,
            "total_amount": data.total_amount,
            "odoo_write_date": data.odoo_write_date,
        }
        if existing is None:
            return flush_insert(
                self.session,
                SaleOrder(odoo_id=data.odoo_id, **values),
                entity_type="sale_order",
                odoo_id=data.odoo_id,
            )
        if not assign_changed(existing, values):
            return PersistenceResult(PersistenceAction.UNCHANGED, existing)
        return flush_update(self.session, existing, entity_type="sale_order", odoo_id=data.odoo_id)
