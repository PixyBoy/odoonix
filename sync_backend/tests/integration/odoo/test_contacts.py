from __future__ import annotations

import pytest

from odoo_sync.infrastructure.odoo import OdooERPAdapter
from tests.integration.odoo.conftest import CONTACTS, by_seed_id, fetch_all_pages

pytestmark = pytest.mark.odoo_integration


def test_seeded_contacts_are_readable(
    odoo_adapter: OdooERPAdapter,
    seed_ids: dict[str, int],
) -> None:
    seeded = by_seed_id(fetch_all_pages(odoo_adapter.fetch_contacts_page), seed_ids, CONTACTS)

    assert set(CONTACTS).issubset(seeded)
    for external_name, expected in CONTACTS.items():
        contact = seeded[external_name]
        assert contact.odoo_id == seed_ids[external_name]
        assert contact.name == expected["name"]
        assert contact.email == expected["email"]
        assert contact.phone == expected["phone"]
        assert contact.mobile == expected["mobile"]
        assert contact.active is True
        assert contact.odoo_write_date is not None
