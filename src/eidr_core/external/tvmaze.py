"""TVmaze's public API on the external chassis: the transport, shared.

TVmaze reached its second consumer on 2026-12-27: BMR-Intake calls it from
two scripts, and eidr-tvmaze ingests the whole catalogue. Its access is
settled: CONFORMS for verify, flag, link and ingest through the public API
(eidr-metadata-sources OD-74, the operator's ruling of 2026-11-25, confirmed
2026-12-27 as OD-74a), rank 12 among sources. The data is CC BY-SA 4.0; the
credit is the ``tvmaze.com`` Alt ID on a record that keeps a TVmaze value.

Why this module exists at all: **TVmaze counts requests per IP address**
("at least 20 calls every 10 seconds"), so every EIDR program on a machine
is one client. BMR-Intake's scripts paced only themselves, 0.55 s apart;
beside an ingest at one a second that is about 2.8 a second from one
address. ``tvmaze_pacer`` puts every caller on one machine-wide scope.

Extracted from BMR-Intake ``delta-2026-12-21/work/tvmaze.py`` (``_get``,
the lookup by IMDb ID, the episode list with specials) and ``lookup.py``
(the title search), with what eidr-tvmaze measured on 2026-12-27 (522
requests; its handoff of that date).

What changed on the way, and why:

* **A failure is never an answer.** BMR-Intake's ``_get`` returned ``None``
  both for a 404 and when its retries ran out, and its caller cached that as
  "no such show" for good. Here only a 404 is "not found" (a response whose
  ``found`` is false); a request that cannot be completed RAISES
  ``TvmazeUnavailable``, so it cannot be stored by mistake.
* **The whole answer comes back, as bytes.** This is the transport layer:
  each method returns a ``TvmazeResponse`` with the body as received (after
  gzip decoding), the parsed JSON, the status, the URL, the headers and the
  time of the fetch. An ingest stores and fingerprints the bytes.
  The conditions, ruled with eidr-metadata-sources on 2026-12-27 (its
  ``docs/FIELD-ALLOWLIST.md``, "Transport layers"; the allow-list's "what a
  shared client returns" is about methods that pick out a value, which a
  transport does not):

  1. A raw answer is for the caller's own working store or for transient
     use (matching, verifying).
  2. Nothing from it reaches an EIDR record except through the caller's
     own allow-list filter (summaries, images and personal details are
     never taken).
  3. Fact methods, when added here, return allow-listed fields only.
  4. This layer keeps no store of response bodies that more than one
     consumer uses. A short in-memory cache inside one process would be
     fine; today there is none.
* **The User-Agent is the caller's**, required, as in ``TmdbClient``.
  TVmaze "strongly recommend[s]" one that identifies the client. Any
  non-empty string is accepted: a URL is contact enough, and a shared
  library never puts one program's (or person's) address on another's
  requests.
* **Redirects are not followed silently.** Only ``/lookup/shows`` is
  documented to answer 301, and it is followed only within the API's own
  host, as a second paced request. A redirect anywhere else raises.
* **403 stops the run.** ``TvmazeForbidden`` is raised at once, never
  retried: a refusal is reported, not worked around (portfolio policy).
* **An embed that did not come back raises** (``TvmazeIncomplete``). A
  silent gap would read as "this show has no seasons".
* **No cache.** The ingest's database is its store; a transient caller
  keeps its own (``eidr_core.external.FactCache``).

TVmaze's website (``www.tvmaze.com``) is not this module's business and is
never requested: its robots.txt bars Claude's readers, and the portfolio
policy bars sessions from it. Everything here goes to ``api.tvmaze.com``.
"""
from __future__ import annotations

import gzip
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from eidr_core.external.failover import (
    RETRY,
    TRANSIENT_HTTP_STATUSES,
    RequestPacer,
    call_with_failover,
    retry_after_seconds,
)

__all__ = [
    "OPTIONAL_EMBEDS",
    "TVMAZE_API",
    "TVMAZE_MIN_INTERVAL",
    "TVMAZE_SCOPE",
    "TvmazeBadRequest",
    "TvmazeClient",
    "TvmazeError",
    "TvmazeForbidden",
    "TvmazeIncomplete",
    "TvmazeResponse",
    "TvmazeUnavailable",
    "tvmaze_pacer",
]

TVMAZE_API = "https://api.tvmaze.com"
# The machine-wide pacer scope every EIDR TVmaze client uses: TVmaze counts
# requests per IP address, so two programs on one machine are one client.
TVMAZE_SCOPE = "tvmaze-api"
# The shortest interval any pacer on the scope may ask for, and the default.
# TVmaze's published limit is 20 calls per 10 seconds, one every 0.5 s;
# 0.55 is BMR-Intake's figure, just under it. It is a FLOOR, not only a
# default, because in RequestPacer's shared mode the program that started
# the last request sets the next start with its OWN interval: one caller
# asking for 0.1 s would break the limit for all of them.
TVMAZE_MIN_INTERVAL = 0.55

# Embeds TVmaze returns only when the thing exists ("only if one such
# episode currently exists"), so their absence is an answer, not a gap.
OPTIONAL_EMBEDS = frozenset({"nextepisode", "previousepisode"})

_LOOKUP_KEYS = ("imdb", "thetvdb", "tvrage")
_SINCE = ("day", "week", "month")
_REDIRECTS = frozenset({301, 302, 303, 307, 308})


class TvmazeError(RuntimeError):
    """Every failure of this client. Catch it to treat them alike; the
    subclasses say which kind. ``status`` is the HTTP status when there was
    one, ``url`` the address asked for."""

    def __init__(self, message: str, *, status: int | None = None, url: str = "") -> None:
        super().__init__(message)
        self.status, self.url = status, url


class TvmazeBadRequest(TvmazeError):
    """HTTP 400: the request itself is wrong (an unknown embed name, a bad
    parameter). Never retried: the same request fails the same way."""


class TvmazeForbidden(TvmazeError):
    """HTTP 403: TVmaze refused this client. Never retried, and not to be
    worked around: stop the run and report it."""


class TvmazeUnavailable(TvmazeError):
    """The request could not be completed: 429 or a 5xx that outlasted the
    retries, a timeout, a dropped connection, or a 200 whose body is torn or
    is not JSON. NOT "not found": nothing is known about the thing asked
    for, so nothing may be stored about it."""


class TvmazeIncomplete(TvmazeError):
    """A 200 whose ``_embedded`` lacks a part that was asked for.
    ``missing`` names the parts."""

    def __init__(self, message: str, *, missing: tuple[str, ...], url: str = "") -> None:
        super().__init__(message, status=200, url=url)
        self.missing = missing


@dataclass(frozen=True)
class TvmazeResponse:
    """One answer from the API, whole.

    ``found`` is false only for HTTP 404, the one answer that means "does
    not exist"; ``data`` is then ``None``. For a 200, ``body`` is the bytes
    as received (after gzip decoding; store or fingerprint these) and
    ``data`` the parsed JSON, a dict or a list; an empty list is a valid
    answer. ``url`` is the address finally answered (for a followed lookup,
    the show's), ``fetched_at`` the time of the answer in UTC, ``headers``
    the response headers as sent (use ``header()`` to read one whatever its
    case).

    This is a raw answer: see the module docstring for what may be done
    with it.
    """

    found: bool
    status: int
    url: str
    fetched_at: datetime
    body: bytes = field(repr=False)
    data: Any = field(repr=False)
    headers: Mapping[str, str] = field(repr=False)

    def header(self, name: str) -> str | None:
        """One response header, matched without regard to case."""
        want = name.casefold()
        for k, v in self.headers.items():
            if k.casefold() == want:
                return v
        return None


def tvmaze_pacer(min_interval: float = TVMAZE_MIN_INTERVAL, *,
                 scope_dir: str | None = None) -> RequestPacer:
    """A pacer on the machine-wide TVmaze scope: one request in flight across
    every EIDR program, at least ``min_interval`` seconds apart and never
    less than ``TVMAZE_MIN_INTERVAL`` (see there for why it is a floor). No
    slow-request pause: that is a Wikimedia rule, and a large show's answer
    normally takes over a second."""
    return RequestPacer(max(TVMAZE_MIN_INTERVAL, float(min_interval)), slow_pause=0.0,
                        max_concurrent=1, shared_scope=TVMAZE_SCOPE, scope_dir=scope_dir)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Makes urllib hand a 3xx back as an HTTPError instead of following it,
    so the client decides (only the documented lookup redirect is followed,
    and as a paced request of its own)."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str,
                         headers: Any, newurl: str) -> None:
        return None


# Built once: an opener that follows no redirect. System trust stores and
# proxies are picked up as urllib's default opener picks them up.
_OPENER = urllib.request.build_opener(_NoRedirect())


def _default_open(req: urllib.request.Request, timeout: float) -> Any:
    return _OPENER.open(req, timeout=timeout)


class _Transient(Exception):
    """A status worth another try (429, 5xx), raised INSIDE the attempt so
    ``call_with_failover`` retries it. ``status`` and ``retry_after`` are the
    attributes the chassis reads."""

    def __init__(self, status: int, retry_after: float | None) -> None:
        super().__init__(f"HTTP {status}")
        self.status, self.retry_after = status, retry_after


@dataclass(frozen=True)
class _Final:
    """A final HTTP answer from one attempt: returned, never retried."""

    status: int
    body: bytes
    headers: Mapping[str, str]
    data: Any = None


def _classify(exc: Exception) -> str:
    # Only transient statuses and transport failures are raised inside the
    # attempt (final statuses are returned), so every exception is a retry.
    return RETRY


def _read_body(resp: Any) -> bytes:
    """The body, gunzipped when the server compressed it (urllib does not
    decode Content-Encoding itself). A torn stream raises, and is retried."""
    raw: bytes = resp.read()
    headers = getattr(resp, "headers", None)
    enc = (headers.get("Content-Encoding") or "").strip().lower() if headers is not None else ""
    return gzip.decompress(raw) if enc in ("gzip", "x-gzip") else raw


def _headers(resp: Any) -> dict[str, str]:
    headers = getattr(resp, "headers", None)
    if headers is None:
        return {}
    return {str(k): str(v) for k, v in headers.items()}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _positive_id(value: Any, what: str) -> int:
    """A TVmaze numeric ID, checked before any request is sent: a caller's
    bad ID is the caller's bug (ValueError), not an answer from TVmaze."""
    if isinstance(value, bool):
        raise ValueError(f"{what} must be a positive integer: {value!r}")
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError(f"{what} must be a positive integer: {value!r}") from None
    if n <= 0 or str(n) != str(value).strip():
        raise ValueError(f"{what} must be a positive integer: {value!r}")
    return n


class TvmazeClient:
    """TVmaze's public API, read-only, raw answers.

    ``user_agent`` is required and names the CALLING program (ValueError
    when empty). ``pacer`` defaults to ``tvmaze_pacer()``, shared
    machine-wide; pass ``tvmaze_pacer(1.0)`` for a slower pace. ``attempts``
    and ``backoff`` are BMR-Intake's budget: four tries, backing off from
    about 2 s (a 429 or 503 waits its Retry-After, or the chassis floor of
    5 s). ``opener`` is for tests: a callable ``(request, timeout)`` that
    returns a response or raises as urllib does; the default follows no
    redirect.

    Every method returns a ``TvmazeResponse`` (``found`` false for a 404)
    or raises a ``TvmazeError``; none returns ``None``.

    The retries are hidden from the caller, so ``counts`` says what they
    cost: a run log reads it instead of parsing this library's log lines,
    whose wording is not a contract (eidr-tvmaze, 2026-12-27).
    """

    def __init__(self, *, user_agent: str, pacer: RequestPacer | None = None,
                 base_url: str = TVMAZE_API, timeout: float = 30.0, attempts: int = 4,
                 backoff: float = 2.0, opener: Callable[..., Any] | None = None) -> None:
        if not (user_agent or "").strip():
            raise ValueError("TvmazeClient needs a user_agent naming the calling program")
        self._ua = user_agent.strip()
        self._pacer = pacer if pacer is not None else tvmaze_pacer()
        self._base = base_url.rstrip("/")
        self._timeout = timeout
        self._attempts = max(1, int(attempts))
        self._backoff = backoff
        self._open: Callable[..., Any] = opener if opener is not None else _default_open
        self._counts = {"requests": 0, "rate_limited": 0, "transient": 0}
        self._counts_lock = threading.Lock()

    @property
    def counts(self) -> dict[str, int]:
        """What this client has sent and met so far, as a copy:
        ``requests`` (every HTTP request sent, retries and followed
        redirects included), ``rate_limited`` (answers of HTTP 429) and
        ``transient`` (every other failure that was retried: a 5xx, a
        timeout, a dropped connection, a torn or non-JSON 200). Per client
        object, not per machine: another program's requests on the shared
        pace are not in it."""
        with self._counts_lock:
            return dict(self._counts)

    def _count(self, key: str) -> None:
        with self._counts_lock:
            self._counts[key] += 1

    # -- transport -----------------------------------------------------------

    def _url(self, path: str, params: Iterable[tuple[str, str]] | None) -> str:
        url = f"{self._base}/{path.lstrip('/')}"
        pairs = list(params or ())
        if pairs:
            # Brackets stay literal: the array form is ``embed[]=a&embed[]=b``.
            url += "?" + urllib.parse.urlencode(pairs, safe="[]")
        return url

    def _send(self, url: str) -> _Final:
        """One paced GET with retries: the final answer, or TvmazeUnavailable."""
        headers = {"Accept": "application/json", "Accept-Encoding": "gzip",
                   "User-Agent": self._ua}

        def attempt(target: str) -> _Final:
            self._count("requests")
            req = urllib.request.Request(target, headers=headers)
            try:
                with self._pacer.request(), self._open(req, self._timeout) as resp:
                    status = int(getattr(resp, "status", 200) or 200)
                    body = _read_body(resp)
                    # A 200 must parse: a proxy's error page or a torn body is
                    # a failed transfer, retried, never an empty answer.
                    data = json.loads(body.decode("utf-8")) if status == 200 else None
                    return _Final(status, body, _headers(resp), data)
            except urllib.error.HTTPError as e:
                if e.code in TRANSIENT_HTTP_STATUSES:
                    self._count("rate_limited" if e.code == 429 else "transient")
                    wait = retry_after_seconds(e)
                    if wait:
                        # The NEXT request waits too, whichever program sends it.
                        self._pacer.back_off(wait)
                    raise _Transient(e.code, wait) from None
                try:
                    body = _read_body(e)
                except (OSError, EOFError, ValueError):
                    body = b""
                return _Final(e.code, body, _headers(e))
            except Exception:
                # A timeout, a dropped connection, a torn or non-JSON 200:
                # the chassis retries it; counted here, then passed on.
                self._count("transient")
                raise

        result, _used, last = call_with_failover(
            [url], attempt, _classify, max_retries=self._attempts,
            backoff=self._backoff, jitter=0.25, op_label="tvmaze")
        if result is None:
            status = last.status if isinstance(last, _Transient) else None
            raise TvmazeUnavailable(
                f"TVmaze did not answer {url} after {self._attempts} tries "
                f"({type(last).__name__}: {last}); nothing is known about it",
                status=status, url=url) from last
        final: _Final = result
        return final

    def get(self, path: str, params: Iterable[tuple[str, str]] | None = None, *,
            follow_redirect: bool = False) -> TvmazeResponse:
        """One GET of ``path`` under the API base, whole.

        ``params`` is a list of ``(name, value)`` pairs, in order (a name may
        repeat, as ``embed[]`` does). 200 and 404 come back as a response;
        400, 403, an unexpected redirect and any other status raise. With
        ``follow_redirect`` a 3xx is followed ONCE, as a second paced
        request, and only to an address on the API's own host. The named
        methods below are this call with the path and the checks filled in.
        """
        url = self._url(path, params)
        final = self._send(url)
        if final.status in _REDIRECTS:
            target = ""
            for k, v in final.headers.items():
                if k.casefold() == "location":
                    target = v
            if not follow_redirect:
                raise TvmazeError(f"TVmaze answered {url} with a redirect ({final.status}) "
                                  f"to {target!r}; not followed", status=final.status, url=url)
            url = self._same_host(url, target, final.status)
            final = self._send(url)
            if final.status in _REDIRECTS:
                raise TvmazeError(f"TVmaze redirected twice from {url}; not followed",
                                  status=final.status, url=url)
        if final.status == 200:
            return TvmazeResponse(True, 200, url, _utcnow(), final.body, final.data,
                                  final.headers)
        if final.status == 404:
            return TvmazeResponse(False, 404, url, _utcnow(), final.body, None, final.headers)
        if final.status == 400:
            raise TvmazeBadRequest(f"TVmaze rejected the request (400): {url}",
                                   status=400, url=url)
        if final.status == 403:
            raise TvmazeForbidden(
                f"TVmaze refused this client (403): {url}. Stop and report; do not retry "
                "or work around it.", status=403, url=url)
        raise TvmazeError(f"TVmaze answered {url} with HTTP {final.status}",
                          status=final.status, url=url)

    def _same_host(self, asked: str, target: str, status: int) -> str:
        """The redirect target re-based on our own base URL, or an error when
        it points anywhere else. Re-basing keeps the request on HTTPS even if
        the Location header says http."""
        ours = urllib.parse.urlsplit(self._base)
        theirs = urllib.parse.urlsplit(urllib.parse.urljoin(asked, target or ""))
        if not target or theirs.hostname != ours.hostname:
            raise TvmazeError(f"TVmaze redirected {asked} off the API host, to {target!r}; "
                              "not followed", status=status, url=asked)
        rebased = f"{self._base}{theirs.path}"
        return rebased + (f"?{theirs.query}" if theirs.query else "")

    # -- the API -------------------------------------------------------------

    def updates(self, since: str | None = None) -> TvmazeResponse:
        """``/updates/shows``: every show's ID with the time it last changed,
        ``{"<show id>": <unix time>}``. ``since`` limits it to the past
        ``"day"``, ``"week"`` or ``"month"``. A change to an episode or
        another child marks its show."""
        if since is None:
            return self.get("updates/shows")
        if since not in _SINCE:
            raise ValueError(f"since must be one of {_SINCE} or None: {since!r}")
        return self.get("updates/shows", [("since", since)])

    def show(self, show_id: int | str, embed: Iterable[str] = ()) -> TvmazeResponse:
        """``/shows/{id}``, with any embeds in the same request.

        ``embed`` names the parts to bring along, for example
        ``("episodeswithspecials", "seasons", "akas", "alternatelists",
        "cast")``. ``embed=("episodes",)`` leaves the specials OUT;
        ``episodeswithspecials`` (undocumented by TVmaze, measured by
        eidr-tvmaze on 2026-12-27) brings them. An unknown name is
        ``TvmazeBadRequest``. Every part asked for must be in the answer's
        ``_embedded`` or ``TvmazeIncomplete`` is raised, except the
        ``OPTIONAL_EMBEDS``, which TVmaze sends only when they exist.
        """
        sid = _positive_id(show_id, "show_id")
        parts = [str(p).strip() for p in embed]
        if any(not p for p in parts) or len(set(parts)) != len(parts):
            raise ValueError(f"embed names must be non-empty and distinct: {parts!r}")
        # One part takes the plain form TVmaze documents; several, the array form.
        params = ([("embed", parts[0])] if len(parts) == 1
                  else [("embed[]", p) for p in parts])
        resp = self.get(f"shows/{sid}", params)
        if resp.found and parts:
            got = resp.data.get("_embedded") if isinstance(resp.data, dict) else None
            have = set(got) if isinstance(got, dict) else set()
            missing = tuple(p for p in parts if p not in have and p not in OPTIONAL_EMBEDS)
            if missing:
                raise TvmazeIncomplete(
                    f"TVmaze's answer for show {sid} lacks the embedded part(s) "
                    f"{', '.join(missing)}; not stored as an empty list", missing=missing,
                    url=resp.url)
        return resp

    def show_episodes(self, show_id: int | str, *, specials: bool = True) -> TvmazeResponse:
        """``/shows/{id}/episodes``: the episode list. Specials are included
        by default here (``specials=1``), because TVmaze's own default leaves
        them out and a caller who forgets would miss them."""
        sid = _positive_id(show_id, "show_id")
        return self.get(f"shows/{sid}/episodes", [("specials", "1")] if specials else None)

    def episode(self, episode_id: int | str) -> TvmazeResponse:
        """``/episodes/{id}``: one episode."""
        return self.get(f"episodes/{_positive_id(episode_id, 'episode_id')}")

    def lookup_show(self, *, imdb: str | None = None, thetvdb: int | str | None = None,
                    tvrage: int | str | None = None) -> TvmazeResponse:
        """``/lookup/shows``: the show that carries another database's ID.

        Exactly one of ``imdb`` (``tt...``), ``thetvdb`` or ``tvrage``.
        TVmaze answers a match with a redirect to the show, which is
        followed within the API host as a second request, so ``data`` is the
        show and ``url`` its address; no match is a 404 (``found`` false).
        Look up by ID, never by title, when an ID is known.
        """
        given = [(k, v) for k, v in zip(_LOOKUP_KEYS, (imdb, thetvdb, tvrage), strict=True)
                 if v is not None and str(v).strip()]
        if len(given) != 1:
            raise ValueError("lookup_show takes exactly one of imdb, thetvdb, tvrage")
        key, value = given[0][0], str(given[0][1]).strip()
        if key == "imdb":
            value = value.lower()
            if not value.startswith("tt") or not value[2:].isdigit():
                raise ValueError(f"bad IMDb id: {imdb!r}")
        elif not value.isdigit():
            raise ValueError(f"bad {key} id: {given[0][1]!r}")
        return self.get("lookup/shows", [(key, value)], follow_redirect=True)

    def search_shows(self, query: str) -> TvmazeResponse:
        """``/search/shows?q=``: TVmaze's title search, a list of
        ``{"score", "show"}``, best first, possibly empty. A title search is
        a guess: prefer ``lookup_show`` when an ID is known."""
        q = (query or "").strip()
        if not q:
            raise ValueError("search_shows needs a non-empty query")
        return self.get("search/shows", [("q", q)])
