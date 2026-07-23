from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from odoo_sync.domain.contracts import ContactData
from odoo_sync.infrastructure.database.repositories.common import assign_changed, values_changed

pytestmark = pytest.mark.unit


def test_equal_strings_and_none_are_unchanged() -> None:
    entity = SimpleNamespace(name="Alice", email=None)

    assert not values_changed(entity, {"name": "Alice", "email": None})
    assert not assign_changed(entity, {"name": "Alice", "email": None})


def test_changed_strings_and_none_transition_are_detected() -> None:
    entity = SimpleNamespace(name="Alice", email=None)

    assert assign_changed(entity, {"name": "Alicia", "email": "a@example.test"})
    assert entity.name == "Alicia"
    assert entity.email == "a@example.test"


def test_boolean_changes_are_detected() -> None:
    entity = SimpleNamespace(active=True)

    assert assign_changed(entity, {"active": False})
    assert entity.active is False


def test_decimal_equality_does_not_use_float_conversion() -> None:
    entity = SimpleNamespace(amount=Decimal("10.10"))

    assert not values_changed(entity, {"amount": Decimal("10.100")})
    assert assign_changed(entity, {"amount": Decimal("10.11")})


def test_equivalent_utc_datetimes_are_unchanged() -> None:
    entity = SimpleNamespace(
        value=datetime(2026, 7, 23, 12, 0, tzinfo=timezone(timedelta(hours=3)))
    )

    assert not values_changed(entity, {"value": datetime(2026, 7, 23, 9, 0, tzinfo=UTC)})
    assert assign_changed(entity, {"value": datetime(2026, 7, 23, 9, 1, tzinfo=UTC)})


def test_internal_foreign_key_changes_are_detected() -> None:
    entity = SimpleNamespace(customer_id=1)

    assert assign_changed(entity, {"customer_id": 2})


def test_change_detection_does_not_mutate_contracts() -> None:
    data = ContactData(
        odoo_id=1,
        name="Alice",
        email=None,
        phone=None,
        mobile=None,
        active=True,
        odoo_write_date=datetime(2026, 7, 23, tzinfo=UTC),
    )
    entity = SimpleNamespace(name="Alice")

    assert not assign_changed(entity, {"name": data.name})
    assert data.name == "Alice"
