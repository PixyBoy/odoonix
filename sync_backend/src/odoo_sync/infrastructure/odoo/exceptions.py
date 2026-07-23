from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any


class OdooIntegrationError(RuntimeError):
    retryable = False

    def __init__(
        self,
        message: str,
        *,
        context: Mapping[str, Any] | None = None,
        retryable: bool | None = None,
    ) -> None:
        super().__init__(message)
        self.context = MappingProxyType(dict(context or {}))
        if retryable is not None:
            self.retryable = retryable


class OdooConfigurationError(OdooIntegrationError):
    pass


class OdooConnectionError(OdooIntegrationError):
    retryable = True


class OdooTimeoutError(OdooIntegrationError):
    retryable = True


class OdooAuthenticationError(OdooIntegrationError):
    pass


class OdooAuthorizationError(OdooIntegrationError):
    pass


class OdooProtocolError(OdooIntegrationError):
    pass


class OdooRemoteFaultError(OdooIntegrationError):
    pass


class OdooResponseError(OdooIntegrationError):
    pass


class OdooMappingError(OdooIntegrationError):
    pass
