from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.domain.persistence import PersistenceAction
from odoo_sync.infrastructure.database.models import Product

from .conftest import UowFactory, product_data


def test_product_insert_update_unchanged_and_precision(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
    capture_updates: list[str],
) -> None:
    with uow_factory() as uow:
        inserted = uow.products.upsert(product_data(price=Decimal("10.10")))
        uow.commit()

    assert inserted.action is PersistenceAction.INSERTED
    assert inserted.entity.sale_price == Decimal("10.10")

    with uow_factory() as uow:
        updated = uow.products.upsert(product_data(price=Decimal("10.11"), internal_reference=None))
        uow.commit()

    assert updated.action is PersistenceAction.UPDATED

    with session_factory() as session:
        before = session.scalar(select(Product.updated_at).where(Product.odoo_id == 201))
        assert session.scalar(select(Product.sale_price).where(Product.odoo_id == 201)) == Decimal(
            "10.11"
        )

    capture_updates.clear()
    with uow_factory() as uow:
        unchanged = uow.products.upsert(
            product_data(price=Decimal("10.11"), internal_reference=None)
        )
        uow.commit()

    with session_factory() as session:
        after = session.scalar(select(Product.updated_at).where(Product.odoo_id == 201))

    assert unchanged.action is PersistenceAction.UNCHANGED
    assert capture_updates == []
    assert after == before


def test_product_duplicate_and_negative_price_database_protection(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        session.add_all(
            [
                Product(
                    odoo_id=700,
                    name="A",
                    sale_price=Decimal("1.00"),
                    product_type="consu",
                    active=True,
                ),
                Product(
                    odoo_id=700,
                    name="B",
                    sale_price=Decimal("1.00"),
                    product_type="consu",
                    active=True,
                ),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        session.add(
            Product(
                odoo_id=701,
                name="Bad",
                sale_price=Decimal("-1.00"),
                product_type="consu",
                active=True,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
