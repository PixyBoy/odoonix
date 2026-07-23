from __future__ import annotations

import pytest

import odoo_sync.cli as cli
from odoo_sync.application.ports import SyncAlreadyRunningError
from odoo_sync.cli import main
from odoo_sync.presentation.cli.exit_codes import INVALID_COMMAND_OR_CONFIG, SYNC_ALREADY_RUNNING

pytestmark = pytest.mark.unit


def test_cli_rejects_missing_sync_type() -> None:
    assert main(["sync"]) == INVALID_COMMAND_OR_CONFIG


def test_cli_rejects_mutually_exclusive_sync_types() -> None:
    assert main(["sync", "--full", "--incremental"]) == INVALID_COMMAND_OR_CONFIG


def test_cli_returns_dedicated_code_when_sync_lock_is_contended(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeSettings:
        odoo_page_size = 200
        odoo_max_page_size = 1000

    class FakeSyncService:
        def run(self, request: object) -> object:
            del request
            raise SyncAlreadyRunningError("another sync process is already running")

    class FakeApplication:
        settings = FakeSettings()
        sync_service = FakeSyncService()

        def close(self) -> None:
            pass

    monkeypatch.setattr(cli, "create_application", FakeApplication)

    assert main(["sync", "--full"]) == SYNC_ALREADY_RUNNING
