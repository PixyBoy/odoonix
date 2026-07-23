from __future__ import annotations

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from odoo_sync.config import Settings

pytestmark = pytest.mark.integration

REQUIRED_TABLES = {
    "contacts",
    "products",
    "sale_orders",
    "sale_order_lines",
    "sync_runs",
    "sync_logs",
}


def table_names(settings: Settings) -> set[str]:
    engine = create_engine(settings.sqlalchemy_url(), pool_pre_ping=True)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_migration_upgrade_downgrade_and_reupgrade(
    settings: Settings,
    alembic_config: Config,
) -> None:
    engine = create_engine(settings.sqlalchemy_url(), pool_pre_ping=True)
    try:
        assert table_names(settings).isdisjoint(REQUIRED_TABLES)

        command.upgrade(alembic_config, "head")
        inspector = inspect(engine)
        assert REQUIRED_TABLES.issubset(set(inspector.get_table_names()))

        indexes = {index["name"] for index in inspector.get_indexes("sync_logs")}
        assert "ix_sync_logs_sync_run_id_entity_type_status" in indexes

        unique_constraints = {item["name"] for item in inspector.get_unique_constraints("contacts")}
        assert "uq_contacts_odoo_id" in unique_constraints

        foreign_keys = {item["name"] for item in inspector.get_foreign_keys("sale_order_lines")}
        assert "fk_sale_order_lines_sale_order_id_sale_orders" in foreign_keys
        assert "fk_sale_order_lines_product_id_products" in foreign_keys

        checks = {item["name"] for item in inspector.get_check_constraints("sync_runs")}
        assert "ck_sync_runs_valid_sync_type" in checks
        assert "ck_sync_runs_finished_at_after_started_at" in checks

        command.check(alembic_config)

        command.downgrade(alembic_config, "base")
        assert table_names(settings).isdisjoint(REQUIRED_TABLES)

        command.upgrade(alembic_config, "head")
        command.upgrade(alembic_config, "head")
        assert REQUIRED_TABLES.issubset(table_names(settings))
    finally:
        with engine.begin() as connection:
            connection.execute(text("SELECT 1"))
        engine.dispose()
