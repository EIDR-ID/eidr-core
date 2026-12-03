"""AltIDTool input-file I/O — THE shared line format implementation.

The EIDR AltIDTool consumes tab-separated lines:

    EIDR_ID <TAB> Type <TAB> Value [<TAB> Domain] [<TAB> Relation]

Canonical composition rules (extracted 2026-08-04 from eidr-wikidata
``bmr/altidtool.py``, the production feed generator — register Phase 3
item 3 / OVERLAPS row 4; format contract: ``specs/altidtool-format.md``):

* No header line.
* **Named types** (IMDB, ISAN, …) carry NO Domain column; **Proprietary**
  rows carry the domain in column 4.
* **Relation is emitted only when non-empty** (blank/absent ≡ IsSameAs to
  the registry). When a named-type row needs a Relation (e.g. Deprecated),
  an EMPTY Domain placeholder keeps the tab positions consistent, so
  Relation is always column 5 when present.
* Lines are therefore 3, 4, or 5 columns wide. ``parse_line`` accepts all
  three shapes (and tolerates BMRtoAltID's fixed-5 output, where trailing
  empties collapse to the same row). It refuses an empty Value and a ``//``
  comment, which are not additions (0.68.0).

Edit files (``parse_edit_line``) may also hold REMOVAL lines (spec v1.1,
narrowed by v1.6 on the operator's ruling of 2026-10-19): ``ID<TAB>Type``
removes every Alt ID of a named type, ``ID<TAB>Proprietary<TAB><TAB>Domain``
removes every Proprietary Alt ID of that domain, and every other removal is
refused -- above all any spelling that would remove ALL of a record's Alt
IDs, and a bare ``Proprietary`` removal that names no domain.
``format_removal`` writes exactly those two forms. It asks ``parse_edit_line``
for the verdict on every line it composes, so the writer and the reader
cannot disagree about which removals exist.

BMR-Review's dedupe pipeline does not emit this format; MCP's
``eidrtoaltid.py`` is a different artifact (an extract REPORT with a header
and its own columns) and is deliberately NOT unified here.

What else lives here, and why
-----------------------------
The module holds three groups, not only the line format described above:

* **The AltIDTool line format** (``AltIdRow``, ``format_line``,
  ``write_lines``, ``parse_line``, ``parse_edit_line``, ``format_removal``,
  ``AltIdRemoval``, ``emission_problem``, ``multi_form_domains``): for
  python-tools' AltIDTool and every writer of AltIDTool files (eidr-wikidata,
  BMRtoAltID).
* **The audit ladder's identity vocabulary** (``IS_SAME_AS``, ``AltId``,
  ``kind_key``, ``is_audited``, ``is_single_form``, ``same_relation``,
  ``offered_once``, ``is_identity_relation``, ``identity_relation_sql``):
  here, not in the altid_audit module, because altid_audit cannot be
  vendored (its db_schemas dependency reads package data by a literal
  package name), and merge rule 18 needs the same vocabulary in a vendored
  copy. altid_audit re-exports it; BMRtoAltID uses it.
* **eidr-wikidata's value checks** (``value_uri_problem``,
  ``apply_altid_corrections``): its validator's rules, which the merge
  engine also calls, so python-tools' MergeTool depends on them through its
  vendored merge.
"""
from __future__ import annotations

import functools
import os
import re
from collections.abc import Iterable
from typing import NamedTuple

__all__ = ["AltIdRow", "AltIdRemoval", "format_line", "write_lines", "parse_line",
           "multi_form_domains",
           "parse_edit_line", "format_removal",
           "is_identity_relation", "identity_relation_sql",
           "emission_problem", "ALT_ID_RELATIONS",
           "IS_SAME_AS", "AltId", "kind_key", "is_audited", "is_single_form",
           "same_relation", "offered_once",
           "value_uri_problem", "apply_altid_corrections"]


class AltIdRow(NamedTuple):
    eidr_id: str
    alt_type: str
    value: str
    domain: str = ""
    relation: str = ""


class AltIdRemoval(NamedTuple):
    """A REMOVAL line from an AltIDTool edit file (spec v1.1; narrowed v1.6).

    ``parse_edit_line`` returns one of two shapes, and only these:

    * ``AltIdRemoval(id, "IMDB")`` -- remove every Alt ID of that NAMED type
      (``ID<TAB>IMDB``, or the same with an empty Value).
    * ``AltIdRemoval(id, "Proprietary", "themoviedb.org/movie")`` -- remove
      every Proprietary Alt ID whose domain is ``domain``
      (``ID<TAB>Proprietary<TAB><TAB>Domain``).

    ``alt_type`` is never empty and a Proprietary removal always carries its
    domain. Operator ruling, 2026-10-19: "Refuse removing all alt IDs. The
    pattern ID<tab>Proprietary<tab><tab>Domain should remove all IDs of that
    domain only (Proprietary by itself without a domain should be refused)."
    Before v1.6 a one-column line (or ``ID<TAB>``, ``ID<TAB><TAB>``) came back
    as ``AltIdRemoval(id, "")``, a remove-EVERYTHING sentinel that stray tabs
    could produce, and ``ID<TAB>Proprietary<TAB><TAB>Domain`` came back with
    the domain dropped -- a removal of every domain. Both are now refused or
    carried, so a caller that acts on ``alt_type`` alone would over-remove
    on a Proprietary line: act on ``domain`` too.

    ``domain`` was added in v1.6 with a default, so ``AltIdRemoval(id, t)``
    still constructs and attribute access is unchanged; a caller that unpacks
    a removal positionally into two names must take three. Producers in this
    portfolio never emit removals (they add); the python-tools ``AltIDTool``
    applies them, and it vendors this module.
    """
    eidr_id: str
    alt_type: str = ""
    domain: str = ""


def format_line(eidr_id: str, alt_type: str, value: str,
                domain: str = "", relation: str = "") -> str:
    """Compose one AltIDTool line per the canonical rules above."""
    if domain:
        line = f"{eidr_id}\t{alt_type}\t{value}\t{domain}"
        if relation:
            line = f"{line}\t{relation}"
    else:
        if relation:
            # empty Domain placeholder keeps Relation at column 5
            line = f"{eidr_id}\t{alt_type}\t{value}\t\t{relation}"
        else:
            line = f"{eidr_id}\t{alt_type}\t{value}"
    return line


def write_lines(path: str | os.PathLike[str],
                rows: Iterable[AltIdRow | tuple[str, ...]]) -> int:
    """Write rows (AltIdRow or plain tuples) to ``path`` as an AltIDTool
    input file (UTF-8, LF). Returns the row count."""
    n = 0
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(format_line(*r) + "\n")
            n += 1
    return n


def parse_line(line: str) -> AltIdRow:
    """Parse a 3/4/5-column AltIDTool ADDITION line back into an AltIdRow.

    Strict: raises ``ValueError`` for anything that is not an addition --
    a width outside 3-5, a ``//`` comment line, an EMPTY (or
    whitespace-only) EIDR ID, or an EMPTY (or whitespace-only) Value. Use
    ``parse_edit_line`` to read edit files, which may hold removals and
    comments.

    Columns come back VERBATIM, untrimmed: this reads exactly what
    ``format_line`` wrote, so ``format_line(*parse_line(line)) == line`` for
    any line it accepts, padding included. ``parse_edit_line`` trims each
    column (the AltIDTool's own reading), so the two differ on a padded
    line. The difference is deliberate: eidr-wikidata reads back lines
    format_line wrote and probes the mirror with those exact values (FCR
    BR-09, owner ruling 2026-12-02).
    """
    body = line.rstrip("\r\n")
    # A comment is not an addition. Before 0.68.0 a ``//`` line with enough
    # tabs came back as a row whose eidr_id was the comment text (dictionary
    # audit 2026-10-02; 0.68.0).
    if body.lstrip().startswith("//"):
        raise ValueError(f"not an AltIDTool line (a // comment): {line!r}")
    parts = body.split("\t")
    if not 3 <= len(parts) <= 5:
        raise ValueError(f"not an AltIDTool line ({len(parts)} columns): {line!r}")
    # An addition with no record to attach to: the AltIDTool cannot place
    # it. parse_edit_line refused it already; parse_line returned it, so a
    # feed with a blank ID column parsed cleanly and failed only at the tool
    # (FCR BR-09). Same message as parse_edit_line's.
    if not parts[0].strip():
        raise ValueError(f"not an AltIDTool edit line (no EIDR ID in column 1): {line!r}")
    # The spec reads a three-column line with an empty Value as a REMOVAL of
    # the type (v1.1), so returning it as an addition with value '' handed a
    # removal to code that only knows additions -- the accident parse_line's
    # strictness exists to prevent (dictionary audit 2026-10-02; 0.68.0).
    if not parts[2].strip():
        raise ValueError(f"not an AltIDTool addition (empty Value; the spec reads "
                         f"this as a removal -- use parse_edit_line): {line!r}")
    parts += [""] * (5 - len(parts))
    return AltIdRow(*parts)


def parse_edit_line(line: str) -> AltIdRow | AltIdRemoval | None:
    """Parse one line of an AltIDTool EDIT file: an addition (``AltIdRow``),
    a removal (``AltIdRemoval``), or ``None`` for a blank or ``//`` comment
    line. ``parse_line`` stays strict (3-5 columns, no comments, no empty
    Value) because the feed generators that call it must never emit a removal
    by accident; this function reads the edit-file superset (less one line
    ``parse_line`` still takes: an addition with an empty Type, refused here).

    Removals (spec v1.6, operator ruling 2026-10-19) -- a line is a removal
    when its Value is empty or absent:

    * ``ID<TAB>Type`` with a NAMED type -> ``AltIdRemoval(id, type)``.
    * ``ID<TAB>Proprietary<TAB><TAB>Domain`` -> ``AltIdRemoval(id,
      "Proprietary", domain)``: that domain's Proprietary Alt IDs only.

    Raises ``ValueError`` for every other removal: an empty Type (``ID``,
    ``ID<TAB>``, ``ID<TAB><TAB>``, ``ID<TAB><TAB><TAB>Domain``, ...), which
    would remove ALL of the record's Alt IDs; ``Proprietary`` with no domain;
    a Domain on a named-type removal; and a Relation on any removal. It also
    raises for an addition with an empty Type (``ID<TAB><TAB>value``), and
    for a line with no EIDR ID or more than five columns.

    Whitespace: only the line terminator is stripped before splitting -- a
    tab is significant and an empty domain column between type and relation
    carries meaning; each column's own surrounding whitespace is trimmed.
    Trailing empty columns (the fixed-5 dialect) change nothing.
    """
    body = line.rstrip("\r\n")
    if not body.strip() or body.lstrip().startswith("//"):
        return None
    cols = [c.strip() for c in body.split("\t")]
    if not cols[0]:
        raise ValueError(f"not an AltIDTool edit line (no EIDR ID in column 1): {line!r}")
    if len(cols) > 5:
        raise ValueError(f"not an AltIDTool line ({len(cols)} columns): {line!r}")
    # One- and two-column lines are padded like the rest, so every width is
    # judged by the same column rules below rather than by its width.
    cols += [""] * (5 - len(cols))
    eidr_id, alt_type, value, domain, relation = cols
    if value:
        # An addition the AltIDTool cannot place: it needs a Type. Before
        # v1.6 this came back as an AltIdRow with alt_type '' (dictionary
        # audit 2026-10-02; operator ruling 2026-10-19).
        if not alt_type:
            raise ValueError(f"not an AltIDTool line (a Value with no Type): {line!r}")
        return AltIdRow(*cols)
    # A removal. Each refusal below is a line whose literal reading removes
    # more than its author can have meant -- the failure is silent and lands
    # on the registry, so the parser refuses rather than guesses.
    if not alt_type:
        # Remove-all, however it is spelled. Stray tabs after an ID used to
        # produce it (``ID<TAB>``, ``ID<TAB><TAB>``), and so did a domain
        # with no type (``ID<TAB><TAB><TAB>Domain``): ruling 2026-10-19,
        # "Refuse removing
        # all alt IDs."
        raise ValueError(f"refused: an AltIDTool removal with no Type would remove "
                         f"every Alt ID on the record (spec v1.6): {line!r}")
    if relation:
        # The spec gives a removal no Relation; ignoring one would remove
        # every relation's IDs when the author asked for one relation's.
        raise ValueError(f"refused: an AltIDTool removal carries no Relation "
                         f"(spec v1.6): {line!r}")
    if alt_type.casefold() == "proprietary":
        if not domain:
            # Ruling 2026-10-19: "Proprietary by itself without a domain
            # should be refused" -- it would remove every domain's IDs.
            raise ValueError(f"refused: a Proprietary removal must name its Domain "
                             f"(ID<TAB>Proprietary<TAB><TAB>Domain; spec v1.6): {line!r}")
        return AltIdRemoval(eidr_id, alt_type, domain)
    if domain:
        # Domain qualifies Proprietary only (column table). On a named type
        # it cannot narrow the removal, so honouring the line would remove
        # the whole type when its author meant less.
        raise ValueError(f"refused: a Domain belongs to Proprietary removals only "
                         f"(spec v1.6): {line!r}")
    return AltIdRemoval(eidr_id, alt_type)


def format_removal(eidr_id: str, alt_type: str, domain: str = "") -> str:
    """Compose one REMOVAL line for an AltIDTool edit file (spec v1.6).

    Writes the only two removals v1.6 accepts, and nothing else:

    * ``format_removal(id, "IMDB")`` -> ``ID<TAB>IMDB``: remove every Alt ID
      of that named type.
    * ``format_removal(id, "Proprietary", "themoviedb.org/movie")`` ->
      ``ID<TAB>Proprietary<TAB><TAB>themoviedb.org/movie``: remove the
      Proprietary Alt IDs of that domain only.

    Raises ``ValueError`` for every form v1.6 refuses -- an empty Type (a
    remove-all), ``Proprietary`` with no domain, a domain on a named type --
    and for any field the line could not carry intact: a tab, CR or LF
    inside a field, surrounding whitespace (the reader trims it), an empty
    EIDR ID, or one starting with ``//`` (the reader takes the line for a
    comment). The guarantee is ``parse_edit_line(format_removal(i, t, d)) ==
    AltIdRemoval(i, t, d)`` whenever this returns.

    Returns the line without a newline, like ``format_line``. The type and
    domain are written as given; ``proprietary`` in any case is Proprietary,
    as the reader treats it.
    """
    # Requested by eidr-imdb (R4.1g, 2026-11-24), which wrote
    # f"{eidr_id}\tIMDB\n" by hand. A removal is the one AltIDTool line whose
    # mistakes delete registry data, so the hand-written form is the thing to
    # replace, not to copy.
    for label, field in (("EIDR ID", eidr_id), ("Type", alt_type), ("Domain", domain)):
        # A tab adds a column and a line break ends the line, so either would
        # let the file say something other than what was asked. The reader
        # never sees an interior newline (it gets one line at a time), so this
        # check cannot be left to it.
        if any(c in field for c in "\t\r\n"):
            raise ValueError(f"refused: the {label} of an AltIDTool removal contains a "
                             f"tab or line break: {field!r}")
    line = (f"{eidr_id}\t{alt_type}\t\t{domain}" if domain
            else f"{eidr_id}\t{alt_type}")
    # The verdict is the parser's, not a second copy of its rules: every
    # form v1.6 refuses raises here with the parser's own reason, and a
    # ruling that changes the parser changes this writer with it.
    parsed = parse_edit_line(line)
    expected = AltIdRemoval(eidr_id, alt_type, domain)
    # Whatever the parser accepts but reads differently (padding it trims, an
    # ID it takes for a comment) is refused too, so a file built from these
    # lines reads back as exactly the removals its author asked for.
    if not isinstance(parsed, AltIdRemoval) or parsed != expected:
        raise ValueError(f"refused: {line!r} would read back as {parsed!r}, not as "
                         f"{expected!r} (check for surrounding whitespace or a "
                         f"leading //)")
    return line


@functools.lru_cache(maxsize=1)
def multi_form_domains() -> frozenset[str]:
    """Proprietary domains exempt from rule 6 (altidtool-format v1.5), lowercase.

    Rule 6 withholds a second ``IsSameAs`` value of one Kind as a conflict.
    A handful of Kinds are multi-valued BY REGISTRY PRACTICE -- most records
    carrying them already hold several identity values -- and rule 6 must not
    fire there. The set is DECLARED in ``multi_form_kinds.json``, beside this
    module, with the measurement that justifies each entry, because it cannot
    be derived:
    v1.3 derived it from ``uri_mapping.json`` entry counts and that was wrong
    on both counts measured 2026-09-26 (duplicate entries are alternate URL
    templates of one form; ``trakt.tv`` numeric and ``trakt.tv/movies`` slug
    are separate registry Kinds, and ``trakt.tv`` holds 20,931 numeric values
    with two records carrying more than one).

    Hosted here, not in a consumer, because it is portfolio data about the
    registry: BMRtoAltID (row audit, T10) and eidr-wikidata (AltIDTool writer)
    must exempt the same Kinds, and BMRtoAltID has no domain table of its own.
    Compare a Kind's domain lowercased; named types (IMDB, ISAN, ...) are
    never in the set.

    An entry is listed on one of two bases, each recorded in the file
    (v1.5, 2026-10-02): ``measured`` (the registry's own practice, above) or
    ``ruled`` -- the operator declares a Kind two-form when its identifiers
    come in two forms nobody outside the registrant can reconcile
    (``mediafilm.ca``: numeric and ``mf-tt-N``, disjoint number ranges).
    Callers see one set either way; the basis matters only to whoever
    reviews the list.

    Read once per process and cached (FCR BP-06): merge() asks for the set
    on every call that needs rule 6, so a MergeTool run re-read the file
    once per row. The file is package data, which changes only with a
    reinstall or a vendor re-sync, and both start a new process. The result
    is a frozenset, so sharing it is safe. A missing file raises and is not
    cached, so a later call after a repair reads it. ``cache_clear()``
    forces a re-read.
    """
    import json
    from importlib.resources import files

    # The file lives INSIDE this package and is found through ``__name__``,
    # never a literal package name. Both halves are for vendoring: the tool
    # copies a module's own directory, package data included, and refuses a
    # module whose text still names its own package (the residual-reference
    # rule; a literal name froze python-tools' copy at 0.34.1 from 0.39.0 on,
    # dictionary audit 2026-10-02). Until 2026-11-29 the file sat in the
    # package's top-level specs/, outside every vendored module, so a copy
    # could not call this and python-tools kept a byte copy of the list
    # (its handoff of 2026-11-28, ask 3a). Now a copy synced from a commit
    # that carries the file reads the same list as eidr-core itself.
    data = files(__name__) / "multi_form_kinds.json"
    if not data.is_file():
        # Reached only by a broken install, or a vendored copy with a file
        # deleted (which the vendoring tool's check reports as drift). Name
        # the file and the remedy rather than a bare FileNotFoundError.
        raise RuntimeError(
            "multi_form_domains() reads multi_form_kinds.json beside the "
            "altidtool_io module, and it is missing; reinstall eidr-core, or "
            "re-sync the vendored copy")
    raw = json.loads(data.read_text(encoding="utf-8"))
    return frozenset(str(e["domain"]).strip().lower() for e in raw["domains"])


# -- the identity relation (0.47.0, BMR-Review's proposal) -------------------
# Rule 1 of altidtool-format: a blank relation MEANS IsSameAs, so "is this Alt
# ID an identity link?" admits a missing relation, an empty one and IsSameAs.
# The portfolio wrote that test out in about twenty places, and the copies are
# where it went wrong: on 2026-09-23 the mirror stored every absent relation
# as '' while the identity predicates admitted only NULL, and 69.6% of IMDb
# identity links were invisible to them. One definition, in both forms.

_IDENTITY_RELATIONS = frozenset({"", "issameas"})
_SQL_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?")


def is_identity_relation(relation: object) -> bool:
    """True when an Alt ID with this relation is an identity link.

    ``None``, an empty or whitespace-only string, and ``IsSameAs`` in any case
    are identity; any other relation (``IsDerivedFrom``, ``Deprecated``,
    ``IsEntirelyContainedBy``, ...) is not.
    """
    return relation is None or str(relation).strip().casefold() in _IDENTITY_RELATIONS


def identity_relation_sql(column: str = "relation") -> str:
    """The same test as a SQL condition for mirror queries.

    Returns ``(<column> IS NULL OR <column> = '' OR <column> = 'IsSameAs')``.
    ``column`` must be a plain identifier, optionally table-qualified
    (``a.relation``); anything else raises ``ValueError``, because this builds
    SQL text and must never carry a caller's data into it. The SQL compares
    ``IsSameAs`` exactly, as the mirror stores it; the Python test also folds
    case and whitespace.
    """
    if not _SQL_IDENTIFIER.fullmatch(column or ""):
        raise ValueError(f"not a SQL column identifier: {column!r}")
    return f"({column} IS NULL OR {column} = '' OR {column} = 'IsSameAs')"



# -- fit to write (0.54.0, reconciliation C5) --------------------------------
# Extracted from BMRtoAltID ``emit.emission_problem`` (content-sha1
# 64cb667f788b). The two checks are constraints of THIS format, not of any one
# producer: AltIDTool needs a Type, and its input is ASCII. Every producer of
# the format needs them, so they live beside ``format_line``.

_EMISSION_FIELDS = ("EIDR ID", "Alt ID Type", "Alt ID Value", "Alt ID Domain",
                    "Alt ID Relation")

# The relations the EIDR 2.7.0 schema allows (common.xsd
# ``alternateIDRelationType``), spelled exactly as the XSD enumerates them:
# the registry compares case-sensitively, so ``isSameAs`` is refused. Kept as
# a literal, not read from the bundled XSD, because this module must vendor
# on its own (python-tools carries it) and the XSDs are mddf_json's package
# data, outside altidtool_io's closure;
# tests/test_altidtool_io.py asserts it equals the enumeration merge reads,
# so a schema update that changes the list fails the suite here.
ALT_ID_RELATIONS: frozenset[str] = frozenset({
    "ContainsAllOf", "ContainsPartOf", "DepictsEvent", "Deprecated", "Duplicate",
    "HasCueSheet", "HasSoundRecording", "IsDerivedFrom", "IsEntirelyContainedBy",
    "IsPartiallyContainedBy", "IsSameAs", "IsSourceOf", "Other",
})


def _relation_accepted(relation: str | None) -> bool:
    """Would the registry take this relation as written? Blank (IsSameAs)
    or exactly one of ``ALT_ID_RELATIONS`` after stripping. One predicate for
    ``emission_problem``'s refusal and ``offered_once``'s choice of which
    repeat to keep, so the copy offered_once keeps is never the one the
    emission check then refuses while an acceptable copy was dropped."""
    rel = (relation or "").strip()
    return not rel or rel in ALT_ID_RELATIONS

# Alt ID types the registry assigns itself and never accepts from a
# submitter (operator ruling 2026-11-28: "A ShortDOI Alt ID is assigned by
# the registry and must never be supplied"). Compared case-insensitively: a
# sheet that spells it ``shortdoi`` still means the registry's own type.
_SYSTEM_ASSIGNED_TYPES = frozenset({"shortdoi"})


def emission_problem(row: AltIdRow, *, source: str = "") -> tuple[str, str] | None:
    """Why this line cannot be written, or ``None`` if it can.

    Returns ``(error_class, detail)``, with ``error_class`` one of, in the
    order checked:

    * ``MISSING_ALT_ID_TYPE`` -- no Type; AltIDTool needs one.
    * ``ALT_ID_SYSTEM_ASSIGNED`` -- a type the registry assigns itself
      (``ShortDOI``, any case), which a submitter must never supply.
    * ``ALT_ID_INVALID_RELATION`` -- a non-blank relation that is not
      exactly one of ``ALT_ID_RELATIONS`` (case-sensitive, as the XSD is;
      surrounding whitespace is ignored because the AltIDTool trims each
      column). A blank relation is IsSameAs and always fine.
    * ``NON_ASCII_VALUE`` -- any field outside ASCII.

    The source's defects come first and the transport's limit (non-ASCII)
    last: a defect is fixed in the source, so it is the more useful thing to
    report. ``source`` names where the Alt ID came from (a BMR sheet's column
    header); when given, the missing-Type detail says the Type was to come
    from that column's Domain, which is how a BMR sheet carries it.

    One function for every producer: C5 ``altid_audit``, BMRtoAltID and
    ``merge`` rule 18.7 all refuse through it, so they cannot disagree about
    which line the registry would take (2026-11-28: before, a relation such
    as a stray QID passed here and the registry refused the line).
    """
    if not row.alt_type:
        if source:
            detail = (f"Column {source!r} has a value but its Domain column is "
                      f"empty, so no Alt ID Type can be derived.")
        else:
            detail = (f"Alt ID value {row.value!r} has no Alt ID Type; AltIDTool "
                      f"requires one.")
        return ("MISSING_ALT_ID_TYPE", detail)
    if row.alt_type.strip().casefold() in _SYSTEM_ASSIGNED_TYPES:
        return ("ALT_ID_SYSTEM_ASSIGNED",
                f"Alt ID Type {row.alt_type!r} is assigned by the registry and must never "
                f"be supplied (value {row.value!r}).")
    if not _relation_accepted(row.relation):
        # BMRtoAltID measured 45 such cells over 228 sheets (2026-11-28):
        # QIDs and column-shifted values in the relation column. Written,
        # each was a line the registry refuses.
        return ("ALT_ID_INVALID_RELATION",
                f"Alt ID Relation {row.relation!r} is not a relation of the EIDR schema "
                f"(one of {', '.join(sorted(ALT_ID_RELATIONS))}, exactly as spelled; "
                f"blank means IsSameAs).")
    for label, value in zip(_EMISSION_FIELDS, (row.eidr_id, row.alt_type, row.value,
                                                row.domain, row.relation), strict=True):
        if value and not value.isascii():
            return ("NON_ASCII_VALUE",
                    f"{label} contains non-ASCII characters ({value!r}); AltIDTool "
                    f"input must be ASCII.")
    return None


# -- Alt-ID identity helpers (moved here from altid_audit, 2026-11-26) -------
# C5's per-Alt-ID identity vocabulary: the tuple a source asserts, its Kind,
# whether rule 6 applies to it and whether two relations are one. Defined
# here, beside is_identity_relation and multi_form_domains which they build
# on, because the merge engine (rule 18, S3) must agree with the audit ladder
# AND vendor, and altid_audit cannot vendor (its db_schemas dependency reads
# package data by a literal package name). altid_audit re-exports every name,
# so its callers are unchanged and there is one definition.

# Blank/NULL is the registry default and means IsSameAs (BMRtoAltID ruling
# 2026-08-26; specs/altidtool-format.md column 5).
IS_SAME_AS = "IsSameAs"

class AltId(NamedTuple):
    """One Alt ID as its source asserts it.

    Field order is BMRtoAltID's, so its tuples pass unchanged. ``source``
    names where the Alt ID came from (a sheet's column header) and is quoted
    in findings: an operator looking at a conflict needs to know which of 200
    columns to open. It plays no part in the audit.
    """

    alt_type: str
    domain: str
    value: str
    relation: str = ""
    source: str = ""

    @property
    def kind(self) -> tuple[str, str]:
        """The duplicate-identity key: Kind ``(Type, Domain)``.

        Register R8 (closed): a blank Domain matches only blank, never by
        resolved URL, so the IMDB type and the imdb.com domain stay two Kinds.
        """
        return (self.alt_type, self.domain)


def kind_key(alt: AltId) -> tuple[str, str, str]:
    """Full R8 identity: Kind ``(Type, Domain)`` plus value."""
    return (alt.alt_type, alt.domain, alt.value)


def is_audited(alt: AltId) -> bool:
    """True when this Alt ID asserts identity, so the audit tests it."""
    return is_identity_relation(alt.relation)


def is_single_form(alt: AltId, multi_form_domains: frozenset[str] | None) -> bool:
    """Does rule 6 apply to this Alt ID's Kind?

    Every named type is single-form. A Proprietary Kind is single-form unless
    its domain is in the multi-form set; with no set, unknown means exempt.
    """
    if alt.alt_type != "Proprietary":
        return True
    if multi_form_domains is None:
        return False
    return alt.domain.strip().casefold() not in multi_form_domains


def same_relation(existing: set[str], relation: str) -> bool:
    """Does ``relation`` match one the record already carries?

    Blank and ``IsSameAs`` are one relation on both sides; otherwise the
    names compare case-insensitively.
    """
    want = _norm_relation(relation)
    return any(_norm_relation(r) == want for r in existing)


def _norm_relation(rel: str) -> str:
    # One spelling per relation, so rule 7 on the record and the two-relation
    # check on the row (2026-11-24) cannot disagree about what "the same
    # relation" is.
    rel = (rel or "").strip()
    return IS_SAME_AS.casefold() if not rel else rel.casefold()


def offered_once(alts: Iterable[AltId]
                 ) -> tuple[list[AltId], frozenset[tuple[str, str, str]]]:
    """``alts`` with exact repeats dropped, and the Kind+values (``kind_key``)
    offered under more than one relation.

    Operator, 2026-11-24: one Kind+value never sits on a record twice,
    whatever the relation. A repeat under the same relation (blank =
    IsSameAs, otherwise case-insensitive, as ``same_relation``) is one line.
    The copy kept is the first whose relation the registry accepts as
    written (blank, or spelled exactly as in ``ALT_ID_RELATIONS``, the test
    ``emission_problem`` applies); when no copy is spelled acceptably, the
    first occurrence, as before. The kept copy takes the first occurrence's
    place in the output, so column order moves no line. (2026-11-29,
    BMRtoAltID's handoff of 2026-11-28 section 4: with columns
    ``deprecated``, ``Deprecated`` the first occurrence was kept, which the
    emission check then refused, so C5 wrote nothing while merge, which
    validates before collapsing, wrote ``Deprecated``; column order decided
    whether the valid copy was written.) Under two relations the source contradicts
    itself and nothing here can say which it means, so the CALLER withholds
    every copy of each Kind+value in ``split`` (``ALT_ID_RELATION_CONFLICT``);
    this function only names them, because what "withheld" means (a finding,
    a conflict, a dropped row) is each caller's.

    A blank value is never in ``split``: it is no Alt ID to contradict, and
    the emission or schema check owns it (it is refused there whatever its
    relation), so naming it here would report one defect twice.

    The rule lived in three places that had drifted -- C5's private
    ``_unique`` (which already left a blank value out), merge rule 18's
    inline block (which did not) and BMRtoAltID's ``extract.offered_once``
    -- and became this one function on 2026-11-28 (BMRtoAltID's proposal).
    The return shape is BMRtoAltID's, so its callers can switch unchanged.
    """
    # Where each (Kind+value, relation) group's kept copy sits in ``out``, so
    # a later, acceptably spelled repeat can replace a miscased first one in
    # place.
    kept: dict[tuple[tuple[str, str, str], str], int] = {}
    relations: dict[tuple[str, str, str], set[str]] = {}
    out: list[AltId] = []
    for alt in alts:
        key, rel = kind_key(alt), _norm_relation(alt.relation)
        relations.setdefault(key, set()).add(rel)
        at = kept.get((key, rel))
        if at is None:
            kept[(key, rel)] = len(out)
            out.append(alt)
        elif (not _relation_accepted(out[at].relation)
              and _relation_accepted(alt.relation)):
            out[at] = alt
    split = frozenset(k for k, rels in relations.items() if len(rels) > 1 and k[2])
    return out, split


# -- value checks and corrections (extracted 2026-11-28 from eidr-wikidata) ---
# From eidr-wikidata ``src/eidr_wikidata/bmr/validator.py`` (last changed in
# its commit 17388ab): the URI-safety part of ``validate_alt_id`` and
# ``apply_altid_corrections``, verbatim in behaviour. merge rule 18.7 named
# them as "further checks ... not extracted, not applied"; extracted here
# (stdlib only, so the module still vendors) so merge applies them and
# eidr-wikidata can adopt them in a later cycle. Left in eidr-wikidata, as
# its own source policy rather than a property of the format: the excluded
# domains, the Wikidata-property-as-domain test, the "domain has a period"
# test (merge checks the domain against the schema's constrainedURIType
# instead) and its case-insensitive copy of the schema patterns (merge reads
# the schema's own, case-sensitively).

# Characters not allowed unescaped in a URI value (validator._INVALID_CHARS_RE).
_URI_UNSAFE = re.compile(r'[\s{}\[\]|\\^`<>]')
# A Wolfram-style entity reference pasted in as a value, e.g.
# Entity["Movie", "MoiEtMonBlanc::9h8j3"] (validator._ENTITY_REF_RE; seen in
# eidr-wikidata's 2026-04-25 run).
_ENTITY_REF = re.compile(r'Entity\[')
_WHITESPACE = re.compile(r'\s')


def value_uri_problem(value: str) -> str | None:
    """Why ``value`` is not safe as an Alt ID value in a URI, or ``None``.

    The checks of eidr-wikidata's ``validate_alt_id`` that look at the value
    alone, in its order, after trimming: empty, internal whitespace, a
    character that is not allowed unescaped in a URI (braces, square
    brackets, pipe, backslash, caret, backtick, angle brackets),
    entity-reference syntax. Returns the reason as prose.

    merge applies it to Proprietary values only (merge-rules 3.3, 18.7): a
    named type is held to its own schema pattern instead, and some named
    types legitimately carry such characters (a SICI-style DOI holds ``<``
    and ``>``).
    """
    value = (value or "").strip()
    if not value:
        return "empty value"
    if _WHITESPACE.search(value):
        return f"internal whitespace in value: {value!r}"
    if _URI_UNSAFE.search(value):
        return f"invalid URI characters in value: {value!r}"
    if _ENTITY_REF.search(value):
        return f"entity reference syntax in value: {value!r}"
    return None


def apply_altid_corrections(alt_type: str, value: str,
                            domain: str = "") -> tuple[str, str, str]:
    """Type-specific corrections; returns ``(alt_type, value, domain)``.

    eidr-wikidata's corrections, verbatim:

    * ``AMG``: the first character upper-cased (``v123`` -> ``V123``; the
      schema pattern is ``[VE]\\d{1,9}``, case-sensitive).
    * ``ISAN`` whose value is twelve characters once dashes and spaces are
      removed (three groups of four, no check digit): a serial ISAN, which
      the ISAN type cannot hold, becomes ``Proprietary`` in domain
      ``isan.org/serial`` (a Kind of the registry's URI mapping).

    Anything else comes back unchanged. A caller that applies a correction
    must say so where a human can see it (merge reports it in ``skipped``);
    a silent correction is a value nobody supplied.
    """
    if alt_type == "AMG":
        value = value[0].upper() + value[1:] if value else value

    if alt_type == "ISAN":
        stripped = value.replace("-", "").replace(" ", "")
        if len(stripped) == 12:
            return "Proprietary", value, "isan.org/serial"

    return alt_type, value, domain
