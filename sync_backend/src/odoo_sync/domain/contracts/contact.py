from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from odoo_sync.domain.validation import (
    normalize_optional_datetime,
    validate_non_empty,
    validate_positive_int,
)


@dataclass(frozen=True, slots=True)
class ContactData:
    odoo_id: int
    name: str
    email: str | None
    phone: str | None
    mobile: str | None
    active: bool
    odoo_write_date: datetime | None

    def __post_init__(self) -> None:
        validate_positive_int(self.odoo_id, "odoo_id")
        validate_non_empty(self.name, "name")
        if not isinstance(self.active, bool):
            raise TypeError("active must be a boolean")
        object.__setattr__(
            self,
            "odoo_write_date",
            normalize_optional_datetime(self.odoo_write_date, "odoo_write_date"),
        )
