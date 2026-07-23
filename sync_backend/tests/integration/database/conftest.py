from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.domain.contracts import ContactData, ProductData, SaleOrderData, SaleOrderLineData
from odoo_sync.infrastructure.database.models import Contact, Product, SaleOrder
from odoo_sync.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork

UowFactory = Callable[[], SqlAlchemyUnitOfWork]
SeedContactProductOrder = Callable[[], tuple[Contact, Product, SaleOrder]]


def dt(minute: int = 0) -> datetime:
    return datetime(2026, 7, 23, 12, minute, tzinfo=UTC)


def contact_data(odoo_id: int = 101, name: str = "Contact 101") -> ContactData:
    return ContactData(
        odoo_id=odoo_id,
        name=name,
        email=f"contact{odoo_id}@example.test",
        phone="111",
        mobile=None,
        active=True,
        odoo_write_date=dt(),
    )


def product_data(
    odoo_id: int = 201,
    name: str = "Product 201",
    price: Decimal = Decimal("10.25"),
    internal_reference: str | None = "SKU-201",
) -> ProductData:
    return ProductData(
        odoo_id=odoo_id,
        name=name,
        internal_reference=internal_reference,
        sale_price=price,
        product_type="consu",
        active=True,
        odoo_write_date=dt(),
    )


def sale_order_data(
    odoo_id: int = 301,
    customer_odoo_id: int = 101,
    total: Decimal = Decimal("20.50"),
) -> SaleOrderData:
    return SaleOrderData(
        odoo_id=odoo_id,
        order_number=f"S{odoo_id}",
        customer_odoo_id=customer_odoo_id,
        order_date=dt(),
        state="sale",
        total_amount=total,
        odoo_write_date=dt(),
    )


def sale_order_line_data(
    odoo_id: int = 401,
    sale_order_odoo_id: int = 301,
    product_odoo_id: int = 201,
    quantity: Decimal = Decimal("2.0000"),
) -> SaleOrderLineData:
    return SaleOrderLineData(
        odoo_id=odoo_id,
        sale_order_odoo_id=sale_order_odoo_id,
        product_odoo_id=product_odoo_id,
        quantity=quantity,
        unit_price=Decimal("10.25"),
        subtotal=Decimal("20.50"),
        odoo_write_date=dt(),
    )


@pytest.fixture
def uow_factory(session_factory: sessionmaker[Session]) -> UowFactory:
    return lambda: SqlAlchemyUnitOfWork(session_factory)


@pytest.fixture
def seed_contact_product_order(
    session_factory: sessionmaker[Session],
) -> SeedContactProductOrder:
    def seed() -> tuple[Contact, Product, SaleOrder]:
        with session_factory() as session:
            contact = Contact(odoo_id=101, name="Contact 101", active=True, odoo_write_date=dt())
            product = Product(
                odoo_id=201,
                name="Product 201",
                internal_reference="SKU-201",
                sale_price=Decimal("10.25"),
                product_type="consu",
                active=True,
                odoo_write_date=dt(),
            )
            session.add_all([contact, product])
            session.flush()
            order = SaleOrder(
                odoo_id=301,
                order_number="S301",
                customer_id=contact.id,
                order_date=dt(),
                state="sale",
                total_amount=Decimal("20.50"),
                odoo_write_date=dt(),
            )
            session.add(order)
            session.commit()
            return contact, product, order

    return seed


@pytest.fixture
def capture_updates(migrated_engine: Engine) -> Iterator[list[str]]:
    statements: list[str] = []

    def before_cursor_execute(
        conn: object,
        cursor: object,
        statement: str,
        parameters: object,
        context: object,
        executemany: bool,
    ) -> None:
        if statement.lstrip().upper().startswith("UPDATE"):
            statements.append(statement)

    event.listen(migrated_engine, "before_cursor_execute", before_cursor_execute)
    try:
        yield statements
    finally:
        event.remove(migrated_engine, "before_cursor_execute", before_cursor_execute)
