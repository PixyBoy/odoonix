from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.domain.persistence import PersistenceAction
from odoo_sync.infrastructure.database.models import Contact

from .conftest import UowFactory, contact_data


def test_contact_insert_fetch_update_and_unchanged(
    uow_factory: UowFactory,
    session_factory: sessionmaker[Session],
    capture_updates: list[str],
) -> None:
    with uow_factory() as uow:
        inserted = uow.contacts.upsert(contact_data())
        uow.commit()

    assert inserted.action is PersistenceAction.INSERTED
    assert inserted.entity.id is not None

    with uow_factory() as uow:
        fetched = uow.contacts.get_by_odoo_id(101)
        assert fetched is not None
        assert fetched.id == inserted.entity.id
        assert set(uow.contacts.get_by_odoo_ids([101, 999])) == {101}
        updated = uow.contacts.upsert(contact_data(name="Changed"))
        uow.commit()

    assert updated.action is PersistenceAction.UPDATED

    with session_factory() as session:
        before = session.scalar(select(Contact.updated_at).where(Contact.odoo_id == 101))

    capture_updates.clear()
    with uow_factory() as uow:
        unchanged = uow.contacts.upsert(contact_data(name="Changed"))
        uow.commit()

    with session_factory() as session:
        after = session.scalar(select(Contact.updated_at).where(Contact.odoo_id == 101))

    assert unchanged.action is PersistenceAction.UNCHANGED
    assert capture_updates == []
    assert after == before


def test_contact_duplicate_protection_and_rollback(
    session_factory: sessionmaker[Session],
    uow_factory: UowFactory,
) -> None:
    with session_factory() as session:
        session.add_all(
            [
                Contact(odoo_id=500, name="A", active=True),
                Contact(odoo_id=500, name="B", active=True),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    with uow_factory() as uow:
        uow.contacts.upsert(contact_data(odoo_id=501))

    with session_factory() as session:
        assert session.scalar(select(Contact).where(Contact.odoo_id == 501)) is None
