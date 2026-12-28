"""Merge a supplied record into the current registry record (S3, merge-rules 1.4.0).

``merge(current, supplied)`` compares the record a sheet row (or any other
source) supplies with the record the registry holds, applies the rule table
of ``specs/merge-rules.md`` and returns a ``ChangeReport``: ``changed`` False
means the caller submits nothing; True means ``merged_xml`` is the Modify to
submit, with every edit listed in ``changes``. It replaces the .NET BMR
tool's Merge mode (``CompareEidrRecord.cs``), whose rules it carries in the
.NET order with the operator's revisions applied; the spec governs where the
two differ, and the docstrings below name each place the .NET source was read
to settle a reading the spec leaves open.

**Pure.** No I/O, SDK, registry or mirror: the caller fetches the current
record and hands over its XML. Stdlib only (``xml.etree`` through the modules
it builds on), so it vendors: the closure is ``["merge", "bmr_map",
"bmr_io", "inheritance", "ids", "ordering", "mddf_json", "altidtool_io",
"normalize", "codes"]`` (tests/test_vendor.py syncs exactly that). Since
2026-11-29 the rule-6 exemption list ships inside ``altidtool_io``, so a
vendored copy reads ``altidtool_io.multi_form_domains()`` like an install
does; ``MergeOptions.multi_form_domains`` remains for a caller that wants
to pass its own set (or vendors from a pin older than the move).

**How.** Both sides are read into the standard record shape
(``bmr_map.record_from_xml``), the rules edit a copy of the current record's
``SelfDefinedMetadata`` (the modification base), and ``bmr_map.record_to_xml``
writes the result. Every element therefore lands in the EIDR 2.7.0 schema's
content-model order by construction (``mddf_json.json_to_xml``), never at a
hand-chosen position: the .NET tool's insertion was ``// TODO: ensure
location correct`` throughout (merge-rules section 6). Per-family caps are the
schema's ``maxOccurs`` read from the bundled ``common.xsd``, never the .NET
hardcoded caps; named Alt ID types, their value patterns and the relation
vocabulary are read from the same schema.

**Replace-class rules** (2, 4 to 7 and the post-process title swap
``post.1``) run only with ``MergeOptions(replace=True)`` (MergeTool
``--replace``). Held in 1.0.0, they shipped in 1.1.0 on the operator's
ruling of 2026-11-28 ("Ship fixed"), with the .NET defects that held them
fixed: AddTitleClass (rule ``1a``, add-only) tested an attribute as an
element and never compared the titles; the title swap copied only the
alternate's TEXT into the main title (which kept its ``lang``) and keyed on
Country of Origin, where the operator chose OriginalLanguage.
SetStructuralType is RETIRED: it had no condition on the supplied record at
all, and ``pre.7`` already makes Abstraction every record a rule can
determine to be one.

**Inherited values** (operator, 2026-12-06, OC-20, merge-rules 1.2.0,
replacing "inherited counts as present" of 2026-10-02 for the fill
decision): for an inheritable field the record does not hold itself, a row
value identical to the inherited one is not added, so the record keeps
inheriting; a differing one is added as the record's own (_inherit_gate).
A differing length is added only under OC-19's guard: a row length that is
a multiple of 10 minutes never overrides an inherited length (merge-rules
1.3.0, operator D67 "(a)", 2026-12-09).
The title swap still reads an inherited OriginalLanguage. Pass the
registry's ``FullMetadata`` (in the same document as the
``SelfDefinedMetadata``, as an API Shim message carries both, or as
``full=``). It is read for comparison only: nothing from it is written
unless the row supplies it too. Without it, a record with a parent whose own
field is absent is skipped with a reason rather than guessed at.

**The base record** is the modification base (OC-22): the registry's own
editable form of the record, which python-tools fetches with GetModBaseTool,
not a resolve of the self-defined view.

**What the base holds is kept** (operator, 2026-12-13, merge-rules 1.4.0):
the base is read with ``record_from_xml(..., language_type=True)``, so a
deprecated language Type stays on its (code, mode) entry and an Associated
Org keeps its SortName; a supplied Type is never written (_read_current,
_read_supplied).
"""
from __future__ import annotations

import copy
import hashlib
import json
import re

# Stdlib ElementTree on purpose, not defusedxml (Full Code Review 2026-12-02,
# bandit B314/B405). The trust boundary: the XML parsed here is registry XML
# from EIDR's own registry and the operator's supplied record
# (_read_supplied).
# ElementTree resolves no external entities, and expat 2.4.1 and later bound
# entity expansion. Revisit with defusedxml at bmr_map's record readers if
# third-party XML ever comes in.
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from functools import cache, lru_cache
from typing import Any, NamedTuple

from eidr_core.altidtool_io import (
    AltId,
    AltIdRow,
    apply_altid_corrections,
    emission_problem,
    format_line,
    is_audited,
    is_single_form,
    kind_key,
    multi_form_domains,
    offered_once,
    same_relation,
    value_uri_problem,
)
from eidr_core.bmr_map import record_from_xml, record_to_xml
from eidr_core.inheritance import is_absent
from eidr_core.mddf_json import eidr_schema
from eidr_core.normalize import ascii_fold, parse_minutes

__all__ = ["SPEC_VERSION", "FUZZY_THRESHOLD", "FUZZY_THRESHOLD_ORG", "RULES", "HELD_RULES",
           "FIELD_KEYS", "MergeOptions", "Change", "Conflict", "Skip", "ChangeReport",
           "merge", "spec_values_digest"]

# The merge-rules.md version this engine implements. eidr-core assigns it;
# a rule, knob or field-key change is a version bump with a new values pin
# (tests/merge_rules_values_pin.json), exactly as compare-spec is versioned.
SPEC_VERSION = "1.4.0"

# The .NET constants, carried verbatim (CompareEidrRecord.cs lines 12-14).
# Reviewable knobs, NOT rulings (merge-rules section 2): "different" means a
# Levenshtein distance ABOVE the threshold between the normalised strings.
FUZZY_THRESHOLD = 4
FUZZY_THRESHOLD_ORG = 6   # org names, so "Company" and "Co" still match

# (id, .NET name, class) in the order the rules run. "pre.N" are the
# pre-process steps (section 3.2) on the fetched record; "skip" rules never
# edit and only report when the supplied record carries the field; "replace"
# rules run only under MergeOptions(replace=True); "post.N" runs last, on the
# merged record (section 3.4).
RULES: tuple[tuple[str, str, str], ...] = (
    ("pre.1", "RemoveRepeatingTitles", "pre"),
    ("pre.2", "RemoveRepeatingDirectors", "pre"),
    ("pre.3", "RemoveRepeatingActors", "pre"),
    ("pre.4", "RemoveRepeatingAssOrgPartyIDs", "pre"),
    ("pre.5", "RemoveRepeatingMetadataAuthorityPartyIDs", "pre"),
    ("pre.6", "CleanCountryOfOrigin", "pre"),
    ("pre.7", "CleanStructuralType", "pre"),
    ("1", "ReplaceTitleLanguage", "add"),
    ("1a", "AddTitleClass", "add"),
    ("2", "ReplaceMode", "replace"),
    ("3", "AddMissingTitle", "add"),
    ("4", "ReplaceReleaseYear1", "replace"),
    ("5", "ReplaceReleaseYear2", "replace"),
    ("6", "ReplaceReleaseDate", "replace"),
    ("7", "ReplaceCountryOfOrigin", "replace"),
    ("8", "AddMissingCountryOfOrigin", "add"),
    ("9", "AddMissingOriginalLanguage", "add"),
    ("10", "AddMissingVersionLanguage", "add"),
    ("11", "AddMissingAssociatedOrg", "add"),
    ("12", "AddMissingDirector", "add"),
    ("13", "AddMissingActor", "add"),
    ("14", "SetPublicationStatus", "skip"),
    ("15", "ReplaceApproxLength", "add"),
    ("16", "AddMissingDescription", "add"),
    ("17", "AddMissingRegistrantExtra", "add"),
    ("18a", "AddMissingMetadataAuthority", "add"),
    ("18", "AddMissingAlternateID", "add"),
    ("19", "AddMissingSeriesInfo", "skip"),
    ("20", "AddMissingSeriesClass", "add"),
    ("21", "AddMissingEndDate", "add"),
    ("22", "AddMissingSeasonNumber", "add"),
    ("23", "AddMissingSeasonClasses", "add"),
    ("24", "AddMissingEpisodeClasses", "add"),
    ("25", "AddMissingDistributionNumber", "add"),
    ("26", "AddMissingHouseNumber", "add"),
    ("27", "AddMissingAlternateNumbers", "add"),
    ("28", "AddMissingTimeSlot", "add"),
    # The .NET name is kept for traceability; the signal is OriginalLanguage,
    # not Country of Origin (operator, 2026-11-28).
    ("post.1", "CorrectMismatchedTitleLanguageCountryOfOrigin", "replace"),
)

# Section 5: rules held for review. Empty since 1.1.0 (operator, 2026-11-28):
# every item held in 1.0.0 shipped fixed, except SetStructuralType, which is
# retired (section 5). Kept, and pinned by spec_values_digest, so a rule held
# in future is declared here rather than quietly left out of RULES.
HELD_RULES: tuple[tuple[str, str], ...] = ()

# The field key of every Change / Conflict / Skip (merge-rules section 5.1,
# ruled 2026-11-26: eidr-wikidata's proposal). Stable across sheet and record,
# so the two-phase contribution ledger keys on (field, value) without
# re-deriving anything; Alt IDs use the ledger's own convention. ``<x>`` is
# lowercased. The normalised value (``Change.value``) is the value
# ``str.strip().lower()``, the ledger's ``value_norm``.
FIELD_KEYS: dict[str, str] = {
    "title:primary": "the main title (ResourceName); value = its text",
    "title:alternate": "an alternate title (AlternateResourceName); value = its text",
    "title_language:primary": "the main title's lang; old/new = the codes, value = its text",
    "title_language:alternate": "an alternate's lang; old/new = the codes, value = its text",
    "title_class:primary": "the main title's titleClass (rule 1a, post.1); value = its text",
    "title_class:alternate": "an alternate's titleClass (rule 1a, post.1); value = its text",
    "structural_type": "StructuralType",
    "referent_type": "ReferentType",
    "mode": "Mode (rule 2)",
    "release_date": "ReleaseDate (rules 4 to 6)",
    "status": "Status (rule 14 only reports)",
    "country_of_origin": "one CountryOfOrigin code",
    "original_language": "one OriginalLanguage; value = code, or code|mode when a mode is set",
    "version_language": "one VersionLanguage; value as original_language",
    "associated_org:<role>": "one AssociatedOrg of that role; value = its party ID, else its name",
    "director": "one Credits/Director; value = its DisplayName",
    "actor": "one Credits/Actor; value = its DisplayName",
    "approximate_length": "ApproximateLength",
    "description:<lang>": "Description with its lang attribute; value = its text",
    "registrant_extra:<key>": "one key:value pair of RegistrantExtra; value = the pair's value",
    "metadata_authority": "one Administrators/MetadataAuthority party ID",
    "alt_id:<type>|<domain>": "one AlternateID of that Kind (domain empty for a named type); "
                              "value = the Alt ID value",
    "series_info": "SeriesInfo flags (rule 19 only reports)",
    "series_class": "SeriesInfo/SeriesClass",
    "end_date": "SeriesInfo/EndDate",
    "season_number": "SeasonInfo/SequenceNumber",
    "season_class": "one SeasonInfo/SeasonClass",
    "episode_class": "one EpisodeInfo/EpisodeClass",
    "distribution_number:<domain>": "SequenceInfo/DistributionNumber",
    "house_sequence:<domain>": "SequenceInfo/HouseSequence",
    "alternate_number:<domain>": "one SequenceInfo/AlternateNumber",
    "time_slot": "EpisodeInfo/TimeSlot",
}

_EIDR = "{http://www.eidr.org/schema}"
_MD = "{http://www.movielabs.com/schema/md/v2.8/md}"
_XS = "{http://www.w3.org/2001/XMLSchema}"


# --------------------------------------------------------------------------
# The report
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class MergeOptions:
    """How to merge.

    ``replace`` also runs the replace-class rules 2, 4, 5, 6, 7 and the
    post-process title swap ``post.1`` (MergeTool ``--replace``; shipped in
    merge-rules 1.1.0, before which True raised). ``altids_only`` runs rule
    18 alone (BMRtoAltID's standard mode; no pre-process either, so nothing
    but Alt IDs can change) and wins over ``replace``. ``multi_form_domains`` is rule 18.5's
    exempt Kinds; None reads ``altidtool_io.multi_form_domains()``, which a
    vendored copy can do since 2026-11-29 (the list moved into
    ``altidtool_io``); a copy synced from an older pin must pass the set.
    """

    replace: bool = False
    altids_only: bool = False
    multi_form_domains: frozenset[str] | None = None


class Change(NamedTuple):
    """One edit made to the modification base. ``field`` is a ``FIELD_KEYS``
    key, ``action`` is ``add``, ``replace`` or ``remove``, ``old``/``new`` the
    element's value before and after (None where there is none), ``value`` the
    normalised value the ledger keys on."""

    rule: str
    field: str
    action: str
    old: str | None
    new: str | None
    value: str


class Conflict(NamedTuple):
    """A supplied value withheld because it contradicts the record or itself;
    never written. ``code`` is C5's vocabulary where C5 has the case
    (``ALT_ID_RELATION_CONFLICT``, ``SAME_KIND_CONFLICT``, and every class
    of ``altidtool_io.emission_problem``: ``MISSING_ALT_ID_TYPE``,
    ``ALT_ID_SYSTEM_ASSIGNED``, ``ALT_ID_INVALID_RELATION``,
    ``NON_ASCII_VALUE``), else ``ALT_ID_*``."""

    rule: str
    field: str
    code: str
    detail: str


class Skip(NamedTuple):
    """A supplied value a rule declined, with the reason (e.g. a similar title
    is present, a schema maximum is reached, a Pro flag)."""

    rule: str
    field: str
    reason: str


@dataclass(frozen=True)
class ChangeReport:
    """What ``merge`` did. A contract from v1 (ruled 2026-09-23): MergeTool's
    ``-f json`` output and eidr-wikidata's ledger read it (``as_dict``).

    ``altid_lines`` holds one AltIDTool line per Alt ID rule 18 added,
    composed by ``altidtool_io.format_line`` (rule 18.6; the ``--altids-only``
    report), and is empty when the current record carries no ID.
    """

    changed: bool
    merged_xml: str | None
    changes: tuple[Change, ...] = ()
    conflicts: tuple[Conflict, ...] = ()
    skipped: tuple[Skip, ...] = ()
    altid_lines: tuple[str, ...] = ()
    spec_version: str = SPEC_VERSION

    def as_dict(self) -> dict[str, Any]:
        """The report as plain JSON-ready data (named fields, not tuples)."""
        return {"spec_version": self.spec_version, "changed": self.changed,
                "merged_xml": self.merged_xml,
                "changes": [c._asdict() for c in self.changes],
                "conflicts": [c._asdict() for c in self.conflicts],
                "skipped": [s._asdict() for s in self.skipped],
                "altid_lines": list(self.altid_lines)}


def spec_values_digest() -> str:
    """sha256 of the values merge-rules pins per version: the two knobs, the
    rule order, the held list and the field-key families. tests/
    merge_rules_values_pin.json holds one digest per ``SPEC_VERSION``, so a
    knob or rule change without a version bump fails the suite."""
    values = {"FUZZY_THRESHOLD": FUZZY_THRESHOLD, "FUZZY_THRESHOLD_ORG": FUZZY_THRESHOLD_ORG,
              "RULES": [list(r) for r in RULES], "HELD_RULES": [list(r) for r in HELD_RULES],
              "FIELD_KEYS": sorted(FIELD_KEYS)}
    blob = json.dumps(values, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


# --------------------------------------------------------------------------
# Comparison classes (section 2)
# --------------------------------------------------------------------------

# CompareString.Compare's punctuation table (StringPunctuation.cs), verbatim
# and in its order: "&" reads "and", dashes become spaces, the rest go.
_PUNCT: tuple[tuple[str, str], ...] = (
    ("&", "and"), ("-", " "), ("‒", " "), ("—", " "), ("～", " "),
    *((c, "") for c in ".。·•…‥,，،、:：;；?"
                       "¿？!¡！\"'‘’“”「」"
                       "﹁﹂『』[]{}()（）【】［］"
                       "«»《》<>/⁄\\|〽"),
)
_SPACES = re.compile(r"\s+")


def _norm(s: object) -> str:
    """The .NET comparison form: diacritics folded (normalize.ascii_fold, the
    portfolio's fold, standing in for the .NET ascii-fold.txt table),
    punctuation per the table above, whitespace collapsed, upper-cased."""
    text = ascii_fold(str(s or ""))
    for a, b in _PUNCT:
        text = text.replace(a, b)
    return _SPACES.sub(" ", text).strip().upper()


def _lev(a: str, b: str) -> int:
    """Levenshtein distance (the .NET LevenshteinDistance2, plain DP)."""
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _distance(a: object, b: object) -> int:
    return _lev(_norm(a), _norm(b))


def _within(a: object, b: object, k: int) -> bool:
    """``_distance(a, b) <= k``, without the DP when the lengths alone settle
    it: a Levenshtein distance is never less than the length difference, so
    strings further apart in length than ``k`` cannot be within it (FCR
    BP-05). Same answer as the comparison in every case; only callers that
    test a threshold use it. Rule 3 keeps ``_distance``, because it tells an
    exact match (silent) from a near one (reported)."""
    na, nb = _norm(a), _norm(b)
    if abs(len(na) - len(nb)) > k:
        return False
    return _lev(na, nb) <= k


def _same(a: object, b: object) -> bool:
    """normalized-exact (countries, languages, org IDs, roles)."""
    return _norm(a) == _norm(b)


def _cf(v: object) -> str:
    """exact class: equal after case-fold (controlled vocabularies)."""
    return str(v or "").strip().casefold()


def _low(v: object) -> str:
    """The ledger's value_norm."""
    return str(v or "").strip().lower()


def _strip_nickname(name: str) -> str:
    # CompareEidrRecord.cond_NotDisplayNameFuzzyMatch: the first quoted span
    # is the nickname. An unclosed quote drops only the quote mark (the .NET
    # Substring(-1 + 1) appended the whole name again).
    i = name.find('"')
    if i < 0:
        return name
    j = name.find('"', i + 1)
    return name[:i] + (name[j + 1:] if j >= 0 else name[i + 1:])


def _names_differ(a: str, b: str) -> bool:
    """Director/actor display names, nickname-in-quotes tolerant (the .NET
    three-step test): the full names, then without the quoted nickname, then
    from the first quote on."""
    if _within(a, b, FUZZY_THRESHOLD):
        return False
    if '"' not in a and '"' not in b:
        return True
    if _within(_strip_nickname(a), _strip_nickname(b), FUZZY_THRESHOLD):
        return False
    tail_a = a.split('"', 1)[1] if '"' in a else a
    tail_b = b.split('"', 1)[1] if '"' in b else b
    return not _within(tail_a, tail_b, FUZZY_THRESHOLD)


def _as_list(v: Any) -> list[Any]:
    if is_absent(v):
        return []
    return list(v) if isinstance(v, list) else [v]


# --------------------------------------------------------------------------
# Schema facts (common.xsd, bundled with mddf_json)
# --------------------------------------------------------------------------

_PATHS = {"base": ("SelfDefinedMetadata", "BaseObjectData"),
          "credits": ("SelfDefinedMetadata", "BaseObjectData", "Credits"),
          "admins": ("SelfDefinedMetadata", "BaseObjectData", "Administrators"),
          "series": ("SelfDefinedMetadata", "ExtraObjectMetadata", "SeriesInfo"),
          "season": ("SelfDefinedMetadata", "ExtraObjectMetadata", "SeasonInfo"),
          "episode": ("SelfDefinedMetadata", "ExtraObjectMetadata", "EpisodeInfo"),
          "sequence": ("SelfDefinedMetadata", "ExtraObjectMetadata", "EpisodeInfo",
                       "SequenceInfo")}


@cache
def _cap(parent: str, child: str) -> float:
    """maxOccurs of ``child`` under ``parent`` in the self-defined schema
    (merge-rules section 2: SCHEMA_MAX from common.xsd, never the .NET caps).
    ``inf`` for unbounded."""
    sch = eidr_schema()
    path = _PATHS[parent]
    typ = sch.element_type(_EIDR + path[0])
    for name in path[1:]:
        typ = sch.content(typ).by_local(name)[0].type
    hits = sch.content(typ).by_local(child)
    if not hits:
        raise RuntimeError(f"the bundled schema has no {child} under {'/'.join(path)}")
    return hits[0].max


def _restriction(type_name: str) -> tuple[list[str], int | None]:
    hit = eidr_schema().types.get(_EIDR + type_name)
    if hit is None:
        return [], None
    node = hit[0]
    pats = [p.get("value", "") for p in node.iter(_XS + "pattern")]
    lengths = [int(m.get("value", "0")) for m in node.iter(_XS + "maxLength")]
    return pats, (min(lengths) if lengths else None)


def _enumeration(type_name: str) -> frozenset[str]:
    # The schema set's own reader (0.94.0), not a walk of the type node: one
    # reading of the facet for every program (FCR x2jA-02).
    try:
        return frozenset(eidr_schema().enumeration(_EIDR + type_name))
    except KeyError:
        raise RuntimeError(f"{type_name} is not in the bundled EIDR schema") from None


@lru_cache(maxsize=1)
def _alt_id_schema() -> tuple[frozenset[str], dict[str, tuple[list[re.Pattern[str]], int | None]],
                              int | None, list[re.Pattern[str]]]:
    """Alt ID facts from the schema (section 6: never a hardcoded type list):
    the type names, each named type's value patterns and maxLength, the
    value length every type inherits (string1024Type) and the Proprietary
    domain pattern (constrainedURIType). XSD patterns are implicitly
    anchored, so they are matched in full. The relation vocabulary is
    ``altidtool_io.ALT_ID_RELATIONS`` (emission_problem checks it), which
    tests/test_altidtool_io.py compares with this schema's enumeration."""
    types = _enumeration("alternateIDTypeType")
    per_type: dict[str, tuple[list[re.Pattern[str]], int | None]] = {}
    for t in types:
        pats, maxlen = _restriction(t)
        per_type[t] = ([re.compile(p) for p in pats], maxlen)
    _, value_max = _restriction("string1024Type")
    domain_pats, _ = _restriction("constrainedURIType")
    return types, per_type, value_max, [re.compile(p) for p in domain_pats]


def _altid_problem(alt: AltId) -> tuple[str, str] | None:
    """Rule 18.7: why this Alt ID cannot be written, or None. Reported, never
    dropped silently. First altidtool_io's ``emission_problem`` -- the one
    check C5 and BMRtoAltID refuse through too, so the three cannot disagree:
    no Type, a system-assigned type (ShortDOI), a relation outside the
    schema, non-ASCII. Then the schema's own constraints, and last
    eidr-wikidata's URI-safety check on a Proprietary value (extracted to
    ``altidtool_io.value_uri_problem``, 1.1.0)."""
    problem = emission_problem(AltIdRow("", alt.alt_type, alt.value, alt.domain, alt.relation))
    if problem is not None:
        return problem
    types, per_type, value_max, domain_pats = _alt_id_schema()
    if alt.alt_type not in types:
        return ("ALT_ID_UNKNOWN_TYPE", f"{alt.alt_type!r} is not an Alt ID type of the schema")
    if not alt.value.strip():
        return ("ALT_ID_INVALID_VALUE", "empty value")
    if value_max is not None and len(alt.value) > value_max:
        return ("ALT_ID_INVALID_VALUE", f"value longer than {value_max} characters")
    if alt.alt_type == "Proprietary":
        if not alt.domain.strip():
            return ("ALT_ID_MISSING_DOMAIN", "a Proprietary Alt ID needs a domain")
        if domain_pats and not any(p.fullmatch(alt.domain) for p in domain_pats):
            return ("ALT_ID_INVALID_DOMAIN", f"domain {alt.domain!r} fails the schema pattern")
        # The schema lets a Proprietary value be any string; the URI the
        # registry builds from it (uri_mapping) cannot carry these
        # characters. Named types are held to their own patterns above.
        unsafe = value_uri_problem(alt.value)
        if unsafe is not None:
            return ("ALT_ID_INVALID_VALUE", unsafe)
        return None
    pats, maxlen = per_type.get(alt.alt_type, ([], None))
    if maxlen is not None and len(alt.value) > maxlen:
        return ("ALT_ID_INVALID_VALUE", f"{alt.alt_type} value longer than {maxlen} characters")
    if pats and not any(p.fullmatch(alt.value) for p in pats):
        return ("ALT_ID_INVALID_VALUE", f"{alt.value!r} does not match the {alt.alt_type} "
                                        f"pattern of the schema")
    return None


# --------------------------------------------------------------------------
# Reading the two records
# --------------------------------------------------------------------------

_BLOCKS = ("SelfDefinedMetadata", "FullMetadata")


def _parse(xml: str | bytes | ET.Element) -> ET.Element:
    return xml if isinstance(xml, ET.Element) else ET.fromstring(xml)


def _read_supplied(supplied: str | bytes | ET.Element | Mapping[str, Any]) -> dict[str, Any]:
    """The supplied block (SelfDefinedMetadata preferred) in the canonical
    record_from_xml shape.

    A standard record (``bmr_map.record_from_row``, B5: a sheet row read
    sparsely on ``bmr_io.family_layout``) is written with ``record_to_xml``
    and read back, so its Alt IDs get their schema Type and both sides share
    one shape. XML may also be a creation element (``Basic``, ``Episode``...),
    whose children are those of a self-defined block.

    Read without the deprecated language Type (record_from_xml's default):
    a supplied record never sets one (operator, 2026-12-13), and a language
    rule 9 or 10 copies from here therefore carries none. _read_current is
    the only reader that keeps it.
    """
    if isinstance(supplied, Mapping):
        view = next((b for b in _BLOCKS if isinstance(supplied.get(b), Mapping)), None)
        if view is None:
            raise ValueError("the supplied record has no SelfDefinedMetadata or FullMetadata")
        supplied = record_to_xml(supplied, view=view)
    root = _parse(supplied)
    try:
        rec = record_from_xml(root)
    except ValueError:
        holder = next((el for el in root.iter()
                       if any(c.tag == _EIDR + "BaseObjectData" for c in el)), None)
        if holder is None:
            raise ValueError("the supplied XML has no BaseObjectData") from None
        wrapped = ET.Element(_EIDR + "SelfDefinedMetadata")
        wrapped.extend(list(holder))
        rec = record_from_xml(wrapped)
    block = rec.get("SelfDefinedMetadata") or rec.get("FullMetadata") or {}
    return dict(block)


def _read_current(current: str | bytes | ET.Element, full: str | bytes | ET.Element | None
                  ) -> tuple[dict[str, Any], dict[str, Any] | None]:
    # language_type=True: merged_xml is the WHOLE modification base written
    # back, so a deprecated language Type the base holds must ride through or
    # every merge deletes it (operator, 2026-12-13: "keep it if it already
    # exists in the record"). The rule, as implemented: a language entry is
    # identified by (code, mode); its Type stays on that entry wherever the
    # sheet lists the language, and survives rule 2 changing its mode to
    # Visual (same entry). Rules 9 and 10 only add (a code+mode not on the
    # record) and remove (und/zxx), never rebuild the list from the sheet,
    # so an entry is never replaced by a supplied one. The supplied side is
    # read WITHOUT the Type (_read_supplied), so a language the sheet adds has
    # none and no rule can set or change one. A FullMetadata in the same
    # document comes along typed, which is harmless: it is compared on
    # (code, mode) only and never written (OC-22).
    rec = record_from_xml(_parse(current), language_type=True)
    base = rec.get("SelfDefinedMetadata")
    if not isinstance(base, Mapping):
        # A FullMetadata base would bake inherited values into the record (the
        # .NET tool merged into FullMetadata and submitted it).
        raise ValueError("current must carry SelfDefinedMetadata, the modification base")
    full_block = rec.get("FullMetadata")
    if full is not None:
        full_block = record_from_xml(_parse(full)).get("FullMetadata")
        if full_block is None:
            raise ValueError("full= holds no FullMetadata")
    return copy.deepcopy(dict(base)), (dict(full_block) if full_block else None)


# --------------------------------------------------------------------------
# The working state
# --------------------------------------------------------------------------

@dataclass
class _Ctx:
    bod: dict[str, Any]
    eom: dict[str, Any]
    s_bod: dict[str, Any]
    s_eom: dict[str, Any]
    f_bod: dict[str, Any] | None
    has_parent: bool
    opts: MergeOptions
    changes: list[Change] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)
    skipped: list[Skip] = field(default_factory=list)
    removed_rx: set[str] = field(default_factory=set)
    altid_adds: list[AltId] = field(default_factory=list)
    _mfd: frozenset[str] | None = None
    _mfd_read: bool = False

    def change(self, rule: str, key: str, action: str, old: Any, new: Any, value: Any) -> None:
        self.changes.append(Change(rule, key, action, None if old is None else str(old),
                                   None if new is None else str(new), _low(value)))

    def skip(self, rule: str, key: str, reason: str) -> None:
        self.skipped.append(Skip(rule, key, reason))

    def conflict(self, rule: str, key: str, code: str, detail: str) -> None:
        self.conflicts.append(Conflict(rule, key, code, detail))

    def mfd(self) -> frozenset[str]:
        # Read once and only when a Proprietary identity value needs rule 6,
        # so a vendored copy without the set fails only where it matters.
        if not self._mfd_read:
            self._mfd = (self.opts.multi_form_domains if self.opts.multi_form_domains is not None
                         else multi_form_domains())
            self._mfd_read = True
        return self._mfd or frozenset()


def _full_cap_reached(ctx: _Ctx, rule: str, key: str, have: int, cap: float) -> bool:
    if have >= cap:
        ctx.skip(rule, key, f"schema maximum {int(cap)} reached")
        return True
    return False


# -- titles ----------------------------------------------------------------

def _title_text(t: Any) -> str:
    return str(t.get("Title") if isinstance(t, Mapping) else t or "")


def _titles(bod: Mapping[str, Any]) -> tuple[list[Any], list[Any]]:
    """(main titles, alternates) as the record holds them (ResourceName is a
    list whose entry 0 is the main title)."""
    return _as_list(bod.get("ResourceName")), _as_list(bod.get("AlternateResourceName"))


def _pre_titles(ctx: _Ctx) -> None:
    """pre.1: alternates equal (normalized-exact) to the main title or to an
    earlier alternate go. The .NET compared against EVERY earlier sibling
    (ID, Mode, ReferentType included), so an alternate "Movie" would have
    been removed beside ReferentType Movie; only titles count here."""
    mains, alts = _titles(ctx.bod)
    seen = {_norm(_title_text(t)) for t in mains}
    kept = []
    for t in alts:
        n = _norm(_title_text(t))
        if n in seen:
            ctx.change("pre.1", "title:alternate", "remove", _title_text(t), None, _title_text(t))
            continue
        seen.add(n)
        kept.append(t)
    if len(kept) != len(alts):
        _set(ctx.bod, "AlternateResourceName", kept)


def _sub(d: dict[str, Any], key: str) -> dict[str, Any]:
    """``d[key]`` when it is a dict (edited in place), else a new empty one
    the caller stores back with ``_set``."""
    v = d.get(key)
    return v if isinstance(v, dict) else {}


def _set(d: dict[str, Any], key: str, value: Any) -> None:
    if is_absent(value):
        d.pop(key, None)
    else:
        d[key] = value


def _dedupe(ctx: _Ctx, rule: str, key: str, items: list[Any],
            ident: Callable[[Any], str | None], show: Callable[[Any], str]) -> list[Any]:
    seen: set[str] = set()
    kept = []
    for it in items:
        k = ident(it)
        if k is not None and k in seen:
            ctx.change(rule, key, "remove", show(it), None, show(it))
            continue
        if k is not None:
            seen.add(k)
        kept.append(it)
    return kept


def _person_name(p: Any) -> str:
    return str(p.get("DisplayName") or "") if isinstance(p, Mapping) else str(p or "")


def _pre_credits(role: str, rule: str) -> Callable[[_Ctx], None]:
    def run(ctx: _Ctx) -> None:
        credits = ctx.bod.get("Credits")
        if not isinstance(credits, dict):
            return
        people = _as_list(credits.get(role))
        kept = _dedupe(ctx, rule, role.lower(), people, lambda p: _norm(_person_name(p)),
                       _person_name)
        if len(kept) != len(people):
            _set(credits, role, kept)
            _set(ctx.bod, "Credits", credits)
    return run


def _org_show(o: Mapping[str, Any]) -> str:
    return str(o.get("DisplayName") or o.get("_organizationID") or "")


def _pre_orgs(ctx: _Ctx) -> None:
    """pre.4: a repeated (role, party ID) among EIDR-party-ID orgs; an org
    without one is never a duplicate (the .NET gave it a fresh GUID)."""
    orgs = _as_list(ctx.bod.get("AssociatedOrg"))

    def ident(o: Any) -> str | None:
        if not isinstance(o, Mapping) or o.get("_idType") != "EIDRPartyID":
            return None
        return _norm(f"{o.get('_role') or ''}{o.get('_organizationID') or ''}")

    kept = []
    seen: set[str] = set()
    for o in orgs:
        k = ident(o)
        if k is not None and k in seen:
            ctx.change("pre.4", f"associated_org:{_low(o.get('_role'))}", "remove", _org_show(o),
                       None, o.get("_organizationID") or _org_show(o))
            continue
        if k is not None:
            seen.add(k)
        kept.append(o)
    if len(kept) != len(orgs):
        _set(ctx.bod, "AssociatedOrg", kept)


def _pre_authorities(ctx: _Ctx) -> None:
    adm = ctx.bod.get("Administrators")
    if not isinstance(adm, dict):
        return
    mas = _as_list(adm.get("MetadataAuthority"))
    kept = _dedupe(ctx, "pre.5", "metadata_authority", mas, _norm, str)
    if len(kept) != len(mas):
        _set(adm, "MetadataAuthority", kept)


def _pre_countries(ctx: _Ctx) -> None:
    """pre.6 CleanCountryOfOrigin, verbatim: a lone AQ becomes XX; with more
    than one country, every XX goes."""
    coo = _as_list(ctx.bod.get("CountryOfOrigin"))
    if len(coo) == 1 and coo[0] == "AQ":
        ctx.bod["CountryOfOrigin"] = ["XX"]
        ctx.change("pre.6", "country_of_origin", "replace", "AQ", "XX", "XX")
    elif len(coo) > 1 and "XX" in coo:
        for _ in range(coo.count("XX")):
            ctx.change("pre.6", "country_of_origin", "remove", "XX", None, "XX")
        _set(ctx.bod, "CountryOfOrigin", [c for c in coo if c != "XX"])


def _pre_structural(ctx: _Ctx) -> None:
    """pre.7 CleanStructuralType, verbatim: a Season or Series is an
    Abstraction, and so is a record whose SeasonInfo names no Parent."""
    st = ctx.bod.get("StructuralType")
    if st is None:
        return
    season = ctx.eom.get("SeasonInfo")
    abstraction = (ctx.bod.get("ReferentType") in ("Season", "Series")
                   or (isinstance(season, Mapping) and is_absent(season.get("Parent"))))
    if abstraction and st != "Abstraction":
        ctx.bod["StructuralType"] = "Abstraction"
        ctx.change("pre.7", "structural_type", "replace", st, "Abstraction", "Abstraction")


# -- rules 1 and 3 ----------------------------------------------------------

def _rule1(ctx: _Ctx) -> None:
    """ReplaceTitleLanguage: an EIDR title whose lang is ``und`` takes the
    lang of a supplied title (main or alternate) with a real lang and the
    same normalized text; the first such supplied title wins."""
    s_titles = [t for group in _titles(ctx.s_bod) for t in group if isinstance(t, Mapping)]
    mains, alts = _titles(ctx.bod)
    for key, group in (("title_language:primary", mains), ("title_language:alternate", alts)):
        for t in group:
            if not isinstance(t, dict) or t.get("_lang") != "und":
                continue
            for s in s_titles:
                lang = s.get("_lang")
                if lang and lang != "und" and _same(_title_text(t), _title_text(s)):
                    t["_lang"] = lang
                    ctx.change("1", key, "replace", "und", lang, _title_text(t))
                    break


def _generated(t: Any) -> bool:
    """A system-generated title (``systemGenerated="true"``): the registry's
    own, so never a source or a target of a title rule's edit."""
    return isinstance(t, Mapping) and str(t.get("SystemGenerated") or "").strip().lower() in (
        "true", "1")


def _rule1a(ctx: _Ctx) -> None:
    """AddTitleClass (1.1.0, at its .NET position after rule 1): an EIDR
    title (main, then alternates) without a ``titleClass`` takes the class of
    the first supplied title (main, then alternates) with the same normalized
    text that carries one. Never overwrites a class: a different one is
    reported as skipped. System-generated titles are neither source nor
    target. The .NET rule never fired (it tested ``titleClass`` as a child
    ELEMENT; it is an attribute) and its condition never compared the titles'
    text, so it would have copied a class onto an unrelated title had it run.
    """
    s_titles = [t for group in _titles(ctx.s_bod) for t in group
                if isinstance(t, Mapping) and not _generated(t) and t.get("TitleClass")]
    mains, alts = _titles(ctx.bod)
    for key, group in (("title_class:primary", mains), ("title_class:alternate", alts)):
        for t in group:
            if not isinstance(t, dict) or _generated(t):
                continue
            match = next((s for s in s_titles if _same(_title_text(t), _title_text(s))), None)
            if match is None:
                continue
            have = t.get("TitleClass")
            if is_absent(have):
                t["TitleClass"] = match["TitleClass"]
                ctx.change("1a", key, "add", None, match["TitleClass"], _title_text(t))
            elif _cf(have) != _cf(match["TitleClass"]):
                ctx.skip("1a", key, f"{_title_text(t)!r} already has class {have!r}; never "
                                    f"overwritten")


def _rule2(ctx: _Ctx) -> None:
    """ReplaceMode (replace-class): a supplied Mode overwrites EIDR's (the
    .NET ``ReplaceMode`` overwrote whenever the supplied one was non-empty).
    Then, as the operator revised it (2026-09-23), when the final Mode is
    ``Visual`` every OriginalLanguage and VersionLanguage takes ``@mode``
    ``Visual`` and the duplicates that makes are discarded (the first copy
    stays): a Visual work has no audio track for a language to belong to.
    """
    s_mode = ctx.s_bod.get("Mode")
    mode = ctx.bod.get("Mode")
    if (is_absent(mode) and ctx.f_bod is not None and not is_absent(s_mode)
            and _cf(ctx.f_bod.get("Mode")) == _cf(s_mode)):
        # OC-20 (1.2.0): the record inherits this very Mode; writing it as
        # the record's own would only stop it inheriting.
        s_mode = None
    if not is_absent(s_mode) and _cf(s_mode) != _cf(mode):
        ctx.bod["Mode"] = s_mode
        ctx.change("2", "mode", "replace", mode, s_mode, s_mode)
        mode = s_mode
    if _cf(mode) != "visual":
        return
    for name, key in (("OriginalLanguage", "original_language"),
                      ("VersionLanguage", "version_language")):
        langs = _as_list(ctx.bod.get(name))
        if not langs:
            continue
        out: list[Any] = []
        for e in langs:
            code, lmode = _lang_parts(e)
            new = dict(e) if isinstance(e, Mapping) else {"value": code}
            if _cf(lmode) != "visual":
                new["_mode"] = "Visual"
                ctx.change("2", key, "replace", _lang_show(e), _lang_show(new), _lang_value(new))
            if any(_same(code, _lang_parts(o)[0]) for o in out):
                ctx.change("2", key, "remove", _lang_show(new), None, _lang_value(new))
                continue
            out.append(new)
        _set(ctx.bod, name, out)


def _rule3(ctx: _Ctx) -> None:
    """AddMissingTitle: each supplied title (main, then alternates) that is
    fuzzy-different from EVERY EIDR title, the ones this rule already added
    included, becomes an alternate. A near match (distance 1 to
    FUZZY_THRESHOLD) is reported as skipped; an exact one is silent."""
    mains, alts = _titles(ctx.bod)
    cap = _cap("base", "AlternateResourceName")
    added = False
    for s in [t for group in _titles(ctx.s_bod) for t in group]:
        # _generated, not truthiness: "false" and "0" are truthy strings, and
        # rules 1a and post.1 already read the flag through _generated, so
        # every title rule agrees on what "generated" means (FCR BR-10).
        if not isinstance(s, Mapping) or _generated(s):
            continue      # a generated title is the registry's, never supplied data
        text = _title_text(s)
        dists = [_distance(text, _title_text(t)) for t in mains + alts]
        if dists and min(dists) <= FUZZY_THRESHOLD:
            if min(dists) > 0:
                ctx.skip("3", "title:alternate", f"similar title present: {text!r}")
            continue
        if _full_cap_reached(ctx, "3", "title:alternate", len(alts), cap):
            continue
        new = {k: v for k, v in (("Title", text), ("TitleClass", s.get("TitleClass")),
                                 ("_lang", s.get("_lang"))) if not is_absent(v)}
        alts.append(new)
        added = True
        ctx.change("3", "title:alternate", "add", None, text, text)
    if added:
        ctx.bod["AlternateResourceName"] = alts


# -- rules 4 to 7 (replace-class) -------------------------------------------------

_YEAR = re.compile(r"\d{4}")
_FULL_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _full_date(v: str) -> date | None:
    """A full ``yyyy-mm-dd`` date, or None. The .NET IsFullReleaseDate also
    took ``/`` separators, but only rule 6's ParseExact("yyyy-MM-dd") ever
    compared them, and a ``/`` date is no schema date to write; here neither
    shape check accepts one."""
    if not _FULL_DATE.fullmatch(v):
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        return None


def _rd_fires(rule: str, e: str, s: str) -> bool:
    """The .NET conditions, verbatim in meaning (CompareEidrRecord.cs):
    4 ``cond_ReleaseYearOnlyLess`` -- both year-only (Int32.Parse of a full
    date throws, so it never fired on one) and supplied < EIDR - 1;
    5 ``cond_ReleaseYearDateLess`` -- EIDR year-only, supplied a full date
    whose year < EIDR + 1, i.e. <= EIDR's year;
    6 ``cond_ReleaseDateLess`` -- both full dates, supplied earlier."""
    if rule == "4":
        return bool(_YEAR.fullmatch(e) and _YEAR.fullmatch(s)) and int(s) < int(e) - 1
    if rule == "5":
        return bool(_YEAR.fullmatch(e)) and _full_date(s) is not None and int(s[:4]) <= int(e)
    de, ds = _full_date(e), _full_date(s)
    return de is not None and ds is not None and ds < de


def _date_rule(rule: str) -> Callable[[_Ctx], None]:
    def run(ctx: _Ctx) -> None:
        """ReplaceReleaseYear1/2 and ReplaceReleaseDate (rules 4, 5, 6),
        replace-class, with section 4: a supplied ``RD:Pro;`` stops them
        (also under --replace), an inherited date counts as present and is
        compared, and when the rule holds against it the row's date is added
        as the record's own (4.2, OC-20, 1.2.0), and replacing a date the
        record flags ``RD:Pro;`` drops that flag, which rule 17 then does not
        put back. When a condition holds and one of those stops it, the rule
        says so in ``skipped``, as rule 15 does."""
        s_val = ctx.s_bod.get("ReleaseDate")
        if is_absent(s_val):
            return
        s = str(s_val).strip()
        key = "release_date"
        own = ctx.bod.get("ReleaseDate")
        inherited = False
        if not is_absent(own):
            e = str(own).strip()
        elif ctx.f_bod is not None and not is_absent(ctx.f_bod.get("ReleaseDate")):
            e, inherited = str(ctx.f_bod["ReleaseDate"]).strip(), True
        elif ctx.has_parent and ctx.f_bod is None:
            # The condition cannot be evaluated; a rule says so only when the
            # supplied date has the shape it reads (4: a year; 5, 6: a date).
            if (_YEAR.fullmatch(s) if rule == "4" else _full_date(s)):
                ctx.skip(rule, key, "the record has a parent and no FullMetadata was given, so "
                                    "its release date is unknown (section 4.2)")
            return
        else:
            return      # required and always present (4.1): nothing to compare with
        if not _rd_fires(rule, e, s):
            return
        if _has_pro(ctx.s_bod.get("RegistrantExtra"), "rd"):
            ctx.skip(rule, key, "supplied date is flagged RD:Pro;: the existing date is "
                                "retained (section 4.1)")
            return
        if inherited:
            # OC-20 (1.2.0, section 4.2): the rule's condition held against
            # the inherited date, so the row's differing date is added as the
            # record's own. Before 1.2.0 an inherited date was never overridden.
            ctx.bod["ReleaseDate"] = s_val
            ctx.change(rule, key, "add", None, s_val, s_val)
            return
        ctx.bod["ReleaseDate"] = s_val
        ctx.change(rule, key, "replace", own, s_val, s_val)
        pairs = _rx_pairs(ctx.bod.get("RegistrantExtra"))
        kept = [p for p in pairs if not (_cf(p[0]) == "rd" and _cf(p[1]) == "pro")]
        if len(kept) != len(pairs):
            for k, v, _ in pairs:
                if _cf(k) == "rd" and _cf(v) == "pro":
                    ctx.change(rule, "registrant_extra:rd", "remove", f"{k}:{v};", None, v)
            ctx.removed_rx.add("rd")
            _set(ctx.bod, "RegistrantExtra", _rx_text(kept))
    return run


def _rule7(ctx: _Ctx) -> None:
    """ReplaceCountryOfOrigin (replace-class, the .NET ``cond_CoOAQnotAQ`` on
    the first country of each side): EIDR's first country is ``XX`` and the
    supplied first is neither ``XX`` nor ``AQ``: the supplied one replaces
    it. pre.6 leaves ``XX`` only as a lone country, so this replaces the
    placeholder in place; rule 8 then adds the rest."""
    coo = _as_list(ctx.bod.get("CountryOfOrigin"))
    s_coo = _as_list(ctx.s_bod.get("CountryOfOrigin"))
    if not coo or not s_coo or _norm(coo[0]) != "XX" or _norm(s_coo[0]) in ("XX", "AQ"):
        return
    old, coo[0] = coo[0], s_coo[0]
    ctx.bod["CountryOfOrigin"] = coo
    ctx.change("7", "country_of_origin", "replace", old, s_coo[0], s_coo[0])


# -- OC-20: inheritable fields the record does not hold itself ---------------

def _inherit_gate(ctx: _Ctx, rule: str, key: str, field: str, own: bool,
                  inherited: list[Any], offered: list[Any],
                  same: Callable[[Any, Any], bool], show: Callable[[Any], str]) -> bool:
    """Whether an add rule for an inheritable LIST field runs (merge-rules
    1.2.0, section 4.2; operator OC-20, 2026-12-06).

    True (run as usual) when the record holds the field itself, when the row
    offers nothing, or when the record inherits nothing there. Otherwise the
    record inherits the field, and inheritance is per FIELD (inheritance rule
    3): one own value stops the whole inherited list. So:

    * every offered value is among the inherited ones: nothing is added and
      the record keeps inheriting (OC-20: "does not fill in a missing
      inheritable value with a value that is identical"); silent, as an
      already-present value is;
    * the row offers something new AND every inherited value: the rule runs
      and adds the row's values as the record's own (they are the row's
      values, so nothing is copied from the parent);
    * the row offers something new but not every inherited value: adding
      would stop the record inheriting the rest, which Merge never removes
      because a cell is blank (R-MERGE-7), so nothing is added and the skip
      names what the row lacks.

    A record with a parent, none of its own and no FullMetadata given cannot
    be judged and is skipped, as rule 15 has been since 1.0.0.
    """
    if own or not offered:
        return True
    if ctx.f_bod is None:
        if ctx.has_parent:
            ctx.skip(rule, key, f"the record has a parent and no FullMetadata was given, so "
                                f"whether it inherits {field} is unknown (section 4.2)")
            return False
        return True
    if not inherited:
        return True
    new = [s for s in offered if not any(same(i, s) for i in inherited)]
    if not new:
        return False
    lacking = [i for i in inherited if not any(same(i, s) for s in offered)]
    if lacking:
        ctx.skip(rule, key, f"the record inherits {field}; the row adds "
                            f"{', '.join(show(s) for s in new)} but lacks the inherited "
                            f"{', '.join(show(i) for i in lacking)}, and a value of its own "
                            f"would stop the record inheriting them (section 4.2)")
        return False
    return True


def _same_language(a: Any, b: Any) -> bool:
    return (_same(_lang_parts(a)[0], _lang_parts(b)[0])
            and _cf(_lang_parts(a)[1]) == _cf(_lang_parts(b)[1]))


def _credits_gate(ctx: _Ctx, rule: str, role: str, credits: Mapping[str, Any],
                  s_credits: Mapping[str, Any]) -> bool:
    """_inherit_gate for Credits, which is ONE inheritable field holding both
    Director and Actor: the decision covers both roles, so rule 12 and rule
    13 decide alike, and adding directors as the record's own keeps the
    inherited actors only when the row supplies them too."""
    own = any(_as_list(credits.get(r)) for r in ("Director", "Actor"))
    f_credits = (ctx.f_bod or {}).get("Credits")
    f_credits = f_credits if isinstance(f_credits, Mapping) else {}

    def tag(r: str, people: Any) -> list[tuple[str, str]]:
        return [(r, n) for p in _as_list(people) if (n := _person_name(p))]

    inherited = [t for r in ("Director", "Actor") for t in tag(r, f_credits.get(r))]
    offered = [t for r in ("Director", "Actor") for t in tag(r, s_credits.get(r))]
    return _inherit_gate(ctx, rule, role.lower(), "Credits", own, inherited, offered,
                         lambda a, b: a[0] == b[0] and not _names_differ(a[1], b[1]),
                         lambda t: f"{t[0]} {t[1]}")


# -- rules 8 to 10 -----------------------------------------------------------

def _rule8(ctx: _Ctx) -> None:
    """AddMissingCountryOfOrigin: supplied codes not present (normalized-
    exact) are added, a supplied XX never (the .NET cond_CountryMismatch);
    then XX goes when anything else is listed."""
    coo = _as_list(ctx.bod.get("CountryOfOrigin"))
    cap = _cap("base", "CountryOfOrigin")
    offered = [c for c in _as_list(ctx.s_bod.get("CountryOfOrigin")) if _norm(c) != "XX"]
    if not _inherit_gate(ctx, "8", "country_of_origin", "CountryOfOrigin", bool(coo),
                         _as_list((ctx.f_bod or {}).get("CountryOfOrigin")), offered, _same,
                         str):
        return
    for c in _as_list(ctx.s_bod.get("CountryOfOrigin")):
        if _norm(c) == "XX" or any(_same(c, e) for e in coo):
            continue
        if _full_cap_reached(ctx, "8", "country_of_origin", len(coo), cap):
            continue
        coo.append(c)
        ctx.change("8", "country_of_origin", "add", None, c, c)
    if "XX" in coo and len(coo) > 1:
        for _ in range(coo.count("XX")):
            ctx.change("8", "country_of_origin", "remove", "XX", None, "XX")
        coo = [c for c in coo if c != "XX"]
    _set(ctx.bod, "CountryOfOrigin", coo)


def _lang_parts(entry: Any) -> tuple[str, str]:
    if isinstance(entry, Mapping):
        return str(entry.get("value") or ""), str(entry.get("_mode") or "")
    return str(entry or ""), ""


def _lang_show(entry: Any) -> str:
    code, mode = _lang_parts(entry)
    return f"{code} ({mode})" if mode else code


def _lang_value(entry: Any) -> str:
    code, mode = _lang_parts(entry)
    return f"{code}|{mode}" if mode else code


def _languages(name: str, rule: str, key: str) -> Callable[[_Ctx], None]:
    def run(ctx: _Ctx) -> None:
        """Add supplied (code, mode) pairs not present (code normalized-exact,
        mode exact); a supplied ``und`` never (cond_OriginalLanguageMatch).
        Then, within each mode, ``und`` goes when another language is listed,
        and so does ``zxx``: a silent Audio track beside English intertitles
        keeps both."""
        langs = _as_list(ctx.bod.get(name))
        cap = _cap("base", name)
        offered = [s for s in _as_list(ctx.s_bod.get(name))
                   if _lang_parts(s)[0] and _norm(_lang_parts(s)[0]) != "UND"]
        if not _inherit_gate(ctx, rule, key, name, bool(langs),
                             _as_list((ctx.f_bod or {}).get(name)), offered, _same_language,
                             _lang_show):
            return
        for s in _as_list(ctx.s_bod.get(name)):
            code, mode = _lang_parts(s)
            if not code or _norm(code) == "UND":
                continue
            if any(_same(code, _lang_parts(e)[0]) and _cf(mode) == _cf(_lang_parts(e)[1])
                   for e in langs):
                continue
            if _full_cap_reached(ctx, rule, key, len(langs), cap):
                continue
            langs.append(copy.deepcopy(s))
            ctx.change(rule, key, "add", None, _lang_show(s), _lang_value(s))
        by_mode: dict[str, list[str]] = {}
        for e in langs:
            code, mode = _lang_parts(e)
            by_mode.setdefault(_cf(mode), []).append(_cf(code))
        kept = []
        for e in langs:
            code, mode = _lang_parts(e)
            codes = by_mode[_cf(mode)]
            if _cf(code) in ("und", "zxx") and any(c != _cf(code) for c in codes):
                ctx.change(rule, key, "remove", _lang_show(e), None, _lang_value(e))
                continue
            kept.append(e)
        _set(ctx.bod, name, kept)
    return run


# -- rule 11 ------------------------------------------------------------------

def _org_matches(e: Mapping[str, Any], s: Mapping[str, Any]) -> bool:
    """cond_OrgsDontMatch, inverted, with org names on FUZZY_THRESHOLD_ORG as
    the spec says (the .NET used FUZZY_THRESHOLD when both sides named the
    org and only the supplied one had an ID). Roles must agree first."""
    if not _same(e.get("_role"), s.get("_role")):
        return False
    s_id, s_name = s.get("_organizationID"), s.get("DisplayName")
    e_id, e_name = e.get("_organizationID"), e.get("DisplayName")
    if s_id and e_id:
        return _same(s_id, e_id)
    if s_name and e_name:
        return _within(s_name, e_name, FUZZY_THRESHOLD_ORG)
    return False


def _rule11(ctx: _Ctx) -> None:
    orgs = _as_list(ctx.bod.get("AssociatedOrg"))
    cap = _cap("base", "AssociatedOrg")
    offered = [s for s in _as_list(ctx.s_bod.get("AssociatedOrg"))
               if isinstance(s, Mapping) and (s.get("_organizationID") or s.get("DisplayName"))]
    inherited = [e for e in _as_list((ctx.f_bod or {}).get("AssociatedOrg"))
                 if isinstance(e, Mapping)]
    if not _inherit_gate(ctx, "11", "associated_org", "AssociatedOrg", bool(orgs), inherited,
                         offered, _org_matches, _org_show):
        return
    for s in _as_list(ctx.s_bod.get("AssociatedOrg")):
        if not isinstance(s, Mapping) or not (s.get("_organizationID") or s.get("DisplayName")):
            continue
        key = f"associated_org:{_low(s.get('_role'))}"
        if any(isinstance(e, Mapping) and _org_matches(e, s) for e in orgs):
            continue
        if _full_cap_reached(ctx, "11", key, len(orgs), cap):
            continue
        orgs.append(copy.deepcopy(dict(s)))
        ctx.change("11", key, "add", None, _org_show(s), s.get("_organizationID") or _org_show(s))
    _set(ctx.bod, "AssociatedOrg", orgs)


# -- rules 12 and 13 ----------------------------------------------------------

def _credits_rule(role: str, rule: str) -> Callable[[_Ctx], None]:
    def run(ctx: _Ctx) -> None:
        s_credits = ctx.s_bod.get("Credits")
        if not isinstance(s_credits, Mapping):
            return
        credits = _sub(ctx.bod, "Credits")
        people = _as_list(credits.get(role))
        cap = _cap("credits", role)
        # A rule whose role the row does not supply has nothing to decide;
        # the other role's rule makes the field-level decision for both.
        if _as_list(s_credits.get(role)) and not _credits_gate(ctx, rule, role, credits,
                                                                s_credits):
            _set(ctx.bod, "Credits", credits)
            return
        for s in _as_list(s_credits.get(role)):
            name = _person_name(s)
            if not name or not all(_names_differ(name, _person_name(e)) for e in people):
                continue
            if _full_cap_reached(ctx, rule, role.lower(), len(people), cap):
                continue
            people.append(copy.deepcopy(dict(s)))
            ctx.change(rule, role.lower(), "add", None, name, name)
        _set(credits, role, people)
        _set(ctx.bod, "Credits", credits)
    return run


# -- rule 14 ------------------------------------------------------------------

def _rule14(ctx: _Ctx) -> None:
    s = ctx.s_bod.get("Status")
    if s and _cf(s) != _cf(ctx.bod.get("Status")):
        ctx.skip("14", "status", "rule 14 is skipped: the registry will not allow it")


# -- rules 15 and 17: RegistrantExtra ------------------------------------------

def _rx_pairs(text: Any) -> list[tuple[str, str, bool]]:
    """RegistrantExtra as (key, value, had_colon) per semicolon-terminated
    token, in order."""
    out = []
    for tok in str(text or "").split(";"):
        tok = tok.strip()
        if not tok:
            continue
        k, colon, v = tok.partition(":")
        out.append((k.strip(), v.strip(), bool(colon)))
    return out


def _rx_text(pairs: list[tuple[str, str, bool]]) -> str | None:
    if not pairs:
        return None
    return " ".join(f"{k}:{v};" if c else f"{k};" for k, v, c in pairs)


def _has_pro(text: Any, key: str) -> bool:
    return any(_cf(k) == key and _cf(v) == "pro" for k, v, _ in _rx_pairs(text))


def _referent_switch(ctx: _Ctx, length: str) -> None:
    """Rule 15 preserves ReferentType (the .NET overwrote it from the sheet,
    section 6), except Movie under 45 minutes becomes Short and Short at 45
    or more becomes Movie.

    The same line as ``MOVIE_MIN_MINUTES`` in the ``length`` module, which sheet
    builders class a new work by. It is written out here and not imported:
    ``merge`` is vendored with a closed module list, and one constant is not
    worth making every vendoring consumer add a module. ``tests/
    test_length.py`` compares the two paths, so they cannot drift."""
    minutes = parse_minutes(length)
    rt = ctx.bod.get("ReferentType")
    if minutes is None or rt not in ("Movie", "Short"):
        return
    new = rt
    if rt == "Movie" and minutes < 45:
        new = "Short"
    elif rt == "Short" and minutes >= 45:
        new = "Movie"
    if new != rt:
        ctx.bod["ReferentType"] = new
        ctx.change("15", "referent_type", "replace", rt, new, new)


def _same_length(a: Any, b: Any) -> bool:
    ma, mb = parse_minutes(a), parse_minutes(b)
    return (ma is not None and mb is not None and abs(ma - mb) < 1e-9) or _cf(a) == _cf(b)


def _round_length(length: Any) -> bool | None:
    """True when the length is a whole multiple of 10 minutes, None when it
    cannot be read. OC-19 takes a round figure as an estimate."""
    minutes = parse_minutes(length)
    if minutes is None:
        return None
    return abs(minutes / 10 - round(minutes / 10)) < 1e-9


def _rule15(ctx: _Ctx) -> None:
    """ReplaceApproxLength as ruled (merge-rules 1.3.0, sections 3 and 4).

    Replace (OC-19, operator 2026-12-06): the row's length replaces the
    record's own when the row has one, the ROW's RegistrantExtra does not
    carry ``AL:Pro;`` and the row's length is not a whole multiple of 10
    minutes; ``AL:Pro;`` then leaves the record's RegistrantExtra. With
    ``replace=True`` (Merge's "adds and replaces", OC-9) that is the whole
    rule. Add-only (``replace=False``, the unattended path) keeps the
    2026-09-30 flagged replace, which replaced only a length the record
    itself flags ``AL:Pro;``, now under OC-19's guard: a round row length no
    longer replaces even a flagged one (the operator's newer rule wins).

    Add: a record with no length of its own takes the row's, unless the row
    flags it ``AL:Pro;``; where the record inherits one (FullMetadata), an
    identical row length is not added and a differing one is added as the
    record's own (OC-20; before 1.2.0 an inherited length counted as
    present and nothing was added), but only under OC-19's guard: a row
    length that is a multiple of 10 minutes (or unreadable) never overrides
    an inherited length (1.3.0, operator D67 "(a)"). A record that inherits
    no length takes a round one as before. The .NET round-figure replacement (EIDR
    10, 15, 30, 60, 90 or 120 replaced by a non-round row value) is not
    carried; OC-19 looks at the ROW's value instead."""
    s_len = ctx.s_bod.get("ApproximateLength")
    if is_absent(s_len):
        return
    s_pro = _has_pro(ctx.s_bod.get("RegistrantExtra"), "al")
    e_len = ctx.bod.get("ApproximateLength")
    key = "approximate_length"
    if not is_absent(e_len):
        if _same_length(e_len, s_len):
            return
        if s_pro:
            ctx.skip("15", key, "supplied length is flagged AL:Pro;: the existing length is "
                                "retained (section 4)")
            return
        if not ctx.opts.replace and not _has_pro(ctx.bod.get("RegistrantExtra"), "al"):
            return      # add-only: an unflagged length on the record is never replaced
        round_ = _round_length(s_len)
        if round_ is not False:
            ctx.skip("15", key, "the row's length is a multiple of 10 minutes (taken as an "
                                "estimate) or unreadable: it never replaces the record's "
                                "length (OC-19)")
            return
        ctx.bod["ApproximateLength"] = s_len
        ctx.change("15", key, "replace", e_len, s_len, s_len)
        pairs = _rx_pairs(ctx.bod.get("RegistrantExtra"))
        kept = [p for p in pairs if not (_cf(p[0]) == "al" and _cf(p[1]) == "pro")]
        if len(kept) != len(pairs):
            for k, v, _ in pairs:
                if _cf(k) == "al" and _cf(v) == "pro":
                    ctx.change("15", "registrant_extra:al", "remove", f"{k}:{v};", None, v)
            _set(ctx.bod, "RegistrantExtra", _rx_text(kept))
        ctx.removed_rx.add("al")
        _referent_switch(ctx, str(s_len))
        return
    inherited = ctx.f_bod.get("ApproximateLength") if ctx.f_bod else None
    if not is_absent(inherited) and _same_length(inherited, s_len):
        return          # OC-20: identical to the inherited length; it keeps inheriting
    if is_absent(inherited) and ctx.has_parent and ctx.f_bod is None:
        ctx.skip("15", key, "the record has a parent and no FullMetadata was given, so whether "
                            "it inherits a length is unknown (section 4.2)")
        return
    if s_pro:
        ctx.skip("15", key, "supplied length is flagged AL:Pro;: never brought in (section 4)")
        return
    if not is_absent(inherited) and _round_length(s_len) is not False:
        # 1.3.0 (operator D67 "(a)", 2026-12-09): adding a differing row
        # length as the record's own overrides the length it inherits, so it
        # takes OC-19's guard exactly as a replace of an own length does. A
        # round (or unreadable) row value is an estimate and never overrides
        # an inherited length, in either mode. A record that inherits nothing
        # (no parent, or a FullMetadata without a length) is unaffected: there
        # is no value to override.
        ctx.skip("15", key, "the row's length is a multiple of 10 minutes (taken as an "
                            "estimate) or unreadable: it never overrides the inherited "
                            "length (section 4.2)")
        return
    ctx.bod["ApproximateLength"] = s_len
    ctx.change("15", key, "add", None, s_len, s_len)
    _referent_switch(ctx, str(s_len))


def _rule16(ctx: _Ctx) -> None:
    """AddMissingDescription: the description AND its language, or nothing
    (one is invalid without the other)."""
    s = ctx.s_bod.get("Description")
    if not isinstance(s, Mapping) or is_absent(s.get("Description")):
        return
    if isinstance(ctx.bod.get("Description"), Mapping):
        return
    lang = s.get("_lang")
    key = f"description:{_low(lang)}"
    if is_absent(lang):
        ctx.skip("16", key, "supplied description has no language; one is invalid without "
                            "the other")
        return
    ctx.bod["Description"] = {"Description": s["Description"], "_lang": lang}
    ctx.change("16", key, "add", None, s["Description"], s["Description"])


def _rule17(ctx: _Ctx) -> None:
    """AddMissingRegistrantExtra: supplied pairs whose key the record lacks
    are added. A supplied ``RD:Pro;`` or ``AL:Pro;`` is never copied (it
    describes the supplied value, which rules 4 to 6 and 15 declined), and a
    key another rule removed in this merge is not put back."""
    pairs = _rx_pairs(ctx.bod.get("RegistrantExtra"))
    have = {_cf(k): v for k, v, _ in pairs}
    added = False
    for k, v, colon in _rx_pairs(ctx.s_bod.get("RegistrantExtra")):
        key = f"registrant_extra:{_low(k)}"
        if _cf(k) in ("rd", "al") and _cf(v) == "pro":
            ctx.skip("17", key, f"{k}:{v}; describes the supplied value: never copied "
                                f"(section 4)")
            continue
        if _cf(k) in ctx.removed_rx:
            ctx.skip("17", key, "removed by another rule in this merge; not put back")
            continue
        if _cf(k) in have:
            if _cf(have[_cf(k)]) != _cf(v):
                ctx.skip("17", key, "the record has this key with another value")
            continue
        pairs.append((k, v, colon))
        have[_cf(k)] = v
        added = True
        ctx.change("17", key, "add", None, f"{k}:{v};" if colon else f"{k};", v)
    if added:
        _set(ctx.bod, "RegistrantExtra", _rx_text(pairs))


# -- rules 18a and 18 ----------------------------------------------------------

def _rule18a(ctx: _Ctx) -> None:
    """AddMissingMetadataAuthority (restored; the .NET call was commented
    out): party IDs not present, to the schema maximum."""
    s_adm = ctx.s_bod.get("Administrators")
    if not isinstance(s_adm, Mapping):
        return
    adm = _sub(ctx.bod, "Administrators")
    mas = _as_list(adm.get("MetadataAuthority"))
    cap = _cap("admins", "MetadataAuthority")
    for m in _as_list(s_adm.get("MetadataAuthority")):
        if any(_cf(m) == _cf(e) for e in mas):
            continue
        if _full_cap_reached(ctx, "18a", "metadata_authority", len(mas), cap):
            continue
        mas.append(m)
        ctx.change("18a", "metadata_authority", "add", None, m, m)
    _set(adm, "MetadataAuthority", mas)
    _set(ctx.bod, "Administrators", adm)


def _alt(entry: Mapping[str, Any], source: str = "") -> AltId:
    return AltId(str(entry.get("Type") or ""), str(entry.get("Domain") or ""),
                 str(entry.get("AltID") or ""), str(entry.get("Relation") or ""), source)


def _altid_key(alt: AltId) -> str:
    return f"alt_id:{alt.alt_type.lower()}|{alt.domain.lower()}"


def _rule18(ctx: _Ctx) -> None:
    """AddMissingAlternateID: BMRtoAltID's rules (section 3.1), relation-aware
    as C5 ``altid_audit`` is since 2026-11-24, on C5's own helpers.

    In order, per supplied Alt ID: 18.7 validation; an exact repeat is kept
    once, and one Kind+value offered under two relations withholds every copy
    (``ALT_ID_RELATION_CONFLICT``); rule 6 (18.5) withholds every identity
    value of a single-form Kind when the supplied record offers two, or when
    the record already claims a different one (``SAME_KIND_CONFLICT``; the
    Kinds ``multi_form_domains`` declares are exempt); then presence (18.2 to
    18.4): the same Kind+value under the same relation (blank = IsSameAs) is
    skipped silently, under another relation it is a conflict. The rest is
    added, and each conflict holds back only its own Alt ID.
    """
    supplied = [_alt(e, f"AlternateID {i}")
                for i, e in enumerate(_as_list(ctx.s_bod.get("AlternateID")), 1)
                if isinstance(e, Mapping)]
    if not supplied:
        return
    current = _as_list(ctx.bod.get("AlternateID"))
    held: dict[tuple[str, str, str], set[str]] = {}
    for e in current:
        if isinstance(e, Mapping):
            a = _alt(e)
            held.setdefault(kind_key(a), set()).add(a.relation)

    valid = []
    for alt in supplied:
        # eidr-wikidata's corrections (altidtool_io.apply_altid_corrections,
        # 1.1.0) before validation, so a salvageable value is judged in its
        # corrected form. Each one is reported in ``skipped`` under the key
        # the value was SUPPLIED with: the supplied form was declined and the
        # corrected one is what rule 18 then adds or refuses, so no value
        # reaches the record that the report does not show.
        t, v, d = apply_altid_corrections(alt.alt_type, alt.value, alt.domain)
        if (t, v, d) != (alt.alt_type, alt.value, alt.domain):
            fixed = alt._replace(alt_type=t, value=v, domain=d)
            ctx.skip("18", _altid_key(alt),
                     f"{alt.value!r} corrected to {t} {v!r}"
                     + (f" in domain {d!r}" if t == "Proprietary" else "") + " (18.7)")
            alt = fixed
        problem = _altid_problem(alt)
        if problem is not None:
            ctx.conflict("18", _altid_key(alt), problem[0], f"{alt.value!r}: {problem[1]}")
        else:
            valid.append(alt)

    # Exact repeats kept once; one value under two relations: every copy out.
    # One helper with C5 (altidtool_io.offered_once), so the two cannot drift.
    unique, split = offered_once(valid)
    withheld: set[tuple[str, str, str]] = set()
    for alt in unique:
        if kind_key(alt) in split:
            ctx.conflict("18", _altid_key(alt), "ALT_ID_RELATION_CONFLICT",
                         f"{alt.value!r} is offered under more than one relation; every copy "
                         f"withheld (18.4)")
            withheld.add(kind_key(alt))

    def single(a: AltId) -> bool:
        return is_single_form(a, ctx.mfd() if a.alt_type == "Proprietary" else None)

    identity = [a for a in unique if is_audited(a) and kind_key(a) not in split]
    by_kind: dict[tuple[str, str], set[str]] = {}
    for a in identity:
        if single(a):
            by_kind.setdefault(a.kind, set()).add(a.value)
    on_record: dict[tuple[str, str], set[str]] = {}
    for (t, d, v), rels in held.items():
        if any(is_audited(AltId(t, d, v, r)) for r in rels):
            on_record.setdefault((t, d), set()).add(v)
    for a in identity:
        if not single(a):
            continue
        if len(by_kind.get(a.kind, ())) > 1:
            ctx.conflict("18", _altid_key(a), "SAME_KIND_CONFLICT",
                         f"{a.value!r}: the supplied record offers "
                         f"{len(by_kind[a.kind])} identity values of one single-form Kind "
                         f"({', '.join(sorted(by_kind[a.kind]))}); withheld (18.5)")
            withheld.add(kind_key(a))
        elif on_record.get(a.kind) and a.value not in on_record[a.kind]:
            ctx.conflict("18", _altid_key(a), "SAME_KIND_CONFLICT",
                         f"{a.value!r}: the record already claims "
                         f"{', '.join(sorted(on_record[a.kind]))} as this Kind's identity; "
                         f"withheld (18.5)")
            withheld.add(kind_key(a))

    added = False
    for alt in unique:
        if kind_key(alt) in withheld:
            continue
        present = held.get(kind_key(alt))
        if present is not None:
            if not same_relation(present, alt.relation):
                ctx.conflict("18", _altid_key(alt), "ALT_ID_RELATION_CONFLICT",
                             f"{alt.value!r} is on the record under relation "
                             f"{', '.join(sorted(r or 'IsSameAs' for r in present))}; the "
                             f"supplied record says {alt.relation.strip() or 'IsSameAs'} (18.4)")
            continue
        entry = {k: v for k, v in (("AltID", alt.value), ("Type", alt.alt_type),
                                   ("Domain", alt.domain or None),
                                   ("Relation", alt.relation.strip() or None)) if v is not None}
        current.append(entry)
        held.setdefault(kind_key(alt), set()).add(alt.relation)
        ctx.altid_adds.append(alt)
        added = True
        ctx.change("18", _altid_key(alt), "add", None, alt.value, alt.value)
    if added:
        ctx.bod["AlternateID"] = current


# -- rules 19 to 28: episodic info ----------------------------------------------

def _info(eom: Mapping[str, Any], name: str) -> dict[str, Any] | None:
    v = eom.get(name)
    return v if isinstance(v, dict) else None


def _rule19(ctx: _Ctx) -> None:
    s = _info(ctx.s_eom, "SeriesInfo") or {}
    e = _info(ctx.eom, "SeriesInfo") or {}
    flags = ("NumberRequired", "DateRequired", "OriginalTitleRequired")
    if any(not is_absent(s.get(f)) and _cf(s.get(f)) != _cf(e.get(f)) for f in flags):
        ctx.skip("19", "series_info", "rule 19 is skipped: SeriesInfo flags must already "
                                      "exist on a Series")


def _series(ctx: _Ctx) -> dict[str, Any] | None:
    """The record's SeriesInfo, created empty on a Series that lacks one."""
    info = _info(ctx.eom, "SeriesInfo")
    if info is None and ctx.bod.get("ReferentType") == "Series":
        info = {}
    return info


def _store(ctx: _Ctx, name: str, info: dict[str, Any]) -> None:
    _set(ctx.eom, name, info)


def _rule20(ctx: _Ctx) -> None:
    s_classes = _as_list((_info(ctx.s_eom, "SeriesInfo") or {}).get("SeriesClass"))
    info = _series(ctx)
    if not s_classes or info is None or not is_absent(info.get("SeriesClass")):
        return
    cap = _cap("series", "SeriesClass")
    out: list[Any] = []
    for c in s_classes:
        if any(_cf(c) == _cf(o) for o in out):
            continue
        if _full_cap_reached(ctx, "20", "series_class", len(out), cap):
            continue
        out.append(c)
        ctx.change("20", "series_class", "add", None, c, c)
    # SeriesClass occurs once in the schema; record_to_xml writes a scalar.
    info["SeriesClass"] = out[0] if cap == 1 else out
    _store(ctx, "SeriesInfo", info)


def _rule21(ctx: _Ctx) -> None:
    """AddMissingEndDate, as ruled; the .NET condition null-dereferenced
    (``ssi == null && ssi.Element(...)``) and never fired."""
    end = (_info(ctx.s_eom, "SeriesInfo") or {}).get("EndDate")
    info = _series(ctx)
    if is_absent(end) or info is None or not is_absent(info.get("EndDate")):
        return
    info["EndDate"] = end
    _store(ctx, "SeriesInfo", info)
    ctx.change("21", "end_date", "add", None, end, end)


def _rule22(ctx: _Ctx) -> None:
    n = (_info(ctx.s_eom, "SeasonInfo") or {}).get("SequenceNumber")
    info = _info(ctx.eom, "SeasonInfo")
    if is_absent(n) or info is None or not is_absent(info.get("SequenceNumber")):
        return
    info["SequenceNumber"] = n
    ctx.change("22", "season_number", "add", None, n, n)


def _classes_rule(rule: str, info_name: str, cls: str, key: str,
                  parent: str) -> Callable[[_Ctx], None]:
    def run(ctx: _Ctx) -> None:
        """Every supplied class not present (exact) is added; the .NET season
        condition copied the season-NUMBER test and never ran (section 6)."""
        info = _info(ctx.eom, info_name)
        s_classes = _as_list((_info(ctx.s_eom, info_name) or {}).get(cls))
        if info is None or not s_classes:
            return
        have = _as_list(info.get(cls))
        cap = _cap(parent, cls)
        for c in s_classes:
            if any(_cf(c) == _cf(h) for h in have):
                continue
            if _full_cap_reached(ctx, rule, key, len(have), cap):
                continue
            have.append(c)
            ctx.change(rule, key, "add", None, c, c)
        _set(info, cls, have)
    return run


def _number(v: Any) -> tuple[str, str]:
    if isinstance(v, Mapping):
        return str(v.get("Number") or ""), str(v.get("Domain") or "")
    return str(v or ""), ""


def _sequence_rule(rule: str, name: str, key: str) -> Callable[[_Ctx], None]:
    def run(ctx: _Ctx) -> None:
        info = _info(ctx.eom, "EpisodeInfo")
        s_seq = (_info(ctx.s_eom, "EpisodeInfo") or {}).get("SequenceInfo")
        s_val = s_seq.get(name) if isinstance(s_seq, Mapping) else None
        if info is None or is_absent(s_val) or not _number(s_val)[0]:
            return
        seq = _sub(info, "SequenceInfo")
        if not is_absent(seq.get(name)):
            return
        seq[name] = copy.deepcopy(s_val)
        info["SequenceInfo"] = seq
        num, dom = _number(s_val)
        ctx.change(rule, f"{key}:{dom.lower()}", "add", None, num, num)
    return run


def _rule27(ctx: _Ctx) -> None:
    """AddMissingAlternateNumbers: a (number, domain) pair not present,
    case-insensitive, up to the schema maximum (the .NET capped at 1)."""
    info = _info(ctx.eom, "EpisodeInfo")
    s_seq = (_info(ctx.s_eom, "EpisodeInfo") or {}).get("SequenceInfo")
    s_nums = _as_list(s_seq.get("AlternateNumber")) if isinstance(s_seq, Mapping) else []
    if info is None or not s_nums:
        return
    seq = _sub(info, "SequenceInfo")
    have = _as_list(seq.get("AlternateNumber"))
    cap = _cap("sequence", "AlternateNumber")
    for n in s_nums:
        num, dom = _number(n)
        key = f"alternate_number:{dom.lower()}"
        if not num or any((_cf(num), _cf(dom)) == tuple(map(_cf, _number(h))) for h in have):
            continue
        if _full_cap_reached(ctx, "27", key, len(have), cap):
            continue
        have.append(copy.deepcopy(n))
        ctx.change("27", key, "add", None, num, num)
    if have:
        seq["AlternateNumber"] = have
        info["SequenceInfo"] = seq


def _rule28(ctx: _Ctx) -> None:
    slot = (_info(ctx.s_eom, "EpisodeInfo") or {}).get("TimeSlot")
    info = _info(ctx.eom, "EpisodeInfo")
    if is_absent(slot) or info is None or not is_absent(info.get("TimeSlot")):
        return
    info["TimeSlot"] = slot
    ctx.change("28", "time_slot", "add", None, slot, slot)


# -- post.1: the title swap (replace-class, post-process) -------------------------

# Codes that name no language a title can be in (ISO 639-2 special codes):
# they give the swap no signal, and an alternate tagged ``und`` must never be
# promoted because the record's OriginalLanguage is ``und`` too.
_NO_LANGUAGE = frozenset({"und", "zxx", "mul", "mis"})


def _primary_subtag(lang: object) -> str:
    """BCP 47 primary language subtag, case-folded: ``en-US`` fits ``en``."""
    return str(lang or "").strip().split("-")[0].casefold()


def _post1(ctx: _Ctx) -> None:
    """The title swap (.NET ``CorrectMismatchedTitleLanguageCountryOfOrigin``),
    corrected (operator, 2026-11-28): when the main title's language fits
    NONE of the record's OriginalLanguage codes and EXACTLY ONE alternate's
    does, the two titles exchange their whole content (text, ``lang``,
    ``titleClass``), so the old main title becomes that alternate, in its
    position. Languages compare by primary subtag. OriginalLanguage is the
    merged record's own, else (none of its own) the inherited one from the
    FullMetadata: inherited counts as present (4.2).

    No OriginalLanguage, or no fitting alternate: nothing, silently. Several
    fitting alternates, or a system-generated title on either side: a
    ``skipped`` entry, since a human may want to choose. The .NET step copied
    only the alternate's TEXT into the main title -- so an English main title
    became "Un film d'exemple" still tagged ``en`` -- left the alternate in
    place, let the last match win, and keyed on the first Country of Origin.
    """
    mains, alts = _titles(ctx.bod)
    if not mains or not isinstance(mains[0], dict) or not alts:
        return
    langs = _as_list(ctx.bod.get("OriginalLanguage"))
    if not langs and ctx.f_bod is not None:
        langs = _as_list(ctx.f_bod.get("OriginalLanguage"))
    codes = {_primary_subtag(_lang_parts(e)[0]) for e in langs} - _NO_LANGUAGE - {""}
    if not codes:
        return
    main = mains[0]
    if _primary_subtag(main.get("_lang")) in codes:
        return
    fits = [i for i, a in enumerate(alts)
            if isinstance(a, dict) and _primary_subtag(a.get("_lang")) in codes]
    if not fits:
        return
    if len(fits) > 1:
        ctx.skip("post.1", "title:primary",
                 f"{len(fits)} alternate titles fit the original language "
                 f"({', '.join(sorted(codes))}); no swap")
        return
    alt = alts[fits[0]]
    if _generated(main) or _generated(alt):
        ctx.skip("post.1", "title:primary", "a system-generated title is never swapped")
        return
    mains[0], alts[fits[0]] = alt, main
    ctx.bod["ResourceName"] = mains
    ctx.bod["AlternateResourceName"] = alts
    new_main, new_alt = _title_text(alt), _title_text(main)
    # Section 5.1: each title's text, lang and class is its own field. Report
    # what changed on each element, the main title first, keyed as rules 1
    # and 1a key them.
    for slot, before, after, text in (("primary", main, alt, new_main),
                                      ("alternate", alt, main, new_alt)):
        ctx.change("post.1", f"title:{slot}", "replace", _title_text(before),
                   _title_text(after), text)
        for attr, family in (("_lang", "title_language"), ("TitleClass", "title_class")):
            old, new = before.get(attr), after.get(attr)
            if _cf(old) == _cf(new):
                continue
            action = "add" if is_absent(old) else "remove" if is_absent(new) else "replace"
            ctx.change("post.1", f"{family}:{slot}", action, old, new, text)


# The pipeline, in RULES order. Kept as a table the conformance test can
# disable one entry of, to prove each fixture fails without its rule.
_PIPELINE: dict[str, Callable[[_Ctx], None]] = {
    "pre.1": _pre_titles,
    "pre.2": _pre_credits("Director", "pre.2"),
    "pre.3": _pre_credits("Actor", "pre.3"),
    "pre.4": _pre_orgs,
    "pre.5": _pre_authorities,
    "pre.6": _pre_countries,
    "pre.7": _pre_structural,
    "1": _rule1,
    "1a": _rule1a,
    "2": _rule2,
    "3": _rule3,
    "4": _date_rule("4"),
    "5": _date_rule("5"),
    "6": _date_rule("6"),
    "7": _rule7,
    "8": _rule8,
    "9": _languages("OriginalLanguage", "9", "original_language"),
    "10": _languages("VersionLanguage", "10", "version_language"),
    "11": _rule11,
    "12": _credits_rule("Director", "12"),
    "13": _credits_rule("Actor", "13"),
    "14": _rule14,
    "15": _rule15,
    "16": _rule16,
    "17": _rule17,
    "18a": _rule18a,
    "18": _rule18,
    "19": _rule19,
    "20": _rule20,
    "21": _rule21,
    "22": _rule22,
    "23": _classes_rule("23", "SeasonInfo", "SeasonClass", "season_class", "season"),
    "24": _classes_rule("24", "EpisodeInfo", "EpisodeClass", "episode_class", "episode"),
    "25": _sequence_rule("25", "DistributionNumber", "distribution_number"),
    "26": _sequence_rule("26", "HouseSequence", "house_sequence"),
    "27": _rule27,
    "28": _rule28,
    "post.1": _post1,
}


def merge(current: str | bytes | ET.Element,
          supplied: str | bytes | ET.Element | Mapping[str, Any],
          options: MergeOptions | None = None, *,
          full: str | bytes | ET.Element | None = None) -> ChangeReport:
    """Merge ``supplied`` into ``current`` under merge-rules 1.4.0.

    ``current`` is the registry's XML for the record: it must hold a
    ``SelfDefinedMetadata`` that is the record's MODIFICATION BASE, the
    registry's own editable form and exactly what a Modify replaces
    (python-tools fetches it with GetModBaseTool; operator OC-22), not a
    resolve of the self-defined view. It may also hold the ``FullMetadata``
    (a resolve message carrying both), or ``full`` gives it separately: it is
    read for comparison only (which values are inherited; rules 2, 4 to 6,
    8 to 13, 15 and post.1), and nothing in it reaches ``merged_xml`` unless
    the supplied record carries it too. ``supplied`` is XML (a self-defined or full block, or a
    creation element such as ``Basic``) or a standard record
    (``bmr_map.record_from_row``). Returns a ``ChangeReport``; ``merged_xml``
    is None when nothing changed. ``options.replace`` adds the replace-class
    rules (2, 4 to 7, post.1). Raises ``ValueError`` for input without the
    blocks named above.
    """
    opts = options or MergeOptions()
    base, full_block = _read_current(current, full)
    s_block = _read_supplied(supplied)
    bod = base.setdefault("BaseObjectData", {})
    eom = _sub(base, "ExtraObjectMetadata")
    ctx = _Ctx(
        bod=bod, eom=eom,
        s_bod=dict(s_block.get("BaseObjectData") or {}),
        s_eom=dict(s_block.get("ExtraObjectMetadata") or {}),
        f_bod=dict(full_block.get("BaseObjectData") or {}) if full_block else None,
        has_parent=any(isinstance(v, Mapping) and not is_absent(v.get("Parent"))
                       for v in eom.values()),
        opts=opts)
    steps = (["18"] if opts.altids_only
             else [r[0] for r in RULES if r[2] != "replace" or opts.replace])
    for rule in steps:
        _PIPELINE[rule](ctx)
    _set(base, "ExtraObjectMetadata", ctx.eom)
    changed = bool(ctx.changes)
    eidr_id = str(bod.get("ID") or "")
    lines = tuple(format_line(eidr_id, a.alt_type, a.value,
                              a.domain if a.alt_type == "Proprietary" else "", a.relation.strip())
                  for a in ctx.altid_adds) if eidr_id else ()
    return ChangeReport(
        changed=changed,
        merged_xml=record_to_xml({"SelfDefinedMetadata": base}) if changed else None,
        changes=tuple(ctx.changes), conflicts=tuple(ctx.conflicts),
        skipped=tuple(ctx.skipped), altid_lines=lines)
