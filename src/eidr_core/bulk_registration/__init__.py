"""One registration process for every bulk ingest (``specs/bulk-registration.md``).

The operator's rule of 2026-12-29: eidr-wikidata, eidr-tvmaze, eidr-imdb and
any later bulk ingest differ in where their data comes from, but "the registry
submission process should be the same". This module is that process up to the
sending: it puts each row of a set on a route, finds the rows of a set that may
be one work, and writes the workbooks. It sends nothing. python-tools'
``BMRTool`` sends, and the operator says when.

Why one function decides, and not each program: forced accept switches the
registry's own duplicate check OFF. A row sent that way by mistake becomes a
duplicate record with nothing to report it, so every test that stands in for
that check is here once, and each one holds the row when it cannot answer.

The function is called again after every step, with what that step found
(``judgements`` after Match and the audit, ``last_match`` after the read-only
Match of the final sheets, the Assigned cells after a send). It keeps no state
of its own: the set's rows and those answers are the state, so a run that
stopped anywhere is resumed by calling it again.

The internal-duplicate keys are extracted from eidr-wikidata
``scripts/check_registration_siblings.py`` (``verdict``, run on production on
2026-12-29), narrowed as the specification's section 4 says.
"""
from __future__ import annotations

import os
import re
import tempfile
import zipfile
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from itertools import combinations
from typing import Any, NamedTuple, Protocol

from ..altidtool_io import domain_key, is_identity_relation, multi_form_domains
from ..bmr_io import (
    ASSIGNED_ID_COLUMN,
    PARENT_COLUMN,
    ROW_ID_COLUMN,
    TEMPLATES,
    WriteReport,
    family_layout,
    write_sheet,
)
from ..bmr_map import creation_type_from_row
from ..bmr_rows import BMR_ROW_LIMIT, chunk_rows
from ..ids import find_content_ids, is_valid_eidr_id
from ..normalize import norm_title, number_parts
from ..registry_children import Child, RegistryUnreadable

__all__ = [
    "CHECK", "DEFERRED", "DONE", "DUPLICATE", "FORCED", "KNOWN_CHILD_PREFIX", "MATCH",
    "MATCHED", "MISSING", "ROUTES", "ROUTE_PROPERTY", "SPEC_VERSION", "UNDECIDED", "WAITING",
    "CombinedIds", "DuplicateGroup", "Judgement", "Plan", "RegistryReader",
    "RoutedRow", "SourceId", "Workbook",
    "combine_ids", "internal_duplicates", "known_episodes", "last_match_of", "resemblance",
    "route", "write_workbooks",
]

#: The version of ``specs/bulk-registration.md`` this module implements.
SPEC_VERSION = "1.12.0"

# The routes (section 3). Three of them are work for BMRTool, in three folders.
MATCH = "MATCH"          # ask the registry and have the candidates judged
CHECK = "CHECK"          # cleared as missing: one read-only Match of the final sheet is due
FORCED = "FORCED"        # send with forced accept
WAITING = "WAITING"      # its parent has no EIDR ID yet; nothing to do until it has
DEFERRED = "DEFERRED"    # held, for the reason given
DUPLICATE = "DUPLICATE"  # the same work as another row, which takes its IDs (section 4a)
DONE = "DONE"            # it has its EIDR ID
ROUTES = (MATCH, CHECK, FORCED, WAITING, DEFERRED, DUPLICATE, DONE)
_WRITTEN = (MATCH, CHECK, FORCED)

# What Match and the audit concluded about a row.
MATCHED = "MATCHED"
MISSING = "MISSING"
UNDECIDED = "UNDECIDED"

NOTES_COLUMN = "Registration Errors & Notes"
#: The custom document property BMRTool requires before a forced run
#: (R-CREATE-12); its value is ``FORCED``.
ROUTE_PROPERTY = "EIDR-Route"
#: How the Unique Row ID of a row that only NAMES a registry child begins.
KNOWN_CHILD_PREFIX = "known-child:"

_TOKEN = re.compile(r"\d{19}")
_LOST_ANSWER = "uncertainwrite:"
# The ends of BMRTool's two R-CREATE-11 notes: a child that is not of this set,
# and one that may be the set's own row still without an answer (1.3.0).
_ROUTE_AGAIN = "route it again"
_RUN_AGAIN = "run the output again"


# --------------------------------------------------------------------------
# What goes in
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Judgement:
    """What Match, the audit and, where it held the row, a person concluded.

    ``rejected`` are the candidates that were looked at and are NOT this work.
    They are what lets a later Match name the same record again without
    sending the row back to be judged twice. They also answer for a Season the
    registry may have under another number (R3), so a Season turned down ONLY
    because its number differs does not belong here.
    """

    verdict: str
    eidr_id: str = ""
    rejected: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if self.verdict not in (MATCHED, MISSING, UNDECIDED):
            raise ValueError(f"unknown verdict {self.verdict!r}")
        if (self.verdict == MATCHED) != bool(self.eidr_id):
            raise ValueError("a MATCHED verdict names its EIDR ID, and no other verdict has one")
        if self.eidr_id and not is_valid_eidr_id(self.eidr_id):
            raise ValueError(f"not a valid EIDR ID: {self.eidr_id!r}")


class RegistryReader(Protocol):
    """What :func:`route` asks about the registry. Tests pass a fake.

    Every method raises :class:`RegistryUnreadable` when there was no answer.
    "No children" and "no such Alt ID" are answers, so they return nothing;
    a reader that returned nothing on a failure would make a full parent look
    empty, which is the one mistake this module exists to prevent.
    """

    def children(self, eidr_id: str) -> Iterable[Child]:
        """The record's children, live (``eidr_core.registry.read_children``)."""

    def record_row(self, eidr_id: str) -> Mapping[str, Any]:
        """The record as a sheet row: ``bmr_map.row_from_record`` with
        ``system_titles="drop"``, since a title the registry made up from the
        parent and the number says nothing the number does not."""

    def with_alt_id(self, domain: str, value: str) -> Iterable[str]:
        """The EIDR IDs of the live records that carry this Alt ID.

        The EIDR mirror may answer it. In the call whose forced workbooks will
        be sent, a mirror more than 24 hours behind is no answer: raise
        :class:`RegistryUnreadable` (5.2)."""


# --------------------------------------------------------------------------
# What comes out
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class RoutedRow:
    """One row's route. ``rule`` is the row of the specification's table that
    decided it, ``level`` its depth in the set (0 has no parent row), and
    ``parent_id`` the EIDR ID its workbook names as the parent."""

    row_id: str
    template: str
    route: str
    rule: str
    reason: str
    level: int = 0
    eidr_id: str = ""
    parent_id: str = ""


@dataclass(frozen=True)
class DuplicateGroup:
    """Rows of the set that may be one work, and why, pair by pair."""

    row_ids: tuple[str, ...]
    reasons: tuple[str, ...]


@dataclass
class Plan:
    """The answer of :func:`route`, in the order the rows were given."""

    rows: dict[str, RoutedRow] = field(default_factory=dict)
    groups: list[DuplicateGroup] = field(default_factory=list)
    #: EIDR ID -> the rows that ended with it, where there is more than one
    #: (section 4a: found late, by the same ID).
    same_record: dict[str, tuple[str, ...]] = field(default_factory=dict)
    #: Parent EIDR ID, in capitals -> the children the registry listed.
    children: dict[str, tuple[Child, ...]] = field(default_factory=dict)
    #: Parents of Seasons about to be sent whose release date nobody gave, so
    #: that 5.10 could not be asked in full. Not an error: the registry asks.
    unchecked_parents: set[str] = field(default_factory=set)
    cells: dict[str, Mapping[str, Any]] = field(default_factory=dict, repr=False)

    def counts(self) -> dict[str, int]:
        """Rows per route, every route named."""
        found = Counter(r.route for r in self.rows.values())
        return {name: found.get(name, 0) for name in ROUTES}

    def on(self, *routes: str) -> list[RoutedRow]:
        return [r for r in self.rows.values() if r.route in routes]


# --------------------------------------------------------------------------
# Reading a row
# --------------------------------------------------------------------------

def _text(value: object) -> str:
    """A cell as text. A whole number Excel stored as 5.0 is '5', and a date
    cell is its ISO date, so a value reads the same typed or computed."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _key(row_id: object) -> str:
    return _text(row_id).casefold()     # as bmr_io.index_rows compares them


class SourceId(NamedTuple):
    """One Alt ID of a row or a record, in a sheet's three columns."""

    value: str
    domain: str
    relation: str = ""

    @property
    def key(self) -> tuple[str, str]:
        """Domain and value: what makes two Alt IDs the same one."""
        return domain_key(self.domain), self.value


def _alt_ids(row: Mapping[str, Any]) -> list[SourceId]:
    layout = family_layout([h for h in row if isinstance(h, str)],
                           ("Alt ID", "Domain", "Relation"))
    out = []
    for n in sorted(layout):
        cells = {m: _text(row.get(h)) for m, h in layout[n].items()}
        if cells.get("Alt ID"):
            out.append(SourceId(cells["Alt ID"], cells.get("Domain", ""),
                                cells.get("Relation", "")))
    for column, domain in (("IMDb", "IMDB"), ("ISAN", "ISAN"), ("V-ISAN", "ISAN")):
        if value := _text(row.get(column)):
            out.append(SourceId(value, domain, _text(row.get(f"{column} Relation"))))
    return out


@dataclass(frozen=True)
class _Facts:
    """What section 4 compares, read from a row once."""

    kind: str
    number: tuple[str, ...]
    number_domain: str
    titles: frozenset[str]
    when: str
    ids: Mapping[tuple[str, str], SourceId]


def _facts(row: Mapping[str, Any], template: str) -> _Facts:
    kind = creation_type_from_row(template, row)
    column = {"Season": "Season No.", "Episode": "Distribution No."}.get(kind, "")
    titles = family_layout([h for h in row if isinstance(h, str)], ("Alternate Title",))
    written = [_text(row.get("Title")),
               *(_text(row.get(h)) for group in titles.values() for h in group.values())]
    return _Facts(
        kind=kind,
        number=number_parts(_text(row.get(column))) if column else (),
        number_domain=domain_key(row.get("Dist. No. Domain")) if kind == "Episode" else "",
        titles=frozenset(t for t in map(norm_title, written) if t),
        when=_iso(_text(row.get("Release Date"))),
        ids={i.key: i for i in _alt_ids(row) if is_identity_relation(i.relation)},
    )


_ISO = re.compile(r"\d{4}(?:-\d{2}(?:-\d{2})?)?")


def _iso(text: str) -> str:
    """The date at its own precision; '' when it is not one.

    Only the ISO forms the registry takes. Anything else counts as no date,
    which makes two rows MORE alike and so holds them."""
    m = _ISO.match(text)
    return m.group(0) if m else ""


def _dates_differ(a: str, b: str) -> bool:
    """True only when both are known and disagree at the precision they
    share: 2001 does not differ from 2001-05-03."""
    shared = min(len(a), len(b))
    return bool(shared) and a[:shared] != b[:shared]


def _resemblance(a: _Facts, b: _Facts, child: bool) -> str:
    """The reason two rows may be one work, or ''. The caller has made sure
    they share a parent, or that neither has one."""
    if child and a.kind == b.kind and a.number and a.number == b.number:
        return f"the same {a.kind} number {'/'.join(a.number)}"
    for key in a.ids.keys() & b.ids.keys():
        found = a.ids[key]
        return f"the same Alt ID {found.value} ({found.domain})"
    # Numbers tell two children apart only inside one numbering: 5 in the
    # broadcaster's and 7 in the distributor's can be one episode.
    if child and a.kind == b.kind and a.number and b.number \
            and a.number_domain == b.number_domain:
        return ""
    if _dates_differ(a.when, b.when):
        return ""
    if shared := a.titles & b.titles:
        return f"the same title {min(shared)!r} and no differing release date"
    # With neither a title nor a number the registry names both after the
    # parent, so they share the title it generates.
    if child and a.kind == b.kind and not (a.titles or b.titles or a.number or b.number):
        return "neither a title nor a number, and no differing release date"
    return ""


def resemblance(a: Mapping[str, Any], b: Mapping[str, Any], *, template_a: str,
                template_b: str | None = None, child: bool) -> str:
    """Why two rows may be the same work (section 4), or ``""``.

    The caller answers for what the rows cannot say: that they share a parent
    (``child=True``) or that neither has one (``child=False``).
    """
    return _resemblance(_facts(a, template_a), _facts(b, template_b or template_a), child)


def _groups(members: Sequence[tuple[str, _Facts]], child: bool,
            distinct: Collection[frozenset[str]]) -> Iterator[DuplicateGroup]:
    """The groups among rows under one parent (or with none).

    Only rows that meet in a bucket are compared, because a set can hold
    millions: every reason :func:`_resemblance` gives has its bucket here,
    and a test compares this with the comparison of every pair.
    """
    buckets: dict[tuple[str, object], list[int]] = defaultdict(list)
    for i, (_row_id, f) in enumerate(members):
        if child and f.number:
            buckets["number", (f.kind, f.number)].append(i)
        for key in f.ids:
            buckets["id", key].append(i)
        for title in f.titles:
            buckets["title", title].append(i)
        if child and not f.titles and not f.number:
            buckets["bare", f.kind].append(i)
    above = list(range(len(members)))

    def top(i: int) -> int:
        while above[i] != i:
            above[i] = above[above[i]]
            i = above[i]
        return i

    reasons: dict[tuple[int, int], str] = {}
    for bucket in buckets.values():
        for x, i in enumerate(bucket):
            for j in bucket[x + 1:]:
                if (i, j) in reasons:
                    continue
                a, b = members[i], members[j]
                if frozenset((_key(a[0]), _key(b[0]))) in distinct:
                    continue
                if why := _resemblance(a[1], b[1], child):
                    reasons[i, j] = f"{a[0]} and {b[0]}: {why}"
                    above[top(j)] = top(i)
    found: dict[int, tuple[set[int], list[str]]] = defaultdict(lambda: (set(), []))
    for pair in sorted(reasons):
        inside, why_list = found[top(pair[0])]
        inside.update(pair)
        why_list.append(reasons[pair])
    for inside, why_list in found.values():
        yield DuplicateGroup(tuple(members[i][0] for i in sorted(inside)), tuple(why_list))


# --------------------------------------------------------------------------
# The set
# --------------------------------------------------------------------------

@dataclass
class _Row:
    row_id: str
    template: str
    cells: Mapping[str, Any]
    facts: _Facts
    assigned: str
    notes: str
    eidr_id: str = ""           # its own, from the cell or the judgement
    parent_raw: str = ""
    parent: _Row | None = None  # its parent row, through same_work
    level: int = 0
    fault: str = ""             # why its place in the set cannot be told

    @property
    def parent_cell_id(self) -> str:
        return self.parent_raw if is_valid_eidr_id(self.parent_raw) else ""

    @property
    def family(self) -> tuple[str, str]:
        """Rows with the same family are compared with each other. A parent
        row and its EIDR ID written in a cell are one parent."""
        if self.parent is not None:
            return ("id", self.parent.eidr_id.upper()) if self.parent.eidr_id \
                else ("row", _key(self.parent.row_id))
        return ("id", self.parent_cell_id.upper()) if self.parent_raw else ("root", "")


def _read_set(sheets: Mapping[str, Iterable[Mapping[str, Any]]],
              judgements: Mapping[str, Judgement],
              same_work: Mapping[str, str]) -> dict[str, _Row]:
    rows: dict[str, _Row] = {}
    for template, cells_list in sheets.items():
        if template not in TEMPLATES or template == "compilation":
            # A Compilation is a header row and its entries, not one row per
            # record, and its entries' order is part of it.
            raise ValueError(f"template {template!r} cannot be routed")
        for cells in cells_list:
            row_id = _text(cells.get(ROW_ID_COLUMN))
            if not row_id:
                raise ValueError("a row has no Unique Row ID")
            if _key(row_id) in rows:
                raise ValueError(f"Unique Row ID {row_id} is used twice in the set")
            assigned = _text(cells.get(ASSIGNED_ID_COLUMN))
            row = _Row(row_id, template, cells, _facts(cells, template), assigned,
                       _text(cells.get(NOTES_COLUMN)), parent_raw=_text(cells.get(PARENT_COLUMN)))
            judged = judgements.get(_key(row_id))
            said = judged.eidr_id if judged else ""
            if is_valid_eidr_id(assigned):
                row.eidr_id = assigned
                if said and said.upper() != assigned.upper():
                    raise ValueError(f"row {row_id} holds {assigned} and was judged to be {said}")
            else:
                row.eidr_id = said
            rows[_key(row_id)] = row
    for what, named in (("judgements", judgements), ("same_work", same_work)):
        if unknown := [k for k in named if k not in rows]:
            raise ValueError(f"{what} names rows that are not in the set: {unknown[:5]}")
    for row in rows.values():
        if not row.parent_raw or row.parent_cell_id:
            continue
        key = _key(row.parent_raw)
        row.parent = rows.get(same_work.get(key, key))
        if row.parent is None:
            row.fault = f"its parent {row.parent_raw} is not in the set"
    for row in rows.values():
        seen = {id(row)}
        above = row.parent
        while above is not None:
            row.level += 1
            if id(above) in seen:
                row.fault = "its parents name each other in a loop"
                break
            seen.add(id(above))
            above = above.parent
    return rows


def _folded(pairs: Mapping[str, Any]) -> dict[str, Any]:
    return {_key(k): v for k, v in pairs.items()}


def _masters(same_work: Mapping[str, str]) -> dict[str, str]:
    """Every duplicate row's surviving row, chains followed to their end."""
    given = {_key(k): _key(v) for k, v in same_work.items()}
    out = {}
    for start in given:
        seen, at = {start}, given[start]
        while at in given:
            if at in seen:
                raise ValueError(f"same_work names rows in a loop at {at}")
            seen.add(at)
            at = given[at]
        if at == start:
            raise ValueError(f"same_work names row {start} as its own duplicate")
        out[start] = at
    return out


def _duplicate_groups(rows: Mapping[str, _Row], same_work: Mapping[str, str],
                      distinct: Iterable[tuple[str, str]]) -> list[DuplicateGroup]:
    apart = {frozenset((_key(a), _key(b))) for a, b in distinct}
    # A row settled as the same work as another is still compared with the
    # rest: a third row may resemble only ITS title. The settled rows are not
    # held again for resembling each other.
    settled: dict[str, list[str]] = defaultdict(list)
    for key, master in same_work.items():
        settled[master].append(key)
    for master, keys in settled.items():
        apart.update(map(frozenset, combinations([master, *keys], 2)))
    families: dict[tuple[str, str], list[_Row]] = defaultdict(list)
    for row in rows.values():
        if not row.fault:
            families[row.family].append(row)
    groups: list[DuplicateGroup] = []
    for family, members in families.items():
        if len(members) > 1:
            groups.extend(_groups([(m.row_id, m.facts) for m in members],
                                  family[0] != "root", apart))
    return groups


def internal_duplicates(sheets: Mapping[str, Iterable[Mapping[str, Any]]], *,
                        same_work: Mapping[str, str] | None = None,
                        distinct: Iterable[tuple[str, str]] = ()) -> list[DuplicateGroup]:
    """The groups of rows in a set that may be one work (section 4).

    For a program that wants the groups settled before it starts;
    :func:`route` finds the same ones itself.
    """
    masters = _masters(same_work or {})
    return _duplicate_groups(_read_set(sheets, {}, masters), masters, distinct)


# --------------------------------------------------------------------------
# The routes
# --------------------------------------------------------------------------

def _unanswered(row: _Row) -> bool:
    """Its registration was sent, and whether it landed is not known."""
    return not row.eidr_id and (_TOKEN.fullmatch(row.assigned) is not None or (
        row.assigned == "ERROR" and row.notes.startswith(_LOST_ANSWER)))


def _closed(row: _Row, judged: Judgement | None) -> str:
    """Why the row's own cells hold it, or ''.

    A judgement does not open a row that ended in an error or whose answer
    was lost: the program clears the cells once the cause is dealt with, so
    that the same file cannot be read two ways.
    """
    cell = row.assigned
    if cell == "ERROR":
        if row.notes.startswith(_LOST_ANSWER):
            return ("its last registration's answer was lost and may have landed: look it up "
                    "before it is sent again")
        return f"it ended in an error: {row.notes or 'no note'}"
    if _TOKEN.fullmatch(cell):
        return "its registration is still pending (the cell holds a token)"
    if judged is not None and judged.verdict == UNDECIDED:
        return "its candidates are not decided yet"
    if cell in ("", "NO MATCH", "Candidates Found"):
        # NO MATCH alone does not clear a row: the audit looks for records
        # Match did not name, and the operator's rule counts on it.
        return f"Match answered {cell!r} and it is not judged yet" if cell and not judged else ""
    return f"its Assigned EIDR ID cell holds {cell!r}, which is not an EIDR ID"


# --------------------------------------------------------------------------
# What the registry would refuse (section 5, point 10)
# --------------------------------------------------------------------------

_TRUE = frozenset({"true", "t", "1", "yes", "y"})      # as bmr_map reads the cell


def _season_number(row: _Row) -> str | None:
    """The Season No. cell of a Season row; None for any other row."""
    return _text(row.cells.get("Season No.")) if row.facts.kind == "Season" else None


def _bad_number(row: _Row) -> str:
    """One such row makes the registry refuse the WHOLE batch unread, with the
    same message on every row of it, so it may never reach a workbook."""
    number = _season_number(row)
    if number and not (number.isascii() and number.isdigit() and int(number) >= 1):
        return f"the registry takes no Season No. {number}: it must be a whole number from 1"
    return ""


def _before(a: str, b: str) -> bool:
    """a is earlier than b at the precision both have; an unknown date is
    earlier than nothing."""
    shared = min(len(a), len(b))
    return bool(shared) and a[:shared] < b[:shared]


def _alike(title: Any) -> str:
    """Case and spacing are not told apart: whether the registry does is not
    known, and a row held too much costs less than a refusal nobody foresaw."""
    return " ".join(_text(title).split()).casefold()


def _refused_by_parent(row: _Row, parent: Mapping[str, Any]) -> str:
    """The reasons seen on 2027-01-01, on Sandbox 2 and in production. An
    Episode has been seen refused for one of them only, so it is asked no other."""
    if row.facts.kind not in ("Season", "Episode"):
        return ""
    starts, ends = row.facts.when, _iso(_text(row.cells.get("End Date")))
    opens = _iso(_text(parent.get("Release Date")))
    closes = _iso(_text(parent.get("End Date")))
    if row.facts.kind == "Episode":
        return (f"it is dated {starts}, after its parent's end date ({closes})"
                if _before(closes, starts) else "")
    if not starts:
        return "a Season needs a release date"
    if _before(starts, opens):
        return f"it begins {starts}, before its parent ({opens})"
    if _before(closes, starts):
        return f"it begins {starts}, after its parent's end date ({closes})"
    if _before(closes, ends):
        return f"it ends {ends}, after its parent's end date ({closes})"
    title = _alike(row.cells.get("Title"))
    if not title and _text(parent.get("Original Title Required")).casefold() in _TRUE:
        return "its parent requires an original title and the row has none"
    if title and title == _alike(parent.get("Title")):
        return ("its title is its parent's title: leave the title off, and the registry makes "
                "its standard one")
    return ""


def _counted(facts: _Facts) -> int | None:
    """The number of a dated Season; None when the order rule cannot use it."""
    if facts.kind != "Season" or not facts.when or len(facts.number) != 1:
        return None
    number = facts.number[0]
    return int(number) if number.isascii() and number.isdigit() else None


def _out_of_order(rows: Iterable[_Row]) -> dict[str, str]:
    """Seasons of one parent whose numbers and dates run in different orders.
    The registry takes the first of such a pair and refuses the second. Either
    a number or a date is wrong and nothing says which, so both are held."""
    families: dict[tuple[str, str], list[tuple[int, _Row]]] = defaultdict(list)
    for row in rows:
        number = _season_number(row)
        if number and row.facts.when and not _bad_number(row):
            families[row.family].append((int(number), row))
    found: dict[str, str] = {}
    for members in families.values():
        members.sort(key=lambda m: m[0])
        for i, (low, a) in enumerate(members):
            for high, b in members[i + 1:]:
                if low < high and _before(b.facts.when, a.facts.when):
                    why = (f"Season {high} ({b.facts.when}) begins before Season {low} "
                           f"({a.facts.when}): a number or a date is wrong")
                    found.setdefault(_key(a.row_id), why)
                    found.setdefault(_key(b.row_id), why)
    return found


class _Router:
    def __init__(self, rows: dict[str, _Row], registry: RegistryReader,
                 judgements: Mapping[str, Judgement],
                 last_match: Mapping[str, Collection[str]], created: Collection[str],
                 fresh_parents: Collection[str], masters: Mapping[str, str],
                 parent_rows: Mapping[str, Mapping[str, Any]]) -> None:
        self.rows, self.registry, self.judgements = rows, registry, judgements
        self.last_match, self.masters = last_match, masters
        self.created = {i.upper() for i in created}
        self.fresh = {i.upper() for i in fresh_parents}
        self.plan = Plan(cells={r.row_id: r.cells for r in rows.values()})
        self.grouped: dict[str, DuplicateGroup] = {}
        self.records: dict[str, _Facts] = {}
        # The set's own registered children: only a child whose ROW is here
        # was compared with the others by section 4, so only such a child
        # may leave its parent counted as empty (5.4).
        self.own = {r.eidr_id.upper() for r in rows.values()
                    if r.eidr_id and r.eidr_id.upper() in self.created}
        self.parent_rows = {i.upper(): r for i, r in parent_rows.items()}
        # A row settled as another row's duplicate is never a record of its
        # own. Nor does a row held for its own dates contradict the others: one
        # Season dated before its Series would hold all its siblings (1.5.0).
        self.disordered = _out_of_order(
            r for k, r in rows.items() if k not in masters
            and (r.eidr_id or not _refused_by_parent(r, self._parent_cells(r))))
        self.families: dict[tuple[str, str], list[_Row]] = defaultdict(list)
        for r in rows.values():
            if r.facts.kind == "Season":
                self.families[r.family].append(r)
        # Families with a row whose record may exist already without the set
        # knowing its ID (5.5). A root has no family: Match is its check.
        self.open = {r.family for r in rows.values() if _unanswered(r)} - {("root", "")}

    def decide(self, row: _Row) -> RoutedRow:
        """The row's route. Its parent row, if any, has been decided."""
        key = _key(row.row_id)

        def to(route: str, rule: str, reason: str, parent_id: str = "") -> RoutedRow:
            return RoutedRow(row.row_id, row.template, route, rule, reason, row.level,
                             row.eidr_id, parent_id)

        if master := self.masters.get(key):
            target = self.rows[master]
            return RoutedRow(row.row_id, row.template, DUPLICATE, "4a",
                             f"the same work as row {target.row_id}, which takes its IDs",
                             row.level, target.eidr_id)
        if row.eidr_id:
            return to(DONE, "", "it has its EIDR ID")
        if row.fault:
            return to(DEFERRED, "R5", row.fault)
        judged = self.judgements.get(key)
        if why := _closed(row, judged):
            return to(DEFERRED, "5.5" if row.notes.startswith(_LOST_ANSWER) else "", why)
        if group := self.grouped.get(key):
            others = ", ".join(i for i in group.row_ids if i != row.row_id)
            return to(DEFERRED, "R4", f"may be the same work as {others}")
        if why := _bad_number(row):
            return to(DEFERRED, "5.10", why)
        if row.parent is not None and not row.parent.eidr_id:
            above = self.plan.rows[row.parent.row_id]
            if above.route == DEFERRED:
                return to(DEFERRED, "R5", f"its parent {above.row_id} is deferred")
            return to(WAITING, "", f"its parent {above.row_id} has no EIDR ID yet")

        parent_id = row.parent.eidr_id if row.parent is not None else row.parent_cell_id
        foreign: list[Child] = []
        rule = "R1"
        try:
            if parent_id:
                rule = "R6"
                if parent_id.upper() not in self.fresh or row.notes.endswith(
                        (_ROUTE_AGAIN, _RUN_AGAIN)):
                    rule = "R2"
                    listed = self._children(parent_id)
                    foreign = [c for c in listed if c.eidr_id.upper() not in self.own]
            if foreign:
                rule = "R3"
            if not parent_id or foreign:
                if foreign and judged is None and row.family in self.open:
                    return to(DEFERRED, "5.5", f"its parent has a child {foreign[0].eidr_id} that "
                              "may be a row of this set still without an answer: get those "
                              "answers first (run BMRTool's output again)", parent_id)
                if judged is None:
                    return to(MATCH, rule, "its parent already has children in the registry"
                              if foreign else "it has no parent", parent_id)
                if why := (self._like_a_child(row, foreign, judged)
                           or self._renumbered(row, foreign, judged)):
                    return to(DEFERRED, rule, why, parent_id)
                if why := self._out_of_order_there(row, foreign):
                    return to(DEFERRED, "5.10", why, parent_id)
            if why := self._would_be_refused(row, parent_id):
                return to(DEFERRED, "5.10", why, parent_id)
            if why := self._id_in_use(row):
                return to(DEFERRED, "5.2", why, parent_id)
            if not parent_id or foreign:
                assert judged is not None
                answered = self.last_match.get(key)
                if answered is None:
                    return to(CHECK, rule, "confirmed missing; the last read-only Match is due",
                              parent_id)
                known = {i.upper() for i in judged.rejected}
                if new := [i for i in answered if i.upper() not in known]:
                    return to(DEFERRED, "5.3", "the last Match names a candidate nobody has "
                              f"rejected: {', '.join(new)}", parent_id)
                return to(FORCED, rule, "confirmed missing", parent_id)
        except RegistryUnreadable as exc:
            return to(DEFERRED, "5.1", f"the registry could not be read ({exc}); "
                      "route the set again", parent_id)
        return to(FORCED, rule, "its parent was just registered" if rule == "R6" else
                  "its parent has no children but this program's own", parent_id)

    def _children(self, parent_id: str) -> tuple[Child, ...]:
        key = parent_id.upper()
        if key not in self.plan.children:
            self.plan.children[key] = tuple(self.registry.children(parent_id))
        return self.plan.children[key]

    def _like_a_child(self, row: _Row, foreign: Iterable[Child], judged: Judgement) -> str:
        """R3: the same comparison as inside the set, against the registry's
        children. Match may miss a sibling whose title is only a number."""
        rejected = {i.upper() for i in judged.rejected}
        for child in foreign:
            if child.eidr_id.upper() in rejected:
                continue
            if why := _resemblance(row.facts, self._record(child, row), True):
                return f"may be the registry's {child.eidr_id}: {why}"
        return ""

    def _record(self, child: Child, row: _Row) -> _Facts:
        if child.eidr_id not in self.records:
            self.records[child.eidr_id] = _facts(
                self.registry.record_row(child.eidr_id), row.template)
        return self.records[child.eidr_id]

    def _renumbered(self, row: _Row, foreign: Iterable[Child], judged: Judgement) -> str:
        """R3, Seasons: the registry may have this one under another number.

        One source numbers by year (2019) where the registry counts (7), or
        the two start at different Seasons. Then the numbers differ, Match
        names no candidate, and the row looks missing. So every Season the
        registry has there must be known to be something else: another row of
        the set, by its EIDR ID or by number and year, or a candidate that was
        looked at and rejected.
        """
        if row.facts.kind != "Season":
            return ""
        others = [r for r in self.families[row.family] if r is not row]
        ids = {r.eidr_id.upper() for r in others if r.eidr_id}
        rejected = {i.upper() for i in judged.rejected}
        for child in foreign:
            if child.eidr_id.upper() in ids | rejected:
                continue
            there = self._record(child, row)
            # A row that is itself judged missing vouches for no record.
            if there.kind != "Season" or any(
                    self._has(r, there) for r in others
                    if (j := self.judgements.get(_key(r.row_id))) is None
                    or j.verdict != MISSING):
                continue
            return (f"the registry's Season {child.eidr_id} (number "
                    f"{'/'.join(there.number) or 'none'}, {there.when or 'no date'}) is no other "
                    "row of the set, so it may be this one under another number")
        return ""

    @staticmethod
    def _has(row: _Row, there: _Facts) -> bool:
        """The row's number is the record's, and the record's year lies in it."""
        first, last = row.facts.when[:4], _iso(_text(row.cells.get("End Date")))[:4]
        return bool(there.number and first and there.when) and row.facts.number == there.number \
            and first <= there.when[:4] <= max(first, last)

    def _out_of_order_there(self, row: _Row, foreign: Iterable[Child]) -> str:
        """5.10, the order rule against the Seasons the registry already has.
        With the registry's dates, also for a child that is a row of the set:
        its own dates are what the registry compares."""
        mine = _counted(row.facts)
        if mine is None:
            return ""
        for child in foreign:
            there = self._record(child, row)
            number = _counted(there)
            if number is None or number == mine:
                continue
            early, late = (there, row.facts) if number < mine else (row.facts, there)
            if _before(late.when, early.when):
                return (f"the registry's Season {number} ({there.when}, {child.eidr_id}) and this "
                        f"Season {mine} ({row.facts.when}) run in different orders by number and "
                        "by date")
        return ""

    def _parent_cells(self, row: _Row) -> Mapping[str, Any]:
        parent_id = row.parent.eidr_id if row.parent is not None else row.parent_cell_id
        given = self.parent_rows.get(parent_id.upper())
        return given if given is not None else row.parent.cells if row.parent is not None else {}

    def _would_be_refused(self, row: _Row, parent_id: str) -> str:
        """5.10, for a row about to be sent. Not for a row on its way to Match:
        its record may be in the registry already, under the dates it has."""
        given = self._parent_cells(row)
        if row.facts.kind == "Season" and not _text(given.get("Release Date")):
            self.plan.unchecked_parents.add(parent_id)
        return _refused_by_parent(row, given) or self.disordered.get(_key(row.row_id), "")

    def _id_in_use(self, row: _Row) -> str:
        """5.2. Also when the record was rejected as a match: one ID on two
        records is wrong whichever is right, so a person looks first."""
        for alt in row.facts.ids.values():
            if on := sorted(set(self.registry.with_alt_id(alt.domain, alt.value))):
                return f"its Alt ID {alt.value} ({alt.domain}) is already on {', '.join(on)}"
        return ""


def route(sheets: Mapping[str, Iterable[Mapping[str, Any]]], registry: RegistryReader, *,
          judgements: Mapping[str, Judgement] | None = None,
          last_match: Mapping[str, Collection[str]] | None = None,
          created: Collection[str] = (),
          fresh_parents: Collection[str] = (),
          same_work: Mapping[str, str] | None = None,
          distinct: Iterable[tuple[str, str]] = (),
          parent_rows: Mapping[str, Mapping[str, Any]] | None = None) -> Plan:
    """Put every row of a set on its route (``specs/bulk-registration.md``).

    Args:
        sheets: The whole set, ``{template key: rows}``, each row a mapping
            from header to value as ``bmr_io.read_sheet`` gives it. Rows that
            already have their EIDR ID stay in the set: the others are
            compared with them.
        registry: Who answers about the registry.
        judgements: Row ID -> what Match and the audit concluded.
        last_match: Row ID -> the candidates the read-only Match of the final
            CHECK sheet named (:func:`last_match_of`). Empty means it named
            none; a row that is not a key has not been through it.
        created: Every EIDR ID this program has registered (its journal).
        fresh_parents: EIDR IDs of parents registered by the run in progress,
            which need no read here. BMRTool still reads them before it sends.
        same_work: Row ID -> the row it is the same work as, once settled.
        distinct: Pairs of rows a person has found to be different works.
        parent_rows: EIDR ID -> that record as a sheet row, for the parents of
            Seasons and Episodes (5.10): Title, Release Date, End Date,
            Original Title Required.
            The mirror may answer, since a wrong answer costs a refusal and
            not a duplicate. Without it a parent's row in the set is used, and
            a parent whose date is unknown is named in
            :attr:`Plan.unchecked_parents`.

    Raises:
        ValueError: the set contradicts itself (a Row ID used twice, a
            judgement for a row that is not there, two EIDR IDs for one row).
    """
    masters = _masters(same_work or {})
    judged: dict[str, Judgement] = _folded(judgements or {})
    rows = _read_set(sheets, judged, masters)
    if lost := [m for m in masters.values() if m not in rows]:
        raise ValueError(f"same_work names rows that are not in the set: {lost[:5]}")
    router = _Router(rows, registry, judged, _folded(last_match or {}), created,
                     fresh_parents, masters, parent_rows or {})
    plan = router.plan
    plan.groups = _duplicate_groups(rows, masters, distinct)
    router.grouped = {_key(i): g for g in plan.groups for i in g.row_ids}
    decided: dict[str, RoutedRow] = plan.rows
    for row in sorted(rows.values(), key=lambda r: r.level):     # stable: parents first
        decided[row.row_id] = router.decide(row)
    plan.rows = {r.row_id: decided[r.row_id] for r in rows.values()}
    holders: dict[str, list[str]] = defaultdict(list)
    for row in rows.values():
        if row.eidr_id:
            holders[row.eidr_id.upper()].append(row.row_id)
    plan.same_record = {i: tuple(r) for i, r in holders.items() if len(r) > 1}
    return plan


# --------------------------------------------------------------------------
# Episodes that need no Match (section 3a)
# --------------------------------------------------------------------------

# Normalized titles that only number the Episode or stand in for a title. Two
# Episodes sharing one share nothing the number did not say already.
_NUMBERING_TITLE = re.compile(
    r"(?:episode|episodio|folge|aflevering|part|teil|avsnitt|afsnit|osa|chapter|kapitel|"
    r"capitulo|week|day|show)?[\d\W]*|tb[acd]|unknown|unnamed|untitled")
# One word beside the Episode's own number, in any language ('jakso 5', 'ep 5').
# It also catches 'First Love' as Episode 1, which costs that row a Match.
_WORD_AND_NUMBER = re.compile(r"[^\W\d]*\W*0*(\d+)\W*[^\W\d]*")


def _names_it(title: str, number: tuple[str, ...]) -> bool:
    """A normalized title that says more than which number the Episode has."""
    if len(title) <= 2 or _NUMBERING_TITLE.fullmatch(title):
        return False
    m = _WORD_AND_NUMBER.fullmatch(title)
    return not (m and (m.group(1),) == number)


def _is_named(row: Mapping[str, Any], number: tuple[str, ...]) -> bool:
    return _names_it(norm_title(_text(row.get("Title"))), number)


def known_episodes(rows: Iterable[Mapping[str, Any]],
                   records: Mapping[str, Mapping[str, Any]], *,
                   own_domains: Collection[str]) -> dict[str, Judgement]:
    """The Episodes of ONE Season that the registry has under the same number
    (section 3a), as judgements for :func:`route`.

    The operator, 2027-01-01: "The TVmaze Episodes can skip Match." The Season
    itself must have been settled by Match: this function cannot see that, and
    under a wrong Season every answer is wrong.

    Only MATCHED is ever said. A row left out is not missing; it goes to Match.

    Args:
        rows: EVERY Episode row of the Season, also those that have their EIDR
            ID: a number or a date is only evidence when one Episode has it.
        records: EIDR ID -> sheet row, for every live Episode of the Season
            (``bmr_map.row_from_record`` with ``system_titles="drop"``).
        own_domains: The domains of the source's own Episode IDs
            (``{"tvmaze.com/episodes"}``). A record that holds another ID of
            the source is another Episode of the source.
    """
    own = {domain_key(d) for d in own_domains}

    def read(cells: Mapping[str, Any]) -> tuple[_Facts, frozenset[str]]:
        # Whatever the relation: a Duplicate of the source is also taken.
        return _facts(cells, "episodic"), frozenset(
            a.value for a in _alt_ids(cells) if a.key[0] in own)

    ours = [(_text(r.get(ROW_ID_COLUMN)), r, *read(r)) for r in rows]
    theirs = [(i, r, *read(r)) for i, r in records.items()]
    numbers = [Counter(f.number for _i, _r, f, _ids in side) for side in (ours, theirs)]
    dates = [Counter(f.when for _i, _r, f, _ids in side) for side in (ours, theirs)]
    by_number = {f.number: (i, r, f, ids) for i, r, f, ids in theirs if f.number}
    holder = {v: i for i, _r, _f, ids in theirs for v in ids}

    by_title: dict[str, str] = {}
    by_date: dict[str, str] = {}
    conflicts = 0
    for row_id, cells, f, ids in ours:
        if f.number not in by_number or any(n[f.number] != 1 for n in numbers):
            continue
        eidr_id, record, g, held = by_number[f.number]
        if f.kind != "Episode" or g.kind != "Episode" or held - ids \
                or any(holder.get(v, eidr_id) != eidr_id for v in ids):
            continue
        if any(_names_it(t, f.number) for t in f.titles & g.titles):
            by_title[row_id] = eidr_id
        elif _is_named(cells, f.number) and _is_named(record, f.number):
            conflicts += 1
        elif len(f.when) == 10 and f.when == g.when and all(d[f.when] == 1 for d in dates):
            by_date[row_id] = eidr_id
    # Where the titles mostly disagree, the two sides number the Season
    # differently, and a date beside a number there is no second witness.
    found = by_title if conflicts > len(by_title) else {**by_title, **by_date}
    assigned = {_text(r.get(ROW_ID_COLUMN)) for r in (c for _i, c, _f, _a in ours)
                if _text(r.get(ASSIGNED_ID_COLUMN))}
    return {i: Judgement(MATCHED, e) for i, e in found.items() if i not in assigned}


# --------------------------------------------------------------------------
# The workbooks
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Workbook:
    """One workbook written, for one BMRTool run."""

    path: str
    route: str
    level: int
    template: str
    row_ids: tuple[str, ...]
    report: WriteReport


def _out_cells(plan: Plan, row: RoutedRow) -> dict[str, Any]:
    cells = dict(plan.cells[row.row_id])
    cells[ASSIGNED_ID_COLUMN] = row.eidr_id or None
    cells[NOTES_COLUMN] = None
    if row.parent_id:
        cells[PARENT_COLUMN] = row.parent_id
    return cells


def _listed_children(plan: Plan, parent_id: str, parent_rows: Mapping[str, str]
                     ) -> list[dict[str, Any]]:
    """Rows that name the parent's known children, each with its EIDR ID.

    BMRTool stops a forced group when the registry lists a child whose ID is
    not in the workbook's Assigned cells (R-CREATE-11). Listing the ones this
    plan has already weighed turns that into the test that is wanted: has a
    child appeared SINCE? A row with an EIDR ID is never sent.
    """
    return [{ROW_ID_COLUMN: parent_rows.get(c.eidr_id.upper(), KNOWN_CHILD_PREFIX + c.eidr_id),
             PARENT_COLUMN: parent_id, "Referent Type": c.referent_type or None,
             "Title": c.title or None, ASSIGNED_ID_COLUMN: c.eidr_id}
            for c in plan.children.get(parent_id.upper(), ())]


def write_workbooks(plan: Plan, out_dir: str, templates: Mapping[str, str], *,
                    extra_columns: Sequence[str] = (),
                    limit: int = BMR_ROW_LIMIT) -> list[Workbook]:
    """Write the plan's MATCH, CHECK and FORCED rows, each route in a folder
    of its own under ``out_dir`` (``match``, ``check``, ``forced``).

    One workbook holds one route, one level and one template. The children of
    one parent stay together, because BMRTool tests a parent against one
    workbook. Only a FORCED workbook carries the mark that lets BMRTool run
    it with forced accept. ``templates`` is ``{template key: path of the
    blank Template-22 file}``; a value with no column on the sheet is refused
    unless ``extra_columns`` names it.

    Raises FileExistsError when a route's folder already holds files: a stale
    FORCED workbook beside new ones would be sent with them. Raises ValueError
    when a template carries the mark itself.
    """
    jobs: dict[tuple[str, int, str], list[RoutedRow]] = defaultdict(list)
    for row in plan.on(*_WRITTEN):
        jobs[row.route, row.level, row.template].append(row)
    for template in sorted({job[2] for job in jobs}):
        if _is_marked(templates[template]):
            # Every workbook made from it would be allowed a forced run.
            raise ValueError(f"{templates[template]} is itself marked {ROUTE_PROPERTY}")
    for name in {route_name for route_name, _level, _template in jobs}:
        folder = os.path.join(out_dir, name.lower())
        if os.path.isdir(folder) and os.listdir(folder):
            raise FileExistsError(f"{folder} already holds files")
        os.makedirs(folder, exist_ok=True)
    holders = {r.eidr_id.upper(): r.row_id for r in plan.on(DONE)}
    out: list[Workbook] = []
    for (name, level, template), rows in sorted(jobs.items()):
        families: dict[str, list[RoutedRow]] = defaultdict(list)
        for row in rows:
            families[row.parent_id.upper() or row.row_id].append(row)
        ordered: list[tuple[bool, dict[str, Any]]] = []
        for members in families.values():
            listed = _listed_children(plan, members[0].parent_id, holders) \
                if name == FORCED and members[0].parent_id else []
            cells = [*listed, *(_out_cells(plan, m) for m in members)]
            ordered += [(n == 0, c) for n, c in enumerate(cells)]
        for n, chunk in enumerate(chunk_rows(ordered, limit=limit,
                                             starts_tree=lambda item: item[0]), 1):
            path = os.path.join(out_dir, name.lower(),
                                f"{name.lower()}_L{level}_{template}_{n:03d}.xlsx")
            report = write_sheet(templates[template], TEMPLATES[template].sheet,
                                 [c for _first, c in chunk], path,
                                 extra_columns=extra_columns, strict=True)
            if name == FORCED:
                _mark_forced(path)
            sent = tuple(_text(c[ROW_ID_COLUMN]) for _first, c in chunk
                         if not c.get(ASSIGNED_ID_COLUMN))
            out.append(Workbook(path, name, level, template, sent, report))
    return out


_CUSTOM_PART = "docProps/custom.xml"
_CUSTOM_NS = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
_VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
_CUSTOM_REL = ("http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
               "custom-properties")
_CUSTOM_TYPE = "application/vnd.openxmlformats-officedocument.custom-properties+xml"


def _is_marked(path: str) -> bool:
    with zipfile.ZipFile(path) as z:
        return _CUSTOM_PART in z.namelist() and \
            ROUTE_PROPERTY.casefold() in z.read(_CUSTOM_PART).decode("utf-8", "replace").casefold()


def _mark_forced(path: str) -> None:
    """Add the text property ``EIDR-Route = FORCED`` to a finished workbook.

    In the file itself and not through openpyxl: loading and saving would
    drop what ``write_sheet`` carried over from the template. Some templates
    ship with a custom property of their own, which is kept.
    """
    with zipfile.ZipFile(path) as z:
        parts = [(i, z.read(i.filename)) for i in z.infolist()]
    names = {i.filename for i, _data in parts}
    custom = next((d for i, d in parts if i.filename == _CUSTOM_PART),
                  f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                  f'<Properties xmlns="{_CUSTOM_NS}"></Properties>'.encode())
    # Excel numbers the properties from 2.
    pid = max((int(n) for n in re.findall(rb'\bpid="(\d+)"', custom)), default=1) + 1
    # The element declares its own namespaces, so it is right whatever
    # prefixes the template's part uses.
    mark = (f'<property xmlns="{_CUSTOM_NS}" xmlns:vt="{_VT_NS}" '
            f'fmtid="{{D5CDD505-2E9C-101B-9397-08002B2CF9AE}}" pid="{pid}" '
            f'name="{ROUTE_PROPERTY}"><vt:lpwstr>{FORCED}</vt:lpwstr></property>').encode()
    end = custom.rindex(b"</")
    custom = custom[:end] + mark + custom[end:]

    def edited(name: str, data: bytes) -> bytes:
        if _CUSTOM_PART in names:
            return custom if name == _CUSTOM_PART else data
        if name == "[Content_Types].xml":
            return data.replace(b"</Types>", f'<Override PartName="/{_CUSTOM_PART}" '
                                f'ContentType="{_CUSTOM_TYPE}"/></Types>'.encode())
        if name == "_rels/.rels":
            return data.replace(b"</Relationships>", f'<Relationship Id="rIdEidrRoute" '
                                f'Type="{_CUSTOM_REL}" Target="{_CUSTOM_PART}"/>'
                                f'</Relationships>'.encode())
        return data

    fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=os.path.dirname(os.path.abspath(path)))
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for info, data in parts:
                z.writestr(info, edited(info.filename, data))
            if _CUSTOM_PART not in names:
                z.writestr(_CUSTOM_PART, custom)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def last_match_of(rows: Iterable[Mapping[str, Any]]) -> dict[str, list[str]]:
    """``last_match`` for :func:`route`, read from the output workbooks of the
    read-only Match of the CHECK sheets.

    A row Match did not answer (an error, a row it did not reach) is left
    out, never given an empty list: an empty list says the registry was asked
    and named nobody, and sends the row.
    """
    out: dict[str, list[str]] = {}
    for row in rows:
        row_id, cell = _text(row.get(ROW_ID_COLUMN)), _text(row.get(ASSIGNED_ID_COLUMN))
        if not row_id:
            continue
        if cell == "NO MATCH":
            out[row_id] = []
        elif is_valid_eidr_id(cell):
            out[row_id] = [cell]
        elif cell == "Candidates Found" and (
                named := find_content_ids(_text(row.get(NOTES_COLUMN)))):
            out[row_id] = named
    return out


# --------------------------------------------------------------------------
# Rows that are one work (section 4a)
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class CombinedIds:
    """What one record takes from the rows that are the same work.

    ``masters`` are the source's own IDs that identify the record, one per own
    domain at most. ``add`` are the Alt IDs to add, with their relations.
    ``questions`` are for a person, and nothing they name is in ``add``.
    """

    masters: tuple[SourceId, ...]
    add: tuple[SourceId, ...]
    questions: tuple[str, ...]


def combine_ids(rows: Sequence[Mapping[str, Any]], own_domains: Collection[str], *,
                on_record: Iterable[SourceId] = ()) -> CombinedIds:
    """The Alt IDs one record takes from rows that are the same work.

    Operator, 2026-12-30: "One of the [source's] IDs is the master, all others are
    flagged Duplicate ... Any other alt IDs associated with the duplicate
    records are also carried forward to the target EIDR ID." And 2026-12-22:
    "the record's original Alt ID must have the Relation IsSameAs", with
    ``Duplicate`` for the IDs "from other records".

    A source can have several ID domains of its own (a title's and a file's).
    The IDs of ONE row are then the master together, one per domain: none of
    them came from another record, so none may become ``Duplicate``.

    Args:
        rows: The rows, the surviving (or registered, or first matched) one
            first: its IDs are the master when the record has none.
        own_domains: The domains of the source's OWN IDs
            (``{"tvmaze.com/episodes"}``). Only their IDs become ``Duplicate``.
        on_record: The Alt IDs the record already has.
    """
    own = {domain_key(d) for d in own_domains}
    several = {domain_key(d) for d in multi_form_domains()}
    have = list(on_record)
    held = {a.key for a in have}
    identity: dict[str, str] = {}       # domain -> the identity value it has
    masters: dict[str, SourceId] = {}   # own domain -> its master
    questions = []
    for alt in have:
        if is_identity_relation(alt.relation):
            domain = alt.key[0]
            identity.setdefault(domain, alt.value)
            if domain in own and masters.setdefault(domain, alt).value != alt.value:
                questions.append(f"the record already has two {alt.domain} IDs as its "
                                 f"identity: {masters[domain].value}, {alt.value}")

    # The master row: the one the record's own IDs came from, else the first
    # that has any. When the record's ID is in none of the rows, every row is
    # another record's, and there is no master row.
    row_ids = [_alt_ids(row) for row in rows]
    on_master = {a.key for a in masters.values()}
    for alts in row_ids:
        mine = [a for a in alts if a.key[0] in own and is_identity_relation(a.relation)]
        if mine and (not on_master or any(a.key in on_master for a in mine)):
            asked = set()
            for alt in mine:
                domain = alt.key[0]
                if domain in masters or domain in asked:
                    continue
                if alt.key in held:
                    # On the record, but not as its identity. Adding cannot
                    # change a relation, so the record would silently stay
                    # without a master here; a person decides.
                    asked.add(domain)
                    relation = next(a.relation for a in have if a.key == alt.key)
                    questions.append(f"{alt.value} ({alt.domain}) should identify the record, "
                                     f"which holds it as {relation}")
                else:
                    masters[domain] = alt._replace(relation="IsSameAs")
            break
    master_keys = {a.key for a in masters.values()}

    add: list[SourceId] = []
    for alt in (a for alts in row_ids for a in alts):
        domain = alt.key[0]
        if alt.key in held:
            continue
        if is_identity_relation(alt.relation):
            if domain in own:
                alt = alt._replace(
                    relation="IsSameAs" if alt.key in master_keys else "Duplicate")
            elif identity.get(domain, alt.value) != alt.value and domain not in several:
                # Two IMDb IDs can mean the rows are not one work.
                questions.append(f"a second {alt.domain} ID: {alt.value} beside "
                                 f"{identity[domain]}")
                continue
            else:
                identity.setdefault(domain, alt.value)
        held.add(alt.key)
        add.append(alt)
    return CombinedIds(tuple(masters.values()), tuple(add), tuple(questions))
