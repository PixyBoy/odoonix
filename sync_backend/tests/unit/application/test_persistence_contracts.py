from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from odoo_sync.domain.exceptions import ContractValidationError
from odoo_sync.domain.persistence import PersistenceAction, PersistenceResult, SyncCounters

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "action",
    [
        PersistenceAction.INSERTED,
        PersistenceAction.UPDATED,
        PersistenceAction.UNCHANGED,
    ],
)
def test_persistence_result_accepts_valid_actions(action: PersistenceAction) -> None:
    entity = object()

    result = PersistenceResult(action=action, entity=entity)

    assert result.action is action
    assert result.entity is entity


def test_persistence_result_rejects_invalid_action() -> None:
    with pytest.raises(ContractValidationError):
        PersistenceResult(action="saved", entity=object())  # type: ignore[arg-type]


def test_persistence_result_is_immutable() -> None:
    result = PersistenceResult(action=PersistenceAction.INSERTED, entity=object())

    def mutate(value: object) -> None:
        setattr(value, "action", PersistenceAction.UPDATED)  # noqa: B010

    with pytest.raises(FrozenInstanceError):
        mutate(result)


def test_sync_counters_valid_and_processed_count() -> None:
    counters = SyncCounters(fetched=7, inserted=1, updated=2, unchanged=3, failed=1)

    assert counters.processed == 7


@pytest.mark.parametrize("value", [-1, True])
def test_sync_counters_reject_invalid_values(value: int | bool) -> None:
    with pytest.raises(ContractValidationError):
        SyncCounters(fetched=value)
