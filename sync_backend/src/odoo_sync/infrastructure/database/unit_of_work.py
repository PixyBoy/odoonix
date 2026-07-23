from __future__ import annotations

from types import TracebackType
from typing import Literal

from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.infrastructure.database.exceptions import TransactionStateError
from odoo_sync.infrastructure.database.repositories import (
    SqlAlchemyContactRepository,
    SqlAlchemyProductRepository,
    SqlAlchemySaleOrderLineRepository,
    SqlAlchemySaleOrderRepository,
    SqlAlchemySyncLogRepository,
    SqlAlchemySyncRunRepository,
)


class SqlAlchemyUnitOfWork:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._session: Session | None = None
        self._entered = False
        self._closed = False
        self._committed = False
        self._contacts: SqlAlchemyContactRepository | None = None
        self._products: SqlAlchemyProductRepository | None = None
        self._sale_orders: SqlAlchemySaleOrderRepository | None = None
        self._sale_order_lines: SqlAlchemySaleOrderLineRepository | None = None
        self._sync_runs: SqlAlchemySyncRunRepository | None = None
        self._sync_logs: SqlAlchemySyncLogRepository | None = None

    def __enter__(self) -> SqlAlchemyUnitOfWork:
        if self._entered:
            raise TransactionStateError("unit of work cannot be entered more than once")
        if self._closed:
            raise TransactionStateError("unit of work is closed")
        self._entered = True
        self._session = self._session_factory()
        self._contacts = SqlAlchemyContactRepository(self._session)
        self._products = SqlAlchemyProductRepository(self._session)
        self._sale_orders = SqlAlchemySaleOrderRepository(self._session)
        self._sale_order_lines = SqlAlchemySaleOrderLineRepository(self._session)
        self._sync_runs = SqlAlchemySyncRunRepository(self._session)
        self._sync_logs = SqlAlchemySyncLogRepository(self._session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        try:
            if exc_type is not None or not self._committed or self._has_open_transaction():
                self.rollback()
        finally:
            if self._session is not None:
                self._session.close()
            self._closed = True
        return False

    @property
    def contacts(self) -> SqlAlchemyContactRepository:
        self._require_active()
        assert self._contacts is not None
        return self._contacts

    @property
    def products(self) -> SqlAlchemyProductRepository:
        self._require_active()
        assert self._products is not None
        return self._products

    @property
    def sale_orders(self) -> SqlAlchemySaleOrderRepository:
        self._require_active()
        assert self._sale_orders is not None
        return self._sale_orders

    @property
    def sale_order_lines(self) -> SqlAlchemySaleOrderLineRepository:
        self._require_active()
        assert self._sale_order_lines is not None
        return self._sale_order_lines

    @property
    def sync_runs(self) -> SqlAlchemySyncRunRepository:
        self._require_active()
        assert self._sync_runs is not None
        return self._sync_runs

    @property
    def sync_logs(self) -> SqlAlchemySyncLogRepository:
        self._require_active()
        assert self._sync_logs is not None
        return self._sync_logs

    def commit(self) -> None:
        session = self._require_open_session()
        session.commit()
        self._committed = True

    def rollback(self) -> None:
        if self._closed:
            return
        session = self._session
        if session is not None:
            session.rollback()

    def _require_open_session(self) -> Session:
        if self._closed:
            raise TransactionStateError("unit of work is closed")
        if self._session is None:
            raise TransactionStateError("unit of work is not active")
        return self._session

    def _require_active(self) -> None:
        self._require_open_session()
        if (
            self._contacts is None
            or self._products is None
            or self._sale_orders is None
            or self._sale_order_lines is None
            or self._sync_runs is None
            or self._sync_logs is None
        ):
            raise TransactionStateError("unit of work is not active")

    def _has_open_transaction(self) -> bool:
        return self._session is not None and self._session.in_transaction()
