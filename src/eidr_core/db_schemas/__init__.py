"""Portfolio database schema contracts — consumer access (register 2.4).

The contracts (generated FROM the live databases, the authoritative source —
operator 2026-08-03) are packaged at ``eidr_core/specs/db_schemas/<db>/``:
``manifest.json`` (machine contract), ``schema.sql`` (human/provisioning
form), ``CHANGES.md``. Regeneration + drift checking:
``eidr-core-ops/tools/dump_db_schema.py`` (moved out of this repo in the
2026-08-30 split; corrected 0.68.0).

Consumers use :func:`assert_tables` as a STARTUP assertion — declare only the
tables/columns your program actually reads, and schema breakage surfaces at
startup with a clear message naming the contract version, instead of as a
mid-run SQL error. This is deliberately the whole API: no typed models, no
query layer (register decision, reaffirmed 2026-08-03).

    from eidr_core.db_schemas import assert_tables
    assert_tables("eidr_mirror_db", {
        "content_core": ["content_id", "referent_type", "release_date"],
        "content_titles": ["content_id", "title", "title_class"],
    })
"""
from __future__ import annotations

import copy
import json
from collections.abc import Mapping, Sequence
from functools import cache
from importlib.resources import files
from typing import Any

# The public surface, as DICTIONARY.md documents it (2026-10-02).
# Star-imports (BMR-Review's shims use them) now take only these names,
# not the stdlib and third-party modules this file imports.
__all__ = [
    "DATABASES",
    "assert_tables",
    "contract_version",
    "excluded_tables",
    "load_manifest",
    "table_columns",
]

# Fourth entry added 2026-09-11 (eidr-imdb request): "all portfolio databases,
# one pattern" was the 2026-08-03 approval; a fourth database is the pattern
# applied, not a new decision.
# Fifth entry added 2026-12-28 (eidr-tvmaze request), on the same footing.
DATABASES = (
    "eidr_mirror_db",
    "eidr_dq_db",
    "language_registry",
    "imdb_snapshot_db",
    "tvmaze_db",
)


# The parse is cached, but the cached dict never leaves this module: until
# 0.68.0 load_manifest returned it directly, so a caller that mutated the
# result (clearing ["tables"]) changed the contract for every later caller in
# the process, assert_tables included (dictionary audit 2026-10-02; 0.68.0).
@cache
def _cached_manifest(database: str) -> dict[str, Any]:
    if database not in DATABASES:
        raise KeyError(f"unknown database {database!r}; known: {DATABASES}")
    p = files("eidr_core") / "specs" / "db_schemas" / database / "manifest.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    # The manifest ships inside the package, so a non-object here is a
    # packaging error: name it now rather than as a TypeError in whichever
    # caller indexes it first.
    if not isinstance(data, dict):
        raise ValueError(f"schema manifest for {database} is not a JSON object "
                         f"(packaging error): {p}")
    return data


def load_manifest(database: str) -> dict[str, Any]:
    """Load a database's schema manifest. Raises KeyError for unknown names.

    Returns a fresh deep copy on every call: the caller owns it and may
    change it without affecting anyone else (0.68.0)."""
    return copy.deepcopy(_cached_manifest(database))


def contract_version(database: str) -> str:
    # str(): the manifest is parsed JSON (Any to the type checker); the
    # signature promises a string.
    return str(_cached_manifest(database)["version"])


def excluded_tables(database: str) -> frozenset[str]:
    """Tables the contract deliberately does not cover: the manifest's
    ``excluded_tables`` (operator scratch tables such as ``temp``,
    db-schema-contracts.md v1.1), or an empty set for a manifest without the
    key (written before v1.1, which means nothing was excluded).

    A program that compares the LIVE database's table list with the
    contract's ``tables`` must subtract these from the live side first."""
    # Why a function for one manifest key (0.96.0): MCP's startup freshness
    # check compared every live table with `tables` and, from 0.95.0, would
    # have reported `temp` as drift on every start, a permanent false alarm
    # that hides real drift (MCP handoff 2026-12-04). Reading the key by hand
    # also means remembering that an absent key means "none", which this
    # spells once. frozenset: membership is the only use, and the caller
    # cannot change the cached contract through it.
    return frozenset(_cached_manifest(database).get("excluded_tables", ()))


def table_columns(database: str, table: str) -> list[str]:
    """Column names of a table per the contract (KeyError if absent)."""
    return [c["name"] for c in _cached_manifest(database)["tables"][table]["columns"]]


# Mapping/Sequence, not dict/list: the body only iterates, so any read-only
# mapping of sequences (a tuple of columns, a MappingProxyType) is accepted;
# None per table is the same as an empty list (FCR core-CM-01, 2026-12-02).
def assert_tables(database: str, needs: Mapping[str, Sequence[str] | None]) -> None:
    """Assert that every table/column this consumer NEEDS exists in the
    contract. ``needs`` = {table: [column, ...]} (empty list or None = table
    presence only). Raises RuntimeError listing every miss, with the
    contract version so the operator knows which schema change to look at.

    This checks a declared subset against the contract. A full comparison of
    the live database's tables with the contract is a different job, and must
    subtract :func:`excluded_tables` from the live side."""
    m = _cached_manifest(database)   # read-only here; no copy needed
    problems = []
    for table, cols in needs.items():
        entry = m["tables"].get(table)
        if entry is None:
            problems.append(f"table {table!r} missing")
            continue
        have = {c["name"] for c in entry["columns"]}
        for col in cols or []:
            if col not in have:
                problems.append(f"{table}.{col} missing")
    if problems:
        raise RuntimeError(
            f"{database} schema contract {m['version']} does not satisfy this "
            f"consumer: " + "; ".join(problems) +
            # The packaged path, not the repo-root specs/ (which holds no
            # db_schemas); corrected 0.68.0, dictionary audit 2026-10-02.
            f". See eidr-core src/eidr_core/specs/db_schemas/{database}/CHANGES.md.")
