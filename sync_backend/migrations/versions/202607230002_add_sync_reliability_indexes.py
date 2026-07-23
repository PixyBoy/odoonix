"""add sync reliability indexes

Revision ID: 202607230002
Revises: 202607230001
Create Date: 2026-07-23 00:02:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision = "202607230002"
down_revision = "202607230001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_sale_orders_order_date",
        "sale_orders",
        ["order_date"],
        unique=False,
    )
    op.create_index(
        "ix_sync_runs_status_started_at",
        "sync_runs",
        ["status", "started_at"],
        unique=False,
    )
    op.create_index(
        "ix_sync_runs_started_at",
        "sync_runs",
        ["started_at"],
        unique=False,
    )
    op.create_index(
        "ix_sync_logs_sync_run_id",
        "sync_logs",
        ["sync_run_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_sync_logs_sync_run_id", table_name="sync_logs")
    op.drop_index("ix_sync_runs_started_at", table_name="sync_runs")
    op.drop_index("ix_sync_runs_status_started_at", table_name="sync_runs")
    op.drop_index("ix_sale_orders_order_date", table_name="sale_orders")
