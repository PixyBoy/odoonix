from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from odoo_sync.infrastructure.database.exceptions import (
    EntityNotFoundError,
    PersistenceSerializationError,
    TransactionStateError,
    translate_integrity_error,
)
from odoo_sync.infrastructure.database.models.sync_log import SyncLog
from odoo_sync.infrastructure.database.models.sync_run import SyncRun

OPERATIONS = {"fetch", "map", "insert", "update", "skip"}
STATUSES = {"success", "error", "skipped"}


class SqlAlchemySyncLogRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(
        self,
        sync_run_id: int,
        entity_type: str,
        odoo_id: int | None,
        operation: str,
        status: str,
        error_type: str | None,
        error_message: str | None,
        payload_snapshot: dict[str, Any] | None,
    ) -> SyncLog:
        if operation not in OPERATIONS:
            raise TransactionStateError(
                "invalid sync log operation",
                context={"operation": operation},
            )
        if status not in STATUSES:
            raise TransactionStateError("invalid sync log status", context={"status": status})
        if self.session.get(SyncRun, sync_run_id) is None:
            raise EntityNotFoundError(
                "sync run does not exist",
                context={"entity_type": "sync_log", "sync_run_id": sync_run_id},
            )
        validate_json_payload(payload_snapshot)
        sync_log = SyncLog(
            sync_run_id=sync_run_id,
            entity_type=entity_type,
            odoo_id=odoo_id,
            operation=operation,
            status=status,
            error_type=error_type,
            error_message=error_message,
            payload_snapshot=payload_snapshot,
        )
        self.session.add(sync_log)
        try:
            self.session.flush()
        except IntegrityError as exc:
            raise translate_integrity_error(exc, entity_type="sync_log", odoo_id=odoo_id) from exc
        return sync_log

    def list_for_run(self, sync_run_id: int) -> list[SyncLog]:
        return list(
            self.session.scalars(
                select(SyncLog).where(SyncLog.sync_run_id == sync_run_id).order_by(SyncLog.id.asc())
            )
        )


def validate_json_payload(payload_snapshot: dict[str, Any] | None) -> None:
    if payload_snapshot is None:
        return
    try:
        json.dumps(payload_snapshot)
    except (TypeError, ValueError) as exc:
        raise PersistenceSerializationError(
            "payload snapshot is not JSON serializable",
            context={"entity_type": "sync_log"},
        ) from exc
