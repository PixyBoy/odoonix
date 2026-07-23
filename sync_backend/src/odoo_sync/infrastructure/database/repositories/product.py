from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.orm import Session

from odoo_sync.domain.contracts import ProductData
from odoo_sync.domain.persistence import PersistenceAction, PersistenceResult
from odoo_sync.infrastructure.database.models import Product
from odoo_sync.infrastructure.database.repositories.common import (
    assign_changed,
    flush_insert,
    flush_update,
    get_by_odoo_id,
    get_by_odoo_ids,
    get_ids_by_odoo_ids,
)


class SqlAlchemyProductRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_odoo_id(self, odoo_id: int) -> Product | None:
        return get_by_odoo_id(self.session, Product, odoo_id)

    def get_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, Product]:
        return get_by_odoo_ids(self.session, Product, odoo_ids)

    def get_ids_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, int]:
        return get_ids_by_odoo_ids(self.session, Product, odoo_ids)

    def upsert(self, data: ProductData) -> PersistenceResult[Product]:
        existing = self.get_by_odoo_id(data.odoo_id)
        values = {
            "name": data.name,
            "internal_reference": data.internal_reference,
            "sale_price": data.sale_price,
            "product_type": data.product_type,
            "active": data.active,
            "odoo_write_date": data.odoo_write_date,
        }
        if existing is None:
            return flush_insert(
                self.session,
                Product(odoo_id=data.odoo_id, **values),
                entity_type="product",
                odoo_id=data.odoo_id,
            )
        if not assign_changed(existing, values):
            return PersistenceResult(PersistenceAction.UNCHANGED, existing)
        return flush_update(self.session, existing, entity_type="product", odoo_id=data.odoo_id)
