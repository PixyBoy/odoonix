from __future__ import annotations

import xmlrpc.client

import pytest

from odoo_sync.config import Settings
from odoo_sync.infrastructure.odoo.client import OdooXmlRpcClient
from odoo_sync.infrastructure.odoo.exceptions import (
    OdooAuthenticationError,
    OdooAuthorizationError,
    OdooProtocolError,
    OdooRemoteFaultError,
    OdooTimeoutError,
)

pytestmark = pytest.mark.unit


class FakeCommon:
    def __init__(self, auth_result: object = 7, version: object | None = None) -> None:
        self.auth_result = auth_result
        self.auth_calls = 0
        self._version = {"server_version": "17.0"} if version is None else version

    def authenticate(self, *_args: object) -> object:
        self.auth_calls += 1
        if isinstance(self.auth_result, BaseException):
            raise self.auth_result
        return self.auth_result

    def version(self) -> object:
        return self._version


class FakeObject:
    def __init__(self, result: object = "ok") -> None:
        self.result = result
        self.calls = 0

    def execute_kw(self, *_args: object) -> object:
        self.calls += 1
        if isinstance(self.result, BaseException):
            raise self.result
        return self.result


def settings() -> Settings:
    return Settings(ODOO_RETRY_BASE_DELAY_SECONDS=0.01, ODOO_RETRY_MAX_DELAY_SECONDS=0.01)


def test_authentication_success_and_cache() -> None:
    common = FakeCommon(9)
    client = OdooXmlRpcClient(
        settings(),
        common_proxy=common,
        object_proxy=FakeObject(),
        sleep=lambda _: None,
    )

    assert client.authenticate() == 9
    assert client.authenticate() == 9
    assert common.auth_calls == 1
    client.invalidate_authentication()
    assert client.authenticate() == 9
    assert common.auth_calls == 2


def test_invalid_credentials_are_not_retried() -> None:
    common = FakeCommon(False)
    client = OdooXmlRpcClient(
        settings(),
        common_proxy=common,
        object_proxy=FakeObject(),
        sleep=lambda _: None,
    )

    with pytest.raises(OdooAuthenticationError):
        client.authenticate()
    assert common.auth_calls == 1


def test_execute_kw_success() -> None:
    client = OdooXmlRpcClient(
        settings(),
        common_proxy=FakeCommon(3),
        object_proxy=FakeObject([1]),
        sleep=lambda _: None,
    )

    assert client.execute_kw("res.partner", "search_read", [[]], {"fields": ["id"]}) == [1]


def test_execute_kw_reauthenticates_once_on_session_failure() -> None:
    class ReauthObject:
        def __init__(self) -> None:
            self.calls = 0

        def execute_kw(self, *_args: object) -> str:
            self.calls += 1
            if self.calls == 1:
                raise xmlrpc.client.Fault(1, "SessionExpiredException")
            return "ok"

    common = FakeCommon(3)
    obj = ReauthObject()
    client = OdooXmlRpcClient(
        settings(),
        common_proxy=common,
        object_proxy=obj,
        sleep=lambda _: None,
    )

    assert client.execute_kw("res.partner", "search_read") == "ok"
    assert common.auth_calls == 2


@pytest.mark.parametrize(
    ("fault", "expected"),
    [
        (xmlrpc.client.Fault(1, "AccessError"), OdooAuthorizationError),
        (xmlrpc.client.Fault(1, "business fault"), OdooRemoteFaultError),
    ],
)
def test_fault_translation(fault: xmlrpc.client.Fault, expected: type[Exception]) -> None:
    client = OdooXmlRpcClient(
        settings(),
        common_proxy=FakeCommon(3),
        object_proxy=FakeObject(fault),
        sleep=lambda _: None,
    )

    with pytest.raises(expected):
        client.execute_kw("res.partner", "search_read")


@pytest.mark.parametrize(
    "exc",
    [
        TimeoutError("timeout"),
        xmlrpc.client.ProtocolError("url", 502, "bad gateway", {}),
        xmlrpc.client.ProtocolError("url", 503, "unavailable", {}),
        xmlrpc.client.ProtocolError("url", 504, "timeout", {}),
    ],
)
def test_retryable_failures_are_retried(exc: BaseException) -> None:
    common = FakeCommon(exc)
    client = OdooXmlRpcClient(
        settings(),
        common_proxy=common,
        object_proxy=FakeObject(),
        sleep=lambda _: None,
    )

    with pytest.raises((OdooTimeoutError, OdooProtocolError)):
        client.authenticate()
    assert common.auth_calls == settings().odoo_retry_attempts


def test_protocol_400_is_not_retried() -> None:
    common = FakeCommon(xmlrpc.client.ProtocolError("url", 400, "bad", {}))
    client = OdooXmlRpcClient(
        settings(),
        common_proxy=common,
        object_proxy=FakeObject(),
        sleep=lambda _: None,
    )

    with pytest.raises(OdooProtocolError):
        client.authenticate()
    assert common.auth_calls == 1


def test_check_connection_sanitized() -> None:
    info = OdooXmlRpcClient(
        settings(),
        common_proxy=FakeCommon(3),
        object_proxy=FakeObject(),
        sleep=lambda _: None,
    ).check_connection()

    assert info.database == "odoo"
    assert info.user_id == 3
    assert info.server_version == "17.0"
    assert "admin" not in repr(info)
