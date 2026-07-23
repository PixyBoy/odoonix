from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from odoo_sync.domain.validation import (
    normalize_datetime,
    normalize_optional_datetime,
    validate_decimal_non_negative,
    validate_non_empty,
    validate_positive_int,
)


@dataclass(frozen=True, slots=True)
class SaleOrderData:
    odoo_id: int
    order_number: str
    customer_odoo_id: int
    order_date: datetime
    state: str
    total_amount: Decimal
    odoo_write_date: datetime | None

    def __post_init__(self) -> None:
        validate_positive_int(self.odoo_id, "odoo_id")
        validate_positive_int(self.customer_odoo_id, "customer_odoo_id")
        validate_non_empty(self.order_number, "order_number")
        validate_non_empty(self.state, "state")
        validate_decimal_non_negative(self.total_amount, "total_amount")
        object.__setattr__(self, "order_date", normalize_datetime(self.order_date, "order_date"))
        object.__setattr__(
            self,
            "odoo_write_date",
            normalize_optional_datetime(self.odoo_write_date, "odoo_write_date"),
        )
