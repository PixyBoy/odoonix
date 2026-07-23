from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from odoo_sync.infrastructure.database.models import (
    Contact,
    Product,
    SaleOrder,
    SaleOrderLine,
    SyncLog,
    SyncRun,
)
from odoo_sync.infrastructure.database.session import SessionFactory

pytestmark = pytest.mark.integration


def expect_integrity_error(session: Session) -> None:
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def create_contact(session: Session, odoo_id: int = 100) -> Contact:
    contact = Contact(odoo_id=odoo_id, name="Phoenix University")
    session.add(contact)
    session.commit()
    return contact


def create_product(session: Session, odoo_id: int = 200) -> Product:
    product = Product(
        odoo_id=odoo_id,
        name="Python Backend Fundamentals",
        sale_price=Decimal("120.00"),
        product_type="consu",
    )
    session.add(product)
    session.commit()
    return product


def create_order(session: Session, contact: Contact, odoo_id: int = 300) -> SaleOrder:
    order = SaleOrder(
        odoo_id=odoo_id,
        order_number="S00001",
        customer_id=contact.id,
        order_date=datetime.now(UTC),
        state="draft",
        total_amount=Decimal("120.00"),
    )
    session.add(order)
    session.commit()
    return order


def test_duplicate_odoo_ids_fail(session_factory: SessionFactory) -> None:
    session = session_factory()
    try:
        contact = create_contact(session)
        product = create_product(session)
        order = create_order(session, contact)
        line = SaleOrderLine(
            odoo_id=400,
            sale_order_id=order.id,
            product_id=product.id,
            quantity=Decimal("1.0000"),
            unit_price=Decimal("120.00"),
            subtotal=Decimal("120.00"),
        )
        session.add(line)
        session.commit()

        session.add(Contact(odoo_id=contact.odoo_id, name="Duplicate"))
        expect_integrity_error(session)
        session.add(
            Product(
                odoo_id=product.odoo_id,
                name="Duplicate",
                sale_price=Decimal("1"),
                product_type="consu",
            )
        )
        expect_integrity_error(session)
        session.add(
            SaleOrder(
                odoo_id=order.odoo_id,
                order_number="S00002",
                customer_id=contact.id,
                order_date=datetime.now(UTC),
                state="draft",
                total_amount=Decimal("1.00"),
            )
        )
        expect_integrity_error(session)
        session.add(
            SaleOrderLine(
                odoo_id=line.odoo_id,
                sale_order_id=order.id,
                product_id=product.id,
                quantity=Decimal("1.0000"),
                unit_price=Decimal("1.00"),
                subtotal=Decimal("1.00"),
            )
        )
        expect_integrity_error(session)
    finally:
        session.close()


def test_unknown_foreign_keys_fail(session_factory: SessionFactory) -> None:
    session = session_factory()
    try:
        product = create_product(session)
        contact = create_contact(session)
        order = create_order(session, contact)

        session.add(
            SaleOrder(
                odoo_id=301,
                order_number="S00003",
                customer_id=999999,
                order_date=datetime.now(UTC),
                state="draft",
                total_amount=Decimal("1.00"),
            )
        )
        expect_integrity_error(session)

        session.add(
            SaleOrderLine(
                odoo_id=401,
                sale_order_id=999999,
                product_id=product.id,
                quantity=Decimal("1.0000"),
                unit_price=Decimal("1.00"),
                subtotal=Decimal("1.00"),
            )
        )
        expect_integrity_error(session)

        session.add(
            SaleOrderLine(
                odoo_id=402,
                sale_order_id=order.id,
                product_id=999999,
                quantity=Decimal("1.0000"),
                unit_price=Decimal("1.00"),
                subtotal=Decimal("1.00"),
            )
        )
        expect_integrity_error(session)
    finally:
        session.close()


@pytest.mark.parametrize(
    "entity",
    [
        Product(odoo_id=201, name="Bad", sale_price=Decimal("-0.01"), product_type="consu"),
        SaleOrderLine(
            odoo_id=401,
            sale_order_id=1,
            product_id=1,
            quantity=Decimal("0.0000"),
            unit_price=Decimal("1.00"),
            subtotal=Decimal("1.00"),
        ),
        SaleOrderLine(
            odoo_id=402,
            sale_order_id=1,
            product_id=1,
            quantity=Decimal("1.0000"),
            unit_price=Decimal("-0.01"),
            subtotal=Decimal("1.00"),
        ),
        SaleOrderLine(
            odoo_id=403,
            sale_order_id=1,
            product_id=1,
            quantity=Decimal("1.0000"),
            unit_price=Decimal("1.00"),
            subtotal=Decimal("-0.01"),
        ),
    ],
)
def test_money_and_quantity_check_constraints_fail(
    session_factory: SessionFactory,
    entity: object,
) -> None:
    session = session_factory()
    try:
        contact = create_contact(session)
        product = create_product(session)
        order = create_order(session, contact)
        if isinstance(entity, SaleOrderLine):
            entity.sale_order_id = order.id
            entity.product_id = product.id
        session.add(entity)
        expect_integrity_error(session)
    finally:
        session.close()


def test_sync_run_and_log_constraints_fail(session_factory: SessionFactory) -> None:
    session = session_factory()
    try:
        now = datetime.now(UTC)
        session.add(SyncRun(sync_type="bad", status="pending", started_at=now))
        expect_integrity_error(session)
        session.add(SyncRun(sync_type="full", status="bad", started_at=now))
        expect_integrity_error(session)
        session.add(SyncRun(sync_type="full", status="pending", started_at=now, fetched_count=-1))
        expect_integrity_error(session)
        session.add(
            SyncRun(
                sync_type="full",
                status="pending",
                started_at=now,
                finished_at=now - timedelta(seconds=1),
            )
        )
        expect_integrity_error(session)

        sync_run = SyncRun(sync_type="full", status="pending", started_at=now)
        session.add(sync_run)
        session.commit()

        session.add(
            SyncLog(
                sync_run_id=sync_run.id, entity_type="contact", operation="bad", status="success"
            )
        )
        expect_integrity_error(session)
        session.add(
            SyncLog(sync_run_id=sync_run.id, entity_type="contact", operation="fetch", status="bad")
        )
        expect_integrity_error(session)
    finally:
        session.close()
