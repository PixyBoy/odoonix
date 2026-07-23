from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.domain.persistence import PersistenceAction
from odoo_sync.infrastructure.database.exceptions import MissingDependencyError
from odoo_sync.infrastructure.database.models import Contact, SaleOrder

from .conftest import UowFactory, contact_data, sale_order_data


def test_sale_order_insert_update_unchanged_and_internal_customer_id(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
    capture_updates: list[str],
) -> None:
    with uow_factory() as uow:
        contact = uow.contacts.upsert(contact_data(odoo_id=101))
        other = uow.contacts.upsert(contact_data(odoo_id=102, name="Other"))
        order = uow.sale_orders.upsert(sale_order_data(customer_odoo_id=101))
        uow.commit()

    assert order.action is PersistenceAction.INSERTED
    assert order.entity.customer_id == contact.entity.id
    assert order.entity.customer_id != 101

    with uow_factory() as uow:
        updated = uow.sale_orders.upsert(
            sale_order_data(customer_odoo_id=102, total=Decimal("30.50"))
        )
        uow.commit()

    assert updated.action is PersistenceAction.UPDATED
    assert updated.entity.customer_id == other.entity.id

    with session_factory() as session:
        before = session.scalar(select(SaleOrder.updated_at).where(SaleOrder.odoo_id == 301))

    capture_updates.clear()
    with uow_factory() as uow:
        unchanged = uow.sale_orders.upsert(
            sale_order_data(customer_odoo_id=102, total=Decimal("30.50"))
        )
        uow.commit()

    with session_factory() as session:
        after = session.scalar(select(SaleOrder.updated_at).where(SaleOrder.odoo_id == 301))

    assert unchanged.action is PersistenceAction.UNCHANGED
    assert capture_updates == []
    assert after == before


def test_sale_order_missing_contact_and_duplicate_protection(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
) -> None:
    with pytest.raises(MissingDependencyError) as exc_info, uow_factory() as uow:
        uow.sale_orders.upsert(sale_order_data(customer_odoo_id=999))

    assert exc_info.value.context["missing_odoo_id"] == 999

    with session_factory() as session:
        contact = Contact(odoo_id=800, name="Contact", active=True)
        session.add(contact)
        session.flush()
        session.add_all(
            [
                SaleOrder(
                    odoo_id=801,
                    order_number="A",
                    customer_id=contact.id,
                    order_date=sale_order_data().order_date,
                    state="sale",
                    total_amount=Decimal("1.00"),
                ),
                SaleOrder(
                    odoo_id=801,
                    order_number="B",
                    customer_id=contact.id,
                    order_date=sale_order_data().order_date,
                    state="sale",
                    total_amount=Decimal("1.00"),
                ),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()
