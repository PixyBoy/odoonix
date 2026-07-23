from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, nullcontext
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.application.services import PayloadSanitizer, ShutdownSignal, SyncService
from odoo_sync.config import Settings
from odoo_sync.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from odoo_sync.infrastructure.odoo import OdooERPAdapter, OdooXmlRpcClient

UowFactory = Callable[[], SqlAlchemyUnitOfWork]
TEST_DB_NAME = "odoo_sync_test"


class RecordingLogger:
    def info(self, event: str, **kwargs: object) -> None:
        del event, kwargs

    def debug(self, event: str, **kwargs: object) -> None:
        del event, kwargs

    def warning(self, event: str, **kwargs: object) -> None:
        del event, kwargs

    def error(self, event: str, **kwargs: object) -> None:
        del event, kwargs


class NoopSyncExecutionLock:
    def acquire(self) -> AbstractContextManager[None]:
        return nullcontext()


SEED_MODULE = "odoonix_sync_seed"
SEED_NAMES = [
    *(f"contact_{index:03d}" for index in range(1, 6)),
    *(f"product_{index:03d}" for index in range(1, 6)),
    *(f"sale_order_{index:03d}" for index in range(1, 4)),
    *(f"sale_order_line_{index:03d}" for index in range(1, 7)),
]


@pytest.fixture
def settings() -> Settings:
    return Settings(
        SYNC_DB_HOST=os.environ.get("SYNC_DB_HOST", "sync-db"),
        SYNC_DB_PORT=int(os.environ.get("SYNC_DB_PORT", "5432")),
        SYNC_DB_NAME=TEST_DB_NAME,
        SYNC_DB_USER=os.environ.get("SYNC_DB_USER", "sync"),
        SYNC_DB_PASSWORD=SecretStr(os.environ.get("SYNC_DB_PASSWORD", "sync")),
    )


@pytest.fixture(autouse=True)
def clean_test_database(settings: Settings) -> Iterator[None]:
    maintenance_url = settings.sqlalchemy_url(database="postgres")
    engine = create_engine(maintenance_url, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :database AND pid <> pg_backend_pid()"
                ),
                {"database": settings.sync_db_name},
            )
            connection.execute(text(f'DROP DATABASE IF EXISTS "{settings.sync_db_name}"'))
            connection.execute(text(f'CREATE DATABASE "{settings.sync_db_name}"'))
        yield
    finally:
        with engine.connect() as connection:
            connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :database AND pid <> pg_backend_pid()"
                ),
                {"database": settings.sync_db_name},
            )
            connection.execute(text(f'DROP DATABASE IF EXISTS "{settings.sync_db_name}"'))
        engine.dispose()


@pytest.fixture
def alembic_config(settings: Settings) -> Config:
    config = Config("alembic.ini")
    config.set_main_option("script_location", "migrations")
    config.set_main_option(
        "sqlalchemy.url",
        settings.sqlalchemy_url().render_as_string(hide_password=False),
    )
    return config


@pytest.fixture
def migrated_engine(settings: Settings, alembic_config: Config) -> Iterator[Engine]:
    command.upgrade(alembic_config, "head")
    engine = create_engine(settings.sqlalchemy_url(), pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def session_factory(migrated_engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(
        bind=migrated_engine,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )


@pytest.fixture
def uow_factory(session_factory: sessionmaker[Session]) -> UowFactory:
    return lambda: SqlAlchemyUnitOfWork(session_factory)


@pytest.fixture
def odoo_client() -> OdooXmlRpcClient:
    return OdooXmlRpcClient(Settings())


@pytest.fixture
def seed_ids(odoo_client: OdooXmlRpcClient) -> dict[str, int]:
    rows = odoo_client.execute_kw(
        "ir.model.data",
        "search_read",
        [[["module", "=", SEED_MODULE], ["name", "in", SEED_NAMES]]],
        {"fields": ["name", "model", "res_id"], "limit": 100, "order": "name asc"},
    )
    assert isinstance(rows, list)
    result = {row["name"]: row["res_id"] for row in rows}
    assert set(result) == set(SEED_NAMES)
    return result


@pytest.fixture
def live_sync_service(
    uow_factory: UowFactory,
) -> Callable[[], SyncService]:
    def make() -> SyncService:
        settings = Settings()
        reader = OdooERPAdapter(OdooXmlRpcClient(settings), settings)
        return SyncService(
            reader,
            uow_factory,
            lambda: datetime.now(UTC).replace(microsecond=0),
            ShutdownSignal(),
            PayloadSanitizer(),
            RecordingLogger(),
            NoopSyncExecutionLock(),
            settings.sync_stale_run_after_seconds,
        )

    return make
