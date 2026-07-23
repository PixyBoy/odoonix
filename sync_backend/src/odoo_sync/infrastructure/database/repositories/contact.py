from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.orm import Session

from odoo_sync.domain.contracts import ContactData
from odoo_sync.domain.persistence import PersistenceAction, PersistenceResult
from odoo_sync.infrastructure.database.models import Contact
from odoo_sync.infrastructure.database.repositories.common import (
    assign_changed,
    flush_insert,
    flush_update,
    get_by_odoo_id,
    get_by_odoo_ids,
    get_ids_by_odoo_ids,
)


class SqlAlchemyContactRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_odoo_id(self, odoo_id: int) -> Contact | None:
        return get_by_odoo_id(self.session, Contact, odoo_id)

    def get_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, Contact]:
        return get_by_odoo_ids(self.session, Contact, odoo_ids)

    def get_ids_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, int]:
        return get_ids_by_odoo_ids(self.session, Contact, odoo_ids)

    def upsert(self, data: ContactData) -> PersistenceResult[Contact]:
        existing = self.get_by_odoo_id(data.odoo_id)
        values = {
            "name": data.name,
            "email": data.email,
            "phone": data.phone,
            "mobile": data.mobile,
            "active": data.active,
            "odoo_write_date": data.odoo_write_date,
        }
        if existing is None:
            return flush_insert(
                self.session,
                Contact(odoo_id=data.odoo_id, **values),
                entity_type="contact",
                odoo_id=data.odoo_id,
            )
        if not assign_changed(existing, values):
            return PersistenceResult(PersistenceAction.UNCHANGED, existing)
        return flush_update(self.session, existing, entity_type="contact", odoo_id=data.odoo_id)
