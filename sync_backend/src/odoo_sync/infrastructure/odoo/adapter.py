from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Protocol, TypeVar

from odoo_sync.application.ports import ConnectionInfo
from odoo_sync.config import Settings
from odoo_sync.domain.contracts import ContactData, ProductData, SaleOrderData, SaleOrderLineData
from odoo_sync.domain.pagination import FetchPageRequest, HasOdooId
from odoo_sync.domain.read_outcome import ReadOutcome, ReadPage, ReadRecordError
from odoo_sync.infrastructure.odoo.exceptions import OdooResponseError
from odoo_sync.infrastructure.odoo.mappers import (
    map_contact,
    map_product,
    map_sale_order,
    map_sale_order_line,
)

T = TypeVar("T", bound=HasOdooId)
RawRecord = dict[str, Any]


class OdooClientProtocol(Protocol):
    def check_connection(self) -> ConnectionInfo: ...

    def execute_kw(
        self,
        model: str,
        method: str,
        args: list[Any] | None = None,
        kwargs: dict[str, Any] | None = None,
    ) -> Any: ...


CONTACT_FIELDS = ["id", "name", "email", "phone", "mobile", "active", "write_date"]
PRODUCT_FIELDS = [
    "id",
    "name",
    "default_code",
    "list_price",
    "detailed_type",
    "active",
    "write_date",
]
SALE_ORDER_FIELDS = [
    "id",
    "name",
    "partner_id",
    "date_order",
    "state",
    "amount_total",
    "write_date",
]
SALE_ORDER_LINE_FIELDS = [
    "id",
    "order_id",
    "product_id",
    "product_uom_qty",
    "price_unit",
    "price_subtotal",
    "write_date",
]


class OdooERPAdapter:
    def __init__(self, client: OdooClientProtocol, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    def check_connection(self) -> ConnectionInfo:
        return self.client.check_connection()

    def fetch_contacts_page(self, request: FetchPageRequest) -> ReadPage[ContactData]:
        return self._fetch_page("contact", "res.partner", CONTACT_FIELDS, request, map_contact)

    def fetch_products_page(self, request: FetchPageRequest) -> ReadPage[ProductData]:
        return self._fetch_page("product", "product.product", PRODUCT_FIELDS, request, map_product)

    def fetch_sale_orders_page(self, request: FetchPageRequest) -> ReadPage[SaleOrderData]:
        return self._fetch_page(
            "sale_order",
            "sale.order",
            SALE_ORDER_FIELDS,
            request,
            map_sale_order,
        )

    def fetch_sale_order_lines_page(self, request: FetchPageRequest) -> ReadPage[SaleOrderLineData]:
        return self._fetch_page(
            "sale_order_line",
            "sale.order.line",
            SALE_ORDER_LINE_FIELDS,
            request,
            map_sale_order_line,
        )

    def _fetch_page(
        self,
        entity_type: str,
        model: str,
        fields: list[str],
        request: FetchPageRequest,
        mapper: Callable[[RawRecord], T],
    ) -> ReadPage[T]:
        if request.page_size > self.settings.odoo_max_page_size:
            raise OdooResponseError("requested page size exceeds configured maximum")
        domain = build_domain(request)
        raw_result = self.client.execute_kw(
            model,
            "search_read",
            [domain],
            {"fields": fields, "order": "id asc", "limit": request.page_size + 1},
        )
        records = validate_record_list(raw_result, model)
        has_more = len(records) > request.page_size
        visible_records = records[: request.page_size]
        outcomes = tuple(map_record(entity_type, record, mapper) for record in visible_records)
        if not outcomes:
            return ReadPage(items=(), next_after_id=None, has_more=False)
        return ReadPage(
            items=outcomes,
            next_after_id=outcomes[-1].odoo_id,
            has_more=has_more,
        )


def build_domain(request: FetchPageRequest) -> list[list[Any]]:
    domain: list[list[Any]] = []
    if request.after_id is not None:
        domain.append(["id", ">", request.after_id])
    if request.updated_after is not None:
        domain.append(["write_date", ">", format_odoo_datetime(request.updated_after)])
    if request.updated_until is not None:
        domain.append(["write_date", "<=", format_odoo_datetime(request.updated_until)])
    return domain


def format_odoo_datetime(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")


def validate_record_list(raw_result: Any, model: str) -> list[RawRecord]:
    if not isinstance(raw_result, list):
        raise OdooResponseError("Odoo search_read response is not a list", context={"model": model})
    records: list[RawRecord] = []
    previous_id = 0
    for raw_record in raw_result:
        if not isinstance(raw_record, dict):
            raise OdooResponseError(
                "Odoo search_read item is not a dictionary", context={"model": model}
            )
        raw_id = raw_record.get("id")
        if isinstance(raw_id, bool) or not isinstance(raw_id, int) or raw_id <= previous_id:
            raise OdooResponseError(
                "Odoo returned duplicate or unordered IDs", context={"model": model}
            )
        previous_id = raw_id
        records.append(raw_record)
    return records


def map_record(
    entity_type: str,
    raw_record: RawRecord,
    mapper: Callable[[RawRecord], T],
) -> ReadOutcome[T]:
    raw_id = raw_record["id"]
    try:
        return ReadOutcome(odoo_id=raw_id, data=mapper(raw_record))
    except Exception as exc:
        return ReadOutcome(
            odoo_id=raw_id,
            error=ReadRecordError(
                entity_type=entity_type,
                odoo_id=raw_id,
                error_type=type(exc).__name__,
                message=safe_message(exc),
                field_name=infer_field_name(exc),
                safe_context=safe_mapping_context(entity_type, raw_record, exc),
            ),
        )


def safe_message(exc: Exception) -> str:
    message = str(exc).strip()
    if not message:
        message = type(exc).__name__
    return message[:300]


def infer_field_name(exc: Exception) -> str | None:
    message = str(exc)
    if " must " in message:
        return message.split(" must ", 1)[0].strip() or None
    if " is " in message:
        return message.split(" is ", 1)[0].strip() or None
    return None


def safe_mapping_context(
    entity_type: str,
    raw_record: RawRecord,
    exc: Exception,
) -> dict[str, object]:
    context: dict[str, object] = {
        "entity_type": entity_type,
        "odoo_id": raw_record["id"],
        "error_category": type(exc).__name__,
    }
    for source_key, target_key in (
        ("name", "name"),
        ("default_code", "internal_reference"),
        ("order_id", "order_id"),
        ("product_id", "product_id"),
    ):
        value = raw_record.get(source_key)
        if isinstance(value, str):
            context[target_key] = value[:80]
        elif isinstance(value, int) and not isinstance(value, bool):
            context[target_key] = value
        elif (
            isinstance(value, list)
            and value
            and isinstance(value[0], int)
            and not isinstance(value[0], bool)
        ):
            context[target_key] = value[0]
    return context
