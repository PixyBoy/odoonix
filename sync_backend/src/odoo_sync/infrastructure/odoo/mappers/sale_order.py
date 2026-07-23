from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from odoo_sync.domain.contracts import SaleOrderData
from odoo_sync.infrastructure.odoo.mappers.common import (
    many2one_id,
    parse_decimal,
    parse_odoo_datetime,
    parse_optional_odoo_datetime,
    positive_int,
    require_key,
    required_string,
)

ENTITY = "sale_order"


def map_sale_order(record: Mapping[str, Any]) -> SaleOrderData:
    return SaleOrderData(
        odoo_id=positive_int(require_key(record, "id", ENTITY), "id", ENTITY, record),
        order_number=required_string(require_key(record, "name", ENTITY), "name", ENTITY, record),
        customer_odoo_id=many2one_id(
            require_key(record, "partner_id", ENTITY), "partner_id", ENTITY, record
        ),
        order_date=parse_odoo_datetime(
            require_key(record, "date_order", ENTITY), "date_order", ENTITY, record
        ),
        state=required_string(require_key(record, "state", ENTITY), "state", ENTITY, record),
        total_amount=parse_decimal(
            require_key(record, "amount_total", ENTITY), "amount_total", ENTITY, record
        ),
        odoo_write_date=parse_optional_odoo_datetime(
            require_key(record, "write_date", ENTITY), "write_date", ENTITY, record
        ),
    )
