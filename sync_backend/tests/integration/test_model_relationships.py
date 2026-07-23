from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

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


def test_entity_relationships_and_delete_behavior(session_factory: SessionFactory) -> None:
    session = session_factory()
    try:
        contact = Contact(odoo_id=1, name="Phoenix University")
        product = Product(
            odoo_id=2,
            name="Python Backend Fundamentals",
            sale_price=Decimal("120.00"),
            product_type="consu",
        )
        order = SaleOrder(
            odoo_id=3,
            order_number="S00001",
            customer=contact,
            order_date=datetime.now(UTC),
            state="draft",
            total_amount=Decimal("120.00"),
        )
        line = SaleOrderLine(
            odoo_id=4,
            sale_order=order,
            product=product,
            quantity=Decimal("1.0000"),
            unit_price=Decimal("120.00"),
            subtotal=Decimal("120.00"),
        )
        session.add_all([contact, product, order, line])
        session.commit()

        assert contact.sale_orders[0].id == order.id
        assert order.customer.id == contact.id
        assert order.lines[0].id == line.id
        assert line.sale_order.id == order.id
        assert product.sale_order_lines[0].id == line.id
        assert line.product.id == product.id

        session.delete(product)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        session.delete(contact)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        line_id = line.id
        session.delete(order)
        session.commit()
        session.expire_all()
        assert session.get(SaleOrderLine, line_id) is None
    finally:
        session.close()


def test_sync_run_log_relationship_and_delete_behavior(session_factory: SessionFactory) -> None:
    session = session_factory()
    try:
        sync_run = SyncRun(
            sync_type="full",
            status="pending",
            started_at=datetime.now(UTC),
        )
        sync_log = SyncLog(
            sync_run=sync_run,
            entity_type="contact",
            operation="fetch",
            status="success",
            payload_snapshot={"odoo_id": 1},
        )
        session.add_all([sync_run, sync_log])
        session.commit()

        assert sync_run.logs[0].id == sync_log.id
        assert sync_log.sync_run.id == sync_run.id

        sync_log_id = sync_log.id
        session.delete(sync_run)
        session.commit()
        assert session.get(SyncLog, sync_log_id) is None
    finally:
        session.close()
