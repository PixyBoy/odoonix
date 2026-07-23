from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from odoo_sync.domain.contracts import ContactData, ProductData, SaleOrderData, SaleOrderLineData
from odoo_sync.domain.exceptions import ContractValidationError

pytestmark = pytest.mark.unit


def aware() -> datetime:
    return datetime(2026, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=3)))


def test_contracts_are_frozen_and_normalize_utc() -> None:
    contact = ContactData(1, "A", None, None, None, True, aware())

    assert contact.odoo_write_date == datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
    with pytest.raises(FrozenInstanceError):
        contact.name = "B"  # type: ignore[misc]


@pytest.mark.parametrize("bad_id", [0, -1, True])
def test_positive_ids_reject_invalid_values(bad_id: int | bool) -> None:
    with pytest.raises(ContractValidationError):
        ContactData(bad_id, "A", None, None, None, True, None)


def test_required_names_reject_empty_values() -> None:
    with pytest.raises(ContractValidationError):
        ProductData(1, "", None, Decimal("1.00"), "service", True, None)


def test_naive_datetimes_are_rejected() -> None:
    with pytest.raises(ContractValidationError):
        SaleOrderData(
            1,
            "SO001",
            2,
            datetime(2026, 1, 1, 12, 0),
            "sale",
            Decimal("1.00"),
            None,
        )


@pytest.mark.parametrize("amount", [Decimal("-0.01"), Decimal("NaN"), Decimal("Infinity")])
def test_product_sale_price_must_be_non_negative_and_finite(amount: Decimal) -> None:
    with pytest.raises(ContractValidationError):
        ProductData(1, "P", None, amount, "service", True, None)


@pytest.mark.parametrize("quantity", [Decimal("0"), Decimal("-1"), Decimal("NaN")])
def test_line_quantity_must_be_positive_and_finite(quantity: Decimal) -> None:
    with pytest.raises(ContractValidationError):
        SaleOrderLineData(1, 2, 3, quantity, Decimal("1.00"), Decimal("1.00"), None)


def test_boolean_fields_must_be_boolean() -> None:
    with pytest.raises(TypeError):
        ContactData(1, "A", None, None, None, 1, None)  # type: ignore[arg-type]
