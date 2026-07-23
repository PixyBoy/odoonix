from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from odoo_sync.domain.contracts import SaleOrderLineData
from odoo_sync.infrastructure.odoo.mappers.common import (
    many2one_id,
    parse_decimal,
    parse_optional_odoo_datetime,
    positive_int,
    require_key,
)

ENTITY = "sale_order_line"


def map_sale_order_line(record: Mapping[str, Any]) -> SaleOrderLineData:
    return SaleOrderLineData(
        odoo_id=positive_int(require_key(record, "id", ENTITY), "id", ENTITY, record),
        sale_order_odoo_id=many2one_id(
            require_key(record, "order_id", ENTITY), "order_id", ENTITY, record
        ),
        product_odoo_id=many2one_id(
            require_key(record, "product_id", ENTITY), "product_id", ENTITY, record
        ),
        quantity=parse_decimal(
            require_key(record, "product_uom_qty", ENTITY), "product_uom_qty", ENTITY, record
        ),
        unit_price=parse_decimal(
            require_key(record, "price_unit", ENTITY), "price_unit", ENTITY, record
        ),
        subtotal=parse_decimal(
            require_key(record, "price_subtotal", ENTITY), "price_subtotal", ENTITY, record
        ),
        odoo_write_date=parse_optional_odoo_datetime(
            require_key(record, "write_date", ENTITY), "write_date", ENTITY, record
        ),
    )
