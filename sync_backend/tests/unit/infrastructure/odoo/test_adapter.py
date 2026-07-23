from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from odoo_sync.application.ports import ConnectionInfo
from odoo_sync.config import Settings
from odoo_sync.domain.pagination import FetchPageRequest
from odoo_sync.infrastructure.odoo.adapter import OdooERPAdapter
from odoo_sync.infrastructure.odoo.exceptions import OdooResponseError

pytestmark = pytest.mark.unit


class FakeClient:
    def __init__(self, result: list[dict[str, Any]] | object) -> None:
        self.result = result
        self.calls: list[tuple[str, str, list[Any], dict[str, Any]]] = []

    def execute_kw(
        self,
        model: str,
        method: str,
        args: list[Any] | None = None,
        kwargs: dict[str, Any] | None = None,
    ) -> Any:
        call_args = [] if args is None else args
        call_kwargs = {} if kwargs is None else kwargs
        self.calls.append((model, method, call_args, call_kwargs))
        return self.result

    def check_connection(self) -> ConnectionInfo:
        return ConnectionInfo(database="odoo", user_id=1, server_version="17.0")


def contact_record(odoo_id: int) -> dict[str, Any]:
    return {
        "id": odoo_id,
        "name": f"C{odoo_id}",
        "email": False,
        "phone": False,
        "mobile": False,
        "active": True,
        "write_date": "2026-01-01 00:00:00",
    }


def test_adapter_uses_exact_search_read_contract_and_lookahead() -> None:
    client = FakeClient([contact_record(1), contact_record(2), contact_record(3)])
    adapter = OdooERPAdapter(client, Settings())
    request = FetchPageRequest(
        page_size=2,
        after_id=5,
        updated_after=datetime(2026, 1, 1, tzinfo=UTC),
        updated_until=datetime(2026, 1, 2, tzinfo=UTC),
    )

    page = adapter.fetch_contacts_page(request)

    assert [item.odoo_id for item in page.items] == [1, 2]
    assert [item.data.odoo_id for item in page.items if item.data is not None] == [1, 2]
    assert page.has_more is True
    assert page.next_after_id == 2
    model, method, args, kwargs = client.calls[0]
    assert model == "res.partner"
    assert method == "search_read"
    assert args == [
        [
            ["id", ">", 5],
            ["write_date", ">", "2026-01-01 00:00:00"],
            ["write_date", "<=", "2026-01-02 00:00:00"],
        ]
    ]
    assert kwargs["fields"] == ["id", "name", "email", "phone", "mobile", "active", "write_date"]
    assert kwargs["order"] == "id asc"
    assert kwargs["limit"] == 3


def test_adapter_returns_empty_page() -> None:
    page = OdooERPAdapter(FakeClient([]), Settings()).fetch_contacts_page(FetchPageRequest(2))

    assert page.items == ()
    assert page.has_more is False


@pytest.mark.parametrize("bad_result", [{"id": 1}, [contact_record(2), contact_record(1)]])
def test_adapter_rejects_invalid_raw_response(bad_result: object) -> None:
    with pytest.raises(OdooResponseError):
        OdooERPAdapter(FakeClient(bad_result), Settings()).fetch_contacts_page(FetchPageRequest(2))
