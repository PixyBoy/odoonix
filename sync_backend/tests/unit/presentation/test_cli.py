from __future__ import annotations

import pytest

from odoo_sync.cli import main
from odoo_sync.presentation.cli.exit_codes import INVALID_COMMAND_OR_CONFIG

pytestmark = pytest.mark.unit


def test_cli_rejects_missing_sync_type() -> None:
    assert main(["sync"]) == INVALID_COMMAND_OR_CONFIG


def test_cli_rejects_mutually_exclusive_sync_types() -> None:
    assert main(["sync", "--full", "--incremental"]) == INVALID_COMMAND_OR_CONFIG
