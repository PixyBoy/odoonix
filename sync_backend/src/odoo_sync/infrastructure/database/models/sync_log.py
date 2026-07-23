from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from odoo_sync.infrastructure.database.base import Base

if TYPE_CHECKING:
    from odoo_sync.infrastructure.database.models.sync_run import SyncRun


class SyncLog(Base):
    __tablename__ = "sync_logs"
    __table_args__ = (
        CheckConstraint(
            "operation IN ('fetch', 'map', 'insert', 'update', 'skip')", name="valid_operation"
        ),
        CheckConstraint("status IN ('success', 'error', 'skipped')", name="valid_sync_log_status"),
        Index("ix_sync_logs_sync_run_id", "sync_run_id"),
        Index(
            "ix_sync_logs_sync_run_id_entity_type_status", "sync_run_id", "entity_type", "status"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    sync_run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("sync_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    odoo_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    operation: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    error_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    sync_run: Mapped[SyncRun] = relationship(
        back_populates="logs",
        passive_deletes=True,
        lazy="selectin",
    )
