from __future__ import annotations

from dataclasses import InitVar, dataclass
from datetime import datetime
from typing import Generic, Protocol, TypeVar

from odoo_sync.domain.exceptions import ContractValidationError
from odoo_sync.domain.validation import normalize_optional_datetime, validate_positive_int


class HasOdooId(Protocol):
    @property
    def odoo_id(self) -> int: ...


T = TypeVar("T", bound=HasOdooId)


@dataclass(frozen=True, slots=True)
class FetchPageRequest:
    page_size: int
    after_id: int | None = None
    updated_after: datetime | None = None
    updated_until: datetime | None = None
    max_page_size: InitVar[int] = 500

    def __post_init__(self, max_page_size: int) -> None:
        if isinstance(self.page_size, bool) or not 1 <= self.page_size <= max_page_size:
            raise ContractValidationError("page_size is outside the allowed range")
        if self.after_id is not None:
            validate_positive_int(self.after_id, "after_id")
        updated_after = normalize_optional_datetime(self.updated_after, "updated_after")
        updated_until = normalize_optional_datetime(self.updated_until, "updated_until")
        if (
            updated_after is not None
            and updated_until is not None
            and updated_after > updated_until
        ):
            raise ContractValidationError("updated_after must be earlier than updated_until")
        object.__setattr__(self, "updated_after", updated_after)
        object.__setattr__(self, "updated_until", updated_until)


@dataclass(frozen=True, slots=True)
class Page(Generic[T]):
    items: tuple[T, ...]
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
            raise ContractValidationError("next_after_id must match the last item Odoo ID")
        if self.has_more and not items:
            raise ContractValidationError("has_more requires items")
