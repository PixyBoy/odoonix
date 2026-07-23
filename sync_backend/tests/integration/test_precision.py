from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from odoo_sync.infrastructure.database.models import Contact, Product, SaleOrder, SaleOrderLine
from odoo_sync.infrastructure.database.session import SessionFactory

pytestmark = pytest.mark.integration


def test_decimal_precision_and_timezone_timestamps(session_factory: SessionFactory) -> None:
    session = session_factory()
    try:
        contact = Contact(odoo_id=1, name="Phoenix University")
        product = Product(
            odoo_id=2,
            name="Precision Course",
            sale_price=Decimal("123.45"),
            product_type="consu",
        )
        order = SaleOrder(
            odoo_id=3,
            order_number="S00001",
            customer=contact,
            order_date=datetime.now(UTC),
            state="draft",
            total_amount=Decimal("370.35"),
        )
        line = SaleOrderLine(
            odoo_id=4,
            sale_order=order,
            product=product,
            quantity=Decimal("3.0001"),
            unit_price=Decimal("123.45"),
            subtotal=Decimal("370.35"),
        )
        session.add_all([contact, product, order, line])
        session.commit()
        session.refresh(line)
        session.refresh(product)

        assert isinstance(product.sale_price, Decimal)
        assert product.sale_price == Decimal("123.45")
        assert isinstance(line.quantity, Decimal)
        assert line.quantity == Decimal("3.0001")
        assert isinstance(line.unit_price, Decimal)
        assert line.unit_price == Decimal("123.45")
        assert line.created_at.tzinfo is not None
        assert line.updated_at.tzinfo is not None
    finally:
        session.close()
