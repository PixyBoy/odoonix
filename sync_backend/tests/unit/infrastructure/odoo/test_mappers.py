from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from odoo_sync.infrastructure.odoo.exceptions import OdooMappingError
from odoo_sync.infrastructure.odoo.mappers.common import (
    many2one_id,
    optional_string,
    parse_decimal,
    parse_odoo_datetime,
)
from odoo_sync.infrastructure.odoo.mappers.contact import map_contact
from odoo_sync.infrastructure.odoo.mappers.product import map_product
from odoo_sync.infrastructure.odoo.mappers.sale_order import map_sale_order
from odoo_sync.infrastructure.odoo.mappers.sale_order_line import map_sale_order_line

pytestmark = pytest.mark.unit


BASE_RECORD = {"id": 10}


def test_common_helpers_handle_false_many2one_datetime_and_decimal() -> None:
    assert optional_string(False, "email", "contact", BASE_RECORD) is None
    assert many2one_id([5, "Name"], "partner_id", "sale_order", BASE_RECORD) == 5
    assert many2one_id((6, "Name"), "partner_id", "sale_order", BASE_RECORD) == 6
    assert parse_odoo_datetime("2026-01-01 10:11:12", "write_date", "x", BASE_RECORD) == datetime(
        2026, 1, 1, 10, 11, 12, tzinfo=UTC
    )
    shifted = datetime(2026, 1, 1, 13, 11, 12, tzinfo=timezone(timedelta(hours=3)))
    assert parse_odoo_datetime(shifted, "write_date", "x", BASE_RECORD) == datetime(
        2026, 1, 1, 10, 11, 12, tzinfo=UTC
    )
    assert parse_decimal("12.3400", "amount", "x", BASE_RECORD) == Decimal("12.3400")


@pytest.mark.parametrize("value", [False, None, [], [0], [True], "1"])
def test_many2one_rejects_invalid_values(value: object) -> None:
    with pytest.raises(OdooMappingError) as exc_info:
        many2one_id(value, "partner_id", "sale_order", BASE_RECORD)
    assert exc_info.value.context["field"] == "partner_id"
    assert "secret" not in str(exc_info.value)


@pytest.mark.parametrize("value", ["bad", datetime(2026, 1, 1)])
def test_datetime_rejects_invalid_values(value: object) -> None:
    with pytest.raises(OdooMappingError):
        parse_odoo_datetime(value, "write_date", "x", BASE_RECORD)


@pytest.mark.parametrize("value", [True, "bad", "NaN", "Infinity"])
def test_decimal_rejects_invalid_values(value: object) -> None:
    with pytest.raises(OdooMappingError):
        parse_decimal(value, "amount", "x", BASE_RECORD)


def test_contact_mapper() -> None:
    contact = map_contact(
        {
            "id": 1,
            "name": "Phoenix",
            "email": False,
            "phone": "1",
            "mobile": False,
            "active": True,
            "write_date": "2026-01-01 00:00:00",
        }
    )

    assert contact.email is None
    assert contact.odoo_write_date == datetime(2026, 1, 1, tzinfo=UTC)


def test_product_mapper_preserves_precision() -> None:
    product = map_product(
        {
            "id": 1,
            "name": "P",
            "default_code": False,
            "list_price": "12.3400",
            "detailed_type": "service",
            "active": True,
            "write_date": False,
        }
    )

    assert product.sale_price == Decimal("12.3400")
    assert product.internal_reference is None


def test_sale_order_mapper_and_errors() -> None:
    order = map_sale_order(
        {
            "id": 1,
            "name": "SO001",
            "partner_id": [5, "Customer"],
            "date_order": "2026-01-01 00:00:00",
            "state": "sale",
            "amount_total": "100.50",
            "write_date": "2026-01-01 00:00:00",
        }
    )

    assert order.customer_odoo_id == 5
    with pytest.raises(OdooMappingError) as exc_info:
        map_sale_order({"id": 1, "name": "SO001"})
    assert exc_info.value.context["entity"] == "sale_order"


def test_sale_order_line_mapper() -> None:
    line = map_sale_order_line(
        {
            "id": 1,
            "order_id": [7, "SO001"],
            "product_id": [8, "P"],
            "product_uom_qty": "2.0000",
            "price_unit": "12.30",
            "price_subtotal": "24.60",
            "write_date": "2026-01-01 00:00:00",
        }
    )

    assert line.sale_order_odoo_id == 7
    assert line.product_odoo_id == 8
    assert line.quantity == Decimal("2.0000")
