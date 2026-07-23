from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.infrastructure.database.models import Contact, Product

from .conftest import UowFactory, contact_data, product_data, sale_order_data


def test_explicit_commit_persists(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
) -> None:
    with uow_factory() as uow:
        uow.contacts.upsert(contact_data(odoo_id=1))
        uow.commit()

    with session_factory() as session:
        assert session.scalar(select(Contact).where(Contact.odoo_id == 1)) is not None


def test_missing_commit_rolls_back(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
) -> None:
    with uow_factory() as uow:
        uow.contacts.upsert(contact_data(odoo_id=2))

    with session_factory() as session:
        assert session.scalar(select(Contact).where(Contact.odoo_id == 2)) is None


def test_exception_rolls_back(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
) -> None:
    with pytest.raises(RuntimeError), uow_factory() as uow:
        uow.contacts.upsert(contact_data(odoo_id=3))
        raise RuntimeError("boom")

    with session_factory() as session:
        assert session.scalar(select(Contact).where(Contact.odoo_id == 3)) is None


def test_multiple_writes_commit_atomically(uow_factory: UowFactory) -> None:
    with uow_factory() as uow:
        contact = uow.contacts.upsert(contact_data(odoo_id=4))
        product = uow.products.upsert(product_data(odoo_id=5))
        order = uow.sale_orders.upsert(sale_order_data(odoo_id=6, customer_odoo_id=4))
        uow.commit()

    assert contact.entity.id is not None
    assert product.entity.id is not None
    assert order.entity.id is not None


def test_one_failed_write_rolls_back_all_writes_in_same_uow(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
) -> None:
    with pytest.raises(IntegrityError), uow_factory() as uow:
        uow.contacts.upsert(contact_data(odoo_id=7))
        uow.products.session.add(
            Product(
                odoo_id=8,
                name="Bad",
                sale_price=Decimal("-1.00"),
                product_type="consu",
                active=True,
            )
        )
        uow.products.session.flush()
        uow.commit()

    with session_factory() as session:
        assert session.scalar(select(Contact).where(Contact.odoo_id == 7)) is None
        assert session.scalar(select(Product).where(Product.odoo_id == 8)) is None


def test_new_unit_of_work_works_after_failure(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
) -> None:
    with pytest.raises(RuntimeError), uow_factory() as uow:
        uow.contacts.upsert(contact_data(odoo_id=9))
        raise RuntimeError("fail")

    with uow_factory() as uow:
        uow.contacts.upsert(contact_data(odoo_id=10))
        uow.commit()

    with session_factory() as session:
        assert session.scalar(select(Contact).where(Contact.odoo_id == 9)) is None
        assert session.scalar(select(Contact).where(Contact.odoo_id == 10)) is not None
