from __future__ import annotations

import pytest

from odoo_sync.config import Settings
from odoo_sync.infrastructure.odoo import OdooERPAdapter

pytestmark = pytest.mark.odoo_integration


def test_successful_authentication(odoo_adapter: OdooERPAdapter, odoo_settings: Settings) -> None:
    info = odoo_adapter.check_connection()

    assert info.database == odoo_settings.odoo_database
    assert info.user_id > 0
    assert info.server_version
