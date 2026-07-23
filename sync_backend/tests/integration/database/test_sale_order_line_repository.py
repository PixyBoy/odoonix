from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.domain.persistence import PersistenceAction
from odoo_sync.infrastructure.database.exceptions import MissingDependencyError
from odoo_sync.infrastructure.database.models import SaleOrderLine

from .conftest import (
    SeedContactProductOrder,
    UowFactory,
    contact_data,
    product_data,
    sale_order_data,
    sale_order_line_data,
)


def test_sale_order_line_insert_update_unchanged_and_internal_relationships(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
    capture_updates: list[str],
) -> None:
    with uow_factory() as uow:
        contact = uow.contacts.upsert(contact_data())
        product = uow.products.upsert(product_data(odoo_id=201))
        other_product = uow.products.upsert(product_data(odoo_id=202, name="Other"))
        order = uow.sale_orders.upsert(sale_order_data(customer_odoo_id=contact.entity.odoo_id))
        line = uow.sale_order_lines.upsert(sale_order_line_data())
        uow.commit()

    assert line.action is PersistenceAction.INSERTED
    assert line.entity.sale_order_id == order.entity.id
    assert line.entity.product_id == product.entity.id
    assert line.entity.sale_order_id != 301
    assert line.entity.product_id != 201

    with uow_factory() as uow:
        updated = uow.sale_order_lines.upsert(
            sale_order_line_data(product_odoo_id=202, quantity=Decimal("3.0000"))
        )
        uow.commit()

    assert updated.action is PersistenceAction.UPDATED
    assert updated.entity.product_id == other_product.entity.id

    with session_factory() as session:
        before = session.scalar(
            select(SaleOrderLine.updated_at).where(SaleOrderLine.odoo_id == 401)
        )

    capture_updates.clear()
    with uow_factory() as uow:
        unchanged = uow.sale_order_lines.upsert(
            sale_order_line_data(product_odoo_id=202, quantity=Decimal("3.0000"))
        )
        uow.commit()

    with session_factory() as session:
        after = session.scalar(select(SaleOrderLine.updated_at).where(SaleOrderLine.odoo_id == 401))

    assert unchanged.action is PersistenceAction.UNCHANGED
    assert capture_updates == []
    assert after == before


def test_sale_order_line_missing_dependencies_duplicate_and_precision(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
    seed_contact_product_order: SeedContactProductOrder,
) -> None:
    seed_contact_product_order()
    with pytest.raises(MissingDependencyError), uow_factory() as uow:
        uow.sale_order_lines.upsert(sale_order_line_data(sale_order_odoo_id=999))

    with pytest.raises(MissingDependencyError), uow_factory() as uow:
        uow.sale_order_lines.upsert(sale_order_line_data(product_odoo_id=999))

    with uow_factory() as uow:
        line = uow.sale_order_lines.upsert(sale_order_line_data(quantity=Decimal("1.2345")))
        uow.commit()

    assert line.entity.quantity == Decimal("1.2345")

    with session_factory() as session:
        session.add(
            SaleOrderLine(
                odoo_id=401,
                sale_order_id=line.entity.sale_order_id,
                product_id=line.entity.product_id,
                quantity=Decimal("1.0000"),
                unit_price=Decimal("1.00"),
                subtotal=Decimal("1.00"),
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
