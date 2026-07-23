#!/usr/bin/env python3
"""Seed deterministic assessment data into Odoo through XML-RPC."""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import time
import urllib.parse
import xmlrpc.client
from dataclasses import dataclass, field
from typing import Any

DEFAULT_NAMESPACE = "odoonix_sync_seed"
DEFAULT_ATTEMPTS = 5
DEFAULT_BASE_DELAY = 1.0
MAX_DELAY = 8.0
FLOAT_TOLERANCE = 0.0001


class SeedError(Exception):
    """Base sanitized seed error."""


class AuthenticationRejectedError(SeedError):
    """Raised when Odoo rejects credentials."""


class TransientRpcError(SeedError):
    """Raised when XML-RPC transport is temporarily unavailable."""


class SeedVerificationError(SeedError):
    """Raised when final seeded data is invalid."""


class BusinessRuleError(SeedError):
    """Raised for non-retryable Odoo business errors."""


@dataclass(frozen=True)
class SeedSettings:
    odoo_url: str
    database: str
    login: str
    password: str
    namespace: str = DEFAULT_NAMESPACE
    retry_attempts: int = DEFAULT_ATTEMPTS
    retry_base_delay_seconds: float = DEFAULT_BASE_DELAY

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> SeedSettings:
        source = os.environ if env is None else env
        settings = cls(
            odoo_url=source.get("ODOO_URL", "http://localhost:8069").rstrip("/"),
            database=source.get("ODOO_DATABASE", source.get("ODOO_DB_NAME", "odoo")),
            login=source.get("ODOO_ADMIN_LOGIN", "admin"),
            password=source.get("ODOO_ADMIN_PASSWORD", "admin"),
            namespace=source.get("ODOO_SEED_NAMESPACE", DEFAULT_NAMESPACE),
            retry_attempts=cls._int_value(
                source.get("ODOO_SEED_RETRY_ATTEMPTS", str(DEFAULT_ATTEMPTS)),
                "ODOO_SEED_RETRY_ATTEMPTS",
            ),
            retry_base_delay_seconds=cls._float_value(
                source.get(
                    "ODOO_SEED_RETRY_BASE_DELAY_SECONDS", str(DEFAULT_BASE_DELAY)
                ),
                "ODOO_SEED_RETRY_BASE_DELAY_SECONDS",
            ),
        )
        settings.validate()
        return settings

    @staticmethod
    def _int_value(value: str, name: str) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError) as exc:
            raise SeedError(f"{name} must be an integer") from exc
        if parsed < 1:
            raise SeedError(f"{name} must be at least 1")
        return parsed

    @staticmethod
    def _float_value(value: str, name: str) -> float:
        try:
            parsed = float(value)
        except (TypeError, ValueError) as exc:
            raise SeedError(f"{name} must be numeric") from exc
        if parsed <= 0:
            raise SeedError(f"{name} must be greater than 0")
        return parsed

    def validate(self) -> None:
        required = {
            "ODOO_URL": self.odoo_url,
            "ODOO_DATABASE": self.database,
            "ODOO_ADMIN_LOGIN": self.login,
            "ODOO_ADMIN_PASSWORD": self.password,
            "ODOO_SEED_NAMESPACE": self.namespace,
        }
        missing = [name for name, value in required.items() if not str(value).strip()]
        if missing:
            raise SeedError(f"Missing required configuration: {', '.join(missing)}")
        parsed = urllib.parse.urlparse(self.odoo_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise SeedError("ODOO_URL must be an absolute http or https URL")

    def sanitized(self) -> dict[str, Any]:
        return {
            "odoo_url": self.odoo_url,
            "database": self.database,
            "login": self.login,
            "password": "***",
            "namespace": self.namespace,
            "retry_attempts": self.retry_attempts,
            "retry_base_delay_seconds": self.retry_base_delay_seconds,
        }


class TimeoutTransport(xmlrpc.client.Transport):
    def __init__(self, timeout: float = 10.0) -> None:
        super().__init__()
        self.timeout = timeout

    def make_connection(self, host: str) -> Any:
        connection = super().make_connection(host)
        connection.timeout = self.timeout
        return connection


class TimeoutSafeTransport(xmlrpc.client.SafeTransport):
    def __init__(self, timeout: float = 10.0) -> None:
        super().__init__()
        self.timeout = timeout

    def make_connection(self, host: str) -> Any:
        connection = super().make_connection(host)
        connection.timeout = self.timeout
        return connection


class OdooXmlRpcClient:
    def __init__(
        self,
        settings: SeedSettings,
        common_proxy: Any | None = None,
        object_proxy: Any | None = None,
    ) -> None:
        self.settings = settings
        self.uid: int | None = None
        transport_class = (
            TimeoutSafeTransport
            if settings.odoo_url.startswith("https://")
            else TimeoutTransport
        )
        transport = transport_class(timeout=10.0)
        self.common = common_proxy or xmlrpc.client.ServerProxy(
            f"{settings.odoo_url}/xmlrpc/2/common",
            allow_none=True,
            transport=transport,
        )
        self.object = object_proxy or xmlrpc.client.ServerProxy(
            f"{settings.odoo_url}/xmlrpc/2/object",
            allow_none=True,
            transport=transport,
        )

    def authenticate(self) -> int:
        def call() -> Any:
            return self.common.authenticate(
                self.settings.database,
                self.settings.login,
                self.settings.password,
                {},
            )

        uid = self._with_retries(call)
        if not uid:
            raise AuthenticationRejectedError(
                "Odoo authentication rejected for configured database/login"
            )
        self.uid = int(uid)
        return self.uid

    def execute_kw(
        self,
        model: str,
        method: str,
        args: list[Any] | None = None,
        kwargs: dict[str, Any] | None = None,
    ) -> Any:
        if self.uid is None:
            raise AuthenticationRejectedError(
                "Odoo XML-RPC client is not authenticated"
            )
        args = [] if args is None else args
        kwargs = {} if kwargs is None else kwargs

        def call() -> Any:
            return self.object.execute_kw(
                self.settings.database,
                self.uid,
                self.settings.password,
                model,
                method,
                args,
                kwargs,
            )

        return self._with_retries(call)

    def _with_retries(self, func: Any) -> Any:
        last_error: Exception | None = None
        for attempt in range(1, self.settings.retry_attempts + 1):
            try:
                return func()
            except xmlrpc.client.Fault as exc:
                raise BusinessRuleError(self._sanitize(str(exc))) from exc
            except xmlrpc.client.ProtocolError as exc:
                if exc.errcode not in {502, 503, 504}:
                    raise BusinessRuleError(
                        f"Odoo XML-RPC protocol error {exc.errcode}"
                    ) from exc
                last_error = exc
            except (ConnectionError, OSError, socket.timeout, TimeoutError) as exc:
                if not self._is_transient(exc):
                    raise BusinessRuleError(self._sanitize(str(exc))) from exc
                last_error = exc
            except Exception as exc:
                raise BusinessRuleError(self._sanitize(str(exc))) from exc
            if attempt < self.settings.retry_attempts:
                delay = min(
                    MAX_DELAY,
                    self.settings.retry_base_delay_seconds * (2 ** (attempt - 1)),
                )
                time.sleep(delay)
        raise TransientRpcError(
            "Odoo XML-RPC transport failed after retries"
        ) from last_error

    @staticmethod
    def _is_transient(exc: Exception) -> bool:
        text = str(exc).lower()
        transient_terms = (
            "connection refused",
            "connection reset",
            "temporarily unavailable",
            "temporary failure",
            "timed out",
            "timeout",
            "name or service not known",
            "nodename nor servname",
            "server unavailable",
        )
        return isinstance(exc, ConnectionError | socket.timeout | TimeoutError) or any(
            term in text for term in transient_terms
        )

    def _sanitize(self, message: str) -> str:
        sanitized = message
        for secret in {self.settings.password, self.settings.odoo_url}:
            if secret:
                sanitized = sanitized.replace(secret, "***")
        return sanitized


class ExternalIdRegistry:
    def __init__(self, client: OdooXmlRpcClient, namespace: str) -> None:
        self.client = client
        self.namespace = namespace

    @staticmethod
    def parse(xmlid: str) -> tuple[str, str]:
        parts = xmlid.split(".")
        if len(parts) != 2 or not all(parts):
            raise SeedVerificationError(f"Malformed external identifier: {xmlid}")
        return parts[0], parts[1]

    def resolve(
        self,
        xmlid: str,
        expected_model: str,
        required: bool = False,
    ) -> int | None:
        module, name = self.parse(xmlid)
        rows = self.client.execute_kw(
            "ir.model.data",
            "search_read",
            [[["module", "=", module], ["name", "=", name]]],
            {"fields": ["id", "model", "res_id"], "limit": 0},
        )
        if not rows:
            if required:
                raise SeedVerificationError(f"Missing external identifier: {xmlid}")
            return None
        if len(rows) > 1:
            raise SeedVerificationError(f"Duplicate external identifier: {xmlid}")
        row = rows[0]
        if row["model"] != expected_model:
            raise SeedVerificationError(
                f"External identifier {xmlid} points to {row['model']}, "
                f"expected {expected_model}"
            )
        res_id = int(row["res_id"])
        count = self.client.execute_kw(
            expected_model,
            "search_count",
            [[["id", "=", res_id]]],
        )
        if count != 1:
            raise SeedVerificationError(
                f"External identifier {xmlid} points to a missing record"
            )
        return res_id

    def register(self, xmlid: str, model: str, res_id: int) -> int:
        module, name = self.parse(xmlid)
        existing = self.resolve(xmlid, model, required=False)
        if existing is not None:
            if existing != res_id:
                raise SeedVerificationError(
                    f"External identifier {xmlid} already points to another record"
                )
            return existing
        return int(
            self.client.execute_kw(
                "ir.model.data",
                "create",
                [
                    {
                        "module": module,
                        "name": name,
                        "model": model,
                        "res_id": res_id,
                        "noupdate": True,
                    }
                ],
            )
        )

    def all_for_model(self, model: str) -> list[dict[str, Any]]:
        return self.client.execute_kw(
            "ir.model.data",
            "search_read",
            [[["module", "=", self.namespace], ["model", "=", model]]],
            {"fields": ["name", "model", "res_id"], "order": "name"},
        )


@dataclass
class SeedSummary:
    counts: dict[str, dict[str, int]] = field(default_factory=dict)
    failures: list[dict[str, str]] = field(default_factory=list)

    def record(self, entity: str, status: str, message: str | None = None) -> None:
        bucket = self.counts.setdefault(
            entity, {"created": 0, "updated": 0, "unchanged": 0, "failed": 0}
        )
        bucket[status] += 1
        if status == "failed":
            self.failures.append({"entity": entity, "message": message or "failed"})

    def merge_status(self, first: str, second: str) -> str:
        if "failed" in {first, second}:
            return "failed"
        if "created" in {first, second}:
            return "created"
        if "updated" in {first, second}:
            return "updated"
        return "unchanged"

    @property
    def overall(self) -> dict[str, int]:
        total = {"created": 0, "updated": 0, "unchanged": 0, "failed": 0}
        for bucket in self.counts.values():
            for key in total:
                total[key] += bucket[key]
        return total

    def as_dict(self) -> dict[str, Any]:
        return {
            "overall": self.overall,
            "entities": self.counts,
            "failures": self.failures,
        }

    def to_json(self) -> str:
        return json.dumps(self.as_dict(), sort_keys=True)


CONTACTS = [
    {
        "external_name": "contact_001",
        "values": {
            "name": "Phoenix University",
            "email": "info@phoenix-university.test",
            "phone": "+98-21-88000001",
            "mobile": "+98-912-1000001",
            "is_company": True,
            "company_type": "company",
        },
    },
    {
        "external_name": "contact_002",
        "values": {
            "name": "Ali Rahimi",
            "email": "ali.rahimi@example.test",
            "phone": "+98-21-88000002",
            "mobile": "+98-912-1000002",
            "is_company": False,
            "company_type": "person",
        },
    },
    {
        "external_name": "contact_003",
        "values": {
            "name": "Sara Mohammadi",
            "email": "sara.mohammadi@example.test",
            "phone": "+98-21-88000003",
            "mobile": "+98-912-1000003",
            "is_company": False,
            "company_type": "person",
        },
    },
    {
        "external_name": "contact_004",
        "values": {
            "name": "Reza Karimi",
            "email": "reza.karimi@example.test",
            "phone": "+98-21-88000004",
            "mobile": "+98-912-1000004",
            "is_company": False,
            "company_type": "person",
        },
    },
    {
        "external_name": "contact_005",
        "values": {
            "name": "Neda Ahmadi",
            "email": "neda.ahmadi@example.test",
            "phone": "+98-21-88000005",
            "mobile": "+98-912-1000005",
            "is_company": False,
            "company_type": "person",
        },
    },
]

PRODUCTS = [
    ("product_001", "Python Backend Fundamentals", "PHX-PY-001", 120.0, "consu"),
    ("product_002", "Advanced Odoo Integration", "PHX-ODOO-002", 180.0, "consu"),
    ("product_003", "PostgreSQL Data Modeling", "PHX-PG-003", 150.0, "consu"),
    ("product_004", "Backend Architecture Workshop", "PHX-ARCH-004", 300.0, "service"),
    ("product_005", "ERP Integration Consulting", "PHX-ERP-005", 500.0, "service"),
]

SALE_ORDERS = [
    ("sale_order_001", "contact_001", "draft", "2026-01-10 09:00:00"),
    ("sale_order_002", "contact_002", "sale", "2026-01-11 09:00:00"),
    ("sale_order_003", "contact_003", "cancel", "2026-01-12 09:00:00"),
]

SALE_ORDER_LINES = [
    ("sale_order_line_001", "sale_order_001", "product_001", 2.0, 120.0),
    ("sale_order_line_002", "sale_order_001", "product_003", 1.0, 150.0),
    ("sale_order_line_003", "sale_order_002", "product_002", 2.0, 180.0),
    ("sale_order_line_004", "sale_order_002", "product_004", 1.0, 300.0),
    ("sale_order_line_005", "sale_order_003", "product_005", 1.0, 500.0),
    ("sale_order_line_006", "sale_order_003", "product_001", 1.0, 120.0),
]


class OdooSeeder:
    def __init__(
        self,
        client: OdooXmlRpcClient,
        registry: ExternalIdRegistry,
        namespace: str,
    ) -> None:
        self.client = client
        self.registry = registry
        self.namespace = namespace
        self.summary = SeedSummary()

    def seed(self) -> SeedSummary:
        contact_ids = self.seed_contacts()
        product_ids = self.seed_products()
        order_ids = self.seed_sale_orders(contact_ids)
        self.seed_sale_order_lines(order_ids, product_ids)
        if self.summary.overall["failed"] == 0:
            self.apply_workflows(order_ids)
        if self.summary.overall["failed"] == 0:
            self.verify()
        return self.summary

    def seed_contacts(self) -> dict[str, int]:
        ids: dict[str, int] = {}
        for contact in CONTACTS:
            xmlid = self.xmlid(contact["external_name"])
            try:
                record_id, status = self.create_or_update(
                    xmlid,
                    "res.partner",
                    contact["values"],
                    list(contact["values"].keys()),
                )
                ids[contact["external_name"]] = record_id
                self.summary.record("contacts", status)
            except SeedError as exc:
                self.summary.record("contacts", "failed", str(exc))
        return ids

    def seed_products(self) -> dict[str, int]:
        ids: dict[str, int] = {}
        for external_name, name, default_code, price, product_type in PRODUCTS:
            xmlid = self.xmlid(external_name)
            values = {
                "name": name,
                "default_code": default_code,
                "list_price": price,
                "type": product_type,
                "detailed_type": product_type,
                "sale_ok": True,
                "active": True,
            }
            try:
                record_id, status = self.create_or_update(
                    xmlid,
                    "product.product",
                    values,
                    list(values.keys()),
                )
                ids[external_name] = record_id
                self.summary.record("products", status)
            except SeedError as exc:
                self.summary.record("products", "failed", str(exc))
        return ids

    def seed_sale_orders(self, contact_ids: dict[str, int]) -> dict[str, int]:
        ids: dict[str, int] = {}
        self._pending_order_status: dict[str, str] = {}
        for external_name, contact_external, _target_state, date_order in SALE_ORDERS:
            try:
                partner_id = contact_ids[contact_external]
            except KeyError:
                self.summary.record(
                    "sale_orders",
                    "failed",
                    f"Missing required customer {contact_external}",
                )
                continue
            xmlid = self.xmlid(external_name)
            values = {
                "partner_id": partner_id,
                "date_order": date_order,
            }
            try:
                record_id, status = self.create_or_update(
                    xmlid,
                    "sale.order",
                    values,
                    list(values.keys()),
                    count=False,
                )
                ids[external_name] = record_id
                self._pending_order_status[external_name] = status
            except SeedError as exc:
                self.summary.record("sale_orders", "failed", str(exc))
        return ids

    def seed_sale_order_lines(
        self, order_ids: dict[str, int], product_ids: dict[str, int]
    ) -> dict[str, int]:
        ids: dict[str, int] = {}
        for (
            external_name,
            order_external,
            product_external,
            quantity,
            price,
        ) in SALE_ORDER_LINES:
            try:
                order_id = order_ids[order_external]
                product_id = product_ids[product_external]
                product = self.read_one(
                    "product.product",
                    product_id,
                    ["name", "uom_id"],
                )
            except KeyError as exc:
                self.summary.record(
                    "sale_order_lines",
                    "failed",
                    f"Missing dependency for {external_name}: {exc}",
                )
                continue
            xmlid = self.xmlid(external_name)
            values = {
                "order_id": order_id,
                "product_id": product_id,
                "name": product["name"],
                "product_uom": self.many2one_id(product["uom_id"]),
                "product_uom_qty": quantity,
                "price_unit": price,
            }
            try:
                record_id, status = self.create_or_update(
                    xmlid,
                    "sale.order.line",
                    values,
                    list(values.keys()),
                )
                ids[external_name] = record_id
                self.summary.record("sale_order_lines", status)
            except SeedError as exc:
                self.summary.record("sale_order_lines", "failed", str(exc))
        return ids

    def apply_workflows(self, order_ids: dict[str, int]) -> None:
        expected = {item[0]: item[2] for item in SALE_ORDERS}
        expected_dates = {item[0]: item[3] for item in SALE_ORDERS}
        for external_name, order_id in order_ids.items():
            status = self._pending_order_status.get(external_name, "unchanged")
            try:
                workflow_status = self.apply_order_state(
                    order_id, expected[external_name]
                )
                date_status = self.ensure_order_date(
                    order_id, expected_dates[external_name]
                )
                self.summary.record(
                    "sale_orders",
                    self.summary.merge_status(
                        self.summary.merge_status(status, workflow_status),
                        date_status,
                    ),
                )
            except SeedError as exc:
                self.summary.record("sale_orders", "failed", str(exc))

    def apply_order_state(self, order_id: int, target_state: str) -> str:
        order = self.read_one("sale.order", order_id, ["state"])
        current = order["state"]
        if current == target_state:
            return "unchanged"
        if target_state == "draft":
            raise BusinessRuleError(
                f"Sale order {order_id} is {current}, expected draft"
            )
        if target_state == "sale":
            if current in {"draft", "sent"}:
                self.client.execute_kw("sale.order", "action_confirm", [[order_id]])
                return "updated"
            raise BusinessRuleError(
                f"Cannot safely confirm sale order {order_id} from state {current}"
            )
        if target_state == "cancel":
            if current in {"draft", "sent", "sale"}:
                self.client.execute_kw("sale.order", "action_cancel", [[order_id]])
                return "updated"
            raise BusinessRuleError(
                f"Cannot safely cancel sale order {order_id} from state {current}"
            )
        raise BusinessRuleError(f"Unsupported target sale order state: {target_state}")

    def ensure_order_date(self, order_id: int, expected_date: str) -> str:
        order = self.read_one("sale.order", order_id, ["date_order"])
        if self.values_equal(order["date_order"], expected_date):
            return "unchanged"
        self.client.execute_kw(
            "sale.order", "write", [[order_id], {"date_order": expected_date}]
        )
        return "updated"

    def create_or_update(
        self,
        xmlid: str,
        model: str,
        desired_values: dict[str, Any],
        compare_fields: list[str],
        count: bool = True,
    ) -> tuple[int, str]:
        record_id = self.registry.resolve(xmlid, model, required=False)
        if record_id is None:
            record_id = int(self.client.execute_kw(model, "create", [desired_values]))
            try:
                self.registry.register(xmlid, model, record_id)
            except SeedError:
                self.safe_cleanup(model, record_id)
                raise
            return record_id, "created"
        current = self.read_one(model, record_id, compare_fields)
        changes = {
            field: desired_values[field]
            for field in compare_fields
            if not self.values_equal(current.get(field), desired_values[field])
        }
        if not changes:
            return record_id, "unchanged"
        self.client.execute_kw(model, "write", [[record_id], changes])
        return record_id, "updated"

    def safe_cleanup(self, model: str, record_id: int) -> None:
        try:
            self.client.execute_kw(model, "unlink", [[record_id]])
        except SeedError:
            pass

    def verify(self) -> None:
        self.verify_external_counts()
        contact_ids = self.verify_contacts()
        product_ids = self.verify_products()
        order_ids = self.verify_orders(contact_ids)
        self.verify_lines(order_ids, product_ids)

    def verify_external_counts(self) -> None:
        expected = {
            "res.partner": 5,
            "product.product": 5,
            "sale.order": 3,
            "sale.order.line": 6,
        }
        for model, count in expected.items():
            rows = self.registry.all_for_model(model)
            names = [row["name"] for row in rows]
            if len(names) != len(set(names)):
                raise SeedVerificationError(
                    f"Duplicate external IDs detected for {model}"
                )
            if len(rows) != count:
                raise SeedVerificationError(
                    f"Expected {count} seed external IDs for {model}, found {len(rows)}"
                )

    def verify_contacts(self) -> dict[str, int]:
        ids: dict[str, int] = {}
        for contact in CONTACTS:
            xmlid = self.xmlid(contact["external_name"])
            record_id = self.registry.resolve(xmlid, "res.partner", required=True)
            assert record_id is not None
            current = self.read_one(
                "res.partner", record_id, list(contact["values"].keys())
            )
            self.assert_values("Contact", xmlid, current, contact["values"])
            ids[contact["external_name"]] = record_id
        return ids

    def verify_products(self) -> dict[str, int]:
        ids: dict[str, int] = {}
        for external_name, name, default_code, price, product_type in PRODUCTS:
            xmlid = self.xmlid(external_name)
            record_id = self.registry.resolve(xmlid, "product.product", required=True)
            assert record_id is not None
            desired = {
                "name": name,
                "default_code": default_code,
                "list_price": price,
                "type": product_type,
                "detailed_type": product_type,
                "sale_ok": True,
                "active": True,
            }
            current = self.read_one("product.product", record_id, list(desired.keys()))
            self.assert_values("Product", xmlid, current, desired)
            ids[external_name] = record_id
        return ids

    def verify_orders(self, contact_ids: dict[str, int]) -> dict[str, int]:
        ids: dict[str, int] = {}
        for external_name, contact_external, state, date_order in SALE_ORDERS:
            xmlid = self.xmlid(external_name)
            record_id = self.registry.resolve(xmlid, "sale.order", required=True)
            assert record_id is not None
            desired = {
                "partner_id": contact_ids[contact_external],
                "date_order": date_order,
                "state": state,
            }
            current = self.read_one(
                "sale.order",
                record_id,
                ["partner_id", "date_order", "state", "name"],
            )
            self.assert_values("Sale Order", xmlid, current, desired)
            ids[external_name] = record_id
        return ids

    def verify_lines(
        self,
        order_ids: dict[str, int],
        product_ids: dict[str, int],
    ) -> None:
        untaxed_by_order: dict[int, float] = {
            order_id: 0.0 for order_id in order_ids.values()
        }
        total_by_order: dict[int, float] = {
            order_id: 0.0 for order_id in order_ids.values()
        }
        for (
            external_name,
            order_external,
            product_external,
            quantity,
            price,
        ) in SALE_ORDER_LINES:
            xmlid = self.xmlid(external_name)
            record_id = self.registry.resolve(xmlid, "sale.order.line", required=True)
            assert record_id is not None
            product = self.read_one(
                "product.product", product_ids[product_external], ["uom_id"]
            )
            desired = {
                "order_id": order_ids[order_external],
                "product_id": product_ids[product_external],
                "product_uom": self.many2one_id(product["uom_id"]),
                "product_uom_qty": quantity,
                "price_unit": price,
            }
            current = self.read_one(
                "sale.order.line",
                record_id,
                [
                    "order_id",
                    "product_id",
                    "product_uom",
                    "product_uom_qty",
                    "price_unit",
                    "price_subtotal",
                    "price_total",
                ],
            )
            self.assert_values("Sale Order Line", xmlid, current, desired)
            expected_subtotal = quantity * price
            if not self.values_equal(current["price_subtotal"], expected_subtotal):
                raise SeedVerificationError(f"{xmlid} subtotal mismatch")
            if float(current["price_total"]) < float(current["price_subtotal"]):
                raise SeedVerificationError(f"{xmlid} total is lower than subtotal")
            untaxed_by_order[order_ids[order_external]] += float(
                current["price_subtotal"]
            )
            total_by_order[order_ids[order_external]] += float(current["price_total"])
        for order_id, expected_untaxed in untaxed_by_order.items():
            order = self.read_one(
                "sale.order",
                order_id,
                ["amount_untaxed", "amount_tax", "amount_total"],
            )
            if not self.values_equal(order["amount_untaxed"], expected_untaxed):
                raise SeedVerificationError(
                    f"Sale order {order_id} untaxed total mismatch"
                )
            if not self.values_equal(order["amount_total"], total_by_order[order_id]):
                raise SeedVerificationError(f"Sale order {order_id} total mismatch")
            expected_tax = total_by_order[order_id] - expected_untaxed
            if not self.values_equal(order["amount_tax"], expected_tax):
                raise SeedVerificationError(f"Sale order {order_id} tax total mismatch")

    def assert_values(
        self,
        label: str,
        xmlid: str,
        current: dict[str, Any],
        desired: dict[str, Any],
    ) -> None:
        for field_name, desired_value in desired.items():
            if not self.values_equal(current.get(field_name), desired_value):
                raise SeedVerificationError(
                    f"{label} {xmlid} field {field_name} mismatch"
                )

    def read_one(self, model: str, record_id: int, fields: list[str]) -> dict[str, Any]:
        rows = self.client.execute_kw(model, "read", [[record_id]], {"fields": fields})
        if len(rows) != 1:
            raise SeedVerificationError(f"Record {model}:{record_id} is missing")
        return rows[0]

    @staticmethod
    def many2one_id(value: Any) -> int:
        if isinstance(value, list | tuple):
            return int(value[0])
        return int(value)

    @classmethod
    def values_equal(cls, current: Any, desired: Any) -> bool:
        if (
            isinstance(current, list | tuple)
            and len(current) >= 1
            and isinstance(desired, int)
        ):
            return int(current[0]) == desired
        if isinstance(desired, float) or isinstance(current, float):
            try:
                return abs(float(current) - float(desired)) <= FLOAT_TOLERANCE
            except (TypeError, ValueError):
                return False
        return current == desired

    def xmlid(self, external_name: str) -> str:
        return f"{self.namespace}.{external_name}"


def run(command: str) -> int:
    try:
        settings = SeedSettings.from_env()
        print(
            f"Seeder configuration: {json.dumps(settings.sanitized(), sort_keys=True)}"
        )
        client = OdooXmlRpcClient(settings)
        client.authenticate()
        registry = ExternalIdRegistry(client, settings.namespace)
        seeder = OdooSeeder(client, registry, settings.namespace)
        if command == "seed":
            summary = seeder.seed()
            print("Seed completed")
            print(f"SUMMARY_JSON {summary.to_json()}")
            return 0 if summary.overall["failed"] == 0 else 1
        seeder.verify()
        summary = SeedSummary()
        print("Seed verification passed")
        print(f"SUMMARY_JSON {summary.to_json()}")
        return 0
    except SeedError as exc:
        summary = SeedSummary()
        summary.record("seed", "failed", str(exc))
        print(f"Seed failed: {exc}", file=sys.stderr)
        print(f"SUMMARY_JSON {summary.to_json()}")
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed or verify Odoo assessment data")
    parser.add_argument("command", choices=["seed", "verify"])
    args = parser.parse_args()
    return run(args.command)


if __name__ == "__main__":
    raise SystemExit(main())
