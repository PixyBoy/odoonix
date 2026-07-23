from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from odoo_sync.config import Settings
from odoo_sync.infrastructure.database.session import create_session_factory

TEST_DB_NAME = "odoo_sync_test"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        path = str(item.fspath).replace("\\", "/")
        if "integration" in path and "integration/odoo" not in path:
            item.add_marker(pytest.mark.integration)


def build_settings(database: str = TEST_DB_NAME) -> Settings:
    return Settings(
        SYNC_DB_HOST=os.environ.get("SYNC_DB_HOST", "127.0.0.1"),
        SYNC_DB_PORT=int(os.environ.get("SYNC_DB_PORT", "5434")),
        SYNC_DB_NAME=database,
        SYNC_DB_USER=os.environ.get("SYNC_DB_USER", "sync"),
        SYNC_DB_PASSWORD=SecretStr(os.environ.get("SYNC_DB_PASSWORD", "sync")),
    )


def assert_safe_test_settings(settings: Settings, production_db_name: str) -> None:
    if settings.sync_db_name == production_db_name:
        raise RuntimeError("test database must not equal production sync database")
    if settings.sync_db_host == "odoo-db":
        raise RuntimeError("tests must not target odoo-db")


def database_url(settings: Settings, database: str) -> URL:
    return settings.sqlalchemy_url(database=database)


@pytest.fixture
def settings() -> Settings:
    production_db_name = os.environ.get("SYNC_PRODUCTION_DB_NAME", "odoonix_sync")
    test_settings = build_settings()
    assert_safe_test_settings(test_settings, production_db_name)
    return test_settings


@pytest.fixture
def alembic_config(settings: Settings) -> Config:
    config = Config("alembic.ini")
    config.set_main_option("script_location", "migrations")
    config.set_main_option(
        "sqlalchemy.url",
        settings.sqlalchemy_url().render_as_string(hide_password=False),
    )
    return config


@pytest.fixture(autouse=True)
def clean_test_database(request: pytest.FixtureRequest, settings: Settings) -> Iterator[None]:
    if "odoo_integration" in request.node.keywords:
        yield
        return
    maintenance_url = database_url(settings, "postgres")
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
def migrated_engine(settings: Settings, alembic_config: Config) -> Iterator[Engine]:
    command.upgrade(alembic_config, "head")
    engine = create_engine(settings.sqlalchemy_url(), pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def session_factory(migrated_engine: Engine) -> sessionmaker[Session]:
    return create_session_factory(migrated_engine)
