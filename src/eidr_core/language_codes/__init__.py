"""The EIDR language code for any code: LanguageCode's export, packaged.

Why this exists. The operator's D70 (2026-12-09): "When two sources use
different codes that are equivalent, the Language API identified EIDR code
(or, lacking an EIDR code, the canonical code) is the preferred EIDR code for
the EIDR registry ... The EIDR equivalent for cmn is zh-cmn." The Language
API's own ``/resolve/<code>?out=EIDR`` does not give that code for most
languages: it is right only for the 477 of the then 8,912 languages that have a row in
its ``EIDR`` scheme, and for the rest it trims to a different language
(``aa-DJ`` -> ``aa``) or answers 404 where D70 says the canonical code
(LanguageCode's measurement, 2026-12-09). LanguageCode therefore exports the
answer for every live language (``exports/eidr-codes/``), and this module
ships that export and reads it, so every program asks one table, offline.
Consumers: eidr-dq (NON_EIDR_LANGUAGE_CODE, GENERIC_LANGUAGE_WITH_DIALECT),
LanguageTool (a generic code beside one of its group members), eidr-wikidata
and eidr-imdb (``pair_facts.write(..., eidr_language=eidr_code)``).

What the table says (LanguageCode's export README; data of 2026-12-13)
---------------------------------------------------------------------
* **EIDR code.** Every live language has one: its code in the registry's
  ``EIDR`` scheme where it has one, otherwise its canonical code (the code
  ``/resolve`` calls ``DOI``). Most languages have no separate EIDR code; the
  exceptions are the Chinese varieties, which follow Arabic's ``ar-`` pattern
  (``cmn`` is ``zh-cmn``, ``yue`` is ``zh-yue``, ``nan`` is ``zh-nan``).
* **Equivalent.** Two codes are equivalent only when they name the same
  registry language. Macrolanguage membership plays no part: ``zh``
  (undifferentiated Chinese) and ``zh-cmn`` (Mandarin) are different
  languages, while ``cmn`` is equivalent to ``zh-cmn``.
* **No trimming.** A code is known only if the registry holds it:
  ``zh-Hant-TW`` is not ``zh-Hant``, ``aa-DJ`` is not ``aa``. A code in no file
  is unknown to the registry; it may still be a valid BCP 47 tag, which is a
  separate check this module does not make.
* **Deprecated** codes are not equivalents. Each lists the EIDR codes of its
  successors: one, several (a split, such as ``sh`` -> ``bs|hr|sr``), or none.
  Only a single successor is an answer (operator rulings 2026-09-24 and D51):
  a split is never resolved to one member, and no code is resolved to ``und``.
* **Ambiguous.** A string that, compared case-insensitively, maps to more
  than one EIDR code across the schemes is marked in the file, and this
  module never chooses among the candidates. If the string is itself an EIDR
  code, it is already correct and the other rows are another scheme's
  outliers (``sr-ME`` is an EIDR code; LMT's ``sr-ME`` row says
  ``sr-Latn-ME``). The 2026-12-13 export marks only that one: the operator's
  Arabic table (D103) and the ``de-CH``/``gsw`` separation (D95) settled the
  other seven of the first export.
* **Generic code**: the EIDR code of the head of the language's group
  (``zh-cmn`` -> ``zh``, ``ar-EG`` -> ``ar``, ``en-US`` -> ``en``). None for a
  head, for a member of an ISO 639-5 collection (a family is not a generic
  code), and for a group without one live head. A group holds regional and
  script forms as well as dialects, one level deep. Which members count as
  dialects is the reader's rule: ``iso639_3`` helps (a member whose ISO 639-3
  differs from its head's is a language of its own, ``ar-EG`` ``arz``; one
  whose ISO 639-3 equals its head's is a regional or script form, ``en-KE``).

Case, spelling and schemes
--------------------------
Lookups compare **case-insensitively** (BCP 47 tags are, and ``/resolve``
does), and every answer is in the registry's spelling: ``EN-us`` resolves to
``en-US`` with status ``case``. Nothing else is folded: no trimming of
whitespace and no ``_`` to ``-`` (CLDR's ``de_CH`` is a row of its own,
because CLDR spells it so). ``is_eidr_code`` alone compares exactly, because
its question is whether a record already carries EIDR's spelling.

Without ``scheme``, a string is looked up across every exported scheme
(``BCP-47``, ``CLDR``, ``ISO_639-1``, ``ISO_639-2``, ``ISO_639-2b``,
``ISO_639-3``, ``ISO_639-5``, ``LMT``) and the canonical (``DOI``) codes. With
``scheme``, only that scheme's rows are read, so a source known to use LMT
gets LMT's answer for a string the schemes disagree on; a string with no row
in that scheme falls back to the EIDR codes, because the export lists only
codes that differ from their EIDR code and so cannot say which schemes spell
a code exactly as EIDR does.

Refreshing the table
--------------------
``python tools/sync_language_codes.py [export dir]`` copies a new export in,
checking every file against its manifest first. The packaged files are never
edited by hand. The data's provenance is ``fingerprint()`` (the export's
``registry_fingerprint``) and ``manifest()``.

The data is read once, on first use, and checked against the packaged
manifest (each file's sha256 and row count, its header and its fields); a
damaged install raises ``LanguageCodesError`` there, never a wrong answer.
Pure: no network, no database. Dependencies: none.
"""
from __future__ import annotations

import functools
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from importlib.resources import files
from types import MappingProxyType
from typing import Any

__all__ = [
    "STATUSES",
    "LanguageCodesError",
    "Resolution",
    "eidr_code",
    "eidr_code_map",
    "fingerprint",
    "generic_code",
    "is_eidr_code",
    "iso639_3",
    "manifest",
    "resolve",
]

# Why ``resolve`` answered as it did. A closed set, in the README's words:
#   eidr        -- the string is an EIDR code, spelled exactly as EIDR does
#   case        -- the string differs from its EIDR code only in letter case
#   equivalent  -- a different code for the same language
#   deprecated  -- a deprecated code; ``candidates`` are its successors' EIDR
#                  codes (none, one or several), and only one is an answer
#   ambiguous   -- the schemes disagree; ``candidates`` are their EIDR codes
#   unknown     -- in no file: unknown to the registry
# eidr-dq needs the distinctions: a case-only difference is not reported as
# a different code, and an ambiguous string is skipped with a warning where
# an unknown one is not a language code the registry holds at all.
STATUSES: tuple[str, ...] = ("eidr", "case", "equivalent", "deprecated", "ambiguous",
                             "unknown")

# The packaged files and their headers. The manifest lists the three TSVs
# with their sha256 and row count; it cannot list itself.
_TSV_COLUMNS: dict[str, tuple[str, ...]] = {
    "eidr-codes.tsv": ("eidr_code", "canonical_code", "generic_eidr_code", "iso639_3"),
    "equivalents.tsv": ("scheme", "code", "eidr_code", "kind", "ambiguous"),
    "deprecated.tsv": ("scheme", "code", "preferred"),
}
_MANIFEST = "manifest.json"
_FILES: tuple[str, ...] = (*_TSV_COLUMNS, _MANIFEST)
# The canonical codes' scheme. deprecated.tsv lists deprecated canonical codes
# under it, and eidr-codes.tsv's canonical_code column holds the live ones.
_DOI = "DOI"


class LanguageCodesError(RuntimeError):
    """The packaged table is damaged or does not match its manifest. Raised
    on first use, never at import, so a program that never asks a language
    question is not stopped by it."""


@dataclass(frozen=True)
class Resolution:
    """What the table says about one string, and why.

    ``eidr_code`` is set exactly when there is one answer: for ``eidr``,
    ``case`` and ``equivalent``, and for a ``deprecated`` code with a single
    successor. ``candidates`` holds every EIDR code the string could mean:
    the answer alone, the successors of a deprecated code (empty when it has
    none), or the disagreeing EIDR codes of an ``ambiguous`` string, sorted.
    So ``eidr_code is not None`` if and only if ``len(candidates) == 1``."""

    code: str
    status: str
    eidr_code: str | None
    candidates: tuple[str, ...]


@dataclass(frozen=True)
class _Language:
    eidr_code: str
    generic: str | None
    iso639_3: str | None


@dataclass(frozen=True)
class _Table:
    manifest: Mapping[str, Any]
    exact: frozenset[str]
    # Every key below is lower-cased: lookups are case-insensitive.
    languages: Mapping[str, _Language]
    # scheme -> code -> EIDR code. DOI holds the live canonical codes.
    equivalents: Mapping[str, Mapping[str, str]]
    # scheme -> code -> successors' EIDR codes.
    deprecated: Mapping[str, Mapping[str, tuple[str, ...]]]
    # Across all schemes: code -> every EIDR code it maps to, and the codes
    # the export marks ambiguous.
    any_equivalent: Mapping[str, frozenset[str]]
    any_deprecated: Mapping[str, tuple[str, ...]]
    ambiguous: frozenset[str]
    schemes: tuple[str, ...]


def _freeze(value: Any) -> Any:
    # manifest() hands out the one parsed copy; a caller must not be able to
    # change what every later call (and fingerprint()) sees.
    if isinstance(value, dict):
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(v) for v in value)
    return value


def _rows(name: str, raw: bytes) -> list[list[str]]:
    """The data rows of one TSV, checked for encoding, line ends, header and
    field count. The export's format: UTF-8, LF, tab-separated, one header."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise LanguageCodesError(f"{name}: not UTF-8 ({exc.reason})") from None
    if "\r" in text:
        raise LanguageCodesError(f"{name}: has CR line ends; the export is LF only")
    if not text.endswith("\n"):
        raise LanguageCodesError(f"{name}: does not end with a line end (truncated?)")
    lines = text[:-1].split("\n")
    columns = _TSV_COLUMNS[name]
    if tuple(lines[0].split("\t")) != columns:
        raise LanguageCodesError(f"{name}: header is {lines[0].split(chr(9))}, "
                                 f"expected {list(columns)}")
    out = []
    for n, line in enumerate(lines[1:], 2):
        cells = line.split("\t")
        if len(cells) != len(columns):
            raise LanguageCodesError(f"{name}: line {n} has {len(cells)} fields, "
                                     f"expected {len(columns)}")
        out.append(cells)
    return out


def _validate(data: Mapping[str, bytes]) -> tuple[dict[str, Any], dict[str, list[list[str]]]]:
    """Check the four files' bytes against the manifest among them; return
    the parsed manifest and each TSV's data rows.

    Private, but imported by the sync tool: it is the one check that both the first load and
    ``tools/sync_language_codes.py`` run, so a refreshed export is refused
    by exactly the rules that would refuse it at runtime."""
    missing = [n for n in _FILES if n not in data]
    if missing:
        raise LanguageCodesError(f"missing file(s): {missing}")
    try:
        man = json.loads(data[_MANIFEST].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LanguageCodesError(f"{_MANIFEST}: not valid JSON ({exc})") from None
    fp = man.get("registry_fingerprint") if isinstance(man, dict) else None
    if not isinstance(fp, str) or not fp.startswith("sha256:"):
        raise LanguageCodesError(f"{_MANIFEST}: no registry_fingerprint")
    listed = man.get("files")
    schemes = man.get("schemes")
    if not isinstance(listed, dict) or not isinstance(schemes, list):
        raise LanguageCodesError(f"{_MANIFEST}: no files or schemes")
    rows: dict[str, list[list[str]]] = {}
    for name in _TSV_COLUMNS:
        entry = listed.get(name)
        if not isinstance(entry, dict):
            raise LanguageCodesError(f"{_MANIFEST}: does not list {name}")
        digest = hashlib.sha256(data[name]).hexdigest()
        if digest != entry.get("sha256"):
            raise LanguageCodesError(f"{name}: sha256 {digest} does not match the "
                                     f"manifest's {entry.get('sha256')}")
        rows[name] = _rows(name, data[name])
        if len(rows[name]) != entry.get("rows"):
            raise LanguageCodesError(f"{name}: {len(rows[name])} rows, the manifest says "
                                     f"{entry.get('rows')}")
    known = {*schemes, _DOI}
    for scheme, code, _target, kind, flag in rows["equivalents.tsv"]:
        if scheme not in known or kind not in ("equivalent", "case") or flag not in ("0", "1"):
            raise LanguageCodesError(f"equivalents.tsv: bad row {scheme}/{code}: scheme, "
                                     "kind or ambiguous out of range")
    for scheme, code, _preferred in rows["deprecated.tsv"]:
        if scheme not in known:
            raise LanguageCodesError(f"deprecated.tsv: bad scheme on {scheme}/{code}")
    return man, rows


def _read_packaged() -> dict[str, bytes]:
    folder = files(__name__) / "data"
    out = {}
    for name in _FILES:
        try:
            out[name] = (folder / name).read_bytes()
        except OSError as exc:
            raise LanguageCodesError(f"packaged {name} is missing ({exc}); reinstall "
                                     "eidr-core") from None
    return out


@functools.lru_cache(maxsize=1)
def _table() -> _Table:
    man, rows = _validate(_read_packaged())
    languages: dict[str, _Language] = {}
    equivalents: dict[str, dict[str, str]] = {}
    any_equivalent: dict[str, set[str]] = {}
    for eidr, canonical, generic, iso in rows["eidr-codes.tsv"]:
        languages[eidr.lower()] = _Language(eidr, generic or None, iso or None)
        # A live canonical code that differs from the EIDR code (cmn for
        # zh-cmn) is the DOI scheme's equivalent. The export also lists each
        # under the schemes that use it; the tests assert the two agree.
        if canonical:
            equivalents.setdefault(_DOI, {})[canonical.lower()] = eidr
            any_equivalent.setdefault(canonical.lower(), set()).add(eidr)
    ambiguous: set[str] = set()
    for scheme, code, target, _kind, flag in rows["equivalents.tsv"]:
        key = code.lower()
        equivalents.setdefault(scheme, {})[key] = target
        any_equivalent.setdefault(key, set()).add(target)
        if flag == "1":
            ambiguous.add(key)
    deprecated: dict[str, dict[str, tuple[str, ...]]] = {}
    any_deprecated: dict[str, tuple[str, ...]] = {}
    for scheme, code, preferred in rows["deprecated.tsv"]:
        successors = tuple(preferred.split("|")) if preferred else ()
        deprecated.setdefault(scheme, {})[code.lower()] = successors
        any_deprecated[code.lower()] = successors
    return _Table(
        manifest=_freeze(man),
        exact=frozenset(lang.eidr_code for lang in languages.values()),
        languages=MappingProxyType(languages),
        equivalents=MappingProxyType({s: MappingProxyType(m) for s, m in equivalents.items()}),
        deprecated=MappingProxyType({s: MappingProxyType(m) for s, m in deprecated.items()}),
        any_equivalent=MappingProxyType({k: frozenset(v) for k, v in any_equivalent.items()}),
        any_deprecated=MappingProxyType(any_deprecated),
        ambiguous=frozenset(ambiguous),
        schemes=(*man["schemes"], _DOI),
    )


def fingerprint() -> str:
    """The packaged export's ``registry_fingerprint`` (``sha256:...``): which
    state of LanguageCode's registry the answers come from."""
    return str(_table().manifest["registry_fingerprint"])


def manifest() -> Mapping[str, Any]:
    """The packaged export's manifest, read-only: ``generated``,
    ``registry_fingerprint``, ``generator_commit``, ``api_version``,
    ``schemes``, ``rulings``, ``derivations`` and each file's ``rows`` and
    ``sha256``."""
    return _table().manifest


def _answer(code: str, target: str) -> Resolution:
    # "case" is decided by comparing the answer with the input, not by the
    # row's kind, so EN-us (no row of its own) and LMT's sw-tz (a case row)
    # get the same status.
    status = "case" if target.lower() == code.lower() else "equivalent"
    return Resolution(code, "eidr" if target == code else status, target, (target,))


def _deprecated(code: str, successors: tuple[str, ...]) -> Resolution:
    # Only a single successor is an answer: a split is never resolved to one
    # of its members, and none is never resolved to und (2026-09-24).
    return Resolution(code, "deprecated", successors[0] if len(successors) == 1 else None,
                      successors)


def resolve(code: str, *, scheme: str | None = None) -> Resolution:
    """What the table says about ``code``: its EIDR code and why (``STATUSES``).

    Case-insensitive; the answer is in EIDR's spelling. Without ``scheme``:
    an EIDR code first (the README: a string that is an EIDR code is already
    correct, even where another scheme's row disagrees), then a string the
    export marks ambiguous, then an equivalent, then a deprecated code.
    With ``scheme`` (one of the manifest's schemes or ``DOI``): that scheme's
    equivalent or deprecated row, else the EIDR codes. An unknown scheme
    raises ``ValueError``: a misspelt scheme would otherwise fall back to the
    EIDR codes and answer as if it had been read."""
    if not isinstance(code, str):
        raise TypeError(f"code must be a str, not {type(code).__name__}")
    t = _table()
    key = code.lower()
    if scheme is not None:
        if scheme not in t.schemes:
            raise ValueError(f"scheme must be one of {t.schemes}, not {scheme!r}")
        target = t.equivalents.get(scheme, {}).get(key)
        if target is not None:
            return _answer(code, target)
        successors = t.deprecated.get(scheme, {}).get(key)
        if successors is not None:
            return _deprecated(code, successors)
    lang = t.languages.get(key)
    if lang is not None:
        return _answer(code, lang.eidr_code)
    if scheme is None:
        if key in t.ambiguous:
            return Resolution(code, "ambiguous", None, tuple(sorted(t.any_equivalent[key])))
        targets = t.any_equivalent.get(key)
        if targets is not None:
            # More than one target without the flag would be an export that
            # breaks its own README; the tests sweep the table for it, and
            # here the README's rule (never choose) holds either way.
            if len(targets) > 1:
                return Resolution(code, "ambiguous", None, tuple(sorted(targets)))
            return _answer(code, next(iter(targets)))
        successors = t.any_deprecated.get(key)
        if successors is not None:
            return _deprecated(code, successors)
    return Resolution(code, "unknown", None, ())


def eidr_code(code: str) -> str | None:
    """The EIDR code for ``code``, or None when there is no single one.

    The code itself in EIDR's spelling when it is an EIDR code (``EN-us`` ->
    ``en-US``); its EIDR code when it is an unambiguous equivalent (``cmn`` ->
    ``zh-cmn``); a deprecated code's single successor; None when the code is
    unknown, ambiguous, or deprecated with no or several successors. It is a
    ``pair_facts.EidrLanguage``: pass ``eidr_language=eidr_code`` to
    ``pair_facts.write``, which then refuses any code whose answer is not the
    code itself, naming the answer. Same as ``resolve(code).eidr_code``."""
    return resolve(code).eidr_code


@functools.lru_cache(maxsize=1)
def eidr_code_map() -> Mapping[str, str]:
    """Every string ``eidr_code`` answers for, lower-cased, to its EIDR code:
    the bulk form, for a program that sweeps a registry.

    ``eidr_code_map().get(code.lower())`` equals ``eidr_code(code)`` for any
    string (the tests hold the two to it), so ``e = m.get(c.lower())`` with
    ``e != c`` is a code to report, and ``e.lower() == c.lower()`` tells a
    case-only difference. EIDR codes map to themselves; ambiguous, unknown
    and split strings are absent. Read-only."""
    t = _table()
    keys = {*t.languages, *t.any_equivalent, *t.any_deprecated}
    out = {}
    for key in sorted(keys):
        answer = resolve(key).eidr_code
        if answer is not None:
            out[key] = answer
    return MappingProxyType(out)


def is_eidr_code(code: str) -> bool:
    """True when ``code`` is an EIDR code spelled exactly as EIDR spells it
    (``en-US`` yes, ``en-us`` no: use ``resolve`` to tell a case-only
    difference from a different code)."""
    return code in _table().exact


def _language(eidr: str) -> _Language:
    lang = _table().languages.get(eidr.lower()) if isinstance(eidr, str) else None
    if lang is None:
        # Not None: None means "no generic code" (or no ISO 639-3), and a
        # caller that passed cmn for zh-cmn must not read that as an answer.
        hint = eidr_code(eidr) if isinstance(eidr, str) else None
        raise ValueError(f"{eidr!r} is not an EIDR language code"
                         + (f"; its EIDR code is {hint!r}" if hint else ""))
    return lang


def generic_code(eidr_code: str) -> str | None:
    """The EIDR code of the head of ``eidr_code``'s group (``zh-cmn`` -> ``zh``,
    ``ar-EG`` -> ``ar``), or None for a head, for a member of an ISO 639-5
    collection, and for a group without one live head. Case-insensitive;
    raises ``ValueError`` for a string that is not an EIDR code (``cmn``):
    pass ``eidr_code(code)`` first."""
    return _language(eidr_code).generic


def iso639_3(eidr_code: str) -> str | None:
    """The ISO 639-3 code of ``eidr_code``'s primary language subtag (``en-US``
    -> ``eng``, ``ar-EG`` -> ``arz``, ``zh-cmn`` -> ``cmn``), or None when the
    language has no BCP 47 code (four in the 2026-12-13 export). Raises
    ``ValueError`` for a string that is not an EIDR code, as ``generic_code``."""
    return _language(eidr_code).iso639_3
