from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from odoo_sync.infrastructure.odoo.exceptions import OdooMappingError


def source_id(record: Mapping[str, Any]) -> int | None:
    value = record.get("id")
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def mapping_error(
    entity: str,
    field: str,
    record: Mapping[str, Any],
    message: str,
) -> OdooMappingError:
    return OdooMappingError(
        message,
        context={"entity": entity, "field": field, "odoo_id": source_id(record)},
    )


def require_key(record: Mapping[str, Any], key: str, entity: str) -> Any:
    if key not in record:
        raise mapping_error(entity, key, record, "required Odoo field is missing")
    return record[key]


def positive_int(value: Any, field: str, entity: str, record: Mapping[str, Any]) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise mapping_error(entity, field, record, "field must be a positive integer")
    parsed: int = value
    return parsed


def required_string(value: Any, field: str, entity: str, record: Mapping[str, Any]) -> str:
    if value is False or not isinstance(value, str) or not value.strip():
        raise mapping_error(entity, field, record, "field must be a non-empty string")
    parsed: str = value
    return parsed


def optional_string(value: Any, field: str, entity: str, record: Mapping[str, Any]) -> str | None:
    if value is False or value is None:
        return None
    if not isinstance(value, str):
        raise mapping_error(entity, field, record, "optional field must be a string or false")
    stripped = value.strip()
    return stripped or None


def boolean(value: Any, field: str, entity: str, record: Mapping[str, Any]) -> bool:
    if not isinstance(value, bool):
        raise mapping_error(entity, field, record, "field must be a boolean")
    return value


def many2one_id(value: Any, field: str, entity: str, record: Mapping[str, Any]) -> int:
    if value is False or value is None:
        raise mapping_error(entity, field, record, "many2one value is required")
    if not isinstance(value, (list, tuple)) or not value:
        raise mapping_error(entity, field, record, "many2one value must be a non-empty list")
    raw_id = value[0]
    return positive_int(raw_id, field, entity, record)


def parse_odoo_datetime(value: Any, field: str, entity: str, record: Mapping[str, Any]) -> datetime:
    if value is False or value is None:
        raise mapping_error(entity, field, record, "datetime value is required")
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise mapping_error(entity, field, record, "datetime must be timezone-aware")
        return value.astimezone(UTC)
    if not isinstance(value, str):
        raise mapping_error(entity, field, record, "datetime value must be a string")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
    except ValueError as exc:
        raise mapping_error(entity, field, record, "invalid Odoo datetime string") from exc
    return parsed


def parse_optional_odoo_datetime(
    value: Any,
    field: str,
    entity: str,
    record: Mapping[str, Any],
) -> datetime | None:
    if value is False or value is None:
        return None
    return parse_odoo_datetime(value, field, entity, record)


def parse_decimal(value: Any, field: str, entity: str, record: Mapping[str, Any]) -> Decimal:
    if isinstance(value, bool):
        raise mapping_error(entity, field, record, "numeric value must not be boolean")
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise mapping_error(entity, field, record, "invalid numeric value") from exc
    if not parsed.is_finite():
        raise mapping_error(entity, field, record, "numeric value must be finite")
    return parsed
