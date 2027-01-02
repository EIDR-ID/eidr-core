"""TheTVDB's API v4 on the external chassis: the transport, shared.

The operator asked for it on 2027-01-01, to start reading TheTVDB: as an
ingest source, as a matching aid, and for eidr-dq's Alt ID consistency check.
Use is settled: PERMISSION-GRANTED for verify, flag, link and ingest
(eidr-metadata-sources OD-59), rank 9 of the one source list (OD-84a). The
link back is the ``thetvdb.com/...`` Alt ID on a record that keeps a value.

The shape is ``external.tvmaze``'s, with the same rules and the same reasons
(read that module's docstring): a failure is never an answer, the whole answer
comes back as bytes and as JSON, the User-Agent is the caller's, no redirect is
followed, 403 stops the run, and nothing is cached here. The conditions for a
raw answer are the same too: it is for the caller's own working store or for
transient use, and nothing from it reaches an EIDR record except through the
caller's allow-list filter (overviews, images, trailers, scores and personal
details are never taken).

What is TheTVDB's own:

* **A key, then a token.** ``POST /login`` turns the API key into a bearer
  token that is valid for a month. The client logs in before its first
  request and keeps the token in memory only. When a later answer is 401 the
  token is renewed once; a second 401 raises ``ThetvdbAuthError``.
* **One key for every program.** It is in ``D:\\Software\\shared\\.secrets.json``
  (section ``thetvdb``), outside every repository (operator, 2027-01-01);
  ``load_credentials`` reads it. Neither key nor token is ever in a URL, a log
  line, an exception or a repr.
* **The PIN is left out when empty.** TheTVDB's documentation: with a key that
  is not user-supported, "completely remove 'pin' from your call".
* **Pages.** The list endpoints answer in pages of 500 and name the next one;
  ``ThetvdbResponse.next_page`` is its number, ``None`` on the last.
  ``links["total_items"]`` counts all records: on 2027-01-01, the day of the
  first live run, 360,088 movies, 176,524 series, 775,080 seasons and
  7,854,070 episodes. A base record has no IDs of other databases; they are
  in the extended record (one request each) and in a search hit.
  TheTVDB recommends a full copy made from the lists and kept current with
  ``updates``, which accepts a time less than 90 days ago.
* **Pace.** TheTVDB publishes no request limit, so the floor is our own:
  ``THETVDB_MIN_INTERVAL``, one request at a time, across every program on the
  machine.
"""
from __future__ import annotations

import json
import os
import threading
import urllib.parse
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from eidr_core.external._http import (
    REDIRECTS,
    Final,
    Transient,
    open_no_redirect,
    paced_send,
    positive_id,
    utcnow,
)
from eidr_core.external.failover import RequestPacer

__all__ = [
    "ENV_API_KEY",
    "ENV_PIN",
    "KINDS",
    "SECRETS_SECTION",
    "SHARED_SECRETS",
    "THETVDB_API",
    "THETVDB_MIN_INTERVAL",
    "THETVDB_SCOPE",
    "ThetvdbAuthError",
    "ThetvdbBadRequest",
    "ThetvdbClient",
    "ThetvdbCredentials",
    "ThetvdbError",
    "ThetvdbForbidden",
    "ThetvdbResponse",
    "ThetvdbUnavailable",
    "credentials_from_secrets",
    "load_credentials",
    "thetvdb_pacer",
]

THETVDB_API = "https://api4.thetvdb.com/v4"
THETVDB_SCOPE = "thetvdb-api"
# A floor, not only a default, for the reason given at TVMAZE_MIN_INTERVAL: on
# a shared scope the last caller's interval sets the next start for everyone.
# TheTVDB publishes no limit, so the figure is ours: four requests a second.
THETVDB_MIN_INTERVAL = 0.25

SHARED_SECRETS = Path(r"D:\Software\shared\.secrets.json")
SECRETS_SECTION = "thetvdb"
ENV_API_KEY = "THETVDB_API_KEY"
ENV_PIN = "THETVDB_PIN"

# What can be read by ID, by the name the API's paths use.
KINDS = ("movies", "series", "seasons", "episodes")
_ACTIONS = ("create", "update", "delete")


class ThetvdbError(RuntimeError):
    """Every failure of this client. ``status`` is the HTTP status when there
    was one, ``url`` the address asked for."""

    def __init__(self, message: str, *, status: int | None = None, url: str = "") -> None:
        super().__init__(message)
        self.status, self.url = status, url


class ThetvdbAuthError(ThetvdbError):
    """TheTVDB does not accept the key (or the PIN), or refused a token it had
    just issued. Never retried: fix the secrets file."""


class ThetvdbBadRequest(ThetvdbError):
    """HTTP 400: the request itself is wrong (an ID that is not one, an
    ``updates`` time 90 days ago or older, or in the future)."""


class ThetvdbForbidden(ThetvdbError):
    """HTTP 403: TheTVDB refused this client. Never retried, and not to be
    worked around: stop the run and report it."""


class ThetvdbUnavailable(ThetvdbError):
    """The request could not be completed: 429 or a 5xx that outlasted the
    retries, a timeout, a dropped connection, or a 200 whose body is torn or
    has no ``data``. NOT "not found": nothing may be stored about the thing
    asked for."""


@dataclass(frozen=True, repr=False)
class ThetvdbCredentials:
    """The API key, and the subscriber PIN for a user-supported key. False
    without a key. The repr never shows either value."""

    api_key: str | None = None
    pin: str | None = None

    def __bool__(self) -> bool:
        return bool(self.api_key)

    def __repr__(self) -> str:
        has = [n for n, v in (("api_key", self.api_key), ("pin", self.pin)) if v]
        return f"ThetvdbCredentials({', '.join(has) or 'empty'})"


def credentials_from_secrets(secrets: Mapping[str, Any] | None, *,
                             environ: Mapping[str, str] | None = None) -> ThetvdbCredentials:
    """Credentials from a loaded secrets mapping, environment first
    (``THETVDB_API_KEY``, with ``THETVDB_PIN``), else its ``thetvdb`` section's
    ``api_key`` and ``pin``. Opens no file; ``environ`` is for tests."""
    env = os.environ if environ is None else environ
    key = (env.get(ENV_API_KEY) or "").strip()
    if key:
        return ThetvdbCredentials(key, (env.get(ENV_PIN) or "").strip() or None)
    block = secrets.get(SECRETS_SECTION) if isinstance(secrets, Mapping) else None
    if not isinstance(block, Mapping):
        return ThetvdbCredentials()
    return ThetvdbCredentials(str(block.get("api_key") or "").strip() or None,
                              str(block.get("pin") or "").strip() or None)


def load_credentials(path: str | os.PathLike[str] = SHARED_SECRETS, *,
                     environ: Mapping[str, str] | None = None) -> ThetvdbCredentials:
    """``credentials_from_secrets`` on the shared secrets file. Empty
    credentials when the file is missing or its fields are still empty, so a
    caller can switch the source off; a file that is not JSON raises
    ``ValueError`` without quoting any of it."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return credentials_from_secrets(None, environ=environ)
    try:
        secrets = json.loads(text)
    except ValueError as e:
        line = getattr(e, "lineno", "?")
        raise ValueError(f"{path} is not valid JSON (line {line})") from None
    return credentials_from_secrets(secrets, environ=environ)


@dataclass(frozen=True)
class ThetvdbResponse:
    """One answer from the API, whole.

    ``found`` is false only for HTTP 404; ``data`` is then ``None``. For a
    200, ``body`` is the bytes as received (after gzip decoding), ``data`` the
    answer's ``data`` member (a dict, or a list for lists, searches and
    updates; an empty list is a valid answer) and ``links`` its page links.
    ``next_page`` is the number of the next page, ``None`` on the last.
    """

    found: bool
    status: int
    url: str
    fetched_at: datetime
    body: bytes = field(repr=False)
    data: Any = field(repr=False)
    links: Mapping[str, Any] = field(repr=False)
    headers: Mapping[str, str] = field(repr=False)
    next_page: int | None = None


def thetvdb_pacer(min_interval: float = THETVDB_MIN_INTERVAL, *,
                  scope_dir: str | None = None) -> RequestPacer:
    """A pacer on the machine-wide TheTVDB scope: one request in flight across
    every EIDR program, never less than ``THETVDB_MIN_INTERVAL`` apart."""
    return RequestPacer(max(THETVDB_MIN_INTERVAL, float(min_interval)), slow_pause=0.0,
                        max_concurrent=1, shared_scope=THETVDB_SCOPE, scope_dir=scope_dir)


def _next_page(links: Mapping[str, Any], url: str) -> int | None:
    """The page number in ``links.next``. A link that is there but names no
    page raises: read as "the last page", it would cut a full copy short and
    look complete."""
    nxt = links.get("next")
    if nxt in (None, ""):
        return None
    page = urllib.parse.parse_qs(urllib.parse.urlsplit(str(nxt)).query).get("page", [""])[0]
    if not page.isdigit():
        raise ThetvdbError(f"TheTVDB's next-page link for {url} names no page: {nxt!r}",
                           status=200, url=url)
    return int(page)


class ThetvdbClient:
    """TheTVDB's API v4, read-only, raw answers.

    ``credentials`` from ``load_credentials`` (ValueError when empty).
    ``user_agent`` is required and names the CALLING program. ``pacer``
    defaults to ``thetvdb_pacer()``, shared machine-wide. ``attempts``,
    ``backoff`` and ``opener`` are as in ``TvmazeClient``. One client may be
    used from several threads; it logs in once.

    Every method returns a ``ThetvdbResponse`` (``found`` false for a 404) or
    raises a ``ThetvdbError``; none returns ``None``.
    """

    def __init__(self, credentials: ThetvdbCredentials, *, user_agent: str,
                 pacer: RequestPacer | None = None, base_url: str = THETVDB_API,
                 timeout: float = 60.0, attempts: int = 4, backoff: float = 2.0,
                 opener: Callable[..., Any] | None = None) -> None:
        if not credentials:
            raise ValueError("ThetvdbClient needs an api_key (the thetvdb section of "
                             f"{SHARED_SECRETS})")
        if not (user_agent or "").strip():
            raise ValueError("ThetvdbClient needs a user_agent naming the calling program")
        self._creds = credentials
        self._ua = user_agent.strip()
        self._pacer = pacer if pacer is not None else thetvdb_pacer()
        self._base = base_url.rstrip("/")
        self._timeout = timeout
        self._attempts = max(1, int(attempts))
        self._backoff = backoff
        self._open: Callable[..., Any] = opener if opener is not None else open_no_redirect
        self._token: str | None = None
        self._login_lock = threading.Lock()
        self._counts = {"requests": 0, "rate_limited": 0, "transient": 0}
        self._counts_lock = threading.Lock()

    @property
    def counts(self) -> dict[str, int]:
        """What this client has sent and met, as a copy: ``requests`` (logins
        and retries included), ``rate_limited`` (HTTP 429) and ``transient``
        (every other failure that was retried)."""
        with self._counts_lock:
            return dict(self._counts)

    def _count(self, key: str) -> None:
        with self._counts_lock:
            self._counts[key] += 1

    # -- transport -----------------------------------------------------------

    def _send(self, url: str, *, token: str | None, data: bytes | None = None) -> Final:
        headers = {"Accept": "application/json", "Accept-Encoding": "gzip",
                   "User-Agent": self._ua}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if data is not None:
            headers["Content-Type"] = "application/json"
        final, last = paced_send(
            url, headers=headers, data=data, pacer=self._pacer, open_url=self._open,
            timeout=self._timeout, attempts=self._attempts, backoff=self._backoff,
            op_label="thetvdb", count=self._count)
        if final is None:
            status = last.status if isinstance(last, Transient) else None
            raise ThetvdbUnavailable(
                f"TheTVDB did not answer {url} after {self._attempts} tries "
                f"({type(last).__name__}: {last}); nothing is known about it",
                status=status, url=url) from last
        return final

    def _login(self, stale: str | None) -> str:
        """The token, logging in when there is none or when it is ``stale``
        (the one just refused). Under a lock, so threads that meet the same
        401 renew it once."""
        with self._login_lock:
            if self._token is not None and self._token != stale:
                return self._token
            url = f"{self._base}/login"
            secret = {"apikey": self._creds.api_key}
            if self._creds.pin:
                secret["pin"] = self._creds.pin
            final = self._send(url, token=None, data=json.dumps(secret).encode("utf-8"))
            if final.status == 401:
                raise ThetvdbAuthError(
                    "TheTVDB does not accept the API key; check the thetvdb section of "
                    f"{SHARED_SECRETS} (a user-supported key also needs its PIN)",
                    status=401, url=url)
            self._raise_for(final, url)
            body = final.data.get("data") if isinstance(final.data, dict) else None
            token = body.get("token") if isinstance(body, dict) else None
            if not isinstance(token, str) or not token:
                raise ThetvdbUnavailable("TheTVDB's login answer holds no token",
                                         status=final.status, url=url)
            self._token = token
            return token

    @staticmethod
    def _raise_for(final: Final, url: str) -> None:
        """Raise for every status that is neither 200 nor 404."""
        if final.status in (200, 404):
            return
        if final.status == 400:
            raise ThetvdbBadRequest(f"TheTVDB rejected the request (400): {url}",
                                    status=400, url=url)
        if final.status == 403:
            raise ThetvdbForbidden(
                f"TheTVDB refused this client (403): {url}. Stop and report; do not retry "
                "or work around it.", status=403, url=url)
        what = "a redirect, not followed" if final.status in REDIRECTS else "an error"
        raise ThetvdbError(f"TheTVDB answered {url} with HTTP {final.status} ({what})",
                           status=final.status, url=url)

    def get(self, path: str, params: Iterable[tuple[str, str]] | None = None
            ) -> ThetvdbResponse:
        """One GET of ``path`` under the API base, whole, logging in first
        when needed. The named methods below are this call with the path and
        the checks filled in."""
        return self._get(path, params or ())

    def _get(self, path: str, params: Iterable[tuple[str, str]], *,
             null_is_none: bool = False) -> ThetvdbResponse:
        url = f"{self._base}/{path.lstrip('/')}"
        pairs = list(params)
        if pairs:
            url += "?" + urllib.parse.urlencode(pairs)
        token = self._token or self._login(None)
        final = self._send(url, token=token)
        if final.status == 401:
            final = self._send(url, token=self._login(token))
            if final.status == 401:
                raise ThetvdbAuthError(f"TheTVDB refused a new token for {url}",
                                       status=401, url=url)
        self._raise_for(final, url)
        if final.status == 404:
            return ThetvdbResponse(False, 404, url, utcnow(), final.body, None, {},
                                   final.headers)
        body = final.data if isinstance(final.data, dict) else {}
        data = body.get("data")
        if data is None and null_is_none and "data" in body:
            data = []
        if data is None:
            # Read as "nothing there", this would be a failure stored as an answer.
            raise ThetvdbUnavailable(f"TheTVDB's answer to {url} holds no data",
                                     status=200, url=url)
        links = body.get("links") or {}
        return ThetvdbResponse(True, 200, url, utcnow(), final.body, data,
                               links, final.headers, _next_page(links, url))

    # -- the API -------------------------------------------------------------

    def record(self, kind: str, thetvdb_id: int | str, *, extended: bool = True,
               translations: bool = False, short: bool = False) -> ThetvdbResponse:
        """One record by kind (``KINDS``) and ID: extended by default, which
        holds the IDs in other databases, the companies and the characters.
        ``translations`` adds the titles in every language (movies, series and
        episodes). ``short`` leaves out characters, artwork and trailers
        (movies and series). ValueError where the API has no such form."""
        _check_kind(kind)
        rid = positive_id(thetvdb_id, "thetvdb_id")
        if (translations or short) and not extended:
            raise ValueError("translations and short belong to the extended record")
        if translations and kind == "seasons":
            raise ValueError("TheTVDB has no translations form of a season")
        if short and kind not in ("movies", "series"):
            raise ValueError(f"TheTVDB has no short form of {kind}")
        params = ([("meta", "translations")] if translations else []) + (
            [("short", "true")] if short else [])
        return self.get(f"{kind}/{rid}" + ("/extended" if extended else ""), params)

    def list_page(self, kind: str, page: int = 0) -> ThetvdbResponse:
        """One page of every record of a kind, as base records. Go on with
        ``next_page`` until it is ``None``."""
        _check_kind(kind)
        return self.get(kind, [("page", _page(page))])

    def series_episodes(self, series_id: int | str, page: int = 0, *,
                        season_type: str = "default") -> ThetvdbResponse:
        """One page of a series' episodes in one season order. ``data`` is
        ``{"series": ..., "episodes": [...]}``. ``"default"`` is the series'
        own default order, usually the order they were aired in; an episode
        need not exist in every order."""
        sid = positive_id(series_id, "series_id")
        if not season_type.strip():
            raise ValueError("season_type must not be empty")
        order = urllib.parse.quote(season_type.strip(), safe="")
        return self.get(f"series/{sid}/episodes/{order}", [("page", _page(page))])

    def find_remote_id(self, remote_id: str) -> ThetvdbResponse:
        """The records that carry another database's ID, for example an IMDb
        ID. ``data`` is a list of ``{"<kind>": base record}``, with the kind in
        the singular; an empty list means none. The ID is not typed: the
        caller checks that the record found is of the kind it expects."""
        rid = str(remote_id or "").strip()
        if not rid:
            raise ValueError("find_remote_id needs an ID")
        # Only here may "data": null mean "none": the whole answer IS the list
        # of hits. Anywhere else it is a broken answer.
        return self._get(f"search/remoteid/{urllib.parse.quote(rid, safe='')}", (),
                         null_is_none=True)

    def search(self, query: str, *, kind: str | None = None, year: int | None = None,
               limit: int | None = None, offset: int | None = None) -> ThetvdbResponse:
        """``/search`` by title. ``kind`` is ``"movie"`` or ``"series"``. The
        index holds series, movies, people and companies, never episodes."""
        if not (query or "").strip():
            raise ValueError("search needs a query")
        if kind not in (None, "movie", "series"):
            raise ValueError(f"kind must be 'movie', 'series' or None: {kind!r}")
        given = (("type", kind), ("year", year), ("limit", limit), ("offset", offset))
        return self.get("search", [("query", query.strip())]
                        + [(k, str(v)) for k, v in given if v is not None])

    def updates(self, since: int, page: int = 0, *, kind: str | None = None,
                action: str | None = None) -> ThetvdbResponse:
        """One page of what changed since a Unix time in seconds, less than 90
        days ago by TheTVDB's clock (``ThetvdbBadRequest`` otherwise; then read
        the records again). ``kind`` limits it to one of ``KINDS``, ``action``
        to ``create``, ``update`` or ``delete``. A deleted double names the
        record it was merged into: ``mergeToType``, ``mergeToId``."""
        params = [("since", str(positive_id(since, "since")))]
        if kind is not None:
            _check_kind(kind)
            params.append(("type", kind))
        if action is not None:
            if action not in _ACTIONS:
                raise ValueError(f"action must be one of {_ACTIONS} or None: {action!r}")
            params.append(("action", action))
        return self.get("updates", [*params, ("page", _page(page))])


def _check_kind(kind: str) -> None:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}: {kind!r}")


def _page(page: int) -> str:
    # The first page is 0, which positive_id refuses.
    if isinstance(page, bool) or not isinstance(page, int) or page < 0:
        raise ValueError(f"page must be 0 or more: {page!r}")
    return str(page)
