"""Minimal JSON-over-HTTP helper for calls between services.

Uses only the standard library so the runtime image needs no extra
dependency.
"""

import json
import socket
from dataclasses import dataclass
from typing import Any
from urllib import error, request


class ServiceUnavailableError(RuntimeError):
    """The remote service could not be reached or failed with a 5xx."""


@dataclass(frozen=True)
class JsonResponse:
    """HTTP status and decoded JSON body of a service call."""

    status: int
    body: Any


def send_json(
    method: str,
    url: str,
    *,
    payload: Any | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 3.0,
) -> JsonResponse:
    """Send a request and return status plus decoded JSON body.

    4xx responses are returned to the caller. Network errors, timeouts and
    5xx responses raise ``ServiceUnavailableError``.
    """
    data = None
    request_headers = {"Accept": "application/json", **(headers or {})}

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        request_headers["Content-Type"] = "application/json"

    http_request = request.Request(
        url,
        data=data,
        headers=request_headers,
        method=method,
    )

    try:
        with request.urlopen(http_request, timeout=timeout) as response:
            return JsonResponse(response.status, _decode(response.read()))

    except error.HTTPError as exc:
        if exc.code >= 500:
            raise ServiceUnavailableError(
                f"{method} {url} failed with {exc.code}."
            ) from None

        return JsonResponse(exc.code, _decode(exc.read()))

    except (error.URLError, socket.timeout, TimeoutError, ConnectionError) as exc:
        raise ServiceUnavailableError(f"{method} {url} failed: {exc}") from None


def _decode(raw: bytes) -> Any:
    if not raw:
        return None

    try:
        return json.loads(raw)
    except ValueError:
        return None
