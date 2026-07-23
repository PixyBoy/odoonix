from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from odoo_sync.domain.exceptions import ContractValidationError


def validate_positive_int(value: int, field_name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ContractValidationError(f"{field_name} must be a positive integer")


def validate_non_empty(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ContractValidationError(f"{field_name} must not be empty")


def normalize_datetime(value: datetime, field_name: str) -> datetime:
    if not isinstance(value, datetime):
        raise ContractValidationError(f"{field_name} must be a datetime")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ContractValidationError(f"{field_name} must be timezone-aware")
    return value.astimezone(UTC)


def normalize_optional_datetime(value: datetime | None, field_name: str) -> datetime | None:
    if value is None:
        return None
    return normalize_datetime(value, field_name)


def validate_decimal_finite(value: Decimal, field_name: str) -> None:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ContractValidationError(f"{field_name} must be a finite Decimal")


def validate_decimal_non_negative(value: Decimal, field_name: str) -> None:
    validate_decimal_finite(value, field_name)
    if value < Decimal("0"):
        raise ContractValidationError(f"{field_name} must not be negative")


def validate_decimal_positive(value: Decimal, field_name: str) -> None:
    validate_decimal_finite(value, field_name)
    if value <= Decimal("0"):
        raise ContractValidationError(f"{field_name} must be greater than zero")
