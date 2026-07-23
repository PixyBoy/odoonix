from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

import pytest

from odoo_sync.domain.exceptions import ContractValidationError
from odoo_sync.domain.pagination import FetchPageRequest, Page

pytestmark = pytest.mark.unit


@dataclass(frozen=True, slots=True)
class Item:
    odoo_id: int


def test_valid_page_request_normalizes_window() -> None:
    request = FetchPageRequest(
        page_size=10,
        after_id=1,
        updated_after=datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
        updated_until=datetime(2026, 1, 2, 0, 0, tzinfo=UTC),
        max_page_size=10,
    )

    assert request.after_id == 1


@pytest.mark.parametrize("page_size", [0, 11, True])
def test_invalid_page_size(page_size: int | bool) -> None:
    with pytest.raises(ContractValidationError):
        FetchPageRequest(page_size=page_size, max_page_size=10)


def test_invalid_cursor_and_window() -> None:
    with pytest.raises(ContractValidationError):
        FetchPageRequest(page_size=1, after_id=0)
    with pytest.raises(ContractValidationError):
        FetchPageRequest(page_size=1, updated_after=datetime(2026, 1, 1))
    with pytest.raises(ContractValidationError):
        FetchPageRequest(
            page_size=1,
            updated_after=datetime(2026, 1, 2, tzinfo=UTC),
            updated_until=datetime(2026, 1, 1, tzinfo=UTC),
        )


def test_empty_page_invariants() -> None:
    assert Page(items=(), next_after_id=None, has_more=False).items == ()
    with pytest.raises(ContractValidationError):
        Page(items=(), next_after_id=1, has_more=False)
    with pytest.raises(ContractValidationError):
        Page(items=(), next_after_id=None, has_more=True)


def test_non_empty_page_invariants() -> None:
    page = Page(items=(Item(1), Item(2)), next_after_id=2, has_more=True)
    assert page.next_after_id == 2
    with pytest.raises(ContractValidationError):
        Page(items=(Item(2), Item(1)), next_after_id=1, has_more=False)
    with pytest.raises(ContractValidationError):
        Page(items=(Item(1), Item(1)), next_after_id=1, has_more=False)
    with pytest.raises(ContractValidationError):
        Page(items=(Item(1),), next_after_id=2, has_more=False)
