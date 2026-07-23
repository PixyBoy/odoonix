from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Generic, TypeVar

from odoo_sync.domain.exceptions import ContractValidationError


class PersistenceAction(StrEnum):
    INSERTED = "inserted"
    UPDATED = "updated"
    UNCHANGED = "unchanged"


T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class PersistenceResult(Generic[T]):
    action: PersistenceAction
    entity: T

    def __post_init__(self) -> None:
        if not isinstance(self.action, PersistenceAction):
            raise ContractValidationError("action must be a PersistenceAction")


@dataclass(frozen=True, slots=True)
class SyncCounters:
    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    failed: int = 0

    def __post_init__(self) -> None:
        for field_name in ("fetched", "inserted", "updated", "unchanged", "failed"):
            value = getattr(self, field_name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ContractValidationError(f"{field_name} must be a non-negative integer")

    @property
    def processed(self) -> int:
        return self.inserted + self.updated + self.unchanged + self.failed
