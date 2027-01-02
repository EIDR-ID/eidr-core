# AltIDTool Input File Format (SPEC v1.9)

**Status:** landed 2026-08-04 (register R9 / Phase 3 item 3). The reference
implementation is **`eidr_core.altidtool_io`** (`format_line` / `write_lines`
/ `parse_line`); the production feed generator (eidr-wikidata
`bmr/altidtool.py`) composes every line through it.

## The format

Tab-separated, UTF-8, LF line endings, **no header line**:

    EIDR_ID <TAB> Type <TAB> Value [<TAB> Domain] [<TAB> Relation]

| Column | Content | Rules |
|---|---|---|
| 1 | EIDR ID | `10.5240/…` of the record receiving the Alt ID |
| 2 | Type | A named EIDR Alt ID type (IMDB, ISAN, …) or `Proprietary` |
| 3 | Value | The identifier value (URI-safe; validated upstream) |
| 4 | Domain | ONLY for `Proprietary` rows (the qualified altIdDomain). Named types leave it out — except as an EMPTY placeholder when column 5 is present |
| 5 | Relation | ONLY when non-empty. **Blank/absent ≡ IsSameAs** (the registry default). Known non-default values in production feeds: `Deprecated`, `IsEntirelyContainedBy` |

Lines are therefore **3, 4, or 5 columns wide**:

    10.5240/AAAA-…-X	IMDB	tt0133093
    10.5240/AAAA-…-X	Proprietary	603	themoviedb.org/movie
    10.5240/AAAA-…-X	IMDB	tt9999999		Deprecated
    10.5240/AAAA-…-X	Proprietary	Q42	wikidata.org	IsEntirelyContainedBy

## Known producers and their conformance

| Producer | Shape | Status |
|---|---|---|
| eidr-wikidata `bmr/altidtool.py` (`altid_additions.tsv`, ~2.2M rows/run) + `outputs` (`missing_from_eidr.altid.tsv`) | canonical variable-width | ✅ composes via `eidr_core.altidtool_io.format_line` (2026-08-04) |
| BMRtoAltID `bmr_to_altid.py` | canonical variable-width | ✅ composes via `eidr_core.altidtool_io.format_line` (2026-08-04; **operator ruling**: variable columns, max 5, no trailing tabs — the fixed-5 dialect is retired; `parse_line` still tolerates old files) |
| EIDR MCP `eidrtoaltid.py` | **NOT this format** — a 2–4 column extract *report* WITH a header (id + value, optional Relation/Resource Name). Previously mischaracterized as a parallel emitter (OVERLAPS row 4 / drift group); corrected 2026-08-04 | out of scope |

## Removal lines (v1.1, 2026-09-11; narrowed v1.6, 2026-10-19)

Edit files also carry **removal** lines, which no portfolio feed generator
emits but which the python-tools `AltIDTool` applies. A line is a removal
when its Value (column 3) is empty or absent. Blank lines and lines starting
with `//` are comments. Exactly two removals are valid:

    10.5240/AAAA-…-X	IMDB                         remove every IMDB Alt ID
    10.5240/AAAA-…-X	IMDB	                     same (empty Value)
    10.5240/AAAA-…-X	Proprietary		themoviedb.org/movie   remove every Proprietary Alt ID of that domain

**Operator ruling, 2026-10-19:** "Refuse removing all alt IDs. The pattern
ID<tab>Proprietary<tab><tab>Domain should remove all IDs of that domain only
(Proprietary by itself without a domain should be refused)."

Every form, by columns after splitting on TAB (trailing empty columns, the
fixed-5 dialect, change nothing; `*` = any or none):

| Line | v1.1–v1.5 | v1.6 |
|---|---|---|
| `ID` | remove every Alt ID | **refused** (remove-all) |
| `ID<TAB>`, `ID<TAB><TAB>`, … (empty Type, empty Value, empty Domain) | remove every Alt ID (stray tabs) | **refused** (remove-all) |
| `ID<TAB><TAB><TAB>Domain` (empty Type, Domain given) | remove every Alt ID (Domain ignored) | **refused** (remove-all) |
| `ID<TAB><TAB>Value…` (empty Type, Value given) | an addition with no Type | **refused** (no Type) |
| `ID<TAB>Named` / `ID<TAB>Named<TAB>` | remove every Alt ID of that type | unchanged |
| `ID<TAB>Named<TAB><TAB>Domain` | remove the type (Domain ignored) | **refused** (Domain is for Proprietary only) |
| `ID<TAB>Proprietary` / `ID<TAB>Proprietary<TAB>` / `…<TAB><TAB>` | remove every Proprietary Alt ID | **refused** (no Domain) |
| `ID<TAB>Proprietary<TAB><TAB>Domain` | remove every Proprietary Alt ID (Domain ignored) | **remove the Proprietary Alt IDs of that Domain only** |
| `ID<TAB>*<TAB><TAB>*<TAB>Relation` (any removal with a Relation) | Relation ignored | **refused** (a removal carries no Relation) |

Why refuse rather than read literally: each refused line removes more than
its author can have meant (stray tabs after an ID removed a record's every
Alt ID; a Domain or Relation that looked like it narrowed a removal was
dropped), and the failure is silent and lands on the registry. The legacy
Java tool read a remove-all from `ID` alone and a domain removal from the
THREE-column `ID<TAB>Proprietary<TAB>DOMAIN`
(`docs/research/legacy-java-tools-extraction.md` in python-tools); this
format never adopted that three-column form, which here is an addition
whose Value is the third column.

`parse_edit_line` in `eidr_core.altidtool_io` reads the superset (addition,
removal, comment) and raises `ValueError` for every refused line;
`AltIdRemoval` carries `eidr_id`, `alt_type` (never empty) and `domain` (set
on a Proprietary removal, empty on a named type). A caller that applies
removals must match the domain as well as the type. `parse_line` stays
strict so a feed generator can never produce a removal by accident. Added
so that the tools can vendor this module (`specs/vendoring.md`) without
losing their removal path.

## Actions dialect (v1.7, 2026-12-04; `CLEAR_RELATION` v1.8, 2026-12-11)

A second input dialect for the same tool: a tab-separated file **with a
header row**, one edit per row. The header is how a reader tells the two
dialects apart: a v1.6 line file has none. Ruled by eidr-core on 2026-12-04,
after python-tools' design (`docs/design/altid-library.md` section 3.2 in
python-tools) and eidr-wikidata's comments. The canonical names are
eidr-wikidata's: its remediation applier
(`scripts/apply_registry_domain_remediation.py`) wrote about 450,000 rows in
this shape, and they read here unconverted (the 321,496 rows of its four
action files on disk on 2026-12-04 all parse and round-trip).

**Columns are mapped by header name, in any order.** Only `Action` and
`Content_ID` must be in the header; a row whose action needs a column the
header lacks is refused. Names are exact (case-sensitive); the whitespace
around a header name or a cell is removed, as is each line's terminator (LF
or CRLF) and a UTF-8 byte-order mark before the header. Blank lines are
skipped. A row shorter than the header reads its missing cells as empty; a
longer one is refused. An unknown or repeated column (an alias counts as its
column) is refused, since a misspelled name would otherwise drop its data
without a word.

| Column | Alias | Content |
|---|---|---|
| `Action` | | One of the seven actions below, or an eidr-wikidata alias |
| `Content_ID` | `EIDR_ID` | The record edited |
| `Id_Type` | `Type` | The Alt ID type (`IMDB`, `Proprietary`, ...) |
| `Value` | | The Alt ID value (the target's, or the one ADD adds) |
| `Current_Domain` | `Domain` | The domain of a Proprietary Alt ID (the target's, or the one ADD adds) |
| `Relation` | | OPTIONAL, not in the canonical header: narrows a target to that relation. Absent or blank: the target matches with any relation |
| `New_Domain` | | RETYPE: the domain the target moves to |
| `New_Value` | | RETYPE: the value the target takes. Optional: absent or blank, the value is unchanged |
| `New_Relation` | | ADD: the added Alt ID's relation (blank is IsSameAs). SET_RELATION: the relation set, never blank. CLEAR_RELATION takes none |
| `Note` | `Reason` | Free text, carried and never sent to the registry |

The canonical header, which `write_actions` writes, is

    Action  Content_ID  Id_Type  Value  Current_Domain  New_Domain  New_Value  New_Relation  Note

with `Relation` added after `Current_Domain` only when some row carries a
target relation.

**The seven actions.** A *target* is `(Id_Type, Current_Domain, Value)`,
compared case-insensitively, and the target's relation when `Relation` is
given. Every action needs `Content_ID`. "Takes no X" means a non-blank X is
refused rather than ignored: an ignored column is a request silently not
carried out.

| Action | Does | Requires | Takes no |
|---|---|---|---|
| `ADD` | Adds `(Id_Type, Value, Current_Domain)` with relation `New_Relation` | `Id_Type`, `Value`; `Current_Domain` for Proprietary, none for a named type | `Relation`, `New_Domain`, `New_Value` |
| `REMOVE` | Removes ONE Alt ID: the target | `Id_Type`, `Value`; `Current_Domain` for Proprietary | `New_Domain`, `New_Value`, `New_Relation` |
| `REMOVE_TYPE` | Removes every Alt ID of a NAMED type | `Id_Type`, not Proprietary | `Value`, `Current_Domain`, `Relation`, `New_*` |
| `REMOVE_DOMAIN` | Removes every Proprietary Alt ID of one domain | `Id_Type` Proprietary, `Current_Domain` | `Value`, `Relation`, `New_*` |
| `RETYPE` | Moves the target to `New_Domain` and/or `New_Value` in one step, keeping its relation | the target, and `New_Domain` or `New_Value`; `New_Domain` only on Proprietary | `New_Relation` |
| `SET_RELATION` | Sets the target's relation to `New_Relation` in place | the target, `New_Relation` | `New_Domain`, `New_Value` |
| `CLEAR_RELATION` | Removes the target's relation in place: the Alt ID then has no relation. A target that already has none is nothing to change; a target not on the record is stale, not an error | the target | `New_Domain`, `New_Value`, `New_Relation` |

`CLEAR_RELATION` (v1.8) is the one way to say "no relation" on an Alt ID
already on the record: `SET_RELATION` with a blank `New_Relation` is still
refused, and a blank `New_Relation` on ADD is the default relation of a NEW
Alt ID. It has no alias, so a `SET_RELATION` row whose relation was lost
is refused rather than read as a request to remove one.

The v1.6 refusals hold here too: no action removes every Alt ID of a record
(`REMOVE_TYPE` with no type), and no Proprietary removal is without a domain
(`REMOVE_DOMAIN` with no domain; `REMOVE_TYPE` of Proprietary is refused and
pointed at `REMOVE_DOMAIN`). A target may describe an Alt ID that breaks the
registry rule (a named type WITH a domain), so that such an entry can be
removed or corrected; ADD and RETYPE never write one.

**eidr-wikidata's ten names are aliases.** The action comes back canonical,
and the original name is appended to `Note` in square brackets, after a
space: `AlloCiné (P1265) [CASE_FIX]`, or `[CASE_FIX]` alone when the note was
empty. A file written back carries the canonical action and the tagged note,
so reading it again adds nothing.

| eidr-wikidata | Canonical | Note tag |
|---|---|---|
| `REMOVE_EXCLUDED` | `REMOVE` | `[REMOVE_EXCLUDED]` |
| `REMOVE_BAD_VALUE` | `REMOVE` | `[REMOVE_BAD_VALUE]` |
| `REMOVE_BARE_DUP` | `REMOVE` | `[REMOVE_BARE_DUP]` |
| `REMOVE_QUALIFIED_DUP` | `REMOVE` | `[REMOVE_QUALIFIED_DUP]` |
| `RETYPE` | `RETYPE` | none (already canonical) |
| `CASE_FIX` | `RETYPE` | `[CASE_FIX]` |
| `RETYPE_VALUE` | `RETYPE` | `[RETYPE_VALUE]` |
| `SET_RELATION` | `SET_RELATION` | none (already canonical) |
| `SET_RELATION_DEPRECATED` | `SET_RELATION` | `[SET_RELATION_DEPRECATED]`; a blank `New_Relation` reads as `Deprecated`, any other relation is refused |
| `ADD_ALTID` | `ADD` | `[ADD_ALTID]`; its `New_Value` and `New_Domain` (where eidr-wikidata writes the added Alt ID) become `Value` and `Current_Domain`, and two different values are refused |

Aliases are read, never written.

**Emission checks.** What an action WRITES must pass the checks every
producer uses: ADD's new Alt ID, RETYPE's Alt ID after the move,
SET_RELATION's target with its new relation, and CLEAR_RELATION's target
with no relation go through `emission_problem` (a missing type, a
system-assigned type such as ShortDOI, a relation outside the schema's,
non-ASCII), and a new Proprietary value through `value_uri_problem` (error
class `ALT_ID_INVALID_VALUE`). A removal writes nothing and is not checked.
The reader does not apply these checks, so a tool can withhold one record
and go on; `action_problem` gives the verdict per row. The writer refuses a
row they reject.

**Reference.** `eidr_core.altidtool_io`: `AltIdAction` (`action` one of the
seven canonical names; fields `action`, `eidr_id`, `alt_type`, `value`,
`domain`, `relation`, `new_domain`, `new_value`, `new_relation`, `note`),
`parse_actions` (raises `ValueError` naming the line for every refusal
above), `format_action` and `write_actions` (canonical header and columns;
they refuse whatever the reader would refuse or read differently, so
`parse_actions` returns exactly what was written), `action_problem` and
`ACTION_COLUMNS`.

## Identity, relation and what "already on the record" means (v1.2, 2026-09-23)

Stated by the operator for IMDb on 2026-09-23 and generalised here because the
shape is the same for every external identifier scheme; the rules are what a
producer or reader must hold to reason correctly, and each has already cost a
consumer a wrong answer.

1. **An identity claim is `IsSameAs` OR an absent relation.** Required Data
   Fields v1.15: a blank Relation reads as `IsSameAs`. The two are one class
   for every counting and lookup purpose. That is how to read what a record
   holds, not what a blank writes: a blank relation on an input line states
   none, and does not write a literal `IsSameAs`. A producer that means
   `IsSameAs` writes it, and removing the relation from an Alt ID already on
   the record is the action `CLEAR_RELATION` (v1.8). A reader that tests the
   literal string alone undercounts identity claims by ~70% (403,410 of
   579,621 IMDb links carry no relation; eidr-imdb's crosswalk did this,
   2026-09-23).
   **In the mirror an absent relation is stored as `NULL` since 2026-09-23;
   before that day it was the empty string**, so a predicate must admit
   `NULL`, `''` and `'IsSameAs'` alike — every one of
   `relation IS NULL OR relation = 'IsSameAs'`'s consumers (BMR-Review,
   eidr-dq, BMRtoAltID) was seeing 30% of the links until the repair.
2. **Identity is many-to-one from the external ID to EIDR, never
   one-to-many.** One external identifier names one thing; at most one EIDR
   record may claim it as identity. Several records claiming one identifier
   under `IsSameAs` is the defect the contested batches repair.
3. **`Deprecated` and `Duplicate` are unbounded and are not identity.** They
   coexist with an identity claim on the same record legitimately (543 IMDb
   records do). A validator enforcing "one identifier per record" flags them
   all wrongly.
4. **Containment and derivation relations (`IsEntirelyContainedBy`,
   `ContainsAllOf`, `IsDerivedFrom`, ...) are legitimate, are other tools' to
   create, and are every producer's to tolerate and never to invent.** A
   second record referencing the identifier under one of these is not a
   rule-2 violation.
5. **"Already on the target record" is Kind + value + relation** (operator
   rule 7, 2026-09-21). Presence is Kind `(Type, Domain)` + value under ANY
   relation; what a producer does with it depends on the relation: the same
   relation → nothing to write; a different relation → a finding for human
   reconciliation, per Alt ID, and never a second line for the same value.
   Producers implementing it: BMRtoAltID (`ALT_ID_RELATION_CONFLICT`),
   eidr-wikidata (`relation_conflict`).
6. **A second `IsSameAs` of one Kind with a DIFFERENT value contradicts the
   first** (eidr-wikidata, 2026-08-09; ruled portfolio-wide 2026-09-23 for the
   merge engine): withheld and reported, never written -- **except on the
   Kinds listed by `eidr_core.altidtool_io.multi_form_domains()`** (v1.4,
   2026-09-26; ruled entries v1.5, 2026-10-02). A Kind is `(type, domain AS THE REGISTRY STORES IT)`:
   `trakt.tv`, `trakt.tv/movies` and `trakt.tv/shows` are three Kinds.
   The exempt list is DECLARED in `src/eidr_core/altidtool_io/multi_form_kinds.json`,
   each entry with its measurement: a Kind is listed when at least half the
   registry records carrying it already hold more than one identity value of
   it, so the registry's own practice says it is multi-valued (2026-09-26:
   `pbs.org` 98.9%, `decellc.com` 79.7%; the next Kind down is 14.2%).
   **v1.3 derived the set from `uri_mapping.json` entry counts and was wrong,
   measured 2026-09-26:** duplicate entries are alternate URL templates of ONE
   form (`wikidata.org` x5, `dfi.dk/movie` x3), and v1.3's worked example was
   false -- the registry stores the `trakt.tv` slug under the separate Kind
   `trakt.tv/movies` (85,036 values), while `trakt.tv` holds 20,931 numeric
   values with two records carrying more than one. The derivation as built
   in eidr-wikidata returned `{thetvdb.com/movie}` (a canonical alias, not a
   second form) and exempted nothing v1.3 intended. The 2,657 `trakt.tv`
   doubles in sheet 029 and the 133,223 withheld proposals v1.3 cited
   predate eidr-wikidata's 2026-08-29 Tier 0 (P8013 slug to
   `trakt.tv/movies`, P12492 numeric to `trakt.tv`); the current writer
   withholds no `trakt.tv` proposal. A Kind with two values from one source
   (`dvdcompare.net`, `kinobox.cz`, `youtube.com`) IS a rule-6 case: the
   source lists two, the registry may hold one as identity, a human decides.
   Consumers call the function; none keeps its own copy of the list.
   **v1.5 (2026-10-02): a Kind may also be listed by operator RULING.** When
   a Kind's identifiers come in two forms that cannot be told apart from
   outside the registrant, the operator may declare it two-form; the entry
   quotes the ruling and records the measurement taken when it was made.
   First entry: `mediafilm.ca` -- operator: "We can't tell, so accept both
   for now." Measured 2026-10-02: 7,681 `mf-tt-N` values (`mf-tt-1624656` to
   `mf-tt-9999443355`) and 3,534 numeric values (127 to 91228), DISJOINT
   ranges, so neither is a rendering of the other; 3 of 11,212 records hold
   one of each and none holds two of one form; the published URL template
   returns 404 for both. Raised by BMRtoAltID's first batch (T6: 77 of 731
   rows carried a numeric value against a record holding `mf-tt-...`, all
   withheld under v1.4). Provisional: reviewed if Mediafilm says the forms
   are one identifier or one is retired. The separate Kind
   `mediafilm.ca/film` (727 values, all `mf-tt`) is single-form and not
   listed.
   **v1.9 (2027-01-01): a ruling may also declare a Kind many-valued,** when
   one work has several valid identifiers of it. First entries: `fandom.com`
   and its 15 language Kinds (`/ca`, `/cs`, `/da`, `/de`, `/es`, `/fr`,
   `/it`, `/ja`, `/nb`, `/nl`, `/no`, `/pl`, `/pt`, `/ru`, `/sv`). Operator,
   asked "Fandom: a work has pages in several wikis and languages. May a
   record hold all of them?": "Yes to all". A new language Kind of
   fandom.com is added to the list, never matched by its prefix.

## For consumers/readers

`parse_line` accepts all three widths and the fixed-5 dialect, and
`parse_edit_line` the v1.6 edit lines (additions, the two removals,
comments). Remediation action TSVs (eidr-wikidata's
`registry_remediation_actions.tsv`, `altid_ruling_actions*.tsv`) are the
actions dialect since v1.7: read them with `parse_actions`, which takes them
unconverted, and write new ones with `write_actions`. A file with a header
row is the actions dialect; one without is v1.6 lines.

## Change history

Earlier versions are marked in the section headings they introduced (v1.1
removal lines, v1.2 identity and relation rules, v1.3-v1.5 rule 6 and the
multi-form Kinds).

- **v1.9 (2027-01-01)** -- rule 6: a Kind may be ruled many-valued;
  `fandom.com` and its 15 language Kinds join `multi_form_kinds.json`
  (operator D198 question 6, asked for by eidr-wikidata). The line format,
  the actions dialect and their readers are unchanged. Reference: eidr-core
  0.152.0.
- **v1.8 (2026-12-11)** -- a seventh canonical action, `CLEAR_RELATION`
  (ruled by eidr-core 2026-12-11 after eidr-imdb's request, operator D104:
  a Deprecated IMDb ID found to resolve has its Deprecated relation removed,
  and many such Alt IDs had no relation before). It removes the relation of
  one Alt ID, the target, in place; requires the target as `SET_RELATION`
  does, `Relation` narrowing it; takes no `New_Domain`, `New_Value` or
  `New_Relation`; what it writes passes the emission checks with no
  relation. An applier reports a target with no relation as nothing to
  change and a target not on the record as stale. `SET_RELATION` still
  refuses a blank `New_Relation`; no alias was added. Wording: rule 1 now
  says that a blank relation on an input line states none and does not
  write a literal `IsSameAs`; rule 1 itself is unchanged. Reference:
  eidr-core 0.102.0. Every v1.7 actions file reads as before; the v1.6
  line format, its readers and `multi_form_kinds.json` are unchanged.
- **v1.7 (2026-12-04)** -- the actions dialect (ruled by eidr-core
  2026-12-04 after python-tools' design and eidr-wikidata's comments): a
  header-led TSV, columns mapped by name, eidr-wikidata's canonical column
  names and four header aliases, six canonical actions (ADD, REMOVE,
  REMOVE_TYPE, REMOVE_DOMAIN, RETYPE, SET_RELATION) and eidr-wikidata's ten
  action names as aliases with the original carried into Note, the v1.6
  refusals, and the emission checks on what an action writes. Reference:
  eidr-core 0.94.0 `AltIdAction`, `parse_actions`, `format_action`,
  `write_actions`, `action_problem`, `ACTION_COLUMNS`. The v1.6 line format,
  its readers and `multi_form_kinds.json` are unchanged.
- **v1.6.1 (2026-11-29)** -- wording only (operator ruling 2026-11-29: a
  wording-only change bumps the patch level). `multi_form_kinds.json` moved
  into the `altidtool_io` package (eidr-core 0.85.0), so that a vendored
  copy can read it; rule 6 names the new path. No rule changed.
- **v1.6 (2026-10-19)** -- removal lines narrowed on the operator's ruling of
  2026-10-19 ("Refuse removing all alt IDs. The pattern
  ID<tab>Proprietary<tab><tab>Domain should remove all IDs of that domain
  only (Proprietary by itself without a domain should be refused)"). Every
  spelling of remove-all (`ID`, `ID<TAB>`, `ID<TAB><TAB>`,
  `ID<TAB><TAB><TAB>Domain`) is refused; `ID<TAB>Proprietary<TAB><TAB>Domain`
  removes that domain's Proprietary Alt IDs only and `AltIdRemoval` gains a
  `domain` field to carry it; a Proprietary removal without a Domain, a
  Domain on a named-type removal, a Relation on any removal, and an addition
  with an empty Type (`ID<TAB><TAB>value`) are refused. Named-type removals
  (`ID<TAB>Type`, with or without an empty Value) are unchanged. Raised by
  the 2026-10-02 dictionary audit.
