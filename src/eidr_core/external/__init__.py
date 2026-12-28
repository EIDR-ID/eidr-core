"""External data-source chassis — the fact-cache seam.

Extracted verbatim from eidr-dq ``src/dq/external/cache.py`` (register R13 /
Phase 3 item 9, 2026-08-06), which was explicitly written for extraction.

THE SEAM
--------
Source clients and identity crosswalks must never know what database, if any,
sits behind the cache. That single property is what decides whether this code
can be shared across the portfolio or stays welded to one program's schema.

So a crosswalk takes a ``FactCache``, never a connection. eidr-dq implements
it over ``dq_external_facts``; another consumer implements it over whatever it
has, over a plain dict, or over nothing at all (``NullFactCache``). Nothing in
this module imports a database driver, and nothing in it should ever need to.

TTL policy is deliberately the implementation's business, not the protocol's:
a caller asking for facts should not have to know how long a fetched fact
stays warm, or that error entries expire sooner than successful ones. An
implementation that keeps nothing is valid.

THE FACT-DICT CONTRACT
----------------------
Providers return, and caches store, normalized fact dicts::

    {
        "status": "found" | "not_found" | "error",
        "facts": {
            "runtime_minutes":         [float, ...],   # all known runtimes
            "episode_runtime_minutes": [float, ...],   # series episode durations
            "release_date":            "YYYY-MM-DD",   # earliest known
            "release_date_precision":  "day" | "month" | "year",
            "label":                   str,            # source's title/label
        },
        "error": str,        # present when status == "error"
    }

This is the same shape ``eidr_core.verify`` consumes — ``release_date_precision``
in particular is what lets a year-precision fact answer an exact-date question
with ``insufficient`` instead of a false ``mismatch``. Cache and verifier are
two halves of one contract; change the shape in both or neither.

ONE HOME PER SOURCE
-------------------
Per-source clients stay with their owning program until a genuine second
consumer appears; only the chassis is shared. Current homes:

* **Wikidata** — here, since 0.63.0-0.66.0: ``eidr_core.external.wikimedia``
  (the Action API rules, the SPARQL transport, the pacers) and
  ``eidr_core.external.wikidata`` (the entity readers, ``external_ids``, and
  ``imdb_qids``, extracted from eidr-dq's batched IMDb lookup, which eidr-dq
  now imports from here). eidr-wikidata keeps what only it needs: entity-fetch
  orchestration, P31 classification and episode expansion.
* **TMDb** — here, ``eidr_core.external.tmdb``: extracted from eidr-dq
  ``external/tmdb.py`` (with BMR-Review's credit reading) when eidr-imdb
  became its third consumer (eidr-metadata-sources OD-72). eidr-dq adopted it
  on 2026-11-27 (its ``external/tmdb.py`` is now a thin wrapper). BMR-Review's
  ``TmdbVerifier`` is the remaining copy; retiring it is BMR-Review's own open
  task (its OPEN_TASKS item of 2026-11-27). eidr-imdb's Phase 5 use is
  pending.
* **TVmaze** — here, ``eidr_core.external.tvmaze`` (0.123.0): the transport
  and the machine-wide pace, extracted from BMR-Intake's two scripts when
  eidr-tvmaze became the second consumer. Raw answers only; fact methods
  wait for a consumer that asks (eidr-wikidata has said what it would want).
* **IMDb** — planned (rate-managed, pre-configured library).

THE OTHER CHASSIS LEGS
----------------------
R13 scopes the chassis as cache + rate limit + retry/backoff + serialization +
secrets convention. Retry/backoff + endpoint failover landed 2026-08-09 in
``eidr_core.external.failover`` (extracted from eidr-wikidata's
``_query_endpoints``). Import it from there: that is the canonical path and
the only one that carries every name; this package re-exports only the
verdicts, ``call_with_failover``, ``classify_sparql_error``,
``endpoint_chain`` and ``RequestPacer``, for compatibility with existing
imports (Full Code Review 2026-12-02: no new re-exports, none removed). The
rate-limit leg is ``failover.RequestPacer`` (0.47.0: a concurrency cap, a
minimum interval and a pause after a slow request, caller-scoped), beside
the ``delay_seconds`` pre-attempt sleep that travelled with the loop. Secrets
convention lives in ``eidr_core.secrets_loader`` (R10); serialization is the
fact-dict contract above.
"""
from __future__ import annotations

import contextlib
import json
import os
import time
from typing import Any, Protocol, runtime_checkable

from .failover import (
    FATAL,
    NEXT_ENDPOINT,
    OUTAGE,
    RETRY,
    RequestPacer,
    call_with_failover,
    classify_sparql_error,
    endpoint_chain,
)

__all__ = [
    "FactCache", "NullFactCache", "DictFactCache", "JsonFactCache", "Key", "Entry",
    # failover chassis. Canonical path: import from eidr_core.external.failover,
    # which carries every name. Only these eight are re-exported here, for
    # compatibility with existing imports; add no more and remove none.
    "RETRY", "NEXT_ENDPOINT", "OUTAGE", "FATAL",
    "call_with_failover", "classify_sparql_error", "endpoint_chain",
    "RequestPacer",
]

Key = tuple[str, str]          # (source, external_id)
# {"status": str, "facts": dict}. dict[str, Any], not a bare dict (FCR
# core-CM-01, 2026-12-02): this alias is the FactCache contract eidr-dq
# implements, and a bare dict is dict[Any, Any] to a consumer's checker.
Entry = dict[str, Any]


@runtime_checkable
class FactCache(Protocol):
    """A batch-oriented store for fetched external facts."""

    def load(self, keys: list[Key], *, refresh: bool = False) -> dict[Key, Entry]:
        """Return the live (non-expired) entries among keys.

        Missing and expired keys are simply absent from the result; the
        caller treats absence as "fetch it". When refresh is true the
        implementation must return nothing, forcing a refetch.
        """
        ...

    def store(self, results: dict[Key, Entry]) -> None:
        """Persist entries, overwriting any existing entry for a key."""
        ...


class NullFactCache:
    """A cache that stores nothing and returns nothing.

    Useful for tests, for one-shot tools, and for a consumer that has no
    persistence and simply wants to fetch every time.
    """

    def load(self, keys: list[Key], *, refresh: bool = False) -> dict[Key, Entry]:
        return {}

    def store(self, results: dict[Key, Entry]) -> None:
        return None


class JsonFactCache:
    """A file-backed cache: one JSON file, optional expiry, no database.

    Added 0.35.0 for the second consumer that wanted persistence
    (BMR-Review T25; eidr-dq keeps its own ``DbFactCache`` because that one
    lives in the DQ schema). It has had no code consumer since: it is kept
    for BMR-Review's open T25 adoption and as the on-disk ``FactCache``
    implementation (Full Code Review 2026-12-02). Entries are written with the time they were
    stored; ``ttl_seconds`` makes older ones invisible to ``load`` -- absent
    means "fetch it", exactly as the protocol says. Writes are whole-file
    and atomic (write to a sibling, then replace), so a crash mid-store
    leaves the previous file. Not safe for two writers at once; that is a
    database's job, not this one's.
    """

    def __init__(self, path: str | os.PathLike[str], *, ttl_seconds: float | None = None) -> None:
        self._path = os.fspath(path)
        self._ttl = ttl_seconds
        self._d: dict[Key, tuple[float, Entry]] = {}
        if os.path.exists(self._path):
            # store() is atomic, so a damaged file comes from outside (a full
            # disk, a hand edit). Raise naming the file rather than a bare
            # JSONDecodeError or unpack error that names nothing; never start
            # empty, which would discard the stored facts without a word.
            try:
                with open(self._path, encoding="utf-8") as fh:
                    for source, ext_id, stored_at, entry in json.load(fh):
                        self._d[(source, ext_id)] = (float(stored_at), entry)
            except (ValueError, TypeError) as exc:
                raise ValueError(
                    f"fact cache {self._path} is not readable; delete or repair it: {exc}"
                ) from exc

    def _live(self, key: Key) -> Entry | None:
        hit = self._d.get(key)
        if hit is None:
            return None
        stored_at, entry = hit
        if self._ttl is not None and time.time() - stored_at > self._ttl:
            return None
        return entry

    def load(self, keys: list[Key], *, refresh: bool = False) -> dict[Key, Entry]:
        if refresh:
            return {}
        out: dict[Key, Entry] = {}
        for k in keys:
            e = self._live(k)
            if e is not None:
                out[k] = e
        return out

    def store(self, results: dict[Key, Entry]) -> None:
        """Persist ``results``; all or nothing, on disk AND in memory.

        The merge is built on a copy and becomes the cache only after the
        file is replaced. Until 0.68.0 entries went into the live dict
        first, so one value ``json`` cannot serialise stayed in memory and
        made every LATER store raise too, and the partial ``.tmp`` was left
        beside the file (dictionary audit 2026-10-02; 0.68.0). Now a failed
        store raises, removes its ``.tmp``, and leaves the cache as it was.
        """
        now = time.time()
        merged = dict(self._d)
        for k, e in results.items():
            merged[k] = (now, e)
        tmp = self._path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump([[s, i, t, e] for (s, i), (t, e) in merged.items()], fh)
            os.replace(tmp, self._path)
        except BaseException:
            # BaseException: a KeyboardInterrupt mid-dump leaves the same
            # half-written sibling. The previous file is untouched either way.
            with contextlib.suppress(OSError):
                os.remove(tmp)
            raise
        self._d = merged


class DictFactCache:
    """An in-memory cache with no expiry. For tests and short-lived runs."""

    def __init__(self, initial: dict[Key, Entry] | None = None) -> None:
        self._d: dict[Key, Entry] = dict(initial or {})

    def load(self, keys: list[Key], *, refresh: bool = False) -> dict[Key, Entry]:
        if refresh:
            return {}
        return {k: self._d[k] for k in keys if k in self._d}

    def store(self, results: dict[Key, Entry]) -> None:
        self._d.update(results)
