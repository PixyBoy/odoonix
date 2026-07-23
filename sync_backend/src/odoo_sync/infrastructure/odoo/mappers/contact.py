from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from odoo_sync.domain.contracts import ContactData
from odoo_sync.infrastructure.odoo.mappers.common import (
    boolean,
    optional_string,
    parse_optional_odoo_datetime,
    positive_int,
    require_key,
    required_string,
)

ENTITY = "contact"


def map_contact(record: Mapping[str, Any]) -> ContactData:
    return ContactData(
        odoo_id=positive_int(require_key(record, "id", ENTITY), "id", ENTITY, record),
        name=required_string(require_key(record, "name", ENTITY), "name", ENTITY, record),
        email=optional_string(require_key(record, "email", ENTITY), "email", ENTITY, record),
        phone=optional_string(require_key(record, "phone", ENTITY), "phone", ENTITY, record),
        mobile=optional_string(require_key(record, "mobile", ENTITY), "mobile", ENTITY, record),
        active=boolean(require_key(record, "active", ENTITY), "active", ENTITY, record),
        odoo_write_date=parse_optional_odoo_datetime(
            require_key(record, "write_date", ENTITY), "write_date", ENTITY, record
        ),
    )
