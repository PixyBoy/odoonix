from __future__ import annotations

import logging
import socket
import time
import xmlrpc.client
from collections.abc import Callable
from typing import Any

from tenacity import Retrying, retry_if_exception, stop_after_attempt, wait_exponential

from odoo_sync.application.ports import ConnectionInfo
from odoo_sync.config import Settings
from odoo_sync.infrastructure.odoo.exceptions import (
    OdooAuthenticationError,
    OdooAuthorizationError,
    OdooConnectionError,
    OdooIntegrationError,
    OdooProtocolError,
    OdooRemoteFaultError,
    OdooResponseError,
    OdooTimeoutError,
)
from odoo_sync.infrastructure.odoo.transport import create_transport

LOGGER = logging.getLogger(__name__)
RETRYABLE_HTTP_CODES = {502, 503, 504}


class OdooXmlRpcClient:
    def __init__(
        self,
        settings: Settings,
        *,
        common_proxy: Any | None = None,
        object_proxy: Any | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings
        self._user_id: int | None = None
        self._sleep = sleep
        transport = create_transport(settings.odoo_url, settings.odoo_request_timeout_seconds)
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

    @property
    def user_id(self) -> int | None:
        return self._user_id

    def invalidate_authentication(self) -> None:
        self._user_id = None

    def authenticate(self) -> int:
        if self._user_id is not None:
            return self._user_id

        def call() -> Any:
            return self.common.authenticate(
                self.settings.odoo_database,
                self.settings.odoo_username,
                self.settings.odoo_password.get_secret_value(),
                {},
            )

        result = self._call_with_retry("authenticate", call)
        if isinstance(result, bool) or not isinstance(result, int) or result <= 0:
            raise OdooAuthenticationError("Odoo authentication failed")
        user_id: int = result
        self._user_id = user_id
        return user_id

    def execute_kw(
        self,
        model: str,
        method: str,
        args: list[Any] | None = None,
        kwargs: dict[str, Any] | None = None,
    ) -> Any:
        if not model.strip() or not method.strip():
            raise OdooProtocolError("Odoo model and method are required")
        positional = [] if args is None else args
        keywords = {} if kwargs is None else kwargs
        try:
            return self._execute_kw_once(model, method, positional, keywords)
        except OdooAuthenticationError:
            self.invalidate_authentication()
            return self._execute_kw_once(model, method, positional, keywords)

    def check_connection(self) -> ConnectionInfo:
        version = self._call_with_retry("version", self.common.version)
        if not isinstance(version, dict):
            raise OdooResponseError("Odoo version response is not a dictionary")
        server_version = version.get("server_version")
        if not isinstance(server_version, str) or not server_version.strip():
            raise OdooResponseError("Odoo server version is missing")
        return ConnectionInfo(
            database=self.settings.odoo_database,
            user_id=self.authenticate(),
            server_version=server_version,
        )

    def _execute_kw_once(
        self,
        model: str,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any],
    ) -> Any:
        user_id = self.authenticate()

        def call() -> Any:
            return self.object.execute_kw(
                self.settings.odoo_database,
                user_id,
                self.settings.odoo_password.get_secret_value(),
                model,
                method,
                args,
                kwargs,
            )

        return self._call_with_retry(f"{model}.{method}", call)

    def _call_with_retry(self, operation: str, call: Callable[[], Any]) -> Any:
        retryer = Retrying(
            retry=retry_if_exception(lambda exc: _is_retryable(exc)),
            stop=stop_after_attempt(self.settings.odoo_retry_attempts),
            wait=wait_exponential(
                multiplier=self.settings.odoo_retry_base_delay_seconds,
                max=self.settings.odoo_retry_max_delay_seconds,
            ),
            reraise=True,
            sleep=self._sleep,
            before_sleep=lambda state: LOGGER.warning(
                "Retrying Odoo XML-RPC operation",
                extra={
                    "operation": operation,
                    "attempt": state.attempt_number,
                    "exception": state.outcome.exception().__class__.__name__
                    if state.outcome
                    else None,
                },
            ),
        )
        try:
            return retryer(lambda: _translate_call(call))
        except OdooIntegrationError:
            raise


def _is_retryable(exc: BaseException) -> bool:
    return isinstance(exc, OdooIntegrationError) and exc.retryable


def _translate_call(call: Callable[[], Any]) -> Any:
    try:
        return call()
    except xmlrpc.client.Fault as exc:
        raise _translate_fault(exc) from exc
    except xmlrpc.client.ProtocolError as exc:
        if exc.errcode in RETRYABLE_HTTP_CODES:
            raise OdooProtocolError(
                "Temporary Odoo HTTP protocol failure",
                context={"http_status": exc.errcode},
                retryable=True,
            ) from exc
        raise OdooProtocolError(
            "Odoo HTTP protocol failure", context={"http_status": exc.errcode}
        ) from exc
    except TimeoutError as exc:
        raise OdooTimeoutError("Odoo XML-RPC request timed out") from exc
    except (ConnectionRefusedError, ConnectionResetError, socket.gaierror) as exc:
        raise OdooConnectionError("Odoo XML-RPC transport is unavailable") from exc
    except OdooIntegrationError:
        raise
    except Exception as exc:
        raise OdooProtocolError("Unexpected Odoo XML-RPC failure") from exc


def _translate_fault(exc: xmlrpc.client.Fault) -> OdooIntegrationError:
    text = exc.faultString
    context = {"fault_code": exc.faultCode}
    if "AccessDenied" in text or "Login failed" in text or "SessionExpired" in text:
        return OdooAuthenticationError("Odoo authentication failed", context=context)
    if "AccessError" in text or "access rights" in text:
        return OdooAuthorizationError("Odoo authorization failed", context=context)
    return OdooRemoteFaultError("Odoo remote fault", context=context)
