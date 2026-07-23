from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, TypeVar

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from odoo_sync.domain.exceptions import ContractValidationError
from odoo_sync.domain.persistence import PersistenceAction, PersistenceResult
from odoo_sync.infrastructure.database.exceptions import PersistenceError, translate_integrity_error

ModelT = TypeVar("ModelT")


def validate_odoo_id(odoo_id: int, field: str = "odoo_id") -> int:
    if isinstance(odoo_id, bool) or not isinstance(odoo_id, int) or odoo_id <= 0:
        raise ContractValidationError(f"{field} must be a positive integer")
    return odoo_id


def normalize_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ContractValidationError("datetime must be timezone-aware")
    return value.astimezone(UTC)


def normalize_model_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def values_changed(entity: Any, values: Mapping[str, Any]) -> bool:
    return any(
        _normalized(getattr(entity, field)) != _normalized(value) for field, value in values.items()
    )


def assign_changed(entity: Any, values: Mapping[str, Any]) -> bool:
    changed = False
    for field, value in values.items():
        if _normalized(getattr(entity, field)) != _normalized(value):
            setattr(entity, field, value)
            changed = True
    return changed


def _normalized(value: Any) -> Any:
    if isinstance(value, datetime):
        return normalize_model_datetime(value)
    if isinstance(value, Decimal):
        return value
    return value


def get_by_odoo_id(session: Session, model: type[ModelT], odoo_id: int) -> ModelT | None:
    validate_odoo_id(odoo_id)
    return session.scalar(select(model).where(model.odoo_id == odoo_id))  # type: ignore[attr-defined]


def get_by_odoo_ids(
    session: Session,
    model: type[ModelT],
    odoo_ids: Sequence[int],
) -> dict[int, ModelT]:
    unique_ids = tuple(dict.fromkeys(validate_odoo_id(odoo_id) for odoo_id in odoo_ids))
    if not unique_ids:
        return {}
    result = session.scalars(select(model).where(model.odoo_id.in_(unique_ids))).all()  # type: ignore[attr-defined]
    return {entity.odoo_id: entity for entity in result}  # type: ignore[attr-defined]


def get_ids_by_odoo_ids(
    session: Session,
    model: type[ModelT],
    odoo_ids: Sequence[int],
) -> dict[int, int]:
    unique_ids = tuple(dict.fromkeys(validate_odoo_id(odoo_id) for odoo_id in odoo_ids))
    if not unique_ids:
        return {}
    rows = session.execute(select(model.odoo_id, model.id).where(model.odoo_id.in_(unique_ids)))  # type: ignore[attr-defined]
    return {int(odoo_id): int(entity_id) for odoo_id, entity_id in rows}


def flush_insert(
    session: Session,
    entity: ModelT,
    *,
    entity_type: str,
    odoo_id: int,
) -> PersistenceResult[ModelT]:
    session.add(entity)
    try:
        session.flush()
    except IntegrityError as exc:
        raise translate_integrity_error(exc, entity_type=entity_type, odoo_id=odoo_id) from exc
    return PersistenceResult(PersistenceAction.INSERTED, entity)


def flush_update(
    session: Session,
    entity: ModelT,
    *,
    entity_type: str,
    odoo_id: int,
) -> PersistenceResult[ModelT]:
    try:
        session.flush()
    except IntegrityError as exc:
        raise translate_integrity_error(exc, entity_type=entity_type, odoo_id=odoo_id) from exc
    except PersistenceError:
        raise
    return PersistenceResult(PersistenceAction.UPDATED, entity)
