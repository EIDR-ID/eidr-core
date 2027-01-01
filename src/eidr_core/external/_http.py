"""The HTTP attempt shared by the raw-answer clients (``tvmaze``, ``thetvdb``).

Private: a consumer uses a client, never this. Moved here out of ``tvmaze``
unchanged when TheTVDB's client became its second user (2027-01-01), so the
rules that keep a failure from looking like an answer exist once: a final
status is returned, a transient one is retried on the machine-wide pace, a 200
must parse, and a redirect is never followed unseen.
"""
from __future__ import annotations

import gzip
import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from eidr_core.external.failover import (
    RETRY,
    TRANSIENT_HTTP_STATUSES,
    RequestPacer,
    call_with_failover,
    retry_after_seconds,
)

REDIRECTS = frozenset({301, 302, 303, 307, 308})


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Makes urllib hand a 3xx back as an HTTPError instead of following it,
    so the client decides (only the documented lookup redirect is followed,
    and as a paced request of its own)."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str,
                         headers: Any, newurl: str) -> None:
        return None


# Built once: an opener that follows no redirect. System trust stores and
# proxies are picked up as urllib's default opener picks them up.
_OPENER = urllib.request.build_opener(NoRedirect())


def open_no_redirect(req: urllib.request.Request, timeout: float) -> Any:
    return _OPENER.open(req, timeout=timeout)


class Transient(Exception):
    """A status worth another try (429, 5xx), raised INSIDE the attempt so
    ``call_with_failover`` retries it. ``status`` and ``retry_after`` are the
    attributes the chassis reads."""

    def __init__(self, status: int, retry_after: float | None) -> None:
        super().__init__(f"HTTP {status}")
        self.status, self.retry_after = status, retry_after


@dataclass(frozen=True)
class Final:
    """A final HTTP answer from one attempt: returned, never retried."""

    status: int
    body: bytes
    headers: Mapping[str, str]
    data: Any = None


def _classify(exc: Exception) -> str:
    # Only transient statuses and transport failures are raised inside the
    # attempt (final statuses are returned), so every exception is a retry.
    return RETRY


def read_body(resp: Any) -> bytes:
    """The body, gunzipped when the server compressed it (urllib does not
    decode Content-Encoding itself). A torn stream raises, and is retried."""
    raw: bytes = resp.read()
    headers = getattr(resp, "headers", None)
    enc = (headers.get("Content-Encoding") or "").strip().lower() if headers is not None else ""
    return gzip.decompress(raw) if enc in ("gzip", "x-gzip") else raw


def response_headers(resp: Any) -> dict[str, str]:
    headers = getattr(resp, "headers", None)
    if headers is None:
        return {}
    return {str(k): str(v) for k, v in headers.items()}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def positive_id(value: Any, what: str) -> int:
    """A source's numeric ID, checked before any request is sent: a caller's
    bad ID is the caller's bug (ValueError), not an answer from the source."""
    if isinstance(value, bool):
        raise ValueError(f"{what} must be a positive integer: {value!r}")
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError(f"{what} must be a positive integer: {value!r}") from None
    if n <= 0 or str(n) != str(value).strip():
        raise ValueError(f"{what} must be a positive integer: {value!r}")
    return n


def paced_send(url: str, *, headers: Mapping[str, str], pacer: RequestPacer,
               open_url: Callable[..., Any], timeout: float, attempts: int, backoff: float,
               op_label: str, count: Callable[[str], None],
               data: bytes | None = None) -> tuple[Final | None, Exception | None]:
    """One paced request with retries: ``(final answer, None)``, or ``(None,
    the last failure)`` when every try failed. ``data`` makes it a POST; it is
    never logged, so a login body may carry a key. ``count`` is called with
    ``requests``, ``rate_limited`` or ``transient``."""

    def attempt(target: str) -> Final:
        count("requests")
        req = urllib.request.Request(target, data=data, headers=dict(headers))
        try:
            with pacer.request(), open_url(req, timeout) as resp:
                status = int(getattr(resp, "status", 200) or 200)
                body = read_body(resp)
                # A 200 must parse: a proxy's error page or a torn body is
                # a failed transfer, retried, never an empty answer.
                parsed = json.loads(body.decode("utf-8")) if status == 200 else None
                return Final(status, body, response_headers(resp), parsed)
        except urllib.error.HTTPError as e:
            if e.code in TRANSIENT_HTTP_STATUSES:
                count("rate_limited" if e.code == 429 else "transient")
                wait = retry_after_seconds(e)
                if wait:
                    # The NEXT request waits too, whichever program sends it.
                    pacer.back_off(wait)
                raise Transient(e.code, wait) from None
            try:
                body = read_body(e)
            except (OSError, EOFError, ValueError):
                body = b""
            return Final(e.code, body, response_headers(e))
        except Exception:
            # A timeout, a dropped connection, a torn or non-JSON 200:
            # the chassis retries it; counted here, then passed on.
            count("transient")
            raise

    result, _used, last = call_with_failover(
        [url], attempt, _classify, max_retries=attempts,
        backoff=backoff, jitter=0.25, op_label=op_label)
    return (result, None) if result is not None else (None, last)
