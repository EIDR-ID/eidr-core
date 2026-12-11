"""The OD-58 pair file: one row of facts per confirmed (EIDR ID, source ID) pair.

Ruled by the operator: D22 (2026-12-04) "(a)": eidr-dq owns the OD-58
contradiction comparison and report; eidr-wikidata and eidr-imdb each emit a
per-pair TSV in one shape that eidr-core specifies. This module IS that
shape, so the two writers and the one reader cannot drift. It holds the
format, never the comparison: eidr-dq compares with ``verify``,
``normalize`` and ``compare`` directly. Design and every ruling behind it:
eidr-core-ops ``designs/od58-pair-tsv-PROPOSAL.md`` (sections 3 and 5).

There is no spec file: all three programs are Python and use this module,
so this docstring and the DICTIONARY carry the format. If a non-Python
reader ever appears, the format moves to ``specs/`` then.

Who writes, who reads
---------------------
* **eidr-wikidata** writes ``pair-facts.wikidata.<date>.tsv`` from its
  confirmed QID pairs and its dump store. Never an IMDb row.
* **eidr-imdb** writes ``pair-facts.imdb.<date>.tsv`` from its own confirmed
  IMDb pairs only, with the licensed snapshot and the public dataset (D21).
* **eidr-dq** finds the newest file per source with ``latest`` and reads it
  with ``read``; ``verify_facts`` hands a row to ``verify``.

The file
--------
``pair-facts.<source>.<YYYY-MM-DD>.tsv`` (``file_name``), the date being the
day it was written. A full set of every eligible pair, never a delta. UTF-8
without BOM, LF line ends, tab-separated, one header row, no quoting; a
value may contain no tab, CR, LF or other control character. Rows sorted by
``eidr_id`` then ``source_id``, so two files diff cleanly. **The header is
the version**: version 1 is exactly ``COLUMNS``; a reader refuses any other
header and names both.

Columns (``PairFacts`` holds them, in this order): ``eidr_id``, ``source``
(``wikidata`` or ``imdb``, one per file), ``source_id`` (``Q`` + digits, or
``tt`` + 7 or more digits), ``source_url`` (the source's own page for that
ID, exactly), ``source_as_of`` (``YYYY-MM-DD``), ``pair_basis`` (how the pair
was confirmed, ``PAIR_BASES``), ``pair_confirmed_at`` (``YYYY-MM-DD`` or
empty), then five facts, each with a ``_refs`` column:

* ``release_date`` ``YYYY``, ``YYYY-MM`` or ``YYYY-MM-DD``: the form is the
  precision, never completed (a year stays a year);
* ``length_minutes`` a positive whole number;
* ``original_languages`` EIDR language codes (operator D70, below);
* ``countries_of_origin`` EIDR country codes: ``codes.normalize_country_code``
  form (``SUHH``, not ``SU``), never ``XX``;
* ``directors`` display names as the source gives them;

and last ``pair_reference`` (0.101.0), the review a person can look up
behind the pair, ``<authority>:<reference>``: the authority before the first
``:``, the reference after it, both non-empty and without surrounding
spaces. **Required on ``external`` rows** (the confirmed-pair history's
``basis``, for example ``jira:SUP-12345``), so eidr-dq's report can show
which outside review made the pair without reading the owning program's
database. Optional on ``human`` and ``rule`` rows, in the same shape (for
example ``bmr-review:<sheet file name>#<row>``: a reader that wants the row
splits on the LAST ``#``, since a file name may contain one; this module
does not parse it). Empty on ``import`` rows, whose source export never
recorded which review it was. It never contains ``|``, so it is never
mistaken for a list (eidr-core's ruling of 2026-12-09, design section 10.7,
the shape as eidr-imdb proposed it).

Lists are joined by ``|``, in the source's order, without repeats.

**Refs** (Wikidata rows only; IMDb is its own source, so its refs are
empty): one slot per value of the field, aligned with it and joined by
``|``; a slot holds the Wikidata items the value's statement cites under
P248 or P143 (``external.wikidata.references``), joined by ``+`` in
ascending QID order. An empty slot means the statement is UNREFERENCED. So a
Wikidata file may only be written from a store that kept references: the
format cannot say "not recorded", and under the operator's D65 "(a)"
(2026-12-09) an unreferenced value counts as independent of IMDb, so a store
that dropped references would make every value cited to IMDb look
independent. Only an explicit citation of IMDb (``Q37312``) in a value's slot
disqualifies it; that test is eidr-dq's, and the slots are what it needs.

**Empty means the source gives nothing usable**, and is never compared:
there is no ``null``, ``0``, ``und`` or ``XX`` placeholder (the operator's
absent-fields rule of 2026-11-13). A pair with all five facts empty is not
written.

Languages (operator D70, 2026-12-09)
------------------------------------
"When two sources use different codes that are equivalent, the Language API
identified EIDR code (or, lacking an EIDR code, the canonical code) is the
preferred EIDR code for the EIDR registry ... The EIDR equivalent for cmn is
zh-cmn." So the file carries EIDR language codes only, and ``write`` refuses
any other, naming the EIDR code to use.

That code is NOT what the Language API's ``/resolve/<code>?out=EIDR``
answers (this docstring said so until 0.101.0, wrongly): ``out=EIDR`` is
right only for the 477 of 8,912 languages with a row in the API's ``EIDR``
scheme, and for the rest it trims to a different language (``aa-DJ`` ->
``aa``) or answers 404 where D70 says the canonical code (LanguageCode's
measurement, 2026-12-09). The bare ``/resolve`` is no better: it answers in
the native ``DOI`` scheme (``/resolve/cmn`` gives ``cmn``). The answer D70
names is LanguageCode's EIDR-code export, which eidr-core packages as
``eidr_core.language_codes``: ``cmn`` -> ``zh-cmn``, ``yue`` -> ``zh-yue``,
``zh`` -> ``zh``, ``en-US`` -> ``en-US``, ``aa-DJ`` -> ``aa-DJ``.

The check is injected: ``write`` takes ``eidr_language``, a callable that
answers with the EIDR code for a code (itself when it already is one) or
None when there is none (for a deprecated code: its single successor's EIDR
code, or None for a split, as the operator ruled on 2026-09-24; also None
for a string the schemes disagree on). A writer passes
``eidr_language=eidr_core.language_codes.eidr_code``, which is exactly that
callable; it stays a parameter so a test can inject answers and so this
module keeps no dependency on the table. ``write`` also checks the form
itself (a BCP 47 shape, never ``und``, ``xx`` or another code
``normalize.norm_lang`` drops), so a placeholder is refused whatever the
authority says (``und`` is in the table as a language, and is still
refused). Nothing here folds a code: ``zh-cmn`` stays ``zh-cmn``, so
whether ``zh`` on a record against ``zh-cmn`` from a source is a
contradiction stays the comparison's question.

What ``write`` cannot see
-------------------------
Whether a pair was confirmed on its own (D65: one identifier never confirms
another) and whether a value came from the named record and not a record
reached through it. Those are the producer's rules, held by taking rows only
from its own confirmed list. Wikidata length is ``external.wikidata.
duration_minutes`` (operator D71 "(a)"), the producer's call.

Pure: no database, no network; the one file is the only I/O. Dependencies:
``ids``, ``codes`` and ``normalize``.
"""
from __future__ import annotations

import os
import re
import tempfile
from collections.abc import Callable, Iterable, Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any, NamedTuple

from eidr_core.codes import UNKNOWN_COUNTRY, normalize_country_code
from eidr_core.ids import is_valid_eidr_id
from eidr_core.normalize import norm_lang

__all__ = [
    "COLUMNS",
    "PAIR_BASES",
    "SOURCES",
    "EidrLanguage",
    "PairFacts",
    "PairFactsError",
    "file_name",
    "latest",
    "read",
    "verify_facts",
    "write",
]

# Version 1 of the header. A reader refuses any other header, so a column
# added, dropped or moved is a new version that every reader notices.
# pair_reference joined in place in 0.101.0 (17 -> 18 columns) without a
# version 2: no file had been written and no program had adopted the module,
# so the change reached nobody (design section 10.7).
COLUMNS: tuple[str, ...] = (
    "eidr_id", "source", "source_id", "source_url", "source_as_of",
    "pair_basis", "pair_confirmed_at",
    "release_date", "release_date_refs",
    "length_minutes", "length_minutes_refs",
    "original_languages", "original_languages_refs",
    "countries_of_origin", "countries_of_origin_refs",
    "directors", "directors_refs",
    "pair_reference",
)

# The ``source`` names ``confirmed_pairs`` uses.
SOURCES: tuple[str, ...] = ("wikidata", "imdb")

# How a pair was confirmed (operator D64 and D65, 2026-12-08; D81,
# 2026-12-09). ``confirmed_pairs.DECIDERS`` plus ``external``:
#   rule     -- an automatic (Tamr) match confirmed by the BMR-Review audit
#               with no human review; BMR-Review's "Accept: sole match"
#               counts (D81 "(a)")
#   human    -- a reviewer confirmed it in the BMR-Review audit
#   external -- a human review outside BMR-Review (a Jira ticket, an outside
#               authority's reviewed list), loaded in bulk (D64 "(a)")
#   import   -- one of the two BMR-Review routes, the source export did not
#               record which; it counts, and is kept apart so nobody invents
#               provenance the export never had
# No value stands for an Alt ID merely present on the record (D64) or for a
# pair reached through another identifier (D65).
PAIR_BASES: tuple[str, ...] = ("rule", "human", "external", "import")

# pair_reference by pair_basis (design 10.7): an outside confirmation with no
# evidence cannot be audited, so external needs one; import rows come from an
# export that never recorded which review it was, so a reference there would
# be invented provenance; rule and human rows may carry BMR-Review's own.
_REFERENCE_REQUIRED = frozenset({"external"})
_REFERENCE_FORBIDDEN = frozenset({"import"})

# The answer of a writer's language authority for one code: the EIDR code
# (the code itself when it already is one), or None when it has none. An
# authority that cannot answer must RAISE, never hand the code back: a file
# written on a guess would carry a code the registry refuses.
# eidr_core.language_codes.eidr_code is one (0.101.0); a writer passes it.
EidrLanguage = Callable[[str], "str | None"]

_FACTS = ("release_date", "length_minutes", "original_languages",
          "countries_of_origin", "directors")
_LISTS = ("original_languages", "countries_of_origin", "directors")
_SOURCE_ID = {"wikidata": re.compile(r"Q[1-9][0-9]*"), "imdb": re.compile(r"tt[0-9]{7,}")}
_URL = {"wikidata": "https://www.wikidata.org/wiki/{}", "imdb": "https://www.imdb.com/title/{}/"}
_QID = re.compile(r"Q[1-9][0-9]*")
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_RELEASE = re.compile(r"[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2})?)?")
_MINUTES = re.compile(r"[1-9][0-9]*")
# A BCP 47 shape: a 2- or 3-letter language, then subtags. The authority
# decides validity; this only keeps out what is no code at all.
_LANG = re.compile(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{1,8})*")
# EIDR's country forms: ISO 3166-1 alpha-2, ISO 3166-3 alpha-4 for a country
# that no longer exists, UN M49 three digits for a region (codes module).
_COUNTRY = re.compile(r"[A-Z]{2}|[A-Z]{4}|[0-9]{3}")
_NAME = re.compile(r"pair-facts\.(?P<source>[a-z]+)\.(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2})\.tsv")
# Any C0 control character or DEL: tab, CR and LF would break the row, and
# the rest are never part of a real value.
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class PairFactsError(ValueError):
    """A row or file that breaks the format. The message names the file, the
    row and the column; the same three are attributes (None where they do
    not apply), so a reader can report the problem without parsing it."""

    def __init__(self, message: str, *, file: str | None = None, row: int | None = None,
                 column: str | None = None) -> None:
        where = ", ".join(p for p in (
            file, f"row {row}" if row is not None else None,
            f"column {column}" if column else None) if p)
        super().__init__(f"{where}: {message}" if where else message)
        self.file, self.row, self.column = file, row, column


class PairFacts(NamedTuple):
    """One row: a confirmed pair, what the source says about five fields, and
    the review behind the pair (``pair_reference``, last).

    Every list is a tuple, in the source's order. Each ``*_refs`` field of a
    Wikidata row holds one tuple of QIDs per value of its field (``((),)``
    for one unreferenced value; ``()`` when the field is empty); an IMDb
    row's refs are all ``()``."""

    eidr_id: str
    source: str
    source_id: str
    source_url: str
    source_as_of: str
    pair_basis: str
    pair_confirmed_at: str = ""
    release_date: str = ""
    release_date_refs: tuple[tuple[str, ...], ...] = ()
    length_minutes: int | None = None
    length_minutes_refs: tuple[tuple[str, ...], ...] = ()
    original_languages: tuple[str, ...] = ()
    original_languages_refs: tuple[tuple[str, ...], ...] = ()
    countries_of_origin: tuple[str, ...] = ()
    countries_of_origin_refs: tuple[tuple[str, ...], ...] = ()
    directors: tuple[str, ...] = ()
    directors_refs: tuple[tuple[str, ...], ...] = ()
    pair_reference: str = ""


def file_name(source: str, written: date) -> str:
    """``pair-facts.<source>.<YYYY-MM-DD>.tsv`` for the day ``written``."""
    if source not in SOURCES:
        raise ValueError(f"source must be one of {SOURCES}, not {source!r}")
    # A datetime is a date, but its isoformat() carries the time, which
    # would make a name latest() never finds.
    if isinstance(written, datetime) or not isinstance(written, date):
        raise TypeError(f"written must be a date, not {type(written).__name__}")
    return f"pair-facts.{source}.{written.isoformat()}.tsv"


def _name_source(path: Path) -> str:
    """The source a file's name gives it. A file whose name is not a
    pair-facts name is refused: ``latest`` would never find it, and the name
    is the only place an empty file's source is recorded."""
    m = _NAME.fullmatch(path.name)
    if not m or m["source"] not in SOURCES or not _is_day(m["date"]):
        raise PairFactsError(f"the file name is not pair-facts.<source>.<YYYY-MM-DD>.tsv "
                             f"with source one of {SOURCES}", file=str(path))
    return m["source"]


def _is_day(text: str) -> bool:
    if not _DAY.fullmatch(text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _is_release(text: str) -> bool:
    if not _RELEASE.fullmatch(text):
        return False
    parts = [int(p) for p in text.split("-")]
    try:
        date(parts[0], parts[1] if len(parts) > 1 else 1, parts[2] if len(parts) > 2 else 1)
    except ValueError:
        return False
    return True


def _qid_key(qid: str) -> int:
    return int(qid[1:])


class _Check:
    """The row rules, shared by ``write`` and ``read`` so the two cannot
    differ on what a valid row is. ``fail`` raises with the file and row."""

    def __init__(self, file: str, source: str, eidr_language: EidrLanguage | None) -> None:
        self.file, self.source = file, source
        self.eidr_language = eidr_language
        # One answer per distinct code per call: a writer's authority may be
        # a web service, and a file repeats a few hundred codes many times.
        self.answers: dict[str, str | None] = {}
        self.seen: set[tuple[str, str]] = set()

    def fail(self, row: int, column: str | None, message: str) -> PairFactsError:
        return PairFactsError(message, file=self.file, row=row, column=column)

    def text(self, row: int, column: str, value: Any) -> str:
        if not isinstance(value, str):
            raise self.fail(row, column, f"must be a str, not {type(value).__name__}")
        if _CONTROL.search(value):
            raise self.fail(row, column, "contains a tab, CR, LF or other control character")
        return value

    def items(self, row: int, column: str, value: Any) -> tuple[str, ...]:
        # A str is a sequence too: ("en") instead of ("en",) would be written
        # as "e|n", a plausible list of two codes. So the type is checked.
        if not isinstance(value, tuple):
            raise self.fail(row, column, f"must be a tuple, not {type(value).__name__}")
        out = tuple(self.text(row, column, v) for v in value)
        for v in out:
            if not v or v != v.strip():
                raise self.fail(row, column, f"{v!r} is empty or has surrounding spaces")
            if "|" in v:
                raise self.fail(row, column, f"{v!r} contains '|', the list separator")
        if len(set(out)) != len(out):
            raise self.fail(row, column, "repeats a value (each is listed once)")
        return out

    def language(self, row: int, code: str) -> None:
        col = "original_languages"
        if not _LANG.fullmatch(code):
            raise self.fail(row, col, f"{code!r} is not a language code")
        if not norm_lang(code):
            raise self.fail(row, col, f"{code!r} is a placeholder, not a language; leave the "
                                      "field empty instead")
        if self.eidr_language is None:
            return
        if code not in self.answers:
            self.answers[code] = self.eidr_language(code) or None
        eidr = self.answers[code]
        if eidr is None:
            raise self.fail(row, col, f"{code!r} has no EIDR language code (unknown, "
                                      "ambiguous, or deprecated without a single successor; "
                                      "operator D70); leave it out")
        if eidr != code:
            raise self.fail(row, col, f"{code!r} is not an EIDR language code; use {eidr!r} "
                                      "(operator D70)")

    def reference(self, row: int, basis: str, value: Any) -> None:
        col = "pair_reference"
        # text() refuses tab, CR, LF and every other control character.
        ref = self.text(row, col, value)
        if not ref:
            if basis in _REFERENCE_REQUIRED:
                raise self.fail(row, col, f"is required on a {basis!r} row: "
                                          "<authority>:<reference>, e.g. jira:SUP-12345")
            return
        if basis in _REFERENCE_FORBIDDEN:
            raise self.fail(row, col, f"must be empty on an {basis!r} row (the source export "
                                      "never recorded which review it was)")
        # '|' would make the cell read as a list of references.
        if "|" in ref:
            raise self.fail(row, col, f"{ref!r} contains '|', the list separator")
        authority, colon, reference = ref.partition(":")
        # A stray space would make "jira: SUP-1" and "jira:SUP-1" two
        # references to one review in eidr-dq's report.
        if not colon or not authority or not reference or authority != authority.strip() \
                or reference != reference.strip():
            raise self.fail(row, col, f"{ref!r} is not <authority>:<reference> (both "
                                      "non-empty, without surrounding spaces)")

    def refs(self, row: int, field: str, count: int, value: Any) -> None:
        column = f"{field}_refs"
        if not isinstance(value, tuple):
            raise self.fail(row, column, f"must be a tuple, not {type(value).__name__}")
        if self.source != "wikidata":
            if value:
                raise self.fail(row, column, "refs on an IMDb row: IMDb is its own source")
            return
        if len(value) != count:
            raise self.fail(row, column, f"{len(value)} slot(s) for {count} value(s); one slot "
                                         "per value, ((),) for one unreferenced value")
        for slot in value:
            if not isinstance(slot, tuple):
                raise self.fail(row, column, f"a slot must be a tuple, not "
                                             f"{type(slot).__name__}")
            for qid in slot:
                if not isinstance(qid, str) or not _QID.fullmatch(qid):
                    raise self.fail(row, column, f"{qid!r} is not a Wikidata item ID")
            keys = [_qid_key(q) for q in slot]
            if keys != sorted(set(keys)):
                raise self.fail(row, column, "a slot's items must be distinct and in "
                                             "ascending QID order")

    def row(self, n: int, r: Any) -> bool:
        """Check one row; True when it carries at least one fact."""
        if not isinstance(r, PairFacts):
            raise self.fail(n, None, f"must be a PairFacts, not {type(r).__name__}")
        eidr_id = self.text(n, "eidr_id", r.eidr_id)
        if not is_valid_eidr_id(eidr_id) or eidr_id != eidr_id.strip().upper():
            raise self.fail(n, "eidr_id", f"{eidr_id!r} is not an EIDR content ID in "
                                          "canonical form")
        if self.text(n, "source", r.source) != self.source:
            raise self.fail(n, "source", f"{r.source!r} in a {self.source!r} file (one source "
                                         "per file, the one its name gives)")
        sid = self.text(n, "source_id", r.source_id)
        if not _SOURCE_ID[self.source].fullmatch(sid):
            raise self.fail(n, "source_id", f"{sid!r} is not a {self.source} ID")
        if self.text(n, "source_url", r.source_url) != _URL[self.source].format(sid):
            raise self.fail(n, "source_url", f"must be {_URL[self.source].format(sid)!r}")
        if not _is_day(self.text(n, "source_as_of", r.source_as_of)):
            raise self.fail(n, "source_as_of", f"{r.source_as_of!r} is not YYYY-MM-DD")
        if self.text(n, "pair_basis", r.pair_basis) not in PAIR_BASES:
            raise self.fail(n, "pair_basis", f"{r.pair_basis!r} is not one of {PAIR_BASES}")
        self.reference(n, r.pair_basis, r.pair_reference)
        at = self.text(n, "pair_confirmed_at", r.pair_confirmed_at)
        if at and not _is_day(at):
            raise self.fail(n, "pair_confirmed_at", f"{at!r} is not YYYY-MM-DD or empty")
        rd = self.text(n, "release_date", r.release_date)
        if rd and not _is_release(rd):
            raise self.fail(n, "release_date", f"{rd!r} is not YYYY, YYYY-MM or YYYY-MM-DD")
        self.refs(n, "release_date", 1 if rd else 0, r.release_date_refs)
        length = r.length_minutes
        # bool is an int; True would be written as "True".
        if length is not None and (isinstance(length, bool) or not isinstance(length, int)
                                   or length <= 0):
            raise self.fail(n, "length_minutes", f"{length!r} is not a positive whole number "
                                                 "of minutes or None")
        self.refs(n, "length_minutes", 0 if length is None else 1, r.length_minutes_refs)
        for field in _LISTS:
            values = self.items(n, field, getattr(r, field))
            if field == "original_languages":
                for code in values:
                    self.language(n, code)
            elif field == "countries_of_origin":
                for c in values:
                    if not _COUNTRY.fullmatch(c) or c != normalize_country_code(c):
                        raise self.fail(n, field, f"{c!r} is not an EIDR country code "
                                                  "(normalize_country_code form)")
                    if c == UNKNOWN_COUNTRY:
                        raise self.fail(n, field, "XX is a placeholder; leave the country out")
            self.refs(n, field, len(values), getattr(r, f"{field}_refs"))
        key = (eidr_id, sid)
        if key in self.seen:
            raise self.fail(n, None, f"a second row for ({eidr_id}, {sid})")
        self.seen.add(key)
        return bool(rd or length is not None or r.original_languages
                    or r.countries_of_origin or r.directors)


def _cells(r: PairFacts) -> list[str]:
    def refs(slots: tuple[tuple[str, ...], ...]) -> str:
        return "|".join("+".join(slot) for slot in slots)

    return [r.eidr_id, r.source, r.source_id, r.source_url, r.source_as_of, r.pair_basis,
            r.pair_confirmed_at,
            r.release_date, refs(r.release_date_refs),
            "" if r.length_minutes is None else str(r.length_minutes),
            refs(r.length_minutes_refs),
            "|".join(r.original_languages), refs(r.original_languages_refs),
            "|".join(r.countries_of_origin), refs(r.countries_of_origin_refs),
            "|".join(r.directors), refs(r.directors_refs),
            r.pair_reference]


def write(path: str | os.PathLike[str], rows: Iterable[PairFacts], *,
          eidr_language: EidrLanguage) -> int:
    """Write a pair-facts file; return the number of rows written.

    Checks every row first and raises ``PairFactsError`` on the first breach,
    so a refused file leaves nothing behind (the previous file, if any,
    stays). It never repairs a value. A row with no facts is left out. Rows
    are sorted by ``eidr_id`` then ``source_id`` and written to a temporary
    file in the same directory, then renamed into place, so a reader never
    sees half a file.
    """
    target = Path(path)
    check = _Check(str(target), _name_source(target), eidr_language)
    kept = [r for n, r in enumerate(rows, 1) if check.row(n, r)]
    kept.sort(key=lambda r: (r.eidr_id, r.source_id))
    text = "".join("\t".join(cells) + "\n" for cells in [list(COLUMNS), *map(_cells, kept)])
    fd, tmp = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return len(kept)


def _parse_refs(cell: str, count: int) -> tuple[tuple[str, ...], ...]:
    # The cell has no slots when the field is empty (and on an IMDb row,
    # which has no refs at all). Otherwise it has one per value, so one value
    # with an empty slot is the empty cell: the count, not the cell, tells ""
    # (one unreferenced value) from "" (no slots). A non-empty cell where no
    # slot belongs is kept as one slot, so the row check refuses it.
    if count == 0:
        return () if cell == "" else (tuple(cell.split("+")),)
    return tuple(() if s == "" else tuple(s.split("+")) for s in cell.split("|"))


def _parse_list(cell: str) -> tuple[str, ...]:
    return () if cell == "" else tuple(cell.split("|"))


def read(path: str | os.PathLike[str], *,
         eidr_language: EidrLanguage | None = None) -> Iterator[PairFacts]:
    """The rows of a pair-facts file, in file order.

    Refuses (``PairFactsError``) a file name that is not a pair-facts name, a
    BOM, CR line ends, a header other than ``COLUMNS`` (the message names
    both), a row with the wrong number of fields, any row ``write`` would
    refuse, and a row with no facts (``write`` never writes one, so the file
    was edited by hand). The whole file is checked before the first row is
    returned, so a refusal never follows rows already acted on. Language
    codes are checked for form; pass ``eidr_language`` to check them
    against an authority as ``write`` does.
    """
    source_path = Path(path)
    check = _Check(str(source_path), _name_source(source_path), eidr_language)
    raw = source_path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise check.fail(1, None, "starts with a byte-order mark")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise check.fail(1, None, f"is not UTF-8 ({exc.reason} at byte {exc.start})") from None
    if "\r" in text:
        raise check.fail(1, None, "has CR line ends or a CR in a value; LF only")
    if not text.endswith("\n"):
        raise check.fail(1, None, "does not end with a line end (truncated?)")
    lines = text[:-1].split("\n")
    header = tuple(lines[0].split("\t"))
    if header != COLUMNS:
        raise PairFactsError(f"header is {list(header)}; version 1 is {list(COLUMNS)}",
                             file=str(source_path), row=1)
    # Slots per value on a Wikidata row; none on an IMDb row.
    per_value = 1 if check.source == "wikidata" else 0
    out: list[PairFacts] = []
    for n, line in enumerate(lines[1:], 2):
        cells = line.split("\t")
        if len(cells) != len(COLUMNS):
            raise check.fail(n, None, f"{len(cells)} fields; the header has {len(COLUMNS)}")
        c = dict(zip(COLUMNS, cells, strict=True))
        length = c["length_minutes"]
        if length and not _MINUTES.fullmatch(length):
            raise check.fail(n, "length_minutes", f"{length!r} is not a positive whole number")
        langs = _parse_list(c["original_languages"])
        countries = _parse_list(c["countries_of_origin"])
        directors = _parse_list(c["directors"])
        row = PairFacts(
            eidr_id=c["eidr_id"], source=c["source"], source_id=c["source_id"],
            source_url=c["source_url"], source_as_of=c["source_as_of"],
            pair_basis=c["pair_basis"], pair_confirmed_at=c["pair_confirmed_at"],
            release_date=c["release_date"],
            release_date_refs=_parse_refs(c["release_date_refs"],
                                          per_value if c["release_date"] else 0),
            length_minutes=int(length) if length else None,
            length_minutes_refs=_parse_refs(c["length_minutes_refs"],
                                            per_value if length else 0),
            original_languages=langs,
            original_languages_refs=_parse_refs(c["original_languages_refs"],
                                                per_value * len(langs)),
            countries_of_origin=countries,
            countries_of_origin_refs=_parse_refs(c["countries_of_origin_refs"],
                                                 per_value * len(countries)),
            directors=directors,
            directors_refs=_parse_refs(c["directors_refs"], per_value * len(directors)),
            pair_reference=c["pair_reference"])
        if not check.row(n, row):
            raise check.fail(n, None, "has no facts; write never writes such a row")
        out.append(row)
    return iter(out)


def latest(directory: str | os.PathLike[str], source: str) -> Path | None:
    """The newest ``pair-facts.<source>.<date>.tsv`` in ``directory``, by the
    date in its name; None when there is none or the directory does not
    exist (eidr-dq reports a missing file as a warning, never a failure).
    Other files, and names whose date is not a real date, are ignored."""
    if source not in SOURCES:
        raise ValueError(f"source must be one of {SOURCES}, not {source!r}")
    folder = Path(directory)
    if not folder.is_dir():
        return None
    found: list[tuple[str, Path]] = []
    for p in folder.iterdir():
        m = _NAME.fullmatch(p.name)
        if m and m["source"] == source and _is_day(m["date"]) and p.is_file():
            found.append((m["date"], p))
    # ISO dates sort as text in date order.
    return max(found)[1] if found else None


def verify_facts(row: PairFacts) -> dict[str, Any]:
    """The fact mapping ``eidr_core.verify`` reads, for one row.

    ``release_date`` as an ISO date with ``release_date_precision`` ``day``,
    ``month`` or ``year`` (``1994`` becomes ``1994-01-01`` at year
    precision), so ``verify.compare_release_date`` compares a year with a
    year and never a padded first of January with a day; ``runtime_minutes``
    as a one-item list. A field the row leaves empty has no key.
    """
    facts: dict[str, Any] = {}
    if row.release_date:
        parts = row.release_date.split("-")
        facts["release_date"] = "-".join(parts + ["01"] * (3 - len(parts)))
        facts["release_date_precision"] = ("year", "month", "day")[len(parts) - 1]
    if row.length_minutes is not None:
        facts["runtime_minutes"] = [row.length_minutes]
    return facts
