from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from odoo_sync.domain.validation import (
    normalize_optional_datetime,
    validate_decimal_non_negative,
    validate_decimal_positive,
    validate_positive_int,
)


@dataclass(frozen=True, slots=True)
class SaleOrderLineData:
    odoo_id: int
    sale_order_odoo_id: int
    product_odoo_id: int
    quantity: Decimal
    unit_price: Decimal
    subtotal: Decimal
    odoo_write_date: datetime | None

    def __post_init__(self) -> None:
        validate_positive_int(self.odoo_id, "odoo_id")
        validate_positive_int(self.sale_order_odoo_id, "sale_order_odoo_id")
        validate_positive_int(self.product_odoo_id, "product_odoo_id")
        validate_decimal_positive(self.quantity, "quantity")
        validate_decimal_non_negative(self.unit_price, "unit_price")
        validate_decimal_non_negative(self.subtotal, "subtotal")
        object.__setattr__(
            self,
            "odoo_write_date",
            normalize_optional_datetime(self.odoo_write_date, "odoo_write_date"),
        )
