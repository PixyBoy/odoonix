from __future__ import annotations

from datetime import UTC, datetime

import pytest

from odoo_sync.domain.exceptions import ContractValidationError
from odoo_sync.domain.sync import EntityCounters, SyncRequest, SyncResult, SyncStatus, SyncType

pytestmark = pytest.mark.unit


def test_sync_request_and_result_invariants() -> None:
    request = SyncRequest(SyncType.FULL, 100, 500)
    now = datetime(2026, 7, 23, 12, tzinfo=UTC)
    counters = EntityCounters(fetched=1, inserted=1)

    result = SyncResult(
        sync_run_id=1,
        sync_type=request.sync_type,
        status=SyncStatus.COMPLETED,
        started_at=now,
        finished_at=now,
        watermark_from=None,
        watermark_to=now,
        counters=counters,
        entity_counters={},
    )

    assert result.status == SyncStatus.COMPLETED


@pytest.mark.parametrize("page_size", [0, 501, True])
def test_sync_request_rejects_invalid_page_size(page_size: int) -> None:
    with pytest.raises(ContractValidationError):
        SyncRequest(SyncType.FULL, page_size, 500)


def test_counter_reconciliation_is_enforced() -> None:
    with pytest.raises(ContractValidationError):
        EntityCounters(fetched=2, inserted=1)


def test_terminal_result_requires_finished_at() -> None:
    now = datetime(2026, 7, 23, 12, tzinfo=UTC)

    with pytest.raises(ContractValidationError):
        SyncResult(
            sync_run_id=1,
            sync_type=SyncType.FULL,
            status=SyncStatus.COMPLETED,
            started_at=now,
            finished_at=None,
            watermark_from=None,
            watermark_to=now,
            counters=EntityCounters(),
            entity_counters={},
        )
