from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Protocol

from odoo_sync.domain.contracts import ContactData, ProductData, SaleOrderData, SaleOrderLineData
from odoo_sync.domain.persistence import PersistenceResult, SyncCounters
from odoo_sync.infrastructure.database.models import Contact, Product, SaleOrder, SaleOrderLine
from odoo_sync.infrastructure.database.models.sync_log import SyncLog
from odoo_sync.infrastructure.database.models.sync_run import SyncRun


class ContactRepository(Protocol):
    def get_by_odoo_id(self, odoo_id: int) -> Contact | None: ...

    def get_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, Contact]: ...

    def get_ids_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, int]: ...

    def upsert(self, data: ContactData) -> PersistenceResult[Contact]: ...


class ProductRepository(Protocol):
    def get_by_odoo_id(self, odoo_id: int) -> Product | None: ...

    def get_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, Product]: ...

    def get_ids_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, int]: ...

    def upsert(self, data: ProductData) -> PersistenceResult[Product]: ...


class SaleOrderRepository(Protocol):
    def get_by_odoo_id(self, odoo_id: int) -> SaleOrder | None: ...

    def get_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, SaleOrder]: ...

    def get_ids_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, int]: ...

    def upsert(self, data: SaleOrderData) -> PersistenceResult[SaleOrder]: ...


class SaleOrderLineRepository(Protocol):
    def get_by_odoo_id(self, odoo_id: int) -> SaleOrderLine | None: ...

    def get_by_odoo_ids(self, odoo_ids: Sequence[int]) -> dict[int, SaleOrderLine]: ...

    def upsert(self, data: SaleOrderLineData) -> PersistenceResult[SaleOrderLine]: ...


class SyncRunRepository(Protocol):
    def create(
        self,
        sync_type: str,
        watermark_from: datetime | None,
        watermark_to: datetime | None,
    ) -> SyncRun: ...

    def get_by_id(self, sync_run_id: int) -> SyncRun | None: ...

    def get_latest(self) -> SyncRun | None: ...

    def get_latest_successful(self) -> SyncRun | None: ...

    def fail_stale_running_runs(
        self,
        *,
        started_before: datetime,
        finished_at: datetime,
        reason: str,
    ) -> int: ...

    def mark_running(self, sync_run: SyncRun) -> SyncRun: ...

    def finish(
        self,
        sync_run: SyncRun,
        status: str,
        counters: SyncCounters,
        error_summary: str | None,
    ) -> SyncRun: ...


class SyncLogRepository(Protocol):
    def add(
        self,
        sync_run_id: int,
        entity_type: str,
        odoo_id: int | None,
        operation: str,
        status: str,
        error_type: str | None,
        error_message: str | None,
        payload_snapshot: dict[str, Any] | None,
    ) -> SyncLog: ...

    def list_for_run(self, sync_run_id: int) -> list[SyncLog]: ...
