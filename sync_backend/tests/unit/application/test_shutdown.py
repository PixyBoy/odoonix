from __future__ import annotations

import signal

import pytest

from odoo_sync.application.services.shutdown import ShutdownSignal

pytestmark = pytest.mark.unit


def test_shutdown_request_and_second_signal_force() -> None:
    shutdown = ShutdownSignal()

    shutdown.request(signal.SIGTERM)
    shutdown.request(signal.SIGINT)

    assert shutdown.requested is True
    assert shutdown.forced is True
    assert shutdown.signum == signal.SIGTERM
