from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, TypeVar, cast

from odoo_sync.application.exceptions import (
    CounterReconciliationError,
    MissingIncrementalBaselineError,
    SyncFatalError,
    SyncLogPersistenceError,
)
from odoo_sync.application.ports import (
    ERPReader,
    SyncAlreadyRunningError,
    SyncExecutionLock,
    UnitOfWork,
    UnitOfWorkFactory,
)
from odoo_sync.application.services.payload_sanitizer import PayloadSanitizer
from odoo_sync.application.services.shutdown import ShutdownSignal
from odoo_sync.application.services.sync_clock import SyncClock, normalize_clock_value
from odoo_sync.domain.contracts import ContactData, ProductData, SaleOrderData, SaleOrderLineData
from odoo_sync.domain.pagination import FetchPageRequest
from odoo_sync.domain.persistence import PersistenceAction, SyncCounters
from odoo_sync.domain.read_outcome import ReadOutcome, ReadPage
from odoo_sync.domain.sync import (
    SYNC_ENTITY_ORDER,
    EntityCounters,
    SyncEntity,
    SyncRequest,
    SyncResult,
    SyncStatus,
    SyncType,
)

T = TypeVar("T", ContactData, ProductData, SaleOrderData, SaleOrderLineData)


@dataclass(slots=True)
class MutableCounters:
    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    failed: int = 0

    def snapshot(self) -> EntityCounters:
        return EntityCounters(
            fetched=self.fetched,
            inserted=self.inserted,
            updated=self.updated,
            unchanged=self.unchanged,
            failed=self.failed,
        )


@dataclass(slots=True)
class RunState:
    sync_run_id: int
    sync_type: SyncType
    started_at: datetime
    watermark_from: datetime | None
    watermark_to: datetime
    entity_counters: dict[SyncEntity, MutableCounters] = field(
        default_factory=lambda: {entity: MutableCounters() for entity in SYNC_ENTITY_ORDER}
    )

    def aggregate(self) -> EntityCounters:
        return EntityCounters(
            fetched=sum(counter.fetched for counter in self.entity_counters.values()),
            inserted=sum(counter.inserted for counter in self.entity_counters.values()),
            updated=sum(counter.updated for counter in self.entity_counters.values()),
            unchanged=sum(counter.unchanged for counter in self.entity_counters.values()),
            failed=sum(counter.failed for counter in self.entity_counters.values()),
        )


@dataclass(frozen=True, slots=True)
class PageDependencyIds:
    contacts: dict[int, int] = field(default_factory=dict)
    products: dict[int, int] = field(default_factory=dict)
    sale_orders: dict[int, int] = field(default_factory=dict)


class MissingPageDependencyError(RuntimeError):
    def __init__(self, message: str, *, context: dict[str, int | str]) -> None:
        super().__init__(message)
        self.context = context


class SyncService:
    def __init__(
        self,
        erp_reader: ERPReader,
        unit_of_work_factory: UnitOfWorkFactory,
        clock: SyncClock,
        shutdown: ShutdownSignal,
        sanitizer: PayloadSanitizer,
        logger: Any,
        execution_lock: SyncExecutionLock,
        stale_run_after_seconds: int,
    ) -> None:
        self.erp_reader = erp_reader
        self.unit_of_work_factory = unit_of_work_factory
        self.clock = clock
        self.shutdown = shutdown
        self.sanitizer = sanitizer
        self.logger = logger
        self.execution_lock = execution_lock
        self.stale_run_after_seconds = stale_run_after_seconds

    def run(self, request: SyncRequest) -> SyncResult:
        try:
            with self.execution_lock.acquire():
                return self._run_locked(request)
        except SyncAlreadyRunningError:
            self.logger.warning(
                "sync_lock_contention",
                sync_type=request.sync_type.value,
                reason_code="sync_already_running",
            )
            raise

    def _run_locked(self, request: SyncRequest) -> SyncResult:
        state: RunState | None = None
        try:
            watermark_to = normalize_clock_value(self.clock())
            self._reconcile_stale_running_runs(watermark_to)
            watermark_from = self._resolve_watermark_from(request)
            state = self._create_run(request.sync_type, watermark_from, watermark_to)
            self._mark_running(state.sync_run_id)
            self.logger.info(
                "sync_started",
                sync_run_id=state.sync_run_id,
                sync_type=request.sync_type.value,
                watermark_from=watermark_from,
                watermark_to=watermark_to,
            )
            self._process_all_entities(state, request.page_size)
            status = (
                SyncStatus.CANCELLED
                if self.shutdown.requested
                else SyncStatus.COMPLETED_WITH_ERRORS
                if state.aggregate().failed
                else SyncStatus.COMPLETED
            )
            return self._finalize(state, status, None)
        except MissingIncrementalBaselineError as exc:
            if state is None:
                watermark_to = normalize_clock_value(self.clock())
                state = self._create_run(request.sync_type, None, watermark_to)
            return self._finalize(state, SyncStatus.FAILED, self.sanitizer.summary(exc))
        except Exception as exc:
            if state is not None:
                with suppress(Exception):
                    self._finalize(state, SyncStatus.FAILED, self.sanitizer.summary(exc))
            self.logger.error(
                "sync_failed",
                error_type=type(exc).__name__,
                error_message=self.sanitizer.message(exc),
            )
            if isinstance(exc, SyncFatalError):
                raise
            raise SyncFatalError(self.sanitizer.message(exc)) from exc

    def _reconcile_stale_running_runs(self, now: datetime) -> None:
        cutoff = now - timedelta(seconds=self.stale_run_after_seconds)
        reason = "stale running sync run reconciled before new sync"
        with self.unit_of_work_factory() as uow:
            reconciled_count = uow.sync_runs.fail_stale_running_runs(
                started_before=cutoff,
                finished_at=now,
                reason=reason,
            )
            uow.commit()
        if reconciled_count:
            self.logger.warning(
                "stale_sync_runs_reconciled",
                reconciled_count=reconciled_count,
                cutoff_timestamp=cutoff,
                reason_code="stale_running_sync_run",
            )

    def _resolve_watermark_from(self, request: SyncRequest) -> datetime | None:
        if request.sync_type == SyncType.FULL:
            return None
        with self.unit_of_work_factory() as uow:
            baseline = uow.sync_runs.get_latest_successful()
            uow.commit()
        if baseline is None or baseline.watermark_to is None:
            raise MissingIncrementalBaselineError(
                "incremental sync requires a completed successful baseline"
            )
        return normalize_clock_value(baseline.watermark_to)

    def _create_run(
        self,
        sync_type: SyncType,
        watermark_from: datetime | None,
        watermark_to: datetime,
    ) -> RunState:
        with self.unit_of_work_factory() as uow:
            sync_run = uow.sync_runs.create(sync_type.value, watermark_from, watermark_to)
            sync_run_id = sync_run.id
            started_at = sync_run.started_at
            uow.commit()
        return RunState(
            sync_run_id=sync_run_id,
            sync_type=sync_type,
            started_at=normalize_clock_value(started_at),
            watermark_from=watermark_from,
            watermark_to=watermark_to,
        )

    def _mark_running(self, sync_run_id: int) -> None:
        with self.unit_of_work_factory() as uow:
            sync_run = uow.sync_runs.get_by_id(sync_run_id)
            if sync_run is None:
                raise SyncFatalError("sync run disappeared before start")
            uow.sync_runs.mark_running(sync_run)
            uow.commit()

    def _process_all_entities(self, state: RunState, page_size: int) -> None:
        for entity in SYNC_ENTITY_ORDER:
            if self.shutdown.requested:
                break
            self._process_entity(state, entity, page_size)

    def _process_entity(self, state: RunState, entity: SyncEntity, page_size: int) -> None:
        fetcher = self._fetcher(entity)
        counters = state.entity_counters[entity]
        after_id: int | None = None
        self.logger.info(
            "entity_sync_started",
            sync_run_id=state.sync_run_id,
            entity_type=entity.value,
        )
        while not self.shutdown.requested:
            page = fetcher(
                FetchPageRequest(
                    page_size=page_size,
                    after_id=after_id,
                    updated_after=state.watermark_from,
                    updated_until=state.watermark_to,
                )
            )
            self.logger.info(
                "page_fetched",
                sync_run_id=state.sync_run_id,
                entity_type=entity.value,
                fetched=len(page.items),
                has_more=page.has_more,
                next_after_id=page.next_after_id,
            )
            self._process_page(state, entity, page, counters)
            if not page.has_more or self.shutdown.requested:
                break
            after_id = page.next_after_id
        self.logger.info(
            "entity_sync_completed",
            sync_run_id=state.sync_run_id,
            entity_type=entity.value,
            **counter_fields(counters.snapshot()),
        )

    def _process_page(
        self,
        state: RunState,
        entity: SyncEntity,
        page: ReadPage[T],
        counters: MutableCounters,
    ) -> None:
        dependency_ids = self._resolve_page_dependency_ids(entity, page)
        for outcome in page.items:
            if self.shutdown.requested:
                break
            counters.fetched += 1
            if outcome.error is not None:
                counters.failed += 1
                self._persist_error_log(
                    state.sync_run_id,
                    entity,
                    outcome.odoo_id,
                    "map",
                    outcome.error.error_type,
                    outcome.error.message,
                    outcome.error.safe_context,
                )
                self.logger.error(
                    "record_failed",
                    sync_run_id=state.sync_run_id,
                    entity_type=entity.value,
                    odoo_id=outcome.odoo_id,
                    operation="map",
                    status="error",
                    error_type=outcome.error.error_type,
                )
                continue
            self._persist_record(state.sync_run_id, entity, outcome, counters, dependency_ids)

    def _resolve_page_dependency_ids(
        self,
        entity: SyncEntity,
        page: ReadPage[Any],
    ) -> PageDependencyIds:
        records = [outcome.data for outcome in page.items if outcome.data is not None]
        if entity == SyncEntity.SALE_ORDER:
            contact_odoo_ids = [record.customer_odoo_id for record in records]
            with self.unit_of_work_factory() as uow:
                contacts = uow.contacts.get_ids_by_odoo_ids(contact_odoo_ids)
                uow.commit()
            return PageDependencyIds(contacts=contacts)
        if entity == SyncEntity.SALE_ORDER_LINE:
            sale_order_odoo_ids = [record.sale_order_odoo_id for record in records]
            product_odoo_ids = [record.product_odoo_id for record in records]
            with self.unit_of_work_factory() as uow:
                sale_order_ids_by_odoo = uow.sale_orders.get_ids_by_odoo_ids(sale_order_odoo_ids)
                products = uow.products.get_ids_by_odoo_ids(product_odoo_ids)
                uow.commit()
            return PageDependencyIds(products=products, sale_orders=sale_order_ids_by_odoo)
        return PageDependencyIds()

    def _persist_record(
        self,
        sync_run_id: int,
        entity: SyncEntity,
        outcome: ReadOutcome[T],
        counters: MutableCounters,
        dependency_ids: PageDependencyIds,
    ) -> None:
        assert outcome.data is not None
        operation = "insert"
        try:
            with self.unit_of_work_factory() as uow:
                repo = self._repo(uow, entity)
                operation = (
                    "update" if repo.get_by_odoo_id(outcome.odoo_id) is not None else "insert"
                )
                result = self._upsert_with_page_dependencies(repo, entity, outcome, dependency_ids)
                uow.commit()
            if result.action == PersistenceAction.INSERTED:
                counters.inserted += 1
                self.logger.info(
                    "record_inserted",
                    sync_run_id=sync_run_id,
                    entity_type=entity.value,
                    odoo_id=outcome.odoo_id,
                    operation="insert",
                    status="success",
                )
            elif result.action == PersistenceAction.UPDATED:
                counters.updated += 1
                self.logger.info(
                    "record_updated",
                    sync_run_id=sync_run_id,
                    entity_type=entity.value,
                    odoo_id=outcome.odoo_id,
                    operation="update",
                    status="success",
                )
            else:
                counters.unchanged += 1
                self.logger.debug(
                    "record_unchanged",
                    sync_run_id=sync_run_id,
                    entity_type=entity.value,
                    odoo_id=outcome.odoo_id,
                    operation="skip",
                    status="success",
                )
        except Exception as exc:
            counters.failed += 1
            context = getattr(exc, "context", {})
            self._persist_error_log(
                sync_run_id,
                entity,
                outcome.odoo_id,
                operation,
                type(exc).__name__,
                self.sanitizer.message(exc),
                context,
            )
            self.logger.error(
                "record_failed",
                sync_run_id=sync_run_id,
                entity_type=entity.value,
                odoo_id=outcome.odoo_id,
                operation=operation,
                status="error",
                error_type=type(exc).__name__,
            )

    def _upsert_with_page_dependencies(
        self,
        repo: Any,
        entity: SyncEntity,
        outcome: ReadOutcome[T],
        dependency_ids: PageDependencyIds,
    ) -> Any:
        assert outcome.data is not None
        if entity == SyncEntity.SALE_ORDER:
            order_data = outcome.data
            assert isinstance(order_data, SaleOrderData)
            customer_id = dependency_ids.contacts.get(order_data.customer_odoo_id)
            if customer_id is None:
                raise MissingPageDependencyError(
                    "contact dependency is missing",
                    context={
                        "entity_type": "sale_order",
                        "missing_odoo_id": order_data.customer_odoo_id,
                    },
                )
            return repo.upsert_with_customer_id(order_data, customer_id)
        if entity == SyncEntity.SALE_ORDER_LINE:
            line_data = outcome.data
            assert isinstance(line_data, SaleOrderLineData)
            sale_order_id = dependency_ids.sale_orders.get(line_data.sale_order_odoo_id)
            if sale_order_id is None:
                raise MissingPageDependencyError(
                    "sale order dependency is missing",
                    context={
                        "entity_type": "sale_order_line",
                        "missing_odoo_id": line_data.sale_order_odoo_id,
                    },
                )
            product_id = dependency_ids.products.get(line_data.product_odoo_id)
            if product_id is None:
                raise MissingPageDependencyError(
                    "product dependency is missing",
                    context={
                        "entity_type": "sale_order_line",
                        "missing_odoo_id": line_data.product_odoo_id,
                    },
                )
            return repo.upsert_with_internal_ids(line_data, sale_order_id, product_id)
        return repo.upsert(outcome.data)

    def _persist_error_log(
        self,
        sync_run_id: int,
        entity: SyncEntity,
        odoo_id: int | None,
        operation: str,
        error_type: str,
        error_message: str,
        context: object,
    ) -> None:
        try:
            with self.unit_of_work_factory() as uow:
                uow.sync_logs.add(
                    sync_run_id=sync_run_id,
                    entity_type=entity.value,
                    odoo_id=odoo_id,
                    operation=operation,
                    status="error",
                    error_type=error_type[:128],
                    error_message=self.sanitizer.message(error_message),
                    payload_snapshot=self.sanitizer.error_payload(
                        entity_type=entity.value,
                        odoo_id=odoo_id,
                        operation=operation,
                        error_type=error_type,
                        context=context if isinstance(context, dict) else None,
                    ),
                )
                uow.commit()
        except Exception as exc:
            raise SyncLogPersistenceError("failed to persist sync log") from exc

    def _finalize(
        self,
        state: RunState,
        status: SyncStatus,
        error_summary: str | None,
    ) -> SyncResult:
        aggregate = state.aggregate()
        processed = aggregate.inserted + aggregate.updated + aggregate.unchanged + aggregate.failed
        if aggregate.fetched != processed:
            raise CounterReconciliationError("aggregate counters do not reconcile")
        with self.unit_of_work_factory() as uow:
            sync_run = uow.sync_runs.get_by_id(state.sync_run_id)
            if sync_run is None:
                raise SyncFatalError("sync run disappeared before finalization")
            uow.sync_runs.finish(
                sync_run,
                status.value,
                SyncCounters(
                    fetched=aggregate.fetched,
                    inserted=aggregate.inserted,
                    updated=aggregate.updated,
                    unchanged=aggregate.unchanged,
                    failed=aggregate.failed,
                ),
                error_summary,
            )
            finished_at = sync_run.finished_at
            uow.commit()
        event_name = {
            SyncStatus.COMPLETED: "sync_completed",
            SyncStatus.COMPLETED_WITH_ERRORS: "sync_completed_with_errors",
            SyncStatus.FAILED: "sync_failed",
            SyncStatus.CANCELLED: "sync_cancelled",
        }.get(status, "sync_completed")
        self.logger.info(
            event_name,
            sync_run_id=state.sync_run_id,
            sync_type=state.sync_type.value,
            status=status.value,
            **counter_fields(aggregate),
        )
        assert finished_at is not None
        return SyncResult(
            sync_run_id=state.sync_run_id,
            sync_type=state.sync_type,
            status=status,
            started_at=state.started_at,
            finished_at=finished_at.astimezone(UTC),
            watermark_from=state.watermark_from,
            watermark_to=state.watermark_to,
            counters=aggregate,
            entity_counters={
                entity: counter.snapshot() for entity, counter in state.entity_counters.items()
            },
        )

    def _fetcher(self, entity: SyncEntity) -> Callable[[FetchPageRequest], ReadPage[Any]]:
        fetcher = {
            SyncEntity.CONTACT: self.erp_reader.fetch_contacts_page,
            SyncEntity.PRODUCT: self.erp_reader.fetch_products_page,
            SyncEntity.SALE_ORDER: self.erp_reader.fetch_sale_orders_page,
            SyncEntity.SALE_ORDER_LINE: self.erp_reader.fetch_sale_order_lines_page,
        }[entity]
        return cast(Callable[[FetchPageRequest], ReadPage[Any]], fetcher)

    def _repo(self, uow: UnitOfWork, entity: SyncEntity) -> Any:
        return {
            SyncEntity.CONTACT: uow.contacts,
            SyncEntity.PRODUCT: uow.products,
            SyncEntity.SALE_ORDER: uow.sale_orders,
            SyncEntity.SALE_ORDER_LINE: uow.sale_order_lines,
        }[entity]


def counter_fields(counters: EntityCounters) -> dict[str, int]:
    return {
        "fetched": counters.fetched,
        "inserted": counters.inserted,
        "updated": counters.updated,
        "unchanged": counters.unchanged,
        "failed": counters.failed,
    }
