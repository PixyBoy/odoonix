"""create initial sync schema

Revision ID: 202607230001
Revises:
Create Date: 2026-07-23 00:01:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision = "202607230001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def create_updated_at_trigger(table_name: str) -> None:
    op.execute(
        f"""
        CREATE TRIGGER trg_{table_name}_updated_at
        BEFORE UPDATE ON {table_name}
        FOR EACH ROW
        EXECUTE FUNCTION set_updated_at()
        """
    )


def drop_updated_at_trigger(table_name: str) -> None:
    op.execute(f"DROP TRIGGER IF EXISTS trg_{table_name}_updated_at ON {table_name}")


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION set_updated_at()
        RETURNS trigger AS $$
        BEGIN
            NEW.updated_at = CURRENT_TIMESTAMP;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )

    op.create_table(
        "contacts",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("odoo_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=64), nullable=True),
        sa.Column("mobile", sa.String(length=64), nullable=True),
        sa.Column("active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("odoo_write_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contacts")),
        sa.UniqueConstraint("odoo_id", name=op.f("uq_contacts_odoo_id")),
    )
    op.create_index(op.f("ix_contacts_odoo_id"), "contacts", ["odoo_id"], unique=False)
    create_updated_at_trigger("contacts")

    op.create_table(
        "products",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("odoo_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("internal_reference", sa.String(length=128), nullable=True),
        sa.Column("sale_price", sa.Numeric(16, 2), nullable=False),
        sa.Column("product_type", sa.String(length=32), nullable=False),
        sa.Column("active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("odoo_write_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("sale_price >= 0", name=op.f("ck_products_sale_price_non_negative")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_products")),
        sa.UniqueConstraint("odoo_id", name=op.f("uq_products_odoo_id")),
    )
    op.create_index(
        op.f("ix_products_internal_reference"), "products", ["internal_reference"], unique=False
    )
    op.create_index(op.f("ix_products_odoo_id"), "products", ["odoo_id"], unique=False)
    create_updated_at_trigger("products")

    op.create_table(
        "sale_orders",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("odoo_id", sa.BigInteger(), nullable=False),
        sa.Column("order_number", sa.String(length=128), nullable=False),
        sa.Column("customer_id", sa.BigInteger(), nullable=False),
        sa.Column("order_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False),
        sa.Column("total_amount", sa.Numeric(16, 2), nullable=False),
        sa.Column("odoo_write_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "total_amount >= 0", name=op.f("ck_sale_orders_total_amount_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["contacts.id"],
            name=op.f("fk_sale_orders_customer_id_contacts"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sale_orders")),
        sa.UniqueConstraint("odoo_id", name=op.f("uq_sale_orders_odoo_id")),
    )
    op.create_index(
        op.f("ix_sale_orders_customer_id"), "sale_orders", ["customer_id"], unique=False
    )
    op.create_index(op.f("ix_sale_orders_odoo_id"), "sale_orders", ["odoo_id"], unique=False)
    op.create_index(
        op.f("ix_sale_orders_order_number"), "sale_orders", ["order_number"], unique=False
    )
    op.create_index(op.f("ix_sale_orders_state"), "sale_orders", ["state"], unique=False)
    create_updated_at_trigger("sale_orders")

    op.create_table(
        "sync_runs",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("sync_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("watermark_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("watermark_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fetched_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("inserted_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("updated_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("unchanged_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "sync_type IN ('full', 'incremental')", name=op.f("ck_sync_runs_valid_sync_type")
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'completed', "
            "'completed_with_errors', 'failed', 'cancelled')",
            name=op.f("ck_sync_runs_valid_sync_run_status"),
        ),
        sa.CheckConstraint(
            "fetched_count >= 0", name=op.f("ck_sync_runs_fetched_count_non_negative")
        ),
        sa.CheckConstraint(
            "inserted_count >= 0", name=op.f("ck_sync_runs_inserted_count_non_negative")
        ),
        sa.CheckConstraint(
            "updated_count >= 0", name=op.f("ck_sync_runs_updated_count_non_negative")
        ),
        sa.CheckConstraint(
            "unchanged_count >= 0", name=op.f("ck_sync_runs_unchanged_count_non_negative")
        ),
        sa.CheckConstraint(
            "failed_count >= 0", name=op.f("ck_sync_runs_failed_count_non_negative")
        ),
        sa.CheckConstraint(
            "finished_at IS NULL OR finished_at >= started_at",
            name=op.f("ck_sync_runs_finished_at_after_started_at"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_runs")),
    )
    op.create_index(op.f("ix_sync_runs_status"), "sync_runs", ["status"], unique=False)
    create_updated_at_trigger("sync_runs")

    op.create_table(
        "sale_order_lines",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("odoo_id", sa.BigInteger(), nullable=False),
        sa.Column("sale_order_id", sa.BigInteger(), nullable=False),
        sa.Column("product_id", sa.BigInteger(), nullable=False),
        sa.Column("quantity", sa.Numeric(16, 4), nullable=False),
        sa.Column("unit_price", sa.Numeric(16, 2), nullable=False),
        sa.Column("subtotal", sa.Numeric(16, 2), nullable=False),
        sa.Column("odoo_write_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_sale_order_lines_quantity_positive")),
        sa.CheckConstraint(
            "unit_price >= 0", name=op.f("ck_sale_order_lines_unit_price_non_negative")
        ),
        sa.CheckConstraint("subtotal >= 0", name=op.f("ck_sale_order_lines_subtotal_non_negative")),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f("fk_sale_order_lines_product_id_products"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sale_order_id"],
            ["sale_orders.id"],
            name=op.f("fk_sale_order_lines_sale_order_id_sale_orders"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sale_order_lines")),
        sa.UniqueConstraint("odoo_id", name=op.f("uq_sale_order_lines_odoo_id")),
    )
    op.create_index(
        op.f("ix_sale_order_lines_odoo_id"), "sale_order_lines", ["odoo_id"], unique=False
    )
    op.create_index(
        op.f("ix_sale_order_lines_product_id"), "sale_order_lines", ["product_id"], unique=False
    )
    op.create_index(
        op.f("ix_sale_order_lines_sale_order_id"),
        "sale_order_lines",
        ["sale_order_id"],
        unique=False,
    )
    create_updated_at_trigger("sale_order_lines")

    op.create_table(
        "sync_logs",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("sync_run_id", sa.BigInteger(), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("odoo_id", sa.BigInteger(), nullable=True),
        sa.Column("operation", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_type", sa.String(length=128), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("payload_snapshot", sa.JSON(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "operation IN ('fetch', 'map', 'insert', 'update', 'skip')",
            name=op.f("ck_sync_logs_valid_operation"),
        ),
        sa.CheckConstraint(
            "status IN ('success', 'error', 'skipped')",
            name=op.f("ck_sync_logs_valid_sync_log_status"),
        ),
        sa.ForeignKeyConstraint(
            ["sync_run_id"],
            ["sync_runs.id"],
            name=op.f("fk_sync_logs_sync_run_id_sync_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_logs")),
    )
    op.create_index(op.f("ix_sync_logs_entity_type"), "sync_logs", ["entity_type"], unique=False)
    op.create_index(op.f("ix_sync_logs_odoo_id"), "sync_logs", ["odoo_id"], unique=False)
    op.create_index(op.f("ix_sync_logs_status"), "sync_logs", ["status"], unique=False)
    op.create_index(
        "ix_sync_logs_sync_run_id_entity_type_status",
        "sync_logs",
        ["sync_run_id", "entity_type", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_sync_logs_sync_run_id_entity_type_status", table_name="sync_logs")
    op.drop_index(op.f("ix_sync_logs_status"), table_name="sync_logs")
    op.drop_index(op.f("ix_sync_logs_odoo_id"), table_name="sync_logs")
    op.drop_index(op.f("ix_sync_logs_entity_type"), table_name="sync_logs")
    op.drop_table("sync_logs")

    drop_updated_at_trigger("sale_order_lines")
    op.drop_index(op.f("ix_sale_order_lines_sale_order_id"), table_name="sale_order_lines")
    op.drop_index(op.f("ix_sale_order_lines_product_id"), table_name="sale_order_lines")
    op.drop_index(op.f("ix_sale_order_lines_odoo_id"), table_name="sale_order_lines")
    op.drop_table("sale_order_lines")

    drop_updated_at_trigger("sync_runs")
    op.drop_index(op.f("ix_sync_runs_status"), table_name="sync_runs")
    op.drop_table("sync_runs")

    drop_updated_at_trigger("sale_orders")
    op.drop_index(op.f("ix_sale_orders_state"), table_name="sale_orders")
    op.drop_index(op.f("ix_sale_orders_order_number"), table_name="sale_orders")
    op.drop_index(op.f("ix_sale_orders_odoo_id"), table_name="sale_orders")
    op.drop_index(op.f("ix_sale_orders_customer_id"), table_name="sale_orders")
    op.drop_table("sale_orders")

    drop_updated_at_trigger("products")
    op.drop_index(op.f("ix_products_odoo_id"), table_name="products")
    op.drop_index(op.f("ix_products_internal_reference"), table_name="products")
    op.drop_table("products")

    drop_updated_at_trigger("contacts")
    op.drop_index(op.f("ix_contacts_odoo_id"), table_name="contacts")
    op.drop_table("contacts")

    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")
