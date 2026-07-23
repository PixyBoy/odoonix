from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Protocol

import pytest
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.application.ports import ConnectionInfo
from odoo_sync.application.services import PayloadSanitizer, ShutdownSignal, SyncService
from odoo_sync.domain.contracts import ContactData, ProductData, SaleOrderData, SaleOrderLineData
from odoo_sync.domain.pagination import FetchPageRequest
from odoo_sync.domain.read_outcome import ReadOutcome, ReadPage, ReadRecordError
from odoo_sync.domain.sync import SyncEntity
from odoo_sync.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork

UowFactory = Callable[[], SqlAlchemyUnitOfWork]


def dt(minute: int = 0) -> datetime:
    return datetime(2026, 7, 23, 12, minute, tzinfo=UTC)


def contact(odoo_id: int, name: str | None = None) -> ContactData:
    return ContactData(
        odoo_id=odoo_id,
        name=name or f"Contact {odoo_id}",
        email=None,
        phone=None,
        mobile=None,
        active=True,
        odoo_write_date=dt(),
    )


def product(odoo_id: int) -> ProductData:
    return ProductData(
        odoo_id=odoo_id,
        name=f"Product {odoo_id}",
        internal_reference=f"SKU-{odoo_id}",
        sale_price=Decimal("10.00"),
        product_type="consu",
        active=True,
        odoo_write_date=dt(),
    )


def order(odoo_id: int, customer_odoo_id: int) -> SaleOrderData:
    return SaleOrderData(
        odoo_id=odoo_id,
        order_number=f"SO{odoo_id}",
        customer_odoo_id=customer_odoo_id,
        order_date=dt(),
        state="sale",
        total_amount=Decimal("20.00"),
        odoo_write_date=dt(),
    )


def line(odoo_id: int, order_odoo_id: int, product_odoo_id: int) -> SaleOrderLineData:
    return SaleOrderLineData(
        odoo_id=odoo_id,
        sale_order_odoo_id=order_odoo_id,
        product_odoo_id=product_odoo_id,
        quantity=Decimal("2.0000"),
        unit_price=Decimal("10.00"),
        subtotal=Decimal("20.00"),
        odoo_write_date=dt(),
    )


def ok(data: Any) -> ReadOutcome[Any]:
    return ReadOutcome(odoo_id=data.odoo_id, data=data)


def bad(entity: SyncEntity, odoo_id: int) -> ReadOutcome[Any]:
    return ReadOutcome(
        odoo_id=odoo_id,
        error=ReadRecordError(
            entity_type=entity.value,
            odoo_id=odoo_id,
            error_type="ValueError",
            message="bad mapped field",
            field_name="name",
            safe_context={"odoo_id": odoo_id},
        ),
    )


def page(*items: ReadOutcome[Any], has_more: bool = False) -> ReadPage[Any]:
    return ReadPage(
        items=items,
        next_after_id=items[-1].odoo_id if items else None,
        has_more=has_more,
    )


class FakeERPReader:
    def __init__(self, pages: dict[SyncEntity, list[ReadPage[Any]]]) -> None:
        self.pages = pages
        self.calls: list[tuple[SyncEntity, FetchPageRequest]] = []
        self.fail_after_contact_page = False
        self._indexes = dict.fromkeys(SyncEntity, 0)

    def check_connection(self) -> ConnectionInfo:
        return ConnectionInfo(database="odoo", user_id=1, server_version="17.0")

    def _next(self, entity: SyncEntity, request: FetchPageRequest) -> ReadPage[Any]:
        self.calls.append((entity, request))
        if (
            self.fail_after_contact_page
            and entity == SyncEntity.CONTACT
            and self._indexes[entity] > 0
        ):
            raise RuntimeError("page fetch failed")
        index = self._indexes[entity]
        self._indexes[entity] += 1
        entity_pages = self.pages.get(entity, [])
        if index >= len(entity_pages):
            return ReadPage(items=(), next_after_id=None, has_more=False)
        return entity_pages[index]

    def fetch_contacts_page(self, request: FetchPageRequest) -> ReadPage[ContactData]:
        return self._next(SyncEntity.CONTACT, request)

    def fetch_products_page(self, request: FetchPageRequest) -> ReadPage[ProductData]:
        return self._next(SyncEntity.PRODUCT, request)

    def fetch_sale_orders_page(self, request: FetchPageRequest) -> ReadPage[SaleOrderData]:
        return self._next(SyncEntity.SALE_ORDER, request)

    def fetch_sale_order_lines_page(self, request: FetchPageRequest) -> ReadPage[SaleOrderLineData]:
        return self._next(SyncEntity.SALE_ORDER_LINE, request)


class RecordingLogger:
    def __init__(
        self,
        shutdown: ShutdownSignal | None = None,
        cancel_after_insert: bool = False,
    ) -> None:
        self.events: list[tuple[str, dict[str, Any]]] = []
        self.shutdown = shutdown
        self.cancel_after_insert = cancel_after_insert

    def info(self, event: str, **kwargs: Any) -> None:
        self.events.append((event, kwargs))
        if self.cancel_after_insert and event == "record_inserted" and self.shutdown is not None:
            self.shutdown.request()

    def debug(self, event: str, **kwargs: Any) -> None:
        self.events.append((event, kwargs))

    def warning(self, event: str, **kwargs: Any) -> None:
        self.events.append((event, kwargs))

    def error(self, event: str, **kwargs: Any) -> None:
        self.events.append((event, kwargs))


class NoopSyncExecutionLock:
    def acquire(self) -> AbstractContextManager[None]:
        return nullcontext()


class ServiceFactory(Protocol):
    def __call__(
        self,
        reader: FakeERPReader,
        clock_values: list[datetime],
        shutdown: ShutdownSignal | None = None,
        logger: RecordingLogger | None = None,
    ) -> SyncService: ...


@pytest.fixture
def uow_factory(session_factory: sessionmaker[Session]) -> UowFactory:
    return lambda: SqlAlchemyUnitOfWork(session_factory)


@pytest.fixture
def service_factory(uow_factory: UowFactory) -> ServiceFactory:
    def make(
        reader: FakeERPReader,
        clock_values: list[datetime],
        shutdown: ShutdownSignal | None = None,
        logger: RecordingLogger | None = None,
    ) -> SyncService:
        values = list(clock_values)

        def clock() -> datetime:
            return values.pop(0)

        shutdown_signal = shutdown or ShutdownSignal()
        return SyncService(
            reader,
            uow_factory,
            clock,
            shutdown_signal,
            PayloadSanitizer(),
            logger or RecordingLogger(shutdown_signal),
            NoopSyncExecutionLock(),
            900,
        )

    return make


def standard_pages() -> dict[SyncEntity, list[ReadPage[Any]]]:
    return {
        SyncEntity.CONTACT: [page(ok(contact(101)))],
        SyncEntity.PRODUCT: [page(ok(product(201)))],
        SyncEntity.SALE_ORDER: [page(ok(order(301, 101)))],
        SyncEntity.SALE_ORDER_LINE: [page(ok(line(401, 301, 201)))],
    }
