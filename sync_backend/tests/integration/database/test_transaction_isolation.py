from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.infrastructure.database.models import Contact, Product

from .conftest import UowFactory, contact_data


def test_per_record_transaction_isolation_capability(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
) -> None:
    for odoo_id in (1, 2):
        with uow_factory() as uow:
            uow.contacts.upsert(contact_data(odoo_id=odoo_id))
            uow.commit()

    with pytest.raises(IntegrityError), uow_factory() as uow:
        uow.products.session.add(
            Product(
                odoo_id=3,
                name="Invalid Product 3",
                sale_price=Decimal("-1.00"),
                product_type="consu",
                active=True,
            )
        )
        uow.products.session.flush()

    for odoo_id in (4, 5):
        with uow_factory() as uow:
            uow.contacts.upsert(contact_data(odoo_id=odoo_id))
            uow.commit()

    with session_factory() as session:
        contact_ids = set(session.scalars(select(Contact.odoo_id)).all())
        assert {1, 2, 4, 5}.issubset(contact_ids)
        assert session.scalar(select(Product).where(Product.odoo_id == 3)) is None
