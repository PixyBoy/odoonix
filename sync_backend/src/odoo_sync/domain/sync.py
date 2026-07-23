from __future__ import annotations

from dataclasses import InitVar, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from odoo_sync.domain.exceptions import ContractValidationError
from odoo_sync.domain.validation import normalize_optional_datetime, validate_positive_int


class SyncType(StrEnum):
    FULL = "full"
    INCREMENTAL = "incremental"


class SyncEntity(StrEnum):
    CONTACT = "contact"
    PRODUCT = "product"
    SALE_ORDER = "sale_order"
    SALE_ORDER_LINE = "sale_order_line"


SYNC_ENTITY_ORDER = (
    SyncEntity.CONTACT,
    SyncEntity.PRODUCT,
    SyncEntity.SALE_ORDER,
    SyncEntity.SALE_ORDER_LINE,
)


class SyncStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class EntityCounters:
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
        if self.fetched != self.inserted + self.updated + self.unchanged + self.failed:
            raise ContractValidationError("entity counters do not reconcile")

    def add(
        self,
        *,
        fetched: int = 0,
        inserted: int = 0,
        updated: int = 0,
        unchanged: int = 0,
        failed: int = 0,
    ) -> EntityCounters:
        return EntityCounters(
            fetched=self.fetched + fetched,
            inserted=self.inserted + inserted,
            updated=self.updated + updated,
            unchanged=self.unchanged + unchanged,
            failed=self.failed + failed,
        )


@dataclass(frozen=True, slots=True)
class SyncRequest:
    sync_type: SyncType
    page_size: int
    max_page_size: InitVar[int] = 500

    def __post_init__(self, max_page_size: int) -> None:
        if not isinstance(self.sync_type, SyncType):
            object.__setattr__(self, "sync_type", SyncType(self.sync_type))
        if isinstance(self.page_size, bool) or not 1 <= self.page_size <= max_page_size:
            raise ContractValidationError("page_size is outside the allowed range")


@dataclass(frozen=True, slots=True)
class SyncResult:
    sync_run_id: int
    sync_type: SyncType
    status: SyncStatus
    started_at: datetime
    finished_at: datetime | None
    watermark_from: datetime | None
    watermark_to: datetime
    counters: EntityCounters
    entity_counters: dict[SyncEntity, EntityCounters] = field(default_factory=dict)

    def __post_init__(self) -> None:
        validate_positive_int(self.sync_run_id, "sync_run_id")
        if not isinstance(self.sync_type, SyncType):
            object.__setattr__(self, "sync_type", SyncType(self.sync_type))
        if not isinstance(self.status, SyncStatus):
            object.__setattr__(self, "status", SyncStatus(self.status))
        for field_name in ("started_at", "finished_at", "watermark_from", "watermark_to"):
            value = getattr(self, field_name)
            normalized = normalize_optional_datetime(value, field_name)
            if normalized is not None:
                normalized = normalized.astimezone(UTC)
            object.__setattr__(self, field_name, normalized)
        if self.finished_at is None and self.status not in {SyncStatus.PENDING, SyncStatus.RUNNING}:
            raise ContractValidationError("terminal sync results must have finished_at")
        counters = dict(self.entity_counters)
        object.__setattr__(self, "entity_counters", counters)
        total = EntityCounters(
            fetched=sum(counter.fetched for counter in counters.values()),
            inserted=sum(counter.inserted for counter in counters.values()),
            updated=sum(counter.updated for counter in counters.values()),
            unchanged=sum(counter.unchanged for counter in counters.values()),
            failed=sum(counter.failed for counter in counters.values()),
        )
        if counters and total != self.counters:
            raise ContractValidationError("aggregate counters do not match entity counters")
