from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from odoo_sync.domain.validation import (
    normalize_optional_datetime,
    validate_decimal_non_negative,
    validate_non_empty,
    validate_positive_int,
)


@dataclass(frozen=True, slots=True)
class ProductData:
    odoo_id: int
    name: str
    internal_reference: str | None
    sale_price: Decimal
    product_type: str
    active: bool
    odoo_write_date: datetime | None

    def __post_init__(self) -> None:
        validate_positive_int(self.odoo_id, "odoo_id")
        validate_non_empty(self.name, "name")
        validate_non_empty(self.product_type, "product_type")
        validate_decimal_non_negative(self.sale_price, "sale_price")
        if not isinstance(self.active, bool):
            raise TypeError("active must be a boolean")
        object.__setattr__(
            self,
            "odoo_write_date",
            normalize_optional_datetime(self.odoo_write_date, "odoo_write_date"),
        )
