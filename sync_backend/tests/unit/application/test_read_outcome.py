from __future__ import annotations

from collections.abc import Callable
from dataclasses import FrozenInstanceError

import pytest

from odoo_sync.domain.exceptions import ContractValidationError
from odoo_sync.domain.read_outcome import ReadOutcome, ReadPage, ReadRecordError

pytestmark = pytest.mark.unit


def test_successful_and_failed_outcomes() -> None:
    success = ReadOutcome(odoo_id=1, data="ok")
    failure: ReadOutcome[str] = ReadOutcome(
        odoo_id=2,
        error=ReadRecordError(
            entity_type="contact",
            odoo_id=2,
            error_type="ValueError",
            message="bad field",
            field_name="name",
            safe_context={"odoo_id": 2},
        ),
    )

    page = ReadPage(items=(success, failure), next_after_id=2, has_more=False)

    assert page.items[0].data == "ok"
    assert page.items[1].error is not None


@pytest.mark.parametrize(
    "outcome",
    [
        lambda: ReadOutcome(odoo_id=0, data="ok"),
        lambda: ReadOutcome(odoo_id=1, data="ok", error=ReadRecordError("contact", 1, "E", "m")),
        lambda: ReadOutcome(odoo_id=1),
        lambda: ReadRecordError("contact", 1, "E", "m", safe_context={"bad": object()}),
    ],
)
def test_invalid_outcomes_are_rejected(outcome: Callable[[], object]) -> None:
    with pytest.raises((ContractValidationError, TypeError)):
        outcome()


def test_read_outcome_is_immutable() -> None:
    outcome = ReadOutcome(odoo_id=1, data="ok")

    with pytest.raises(FrozenInstanceError):
        outcome.odoo_id = 2  # type: ignore[misc]
