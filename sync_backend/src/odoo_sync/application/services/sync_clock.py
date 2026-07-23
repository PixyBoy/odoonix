from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from odoo_sync.domain.exceptions import ContractValidationError

SyncClock = Callable[[], datetime]


def utc_sync_clock() -> datetime:
    return normalize_clock_value(datetime.now(UTC))


def normalize_clock_value(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ContractValidationError("clock returned a naive datetime")
    return value.astimezone(UTC).replace(microsecond=0)
