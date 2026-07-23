from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any


def to_jsonable(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, StrEnum):
        return value.value
    if is_dataclass(value) and not isinstance(value, type):
        return {key: to_jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, dict):
        return {str(to_jsonable(key)): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    return value


def json_line(value: Any) -> str:
    return json.dumps(to_jsonable(value), sort_keys=True)


def sync_summary(value: Any) -> str:
    counters = value.counters
    return (
        f"sync_run_id={value.sync_run_id} status={value.status.value} "
        f"fetched={counters.fetched} inserted={counters.inserted} "
        f"updated={counters.updated} unchanged={counters.unchanged} failed={counters.failed}"
    )


def status_summary(value: Any) -> str:
    return (
        f"sync_run_id={value.id} status={value.status} sync_type={value.sync_type} "
        f"fetched={value.fetched} inserted={value.inserted} updated={value.updated} "
        f"unchanged={value.unchanged} failed={value.failed}"
    )
