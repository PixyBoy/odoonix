from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Identity,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from odoo_sync.infrastructure.database.base import Base

if TYPE_CHECKING:
    from odoo_sync.infrastructure.database.models.sync_log import SyncLog


class SyncRun(Base):
    __tablename__ = "sync_runs"
    __table_args__ = (
        CheckConstraint("sync_type IN ('full', 'incremental')", name="valid_sync_type"),
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'completed_with_errors', "
            "'failed', 'cancelled')",
            name="valid_sync_run_status",
        ),
        CheckConstraint("fetched_count >= 0", name="fetched_count_non_negative"),
        CheckConstraint("inserted_count >= 0", name="inserted_count_non_negative"),
        CheckConstraint("updated_count >= 0", name="updated_count_non_negative"),
        CheckConstraint("unchanged_count >= 0", name="unchanged_count_non_negative"),
        CheckConstraint("failed_count >= 0", name="failed_count_non_negative"),
        CheckConstraint(
            "finished_at IS NULL OR finished_at >= started_at",
            name="finished_at_after_started_at",
        ),
        Index("ix_sync_runs_status_started_at", "status", "started_at"),
        Index("ix_sync_runs_started_at", "started_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    sync_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    watermark_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    watermark_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    inserted_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    updated_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    unchanged_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    logs: Mapped[list[SyncLog]] = relationship(
        back_populates="sync_run",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )
