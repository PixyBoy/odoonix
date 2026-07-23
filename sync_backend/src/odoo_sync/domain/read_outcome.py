from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Generic, TypeVar

from odoo_sync.domain.exceptions import ContractValidationError
from odoo_sync.domain.validation import validate_positive_int

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class ReadRecordError:
    entity_type: str
    odoo_id: int
    error_type: str
    message: str
    field_name: str | None = None
    safe_context: dict[str, object] | None = None

    def __post_init__(self) -> None:
        validate_positive_int(self.odoo_id, "odoo_id")
        if not self.entity_type.strip():
            raise ContractValidationError("entity_type must not be empty")
        if not self.error_type.strip():
            raise ContractValidationError("error_type must not be empty")
        context = dict(self.safe_context or {})
        try:
            json.dumps(context)
        except (TypeError, ValueError) as exc:
            raise ContractValidationError("safe_context must be JSON serializable") from exc
        object.__setattr__(self, "safe_context", context)


@dataclass(frozen=True, slots=True)
class ReadOutcome(Generic[T]):
    odoo_id: int
    data: T | None = None
    error: ReadRecordError | None = None

    def __post_init__(self) -> None:
        validate_positive_int(self.odoo_id, "odoo_id")
        if (self.data is None) == (self.error is None):
            raise ContractValidationError("exactly one of data or error must be present")
        if self.error is not None and self.error.odoo_id != self.odoo_id:
            raise ContractValidationError("error Odoo ID must match outcome Odoo ID")


@dataclass(frozen=True, slots=True)
class ReadPage(Generic[T]):
    items: tuple[ReadOutcome[T], ...]
    next_after_id: int | None
    has_more: bool

    def __post_init__(self) -> None:
        items = tuple(self.items)
        object.__setattr__(self, "items", items)
        if not items:
            if self.has_more or self.next_after_id is not None:
                raise ContractValidationError("empty pages cannot have a cursor or has_more")
            return
        ids = [item.odoo_id for item in items]
        if ids != sorted(ids) or len(ids) != len(set(ids)):
            raise ContractValidationError("page item Odoo IDs must be strictly ascending")
        if self.next_after_id != ids[-1]:
            raise ContractValidationError("next_after_id must match the last outcome Odoo ID")
