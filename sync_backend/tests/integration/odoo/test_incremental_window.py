from __future__ import annotations

from datetime import timedelta

import pytest

from odoo_sync.infrastructure.odoo import OdooERPAdapter
from tests.integration.odoo.conftest import CONTACTS, by_seed_id, fetch_all_pages

pytestmark = pytest.mark.odoo_integration


def test_incremental_window_boundaries_and_pagination(
    odoo_adapter: OdooERPAdapter,
    seed_ids: dict[str, int],
) -> None:
    full = fetch_all_pages(odoo_adapter.fetch_contacts_page, page_size=2)
    seeded = by_seed_id(full, seed_ids, CONTACTS)
    seeded_contacts = [seeded[name] for name in CONTACTS]
    write_dates = [item.odoo_write_date for item in seeded_contacts]
    assert all(write_date is not None for write_date in write_dates)
    lower = min(write_dates)
    upper = max(write_dates)

    assert lower is not None
    assert upper is not None
    lower_names = {name for name, item in seeded.items() if item.odoo_write_date == lower}
    later_names = {
        name
        for name, item in seeded.items()
        if item.odoo_write_date is not None and item.odoo_write_date > lower
    }
    before_lower = lower - timedelta(seconds=1)
    after_lower_second = lower + timedelta(seconds=1)
    after_upper = upper + timedelta(seconds=1)
    up_to_after_lower_second = by_seed_id(
        fetch_all_pages(
            odoo_adapter.fetch_contacts_page,
            page_size=2,
            updated_until=after_lower_second,
        ),
        seed_ids,
        CONTACTS,
    )
    after_lower_guard = by_seed_id(
        fetch_all_pages(
            odoo_adapter.fetch_contacts_page,
            page_size=2,
            updated_after=after_lower_second,
        ),
        seed_ids,
        CONTACTS,
    )
    after_full_window = by_seed_id(
        fetch_all_pages(odoo_adapter.fetch_contacts_page, page_size=2, updated_after=after_upper),
        seed_ids,
        CONTACTS,
    )
    window = by_seed_id(
        fetch_all_pages(
            odoo_adapter.fetch_contacts_page,
            page_size=2,
            updated_after=before_lower,
            updated_until=after_upper,
        ),
        seed_ids,
        CONTACTS,
    )

    assert lower_names.issubset(up_to_after_lower_second)
    assert not lower_names.intersection(after_lower_guard)
    assert later_names.issubset(window)
    assert not set(CONTACTS).intersection(after_full_window)
    assert all(before_lower < item.odoo_write_date <= after_upper for item in window.values())
    assert set(CONTACTS).issubset(by_seed_id(full, seed_ids, CONTACTS))
