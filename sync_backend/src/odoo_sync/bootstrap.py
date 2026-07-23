from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Engine

from odoo_sync.application.services import (
    PayloadSanitizer,
    ShutdownSignal,
    SyncService,
    SyncStatusService,
    utc_sync_clock,
)
from odoo_sync.config import Settings
from odoo_sync.infrastructure.database.engine import create_engine
from odoo_sync.infrastructure.database.session import create_session_factory
from odoo_sync.infrastructure.database.sync_execution_lock import PostgresSyncExecutionLock
from odoo_sync.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from odoo_sync.infrastructure.logging import configure_logging
from odoo_sync.infrastructure.odoo import OdooERPAdapter, OdooXmlRpcClient


@dataclass(slots=True)
class Application:
    settings: Settings
    engine: Engine
    shutdown: ShutdownSignal
    sync_service: SyncService
    sync_status_service: SyncStatusService

    def close(self) -> None:
        self.engine.dispose()
        self.shutdown.restore()


def create_application(*, install_signals: bool = True) -> Application:
    settings = Settings()
    logger = configure_logging(settings)
    engine = create_engine(settings)
    session_factory = create_session_factory(engine)

    def uow_factory() -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(session_factory)

    odoo_client = OdooXmlRpcClient(settings)
    odoo_adapter = OdooERPAdapter(odoo_client, settings)
    execution_lock = PostgresSyncExecutionLock(engine, settings.sync_lock_key, logger)
    shutdown = ShutdownSignal()
    if install_signals:
        shutdown.install()
    sanitizer = PayloadSanitizer(
        message_max_length=settings.sync_error_message_max_length,
        summary_max_length=settings.sync_error_summary_max_length,
        payload_max_depth=settings.sync_log_payload_max_depth,
    )
    logger.info("application_started", log_format=settings.log_format)
    return Application(
        settings=settings,
        engine=engine,
        shutdown=shutdown,
        sync_service=SyncService(
            odoo_adapter,
            uow_factory,
            utc_sync_clock,
            shutdown,
            sanitizer,
            logger,
            execution_lock,
            settings.sync_stale_run_after_seconds,
        ),
        sync_status_service=SyncStatusService(uow_factory),
    )
