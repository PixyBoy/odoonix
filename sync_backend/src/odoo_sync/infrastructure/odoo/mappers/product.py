from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from odoo_sync.domain.contracts import ProductData
from odoo_sync.infrastructure.odoo.mappers.common import (
    boolean,
    optional_string,
    parse_decimal,
    parse_optional_odoo_datetime,
    positive_int,
    require_key,
    required_string,
)

ENTITY = "product"


def map_product(record: Mapping[str, Any]) -> ProductData:
    return ProductData(
        odoo_id=positive_int(require_key(record, "id", ENTITY), "id", ENTITY, record),
        name=required_string(require_key(record, "name", ENTITY), "name", ENTITY, record),
        internal_reference=optional_string(
            require_key(record, "default_code", ENTITY), "default_code", ENTITY, record
        ),
        sale_price=parse_decimal(
            require_key(record, "list_price", ENTITY), "list_price", ENTITY, record
        ),
        product_type=required_string(
            require_key(record, "detailed_type", ENTITY), "detailed_type", ENTITY, record
        ),
        active=boolean(require_key(record, "active", ENTITY), "active", ENTITY, record),
        odoo_write_date=parse_optional_odoo_datetime(
            require_key(record, "write_date", ENTITY), "write_date", ENTITY, record
        ),
    )
