from __future__ import annotations

from types import TracebackType
from typing import Protocol

from odoo_sync.application.ports.repositories import (
    ContactRepository,
    ProductRepository,
    SaleOrderLineRepository,
    SaleOrderRepository,
    SyncLogRepository,
    SyncRunRepository,
)


class UnitOfWork(Protocol):
    @property
    def contacts(self) -> ContactRepository: ...

    @property
    def products(self) -> ProductRepository: ...

    @property
    def sale_orders(self) -> SaleOrderRepository: ...

    @property
    def sale_order_lines(self) -> SaleOrderLineRepository: ...

    @property
    def sync_runs(self) -> SyncRunRepository: ...

    @property
    def sync_logs(self) -> SyncLogRepository: ...

    def __enter__(self) -> UnitOfWork: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool | None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> UnitOfWork: ...
