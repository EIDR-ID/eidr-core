# eidr-core dictionary: Changes archive

Release notes moved out of `DICTIONARY.md`'s Changes section at 0.83.0
(2026-11-28), so the dictionary stays readable. Newest first; each entry
says what a consumer could notice. Entries from 0.70.0 on are in
`DICTIONARY.md`. Nothing here is regenerated: it is the record as written
at each release.

### 0.69.1 (2026-10-19)

* **Golden pairs:** `episode-part-one-sided-corroborated-stays-in-review`
  moved from `golden_pairs_pending` into the corpus (46 fixtures), now that
  BMR-Review keeps the part-ambiguous cap (option a). It pins compare-spec
  2.21.0 behaviour, so the spec version is unchanged; a conformance suite
  that globs the corpus runs one more pair.

### 0.69.0 (2026-10-19)

The operator's rulings of 2026-10-19 on the audit's ten open questions.
compare-spec 2.21.0, altidtool-format v1.6, title-display-order v1.1 and
normalized-record v1.1. Golden pairs restamped (no score moved) plus a new
pair, `episode-estimated-year-gap-scores-below-year-match`; the corroborated
one-sided-part fixture waits in `golden_pairs_pending` for BMR-Review's
scorer decision.

* **`compare.cmp_titles`:** an Episode or Season pair with a part number
  on one side only (`Show Part 2` vs `Show`) is `part_ambiguous`, not
  `part_conflict`; films are unchanged.
* **`compare.cmp_release_date`:** estimated-date leniency divides every
  date distance by `DATE_ESTIMATED_LENIENCY` instead of multiplying the
  credit, so an estimated mismatch never outscores an exact match; ` est`
  appears only where the flag changed the score.
* **`compare.cmp_alt_ids`:** docstring and spec say the Kind rule (domain,
  else type) equals "type and domain equal", since only Proprietary carries
  a domain. No behaviour change.
* **`normalize.norm_title`:** leading Italian `lo` and (before an Italian
  plural or number) `i` are stripped as articles before numeral folding;
  English `I ...` titles are unchanged.
* **`normalize.parse_minutes`:** every valid ISO 8601 runtime form, whole
  (fractions, weeks, days, the alternative form), else `None`; `P78M`
  (months), negative and non-finite numbers are `None`; `a:b` is minutes
  and seconds.
* **`normalize.norm_lang`:** the wildcard test runs on the primary subtag
  (`und-Latn`, `xx-YY` give `''`).
* **`altidtool_io.parse_edit_line`:** removing all of a record's Alt IDs
  is refused; `ID<TAB>Proprietary<TAB><TAB>Domain` removes that domain only
  (new `AltIdRemoval.domain`); Proprietary without a domain, a Domain on a
  named type, a Relation on a removal and a Value with no Type are refused.
* **`ordering`:** a Title Class never places a title (except Internal), so
  a Release-class alternate no longer sorts above the ResourceName;
  `is_resource_class` is removed (no consumer imported it).
* **`inheritance`:** `TitleConstructionError.partial` drops a stale
  system-generated title in both adapters.
* **`ids.find_content_ids`:** an ID after `/` stays unmatched, now by
  ruling and pinned by a test.
* **`external.wikidata.alternate_titles`:** docstring states the widened
  Alternate Title rule (OD-36c2); behaviour unchanged pending OD-47.

### 0.68.1 (2026-10-18)

* **`vendor.sync`** now refuses a module list that a RELATIVE import
  leaves (`from ..ids import x` inside `bmr_io` reaches `ids`); only absolute
  `eidr_core` imports were checked. A `bmr_io`-only sync used to succeed and
  the copy's `resolve_parent` then raised ModuleNotFoundError (found by
  python-tools' trial). Vendor `bmr_io` with `ids`. No current vendored
  consumer is affected (python-sdk `ids`; python-tools `altidtool_io`).
  `check` is unchanged.

### 0.68.0 (2026-10-18)

Fixes from the 2026-10-02 dictionary audit (the open items triaged against
0.67.0). One signature widens; the rest are behaviour a caller could notice.

* **`bmr_io`:** `transplant` (so `write_sheet`, `subset_rows`, `fill_column`)
  pairs worksheets by tab name, not part path: a template numbered out of tab
  order no longer gets one tab's content under another (no real workbook was).
  `expand_family` takes keyword-only `header_row=` (default row 3).
  `check_sheet` accepts a sheet with no `<dimension>` (it raised TypeError) and
  reads past a stale one; `read_headers` works on such a read-only sheet.
* **`altidtool_io.parse_line`** raises ValueError for an empty Value (a
  removal under spec v1.1) and for a `//` comment line; it returned them as
  rows. Read edit files with `parse_edit_line`, which is unchanged.
* **`normalize`:** `parse_date` returns `(year, None)` for an impossible
  `YYYY-MM-DD` date, so `compare.cmp_release_date` scores it as year-only
  instead of raising (golden pairs unchanged). `sanitize_field` strips last,
  so an edge control character leaves no space (`'a\t'` -> `'a'`); EIDR MCP's
  two copies changed with it. `nfkc` / `ascii_fold` are typed by overloads
  (`None` -> `None`).
* **`inheritance.build_full_record`:** `titles=None` is untitled (a title is
  generated or inherited, or TitleConstructionError raised, as
  `build_full_base` does); a `ResourceName` in a custom `attrs` is ignored.
* **`external`:** `call_with_failover(max_retries<1)` raises ValueError;
  `retry_after_seconds` also reads `exc.response.headers` when `exc.headers`
  lacks the header, and takes a naive `now` as UTC; a failed
  `JsonFactCache.store` leaves the file, the memory and no `.tmp` behind.
* **`registry`:** `build_registry_credentials` raises KeyError for a null or
  blank USER_ID / PARTY_ID / PASSWORD (a null was sent as `'None'`) and
  TypeError for a non-mapping section; `parse_operation_status(es)` no longer
  lets a block without `<Code>` take the next block's verdict.
* **`secrets_loader.load_secrets`:** empty `local_flag_envs` /
  `local_path_envs` no longer raise IndexError on the AWS-failure path.
* **`verify`:** an unknown `compare_release_date` mode raises ValueError;
  `compare_year_arbitration` returns `insufficient` when the two fields
  agree; `runtime_candidates` reads a single value as one runtime. The module
  now vendors on its own.
* **`codes.normalize_country_code`** takes an int M49 code
  (`code: str | int | None`; `19` -> `"019"`).
* **`db_schemas.load_manifest`** returns a fresh deep copy each call.
* **`vendor`:** a missing or malformed `vendor.toml`, a corrupt
  `MANIFEST.json` or no `git` exit 2 with a message (they exited 1 with a
  traceback, which read as drift).
* Docstrings corrected across `compare`, `external`, `registry`,
  `secrets_loader`, `ids`, `db_schemas`; README module map rows for `ids` and
  `external`.

### 0.67.0 (2026-10-18)

* **`bmr_io` fixes from the 2026-10-02 dictionary audit:**
  `fix_shared_strings` raises `ValueError` on an existing shared-strings
  table that does not parse, instead of rebuilding it and mis-pointing
  existing cells, and relates a part it creates from the workbook;
  `write_sheet` removes `out_path` on any failure after the copy (it left a
  template copy that read as a finished sheet); `fill_column` accepts digit
  -string row keys (it raised `KeyError` after the copy). Docstrings
  corrected: `fill_column` is not byte-for-byte (formula cached values),
  `WriteReport.capped`, `Template.headers` conformance, `parent_chain`'s
  walk, the module's `RepeatPlan` note. Checked on BMR-Review's three
  `_assessed` workbooks with no shared-strings part: filled, part and
  relationship present, read back.

### 0.66.0 (2026-10-18)

* **C8 part 3, the SPARQL side of the shared Wikidata client.**
  `external.wikimedia`: `sparql_select` (one query across `SPARQL_CHAIN`
  under the machine-wide pacer, returning the endpoint that answered),
  `sparql_request` (GET or POST by host, gzip), `classify_sparql_http`,
  `SPARQL_PREFIXES`, `SPARQL_ENDPOINT_METHODS`, all extracted from eidr-dq's
  portable client. `external.wikidata.imdb_qids`: IMDb IDs to QIDs by P345,
  batched, lowest QID wins (eidr-dq's `resolve_imdb_batch`; identical on 403
  live IDs). Additive.

### 0.65.0 (2026-10-18)

* **`external.wikimedia`: SPARQL and QLever.** `sparql_pacer` (one request
  at a time, 1 s apart, machine-wide on `SPARQL_SCOPE` = `"wikidata-sparql"`,
  eidr-wikidata's name and numbers), `QLEVER_WIKIDATA_ENDPOINTS` and
  `SPARQL_CHAIN` (WDQS, then QLever only as a per-request fallback: OD-49,
  conditions QAC1-QAC6). Additive.
* **`action_api_json(opener=None)`:** the default `urllib.request.urlopen`
  is now looked up at call time, so a test that patches it reaches the
  request (eidr-wikidata's note). Compatible.
* **New: `external.wikidata.external_ids` and `RETIRED_ID_REASONS`**: a
  deprecated identifier is published as `Deprecated` only when it was
  retired (operator OD-43); same decision as eidr-wikidata on 100 live
  deprecated IMDb IDs. Additive.

### 0.64.0 (2026-10-18)

* **New module `eidr_core.external.wikidata` (C8, part 2):** a Wikidata
  entity read into BMR template fields (`bmr_facts`, keyed by Template-22
  header, operator 2026-10-18) under the integration package's rules:
  deprecated rank never used, preferred first, the Release Date tiers with
  `RD:Pro;` and the P580 exception, P2441 never an Alternate Title,
  references readable. Full director and actor lists, for matching.
  Extracted from eidr-wikidata; on 200 live entities identical except two
  cast lists that drop a deprecated cast member. Additive.
* **New: `bmr_rows.cap_credits`, `BMR_MAX_DIRECTORS` (2), `BMR_MAX_ACTORS`
  (4)** -- for writing a BMR row only; matching uses the full lists
  (operator, 2026-10-18). Additive.

### 0.63.0 (2026-10-17)

* **New module `eidr_core.external.wikimedia` (reconciliation C8, part 1):**
  Wikimedia's Action API access rules once -- `user_agent` (AC1),
  `action_api_pacer` on the machine-wide scope `ACTION_API_SCOPE` (AC2,
  AC9), `action_api_json` (gzip, `maxlag`, `Retry-After` passed on to the
  next request; AC3, AC4), `classify_action_api`, `MaxLag`, and the endpoint
  constants (`WDQS_ENDPOINT` the one SPARQL default; QLever not cleared).
  Extracted from eidr-wikidata's client, identical to it on every retry
  path. For eidr-wikidata, BMR-Review and eidr-dq. Additive.

### 0.62.0 (2026-10-17)

* **`bmr_rows` defaults, per the operator's rulings of 2026-10-17:**
  `registrant_party` with `IMDB_PARTY` (`10.5237/27B2-6941`, IMDb is an EIDR
  member) and `EIDR_CATALOG_PARTY` (`10.5237/FFDA-9947`, for non-member
  sources such as Wikidata), and no Metadata Authority on inbound rows;
  `original_languages` (intertitles are language material, so a silent work
  keeps its language with mode Visual; `zxx` only for material with no
  narrative language, such as actualities and stock footage);
  `title_language`. Additive.
* **`chunk_rows` / `BMR_ROW_LIMIT`: the limit is a guideline** against the BMR
  tool's memory errors, not a hard cutoff (5,000 for wide rows; about 25,000
  for a default template). Docs only.

### 0.61.0 (2026-10-17)

* **`external.RequestPacer(shared_scope=..., scope_dir=...)`**: pacers in
  different processes with the same scope name share one pace (the slots,
  the spacing, the slow pause, `back_off`). For Wikidata's AC9, which counts
  all of EIDR's programs as one client (eidr-metadata-sources' request of
  2026-10-17): eidr-wikidata's Action API client and BMR-Review's verifier
  adopt it with one scope name, for example `"wikimedia-action-api"`. OS file
  locks (msvcrt / flock), standard library only; a dead holder releases its
  slot. Default `None` is today's in-process pacer, unchanged. Additive.

### 0.60.0 (2026-10-17)

* **New module `eidr_core.bmr_rows` (reconciliation C2, first part):** the R1
  column names (`SOURCE_ASSERTED_COLUMN`, `REGISTRY_IDS_COLUMN`) and
  `registry_ids_cell`; `number_families` (from eidr-imdb); `chunk_rows`, the
  BMR files of at most 5,000 rows with Series trees whole (from eidr-wikidata,
  with the ruled change that the limit is a ceiling); `join_notes`. The rest
  of C2 waits on three operator questions (in the interfaces doc). Additive.
* **New: `codes.country_list`** (XX only alone, empty means XX) and
  `codes.UNKNOWN_COUNTRY`. Additive.

### 0.59.0 (2026-10-16)

* **New module `eidr_core.swap` (reconciliation C9):** the non-Abstraction
  swap. `abstraction_ancestors(ids, conn=...)` finds the first valid
  Abstraction above each record, `plan_swaps(claims, types, ancestors,
  verified=...)` decides keep, swap or Help-Desk, and `swap_note` and
  `SWAP_NOTE` give the fixed `SWAPPED:` note. Extracted from eidr-imdb and
  eidr-wikidata, which each carried a copy, and checked against both on the
  live mirror: 21,548 records, identical ancestors, decisions and notes.
  Additive.

### 0.58.0 (2026-10-16)

* **`bmr_map.row_from_blocks` / `row_from_record` never write a ShortDOI.**
  The registry issues it, so it is not part of a submission. `record_from_xml`
  keeps it, as the export spec requires, so until now every row built from
  XML put the ShortDOI in an `Alt ID N` column; BMR-Review dropped it as a
  caller step, and XML_to_JSON asked for the rule here before its exporter
  retains ShortDOI. No output changes for either today. The vendoring
  closure of `bmr_map` gains `ordering` (`is_shortdoi`).
* **Docs: the identity lookup does not ride the partial index.** BMRtoAltID
  measured on the live mirror that `lookup_alt_ids` (and `claimants_of`) are
  driven by the plain `alt_id` index whatever the predicate's wording; the
  comments and `identity_relation_sql`'s "when not to use" no longer say a
  reword loses an index. No code change.

### 0.57.0 (2026-10-15)

* **Fix, `altid_audit`: IMDB and ISAN identity lookups found nothing.** A
  blank domain was sent as NULL and matched with `IS NOT DISTINCT FROM`, but
  the mirror stores a named type's blank domain as `''` and never as NULL
  (4,830,585 rows). So every named-type lookup came back empty, and the
  audit never reported `MULTI_RECORD_ALT_ID`, `ASSERTED_ID_MISMATCH`,
  `ALT_IDS_DISAGREE` or `UNASSERTED_RESOLVED` for an IMDb or ISAN ID. That
  was inherited from BMRtoAltID's audit, where it had been since audit mode
  began; a 20,000-key test batch matched 0 rows before and 20,080 after.
  Blank is now sent as `''`, and a NULL domain still matches blank. **Audit
  output changes:** more findings and fewer lines where a row's IMDb ID is on
  another record (BMRtoAltID's `medium-resolved.xlsx`: 159 lines down to 153,
  with 23 `ASSERTED_ID_MISMATCH` and 19 `MULTI_RECORD_ALT_ID` on IMDb). Runs
  with `--write-only mediafilm.ca` are unchanged.
* **New module `eidr_core.lookup` (reconciliation C1):** `resolve_aliases` /
  `resolve_alias` (`AliasResult(target, chain, outcome)`, outcome `live`,
  `tombstoned`, `cycle`, `missing` or `exceeded`), `live_status`,
  `claimants` / `claimants_of` (every identity claimant, never chosen), and
  `seasons_under` (R9). Extracted and checked against eidr-wikidata's,
  eidr-imdb's and BMRtoAltID's code on the live mirror: identical on 52,904
  IDs. Additive.

### 0.56.0 (2026-10-15)

* **`bmr_map.row_from_blocks` / `row_from_record` write only the tab's own
  language family.** Original Language on the Abstraction templates,
  Version Language on Edit and Manifestation, none on Clip, as `Language
  Mode` already did since 0.51.0. Before, an Edit built from `full` carried
  its inherited Original Language into a column the Edit tab does not have,
  and `write_sheet` dropped and reported it (BMR-Review: 272 values on 271
  audit Edit rows, one warning per sheet). Sheets come out the same; the
  warnings go. `PRODUCED_BASES` moves `Original Language` and `Version
  Language` to the templates that carry them. A caller reading the returned
  dict for the other family no longer finds it.
* **New keyword `system_titles="keep"|"drop"`** on both. `"drop"` withholds a
  system-generated main title from `Title` (and its class and language)
  without promoting the next title: for a sheet that may be registered,
  where the title would otherwise become user-supplied and stop being
  regenerated (BMR-Review's T20 finding; 122 of its 681 records carry one).
  Default `"keep"`, today's behaviour. Additive.

### 0.55.0 (2026-10-15)

* **`altid_audit` never writes to the tombstone.** A deleted record aliases
  `10.5240/0000-0000-0000-0000-0000-X`, which is itself a valid record, so
  an asserted ID of a deleted record was followed there and the row's Alt
  IDs offered to the tombstone. Such a row is now `ASSERTED_ID_DELETED`, a
  new row-level finding class: nothing on the row is written, in either
  quarantine mode. A caller that maps finding classes to a vocabulary of
  its own must add it (BMRtoAltID's `report.ERROR_CLASSES` has it). Found
  while measuring C1's premise; no sheet on this machine had such a row,
  and the tombstone carries only its own ShortDOI.
* **New: `ids.TOMBSTONE_ID`**, the content tombstone, for every caller that
  follows alias chains (eidr-wikidata, python-sdk and python-tools each spell
  it out). Additive.

### 0.54.0 (2026-10-15)

* **New module `eidr_core.altid_audit` (reconciliation C5):** the Alt-ID
  audit ladder. `audit_rows(rows, client)` checks the Alt IDs a source
  asserts for a record against the mirror (aliases, identity lookups, the
  asserted record, rule 6, rule 7, emission) and returns per row the
  AltIDTool lines safe to write and structured findings; `audit()` is the
  one-record form and `MirrorClient` the batched mirror reader. Extracted
  from BMRtoAltID's audit, with two parameters for the other writers:
  `quarantine` (`"row"`, BMRtoAltID's ruling, or `"alt_id"`) and the
  `contributed` ledger gate. Checked back to back against BMRtoAltID's own
  audit on the live mirror: AltIDTool files and reports byte-identical on
  every sheet run. Additive.
* **New: `altidtool_io.emission_problem(row, *, source="")`**, the format's
  two write checks (missing Type, non-ASCII), moved from BMRtoAltID so every
  producer of the format can run them. Additive.

### 0.53.0 (2026-10-15)

* **New module `eidr_core.verdicts` (reconciliation C4):** reads BMR-Review's
  verdicts off an assessed and reviewed sheet (`resolve_sheet`,
  `resolve_row`, `fill_map`, `Resolution`). Extracted from BMRtoAltID's
  resolver; its 60 verdict tests pass against this module and every assessed
  sheet on this machine resolves identically. Two parameters added, each
  defaulting to BMRtoAltID's behaviour: `assigned_id_role` (`"proposal"` for
  a sheet that pre-fills the claimant) and `no_id_sentinels`. Additive.

### 0.52.0 (2026-10-15)

* **New: `bmr_map.record_from_xml(xml)`**, registry XML (a resolve result's
  block, or an API Shim `Message`) to the standard record `row_from_record`
  takes, on stdlib ElementTree. For BMR-Review's T20 and python-tools'
  FlattenTool, which hold registry XML rather than XML_to_JSON's JSON.
  Additive. Checked against XML_to_JSON's mirror export of 363 records: 722
  of 722 BMR rows equal, apart from that export's own rendering (it
  normalises durations, drops ShortDOI, and gives a Self `Status` the
  SelfDefined XML does not state). It replaces no existing reader:
  XML_to_JSON reads the mirror database, not XML.

### 0.51.0 (2026-10-14)

* **`bmr_map`: `Language Mode` belongs to the template's own language
  family, in both directions.** Every Template-22 tab has one `Language
  Mode` family: Original Language's on Non-Episodic, Episodic and
  Compilation, Version Language's on Edit and Manifestation; Clip has none.
  `row_from_blocks` used to write it from both families, so an Edit or
  Manifestation built from `full` carried the parent's inherited Original
  Language mode beside its own Version Language (XML_to_JSON: 398 of 400 rows
  of a delivered Edit sheet; 10,357 of 10,358 Manifestation rows). It now
  writes it only from the template's family. `record_from_row` used to drop
  the column (about 254,000 real rows carry one); it now returns those
  languages as `{"value": lang, "_mode": mode}`, the mirror export's shape,
  and plain strings where there is no mode. `PRODUCED_BASES["clip"]` no
  longer lists `Language Mode`. Requested by XML_to_JSON; a behaviour change,
  hence the minor bump.
* **Correction to the 0.49.0 entry:** "the output is the reference's" holds
  except for Details. The reference's row -> record read only `Edit Details
  1` / `Manif Details 1`; `record_from_row` reads every group (9 real rows
  differ, each now keeping data the reference dropped).
* **`bmr_io.fix_shared_strings` keeps C1 characters.** It decoded each inline
  string with `html.unescape`, which maps numeric references 128-159 to
  Windows-1252, so a U+0096 in a cell came out of `write_sheet` as an en
  dash, unreported (python-tools: three production Service names). It now
  decodes with XML's rules. Any `write_sheet` caller could have been
  affected; values without U+0080-U+009F are unchanged.

### 0.50.0 (2026-10-13)

* **compare-spec 2.20.0: four fixtures, no value change.** The golden-pair
  `ancestry` block (defined at 2.17.0) is now used: three fixtures carry the
  parent chain the 2.16.0 cross-type rules climb (an Anthology Episode meets
  a Basic; an episode user-titled "Pilot" meets its Basic under the Series'
  title; a retitled Edit meets its ancestor's sibling). A loader that ignores
  the block fails them. A fourth (BMR-Review T44) pins that a system-titled
  95-minute Episode is not a TV movie. Corpus 44 (30 `pair`, 13 `case`,
  1 `recovery_pool`); the 40 existing fixtures moved by version stamp only.
  An engine's record source must return a fresh record per `load`. See
  `specs/golden-pairs.md` section 2 and porting requirements 1 and 5.

### 0.49.1 (2026-10-13)

* **`inheritance.build_full_base` returns its keys in a stable order.** It
  appended inherited fields in a frozenset's iteration order, which follows
  string hashing, so the same input gave a Full `BaseObjectData` with
  differently ordered keys in every process (`PYTHONHASHSEED`). Values were
  always equal. The order is now the parent's key order, then any remaining
  inheritable field sorted. A consumer that writes Full JSON now writes the
  same bytes on every run. Found comparing two XML_to_JSON runs byte for byte.

### 0.49.0 (2026-10-13)

* **New module `eidr_core.bmr_map` (B5): standard record <-> Template-22
  row.** `row_from_record` / `row_from_blocks` map a record to a row, and
  `record_from_row` maps a row back to the self-defined record. Extracted
  from XML_to_JSON's frozen mapper and inverse (content-sha1
  `4cda07af7ba7`) on the six conditions of 2026-09-23; the output is the
  reference's, checked against it on real sheets and 20,000 synthetic
  records. `PRODUCED_BASES` and `NEVER_PRODUCED` let a guardrail compare a
  template with the module instead of a transcribed list. Additive; nothing
  existing changed behaviour. XML_to_JSON and python-tools adopt it in their
  own cycles.
* **`bmr_io` and `inheritance` are now vendorable.** Seven comments and
  docstrings named their own package, which `vendor sync` refuses; reworded,
  no code changed. The vendoring closure for `bmr_map` is
  `["bmr_map", "bmr_io", "inheritance", "ids", "ordering"]`, tested by a real sync.

### 0.48.0 (2026-10-03)

* **compare-spec 2.19.0.** Four gate values are added and none changed:
  `GATE_EPISODE_TVMOVIE_MIN_MINUTES` 61, `GATE_SHORT_SERIES_MAX_EPISODES` 3,
  `GATE_SERIAL_MAX_YEAR` 1956 and `GATE_SERIAL_MAX_EPISODE_MINUTES` 30.
  There are three new cross-type candidate rules, from the operator's
  statement on the Medium review:
  * a user-titled Episode longer than an hour meets Basic (released as a
    TV movie);
  * a Series with at most 3 live episodes meets Basic (a short series
    listed as a movie);
  * a theatrical serial meets Basic.

  Each is capped into Review and never auto-matched. The corpus has 40
  fixtures (26 `pair`, 13 `case`, 1 `recovery_pool`). The rules live in
  BMR-Review's gate; no eidr-core library code changed. See
  `specs/compare-spec.md`, including porting requirement 5.

### 0.47.0 (2026-10-02)

These widenings were asked for in the projects' replies to the dictionary.
Each one is additive.

* `altidtool_io.is_identity_relation(relation)` and
  `altidtool_io.identity_relation_sql(column)` are the identity-relation
  test (missing, empty or `IsSameAs`), in Python and in SQL (BMR-Review).
* `ordering.is_shortdoi` ignores whitespace around its two halves
  (BMR-Review). `compare.cmp_alt_ids` now uses both shared tests; its
  results are unchanged.
* `bmr_io.open_sheet` / `read_sheet`: `stop="skip_blank_first_col"`
  skips a row whose column A is blank and keeps reading (BMR-Review).
* `compare.fuzzy(a, b)`, the composed similarity, is public (De-Dupe UI
  S-35). The private names remain as aliases.
* `classify_sparql_error(exc, retry_timeouts=False)` can retry a timeout on
  the same endpoint (eidr-wikidata).
* `external.RequestPacer` applies Wikimedia's pacing rules, with the scope
  chosen by the caller (eidr-wikidata and BMR-Review each carried one).
* `ids.CONTENT_ID_SUFFIX`: both Content ID patterns are built from it
  (python-sdk).
* Prose: `find_content_ids` explains the percent-encoded redirect URL.
  `is_valid_party_id` explains why the registry accepts `SUPERPARTY`.
  The conventions gain a bullet on aliased IDs (MCP, python-sdk).

### 0.46.0 (2026-10-02)

* **New module `eidr_core.dictionary`.** Run `python -m eidr_core.dictionary
  <name>`, or call `lookup(name)`, `changes(since)` or `text()`. It answers
  from the copy of this dictionary that ships inside the installed package,
  so the answer always matches the code you run. The copy in your
  project's root is a convenience for sessions that cannot run Python.
* **Every public module now declares `__all__`.** The lists contain exactly
  the names this dictionary documents, plus `normalize.canon_country`.
  * Importing by name is unchanged.
  * `from eidr_core.X import *` no longer brings in the modules' own
    imports (`re`, `fuzz`, `dataclass` and so on). From `eidr_core.compare`
    it no longer brings `config`, the private parameter module, either.
  * BMR-Review's shims were checked: every name its code takes through them
    is in the new lists.
* The **Used by.** line of each module is now generated from a scan of the
  consumer trees at each release. Vendored copies are listed with their pin.
* Your project's `EIDR-CORE-DICTIONARY.md` is now **gitignored**. eidr-core
  delivers it like `SESSION_BRIEF.md` and no longer commits it, so a new
  edition costs your repository nothing. The session brief still lists it,
  and says when it changed.

### 0.45.1 (2026-10-02)

* `altidtool_io` can be vendored again. `multi_form_domains()` no longer
  names its own package in a string, which had made `eidr_core.vendor`
  refuse the module since 0.39.0. Where eidr-core is installed, nothing
  changes. In a vendored copy, `multi_form_domains()` raises `RuntimeError`,
  because no package data is carried; the line functions work as before.
  `tests/test_vendor.py` now runs the real module through `sync`.

### 0.45.0 (2026-10-02)

Two silent-failure fixes that the dictionary audit found. Both were
approved by the operator.

* `normalize.alias_name` / `normalize.norm_name`: the name alias map (CT + T)
  is resolved as one map, so a chain that crosses the two domains is
  followed. Exactly one entry moves: `jacque` now gives `jacob`, as
  `jacques` already did. `Jacque Brel` and `Jacques Brel` now normalise
  alike. Title normalisation is unchanged.
* `secrets_loader.load_local`: the trailing-comma repair no longer touches
  string values. Before, a password containing `,}` or `,]` was silently
  altered. A file with a UTF-8 byte-order mark now loads.
  `secrets_loader.load_aws` raises `SecretsError` for a payload that is not
  JSON.

### 0.44.0 (2026-10-02)

* **compare-spec 2.18.0: Internal titles count, discounted.** The packaged
  spec now defines `INTERNAL_TITLE_DISCOUNT` (0.8) and
  `INTERNAL_TITLE_ACCEPT_REQUIRES_ALT_ID` (true). A consumer that registers
  `load_spec()` with `compare.set_params` now gets Internal-class titles
  (machine translations) in `compare.cmp_titles`, at the discount. Scores
  move wherever a candidate carries an Internal title.
* `compare.cmp_titles` with the discount registered: an Internal pair earns
  first-match credit only, never the accumulation bonus. Without the knob,
  nothing changes.
* The Accept cap for an Internal-carried title is BMR-Review's scorer rule.
  eidr-core carries only its constant in the spec.
* The golden corpus has 38 fixtures (24 `pair`, 13 `case`, 1
  `recovery_pool`). `case` fixtures' `notes_match` and `notes_not_match` now
  read the assessment's notes AND its reason, and `expected` records
  `reason`. See `specs/golden-pairs.md`.

### 0.43.0 (2026-10-02)

* **First edition of this dictionary.** It covers all public names in
  0.43.0, the specs, and the conventions.
* `eidr_core.altidtool_io.multi_form_domains()` now also returns
  `mediafilm.ca`, the first entry listed by operator ruling (altidtool-format
  v1.5, operator: "We can't tell, so accept both for now"). A numeric value
  beside an `mf-tt-N` value of that Kind is no longer a rule-6 conflict.
  Callers change nothing.
* `specs/merge-rules.md` (a DRAFT; nothing is built): section 4.2, "an
  inherited value counts as present", is now the operator's ruling.

### Before 0.43.0

Until 2026-12-02 the release history before 0.43.0 lived as comments at the
top of `pyproject.toml`. Those notes are kept below, as written, under
"Release notes from pyproject.toml" (moved by the Full Code Review, FCR
core-CA-23; the 0.43.0-0.70.0 notes there were already in this archive or in
`DICTIONARY.md`). These recent changes may still be reaching consumers:

* **0.42.1:** an `<OperationStatus>` block that says pending (Code 2) is no
  verdict. `parse_operation_status` returns `None` for it, and
  `parse_operation_statuses` leaves it out.
* **0.42.0:** `call_with_failover` honours Retry-After on 429 and 503. Memory
  across calls is a caller-owned `cooldowns` dict, never hidden module state.
* **0.40.0:** `cmp_titles` includes Internal-class titles at a discount when
  the registered params carry `INTERNAL_TITLE_DISCOUNT`. It is inert until a
  compare-spec version defines the knob.

#### Release notes from pyproject.toml

Moved here verbatim on 2026-12-02 from the comment block above `version =`
in `pyproject.toml`, newest first. They are the only versioned record of
these releases, including the operator's 0.19.0 and 0.20.0 rulings on
inheritance.

##### 0.40.0 (2026-09-30)

Additive, inert. cmp_titles INCLUDES Internal-class titles (machine
translations) at a discount when the registered params carry
INTERNAL_TITLE_DISCOUNT; without the knob nothing changes, byte for byte
(LanguageTool's request; normalized-record.md 4.1 / section 7 gap 1).
BMR-Review adds the knob and measures before a compare-spec version makes it
live. Also specs/merge-rules.md as a DRAFT (no version, nothing built) and
golden_pairs_pending/ for fixtures that wait on their engine version.

##### 0.20.2 (2026-08-30)

Compilation is NOT a child (tree root: entries, no Parent ID). CHILD_TYPES
closes the world; a parent supplied for a non-child type is IGNORED in both
adapters. TitleConstructionError now carries .partial/.provenance so a caller
that proceeds does not re-derive inheritance through a second code path.

##### 0.20.1 (2026-08-30)

FIX two residual adapter divergences found by audit -- the object adapter
inherited titles only for the three NAMED child types (a Compilation child
got the title through one shape and not the other), and a kept
system-generated title was stamped self_defined=True. Both adapters now
behave identically for any creation type, pinned cross-shape.

##### 0.20.0 (2026-08-30)

POLICY CORRECTIONS from the operator. (a) AlternateResourceName is NOT
inheritable -- only the primary ResourceName is; the set is 12 fields, not
13. (b) What BLOCKS inheritance is a USER-SUPPLIED value: a system-generated
ResourceName no longer blocks, so a corrected parent title now propagates
instead of a stale derived string outliving it. Both change what consumers
produce.

##### 0.19.0 (2026-08-30)

A FIX I shipped in 0.18.0, plus a SCORING change.
(a) build_full_base overwrote a submitted ResourceName with a generated
    title -- the JSON adapter broke on the 13th field the rule its own
    loop applies to the other 12, and disagreed with the object adapter.
    Raised by XML_to_JSON; operator ruled. (b) is_absent is now PUBLIC:
    it is policy, and a consumer had to copy it because it was private.
(c) cmp_titles compares a ONE-SIDED system-generated title instead of
    dropping it (operator ruling via BMR-Review). (c) MOVES SCORES --
    BMR-Review measures it in its own tuning cycle.

##### 0.18.0 (2026-08-29)

New MODULE -- eidr_core.inheritance. Full-record construction (what a child
inherits from its parent + the four system-generated title patterns),
accepted from BMR-Review with XML_to_JSON as the reference implementation. A
SPECIFICATION from the EIDR schema's inheritedBaseObjectInfoGroup, not a
convenience: all three prior implementations were wrong in different ways.
Two shape adapters, one policy; eidr_core imports neither consumer's model.

##### 0.17.1 (2026-08-28)

FIX -- 0.17.0's writable= was dead on arrival. It imported Registry from
`eidr` (top level) where it actually lives in `eidr.registries`; Client and
Credentials ARE top-level, which is the trap. Found by eidr-dq. The 3 tests
missed it because the guard short-circuits before the import, so only the
rejection path was covered.

##### 0.17.0 (2026-08-27)

Additive, both raised by eidr-dq while adopting its OPEN_TASKS T1/T2 --
get_registry_client gains writable= (and declares the Registry pass-through
that already worked but was undeclared), and the failover signature matching
is now case-insensitive. No existing call site changes.

##### 0.16.0 (2026-08-26)

bmr_io.open_sheet -- the STREAMING reader, contributed by BMRtoAltID for
sheets too large to materialize (60k rows x 500+ columns). read_sheet is now
a list() over it, so both share one implementation. Additive; no existing
caller changes. NOTE: BMRtoAltID's handoff proposed 0.15.0, which had
already been taken by eidr_core.ids the same day -- two sessions numbering
independently is why a consumer must not pick the version (see CLAUDE.md
"Proposing a change to shared code").

##### 0.15.0 (2026-08-26)

New MODULE -- eidr_core.ids (EIDR Content ID syntax + ISO 7064 Mod 37,36
check character), accepted from BMR-Review over R13's second-consumer rule
because the shape is externally specified and a wrong implementation fails
silently against real data. Register decision log.

##### 0.14.0 (2026-08-25)

New public API surface -- read_headers grew a header_row= parameter
(compatible default) so a consumer that DISCOVERS its header row can stop
keeping a second implementation (register R3). Minor, not patch: consumers
pin @main so the number is informational, but it should still say
"something was added" rather than "something was fixed".

##### 0.13.2 (2026-08-10)

A dev-tooling-only bump -- no runtime code moved, but T6 makes this repo's
CI gate the precondition for consumers pinning @main, so WHICH checker
verified the py.typed annotations is part of what that version identifies.
