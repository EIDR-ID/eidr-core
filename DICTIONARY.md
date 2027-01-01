# eidr-core dictionary

Documents eidr-core <!-- dict-version -->0.136.0<!-- /dict-version -->. The canonical
copy is `DICTIONARY.md` at the root of
[EIDR-ID/eidr-core](https://github.com/EIDR-ID/eidr-core) (public); on the
portfolio machine, `D:\Software\eidr-core\DICTIONARY.md`. A file named
`EIDR-CORE-DICTIONARY.md` in your project is a published copy that eidr-core
refreshes. Never edit it. Wherever eidr-core is installed,
`python -m eidr_core.dictionary <name>` prints one entry from the copy that
shipped with the installed code.

## Read this first

**What this is.** Every public function, class and constant in eidr-core. For
each: the exact signature; each parameter's type, default and purpose; what it
returns; and what it does. Each module also says when to use it and when not
to. The closing sections cover the language-neutral specs and data files, and
the conventions every consumer follows.

**The rule for every project (operator, 2026-10-02).** Read this dictionary
before you ask eidr-core a question, or propose a change or an addition to it.

* If it answers your question, you have your answer.
* If eidr-core already does what you need, call it. Do not write your own
  copy. A second implementation of shared logic is treated as a bug until
  proven otherwise (eidr-core `CLAUDE.md`, "The organizing rule").
* If a function almost fits, propose widening it. A new parameter whose
  default keeps today's behaviour is cheap. A parallel function is not.
* A proposal names the entries it touches and says why they do not serve.

**Where to start.** "Find it fast" maps common needs to the right name. The
Index lists every public name in one line each. Then read the module section.

**How to read an entry.**

* The code block is the exact signature, copied from the source.
* The table lists each parameter. The Default column says "required" when there
  is none, and "keyword-only" when the argument must be passed by name.
* **Returns** gives the annotated return type and what it means.
* **Does.** says what the symbol does, its side effects, and the errors it
  raises. **Notes.**, when present, lists pitfalls.
* For a class, the table lists its fields or its methods.

**How it stays true.** `tools/gen_dictionary.py` writes the signatures, types
and defaults from the source, and a person writes the prose. eidr-core's test
suite fails in any of these cases:

* a public name has no entry;
* an entry names something that no longer exists;
* a generated part is stale, or a purpose is missing;
* a release has no heading under Changes.

So no eidr-core release ships without its dictionary update. At each release `--write --usage` refreshes the "Used by." blocks from the consumer trees and also prints the public names no scanned consumer imports (a report; nothing fails on it). `--check` refuses `--usage`, because it never compares those blocks.

**How it reaches you.** eidr-core publishes a fresh copy to every project,
as `EIDR-CORE-DICTIONARY.md` at its root, whenever eidr-core changes in a way
a consumer could notice. The copy is delivered the way `SESSION_BRIEF.md` is.
It is gitignored, never committed in your project, and your session brief
says when a new edition has arrived. That means a release, a new or changed public name,
or a spec change. **Changes**, below, says what moved, newest first. When your
copy changes, read the new Changes entries first.

**Installing.** eidr-core is not on PyPI. Install it from the repository,
with the extras you need, and pin `@main`:

    pip install "eidr-core[bmr,registry] @ git+https://github.com/EIDR-ID/eidr-core.git@main"

| Extra | Pulls | Needed for |
|---|---|---|
| (none) | nothing: the base install is stdlib-only | every module not listed below |
| `compare` | rapidfuzz | `eidr_core.compare` (imported at module load) |
| `bmr` | openpyxl | `eidr_core.bmr_io` functions that open or write a workbook |
| `aws` | boto3 | the AWS path of `eidr_core.secrets_loader` |
| `scripts` | regex | every function of `eidr_core.scripts` (imported on first use) |
| `registry` | `eidr[client]`, the EIDR Python SDK from PyPI | `eidr_core.registry.get_registry_client` |

`eidr_core.__version__` is the installed version. Under an editable install,
it reads the checkout's `pyproject.toml`, so it is never stale.

## Changes

Newest first. Each entry says what a consumer could notice.

### 0.136.0 (2026-12-31)

* **`registry.read_children`, `registry.Child` and `registry.RegistryUnreadable` can be vendored alone.** They now live in a new top-level module, `eidr_core.registry_children` (standard library only; the SDK is the caller's), and `eidr_core.registry` re-exports them. A vendoring consumer lists `registry_children`. Asked for by python-tools, which cannot vendor `registry`.
* **`combine_ids` asks when the ID that should be the master is already on the record under another relation** (BMR-Intake, 5 records that hold it as `Duplicate`). Until now it was named in `masters` with nothing in `add` and no question, so the record would have stayed without a master. It is now in `questions` and not in `masters`.
* **What a consumer could notice:** the new question above; nothing when it imports from `eidr_core.registry`. The submodule `eidr_core.registry.children` of 0.134.0 and 0.135.0 is gone.
* **`specs/bulk-registration.md` 1.2.0, section 5.2:** the EIDR mirror may answer the Alt ID check (`RegistryReader.with_alt_id`). For the forced workbooks it may be at most 24 hours behind; a reader over an older mirror raises `RegistryUnreadable`, which holds the row. The function itself is unchanged.

### 0.135.0 (2026-12-31)

* **`bulk_registration.combine_ids` keeps one master ID in each of the source's own domains** (specs/bulk-registration.md 1.1.0, section 4a; found by BMR-Intake on 3,166 real groups). A source can have two domains of its own, one for the title and one for the file. 0.134.0 allowed one master over both and marked the surviving row's second ID `Duplicate`, against the operator's ruling of 2026-12-22 ("the record's original Alt ID must have the Relation IsSameAs"; `Duplicate` is for IDs "from other records"). The masters now all come from one row: the one whose ID the record already has, else the first. An ID that only another row has is `Duplicate`.
* **`CombinedIds.master` is replaced by `CombinedIds.masters`,** a tuple.
* **What a consumer could notice:** code written against 0.134.0 reads `masters` instead of `master`. For a source with one own domain the IDs and relations are the same as before. Routes and workbooks are unchanged.

### 0.134.0 (2026-12-31)

* **New module `eidr_core.bulk_registration` and new specification `specs/bulk-registration.md` 1.0.0: one registration process for every bulk ingest** (operator, 2026-12-29: "the registry submission process should be the same"). `route` puts every row of a set on a route (`MATCH`, `CHECK`, `FORCED`, `WAITING`, `DEFERRED`, `DUPLICATE`, `DONE`) with the rule and the reason; `write_workbooks` writes the workbooks for `BMRTool`, and only the forced ones carry the mark it requires; `last_match_of` reads the last read-only Match; `internal_duplicates` and `resemblance` find rows of a set that may be one work; `combine_ids` gives one record the IDs of every row that is the same work. It sends nothing. 46 vectors in `specs/bulk_registration/vectors.json`.
* **New `registry.read_children`, `registry.Child` and `registry.RegistryUnreadable`:** a record's children, read live. A failure raises and is never an empty list. Extracted from python-tools' BMRTool.
* **`compare.number_parts` and `compare.same_number` now live in `normalize`** and are re-exported by `compare`: the same functions, usable without the `compare` extra.
* **What a consumer could notice:** nothing changes for existing calls. eidr-wikidata, eidr-tvmaze and eidr-imdb adopt `bulk_registration` for their next registration and keep no forced-accept or duplicate rule of their own.

### 0.133.0 (2026-12-31)

* **`length.series_slot` keeps a short average as it is** (operator, 2026-12-31, work-list D184). An average of 22 minutes or less comes back in whole minutes, never under 1; the slots 30, 60, 90 and 120 apply from 23 minutes up. Until now anything under 30 gave 30. New constant `SERIES_UNROUNDED_MAX` (22). The row is marked `AL:Pro;` either way. By the same ruling a length the source itself states for a series (TVmaze's `runtime`) is a stated length: not passed through `series_slot`, not marked, used before any average.
* **`bmr_map.record_to_xml` writes `<SeriesInfo><NumberRequired>false</NumberRequired></SeriesInfo>` for a Series that holds no Series field** (operator, 2026-12-31, D185: "It has to include something, number required false seemed the easiest default to use since it doesn't change the default situation."). The registry refuses a Series whose `SeriesInfo` is missing or empty, on a match query as on a creation, and assumes false when Number Required is absent. A Series with any Series field is written as before. `record_from_row` is unchanged: the record still holds no `ExtraObjectMetadata` for such a row.
* **merge-rules document 1.4.3, fixture inputs only:** four merge-pairs `current.xml` files (r19, r20, r21, net6) gain the default. `merge.SPEC_VERSION` and the values pin stay 1.4.0; no expected result changes.
* **What a consumer could notice:** `series_slot(11)` is 11 where it was 30. The XML of a Series with no Series field gains one element with a value; every other record's XML is byte-identical. A program that writes Number Required false on its Series rows only to satisfy the registry may stop; a sheet check that refuses a Series row for having no Series field (python-tools, R-SHEET-37) is no longer needed once this version is vendored.

### 0.132.2 (2026-12-30)

* **0.132.1's change to `bmr_map.record_to_xml` is withdrawn.** It wrote `<ExtraObjectMetadata><SeriesInfo/>` for a Series with no Series field. python-tools tested it against Sandbox 2: the registry refuses that as well ("Empty tag <SeriesInfo></SeriesInfo> not permitted"), on a match query and so most likely on a creation. A Series needs at least one real `SeriesInfo` child, and the writer does not invent a value the sheet did not give. The writer is as in 0.132.0, and the four merge-pairs fixtures are as before (merge-rules document 1.4.2; `merge.SPEC_VERSION` and the values pin unchanged throughout).
* **What replaces it is a sheet rule, not shared code:** a Series row must fill at least one of Series Class, End Date, Number Required, Date Required and Original Title Required (python-bmr requirements R-SHEET-37, python-tools' check). A program that builds Series rows should fill Series Class.
* **`is_registry_fault` recognizes `5 / other error / system busy: ...`** (three match queries in eidr-wikidata's production Match of 2026-12-31 answered "system busy: de-duplication connection failure", and all three were answered properly on the next try). It is the first form seen on a read. `OperationStatus.is_registry_fault` and `is_record_fault` follow.
* **What a consumer could notice:** a caller that retries registry faults now retries this answer where it reported an error; a caller that vendored 0.132.1's `bmr_map` should sync to this version. Nothing else changes.

### 0.132.1 (2026-12-30)

*Withdrawn by 0.132.2; kept for the record.*


* **`bmr_map.record_to_xml` always writes `<ExtraObjectMetadata><SeriesInfo/>` for a Series** (found by python-tools in the first live `BMRTool` Create, Sandbox 2, 2026-12-30). A Series row that fills none of Series Class, End Date and the three Required flags went out with no `ExtraObjectMetadata`, and the registry refused the creation: "The content of element 'Series' is not complete." The schema requires `SeriesInfo` on a Series and makes each of its children optional. The element is added on writing; `record_from_row` is unchanged and still returns no `ExtraObjectMetadata` for such a row, so the JSON record keeps to "absent values are not written".
* **merge-rules document 1.4.1, fixtures only:** four merge-pairs `current.xml` inputs (Series records with no Series field: r19, r20, r21, net6) gain the element, since they are written by the same function. `merge.SPEC_VERSION` and the values pin stay 1.4.0; no expected result changes.
* **What a consumer could notice:** the XML of a Series with no Series field gains one empty element; every other record's XML is byte-identical. A consumer that vendors `bmr_map` (python-tools) gets the fix by syncing to this version; the vendoring contract is unchanged. Nothing changes for a reader: `record_from_xml` reads the empty element as no value.

### 0.132.0 (2026-12-30)

* **A standalone TV program's kinds are now `movie` (90) and `special` (60); `comedy` and `drama` are no longer among them** (operator, 2026-12-30, refining his D176 answer: "Standalone TV shows (such as comedy specials) will have their own default durations. Episodes tend to be 30 mintues for comedies and 60 minutes for dramas. (There are exceptions, which is why these have to be flagged in registrant extra.)"; then, on the work list's D180: a TV special 60 whatever its genre, a TV movie 90, no estimate for home video or any other standalone show). `TV_ESTIMATES` is `{"movie": 90, "special": 60}`. **`estimate("TV", year, tv_kind="comedy")` and `tv_kind="drama"` now return None**, where 0.131.0 returned 30 and 60.
* **New `length.episode_estimate(genre)` and `EPISODE_ESTIMATES`** (`comedy` 30, `drama` 60): what an Episode tends to run. By his D180 answer the caller writes it on the Series when the Series is registered in the same set with no length, and on the Episode itself only under a Series already in the registry without a usable length; marked `AL:Pro;` either way; last in the order (the Episode's own length, its Series' length, an average for the series, then this).
* **New `length.series_slot(minutes)` and `SERIES_SLOTS`** (operator, D181: "round estimated series durations to 30, 60, 90, 120 (typical TV timeslots)"). Nearest slot; a tie goes to the longer (45 gives 60), which is eidr-core's reading; under 30 gives 30, over 120 gives 120. For an average only, never for a stated Series length. `ValueError` for a value that is not a positive number.
* **A Series may carry an estimate:** `ESTIMATED_REFERENTS` is `("Movie", "TV", "Series")`, so `refusal` no longer refuses a provisional length on a Series for its type (0.131.0 did, which eidr-imdb found). The `und`/`XX` rule applies to it as to any root record. `estimate("Series", ...)` still returns None: the value is the caller's.
* **Reason text changed:** `estimated length on a <type>; only a Movie's, a TV program's or a Series' length is estimated`. Test for None, not for text.
* **What a consumer could notice:** a caller that maps a genre to `tv_kind` gets None for a standalone program until it maps a special to `special`; a test that pins 30 or 60 on a standalone TV program fails by design. A caller that iterates `ESTIMATED_REFERENTS` to decide what to pass to `estimate` now meets "Series", for which `estimate` returns None. Nothing else changes: Movie estimates, the 45-minute line, `has_parent`, the seconds rules.
* **Not shared code:** where an average comes from (IMDb's episode runtimes, TVmaze's `average_runtime`, a search) and the mapping of a source's genres and types to the keys are each program's own.

### 0.131.0 (2026-12-29)

* **`length.estimate` also estimates a non-episodic TV programme of a known kind** (operator, 2026-12-29, work-list D176: "A non-episodic TV record would have its own estimate based on genre (if known) -- comedy 30 minutes, drama 60 minutes, TV movie 90 minutes."). New keyword `tv_kind` and new constant `TV_ESTIMATES` (`comedy` 30, `drama` 60, `movie` 90). The caller maps its own data to one of the three keys; a TV programme of any other or unknown kind still gets None. The year table stays a film's. `ESTIMATED_REFERENTS` is now `("Movie", "TV")`.
* **`length.refusal` gains `has_parent`** (operator: "The XX and und rule for estimates applies to root records. Child records can always adopt their parent record's duration."). With `has_parent=True` it returns None: a child with no length inherits, and a length copied from the parent may carry `AL:Pro;`.
* **Reason texts changed:** `no length, and none could be estimated for this type`; `estimated length on a <type>; only a Movie's or a TV programme's length is estimated`. Test for None, not for text.
* **What a consumer could notice:** `estimate("TV", year)` without `tv_kind` returns None as before, so nothing changes until a caller passes the kind. An estimate marked on a TV row is no longer refused for its type. A caller that passes child rows to `refusal` should pass `has_parent=True`; without it they are judged as root records, as before.
* **Not shared code, by his words:** an Episode's length comes from its ancestors; where the Series has none, a provisional value for the Series may be found by a web search for its average episode length. That lookup is each ingest program's own step.

### 0.130.0 (2026-12-29)

* **`length.refusal`: an estimated length is refused only beside BOTH `und` and `XX`** (operator, 2026-12-29: "You can use estimated durations unless BOTH country = XX and original language = und. A human operator may choose to go ahead and use estimated durations in these cases, but the automated tools should not."). Until now either one refused the row (his ruling of 2026-12-27, which this narrows). The reason text is now `estimated length beside both und and XX`.
* **`external.wikidata.duration_minutes` never returns 0** (operator: "Never round to zero."). A stated length that is zero, negative or under 30 seconds now gives None, where it gave 0, which the registry refuses. New `external.wikidata.duration_seconds(entity)` gives the same statement in exact seconds.
* **New in `length`: `under_30_seconds(referent, seconds)`, `seconds_timecode(seconds)`, `SECONDS_LENGTH_BELOW` (30), `SECONDS_LENGTH_REFERENTS`.** A length under 30 seconds on a Short, Supplemental or Web is kept and written in seconds as a timecode (`00:00:21.36`; up to three decimals, only when needed). On any other type `under_30_seconds` returns None and the caller treats the work as having no stated length.
* **What a consumer could notice:** a row with an estimated length beside only `und`, or only `XX`, is no longer refused; eidr-wikidata measured 2,287 such new-film rows on 2026-12-27. A caller that tested `duration_minutes(...) == 0` now gets None. A caller that matched the old reason text `und or XX` must change; test for None.
* **Not in this release, waiting for one answer from the operator:** which types besides Movie take the estimate table; Series and Compilations at 0, Seasons with no length, and Edits and Manifestations copying the parent's length with `AL:Pro;`, as shared code.

### 0.129.0 (2026-12-28)

* **compare-spec 2.44.0: the early-cinema hold on an Edit needs the pair to Accept apart from the date** (De-Dupe UI's finding on the 2.43.0 branch; from BMR-Review's branch `early-arm-would-accept-2026-12-28`; numbered and executed by eidr-core). No value is added or moved (79; the digest is 2.42.0's). **No code in `eidr_core` changes.** `specs/compare-spec.md` entry 29.
* **The fault in 2.43.0.** On the early-cinema arm of the Edit release-date rule, any date-free Review counted as "would Accept", so a weak pair of early Edits was held for a reviewer where its EditInfo should have rejected it. "Would Accept" is now judged on the date-free score with the cap's re-shot arm off and every other rule on. A pair held apart from the date only by the no-corroboration cap is not held by the guard.
* **Golden corpus 142 -> 143** (55 `pair`, 86 `case`, 2 `recovery_pool`). Added: `edit-early-short-reshot-weak-pair-not-held`. `edit-release-year-alone-does-not-decide` gains `notes_match: ["not decisive on its own"]`.
* **What a consumer could notice:** nothing on real data. Measured by BMR-Review: no audited Edit row has a release year at or before 1915.

### 0.128.0 (2026-12-28)

* **compare-spec 2.43.0: 2.42.0's Edit release-date rule corrected, and two operator rules from audit round 15** (De-Dupe UI S-62; from BMR-Review's branch `numbers-and-edit-dates-2026-12-28`; numbered and executed by eidr-core). No value is added or moved (79; the digest is 2.42.0's). **No code in `eidr_core` changes.** `specs/compare-spec.md` entry 28.
* **The correction.** Under 2.42.0 the release date between two Edits was set aside only where it had kept the pair out of Accept, so a cut ten years off scored 100.0 and a cut one year off kept 86.1. Now the date-free score stands whenever the date is the only difference and no guard holds. The two date guards (full dates that differ under an Episode; the early-cinema cap) now hold an Edit at Review whatever else differs, when apart from the date the pair would Accept.
* **The numbered-parts floor respects the creation-type gate.** A pair the gate ruled ineligible is no longer lifted to 30.0 Review because both titles carry a part number and the year matches.
* **Spelled-out numbers.** A generic Episode title's numbers may be spelled out in English ("Episode Three" under Distribution Number 3): a porting requirement for any copy of the discard rules.
* **A second kind of not-counted row.** A rationale row with a quality and `applicable: false` is either a value that is not the record's own or, since 2.42.0, the release date an Edit pair set aside; the detail text tells them apart.
* **Golden corpus 137 -> 142** (55 `pair`, 85 `case`, 2 `recovery_pool`). Added: `edit-release-date-set-aside-when-the-pair-already-accepts`, `edit-episode-full-dates-differ-held-beside-another-difference` (with an `ancestry` block; seven fixtures carry one), `edit-early-short-reshot-held-whatever-the-editinfo`, `episode-spelled-out-number-titles-told-apart-by-number`, `crosstype-ineligible-pair-not-held-by-numbered-parts-floor`. No existing fixture moves.
* **What a consumer could notice:** measured by BMR-Review, no label moves on any labelled corpus; on live audit rounds 15 and 16, rows needing a reviewer go from 1,047 to 1,027.

### 0.127.0 (2026-12-28)

* **compare-spec 2.42.0: between two Edits, a release date that is the only difference does not decide** (operator ruling of 2026-12-28; from BMR-Review's branch `edit-release-date-2026-12-28`; numbered and executed by eidr-core). One value is added, `EDIT_RELEASE_DATE_ALONE_NOT_DECISIVE` (true): 79 values, and the values digest moves for the first time since 2.37.0. **No code in `eidr_core` changes.** In BMR-Review's engine, when two Edits differ only by release date, the pair is scored with the date not counted and the Edit boolean decides. The exception: when the pair would otherwise Accept and the dates are full dates that differ under an Episode, or the early-cinema cap applies, the pair is held at Review whatever its EditInfo. Beside any other difference the date counts as before. The porting requirement is `specs/compare-spec.md` entry 27.
* **Golden corpus 133 -> 137.** Added (`case`): `edit-release-year-alone-does-not-decide`, `edit-episode-full-dates-differ-held-whatever-the-editinfo`, `edit-episode-full-dates-differ-held-with-identical-editinfo`, `edit-of-a-basic-full-dates-differ-editinfo-decides`. The two `edit-episode-` fixtures carry an `ancestry` block (six fixtures now do).
* **Six fixtures amended:** the six `edit-` fixtures of 2.39.0 to 2.41.0 that use "another cut" of Blade Runner. That record's title is now "Bladerunner: The Final Cut", so it differs from the work by more than its date and stays in the Review band. Invariants unchanged; snapshots move where the title and its score appear.
* **What a consumer could notice:** an Edit row that was a Review only for its release date becomes a match on the proposal it already showed. Measured by BMR-Review on audit rounds 2 to 16: 5 of 2,352 Edit rows move; no labelled corpus contains an Edit-against-Edit pair. A conforming implementation must add the value and the rule, and its loader must honour the two new `ancestry` blocks.

### 0.126.0 (2026-12-28)

* **A fifth database contract: `tvmaze_db`** (asked for by eidr-tvmaze, its owner and only writer). First contract 2026.12.28: 13 tables in `public` (`show`, `season`, `episode`, `show_aka`, `show_cast`, `network`, `web_channel`, `show_list`, `alternate_list`, `change`, `response`, `run`, `reject`), no excluded table. `db_schemas.DATABASES` lists it, so `assert_tables("tvmaze_db", ...)`, `contract_version`, `table_columns` and `load_manifest` accept the name.
* **The database is empty and may still change.** eidr-tvmaze's trial ingest comes next and could move a column; a change arrives as a new contract version with a `CHANGES.md` entry. Declare only the tables and columns you read.
* **`specs/db-schema-contracts.md` v1.1.1** (a table row and wording; no rule changes). No other contract is regenerated.
* **What a consumer could notice:** nothing changes for existing calls. Code that iterates `DATABASES` sees five names.

### 0.125.0 (2026-12-28)

* **New module `eidr_core.length`: Movie or Short by length, and the estimate for a Movie with no length** (operator rulings of 2026-12-27 and 2026-12-28, given in the eidr-imdb session; extracted from eidr-imdb's `mapping.movie_or_short`, `length.estimate`, `length.refusal` and `length.add_flag` at its commit `45ac688`). `movie_or_short(referent, minutes)`: a Movie or Short of 45 minutes or more is a Movie, a shorter one a Short, exactly 45 is a Movie, and no other type is switched. `estimate(referent, year)`: minutes for a Movie by release year (1 before 1900, a table through 1925, 90 after), `None` for every other type. `refusal(length, provisional, referent, languages, countries)`: why a row may not be registered for its length. `add_flag(extra)`: adds `AL:Pro;` once. Constants `MOVIE_MIN_MINUTES`, `MOVIE_DEFAULT_MINUTES`, `EARLY_YEARS`, `ESTIMATED_REFERENTS`, `PROVISIONAL_FLAG`.
* **Why:** three programs drew the line in three places. eidr-wikidata made a film of exactly 45 minutes a Short and estimated a flat 90 minutes for any year; BMR-Intake's Delta scripts used 40 minutes.
* **Changed from eidr-imdb's originals, on purpose:** `estimate` returns `None` for a type that may not be estimated, where the original returned v0.04's values for Short, TV, Web and Supplemental and 90 for an unknown type. `add_flag` joins with one space, as `merge` writes Registrant Extra. `movie_or_short` accepts a `float` as well as an `int`. The reasons `refusal` returns carry no ruling numbers.
* **`merge` is not changed.** Rule 15 already switched at 45. It keeps its own constant, because `merge` is vendored with a closed module list; a new test holds rule 15 and `movie_or_short` to the same answer for the same length.
* **What a consumer could notice:** nothing changes for existing calls. eidr-imdb, eidr-wikidata and BMR-Intake should replace their own line and table with this module in their next cycle; eidr-tvmaze has nothing to change, since TV is never switched or estimated.

### 0.124.0 (2026-12-27)

* **`external.tvmaze.TvmazeClient.counts`** (asked for by eidr-tvmaze): a read-only property giving a copy of `{"requests", "rate_limited", "transient"}` for that client object. `requests` is every HTTP request sent, retries and followed redirects included; `rate_limited` is the HTTP 429 answers; `transient` is every other retried failure (a 5xx, a timeout, a dropped connection, a torn or non-JSON 200).
* **Why:** the client hides its retries, and a run log must say how often TVmaze pushed back. eidr-tvmaze was counting them from the wording of `eidr_core.external.failover`'s log lines. **Log wording is not a contract** and may change without a dictionary entry; read `counts` instead.
* **What a consumer could notice:** nothing changes for existing calls.

### 0.123.0 (2026-12-27)

* **New module `eidr_core.external.tvmaze`: the shared transport for TVmaze's public API** (asked for by eidr-tvmaze; extracted from BMR-Intake's `tvmaze.py` and `lookup.py`). `TvmazeClient` with `get`, `show` (any embeds in one request), `updates`, `show_episodes`, `episode`, `lookup_show` and `search_shows`; `TvmazeResponse` (the whole answer: bytes, parsed JSON, status, URL, headers, time); `tvmaze_pacer` on the machine-wide scope `tvmaze-api`; the exceptions `TvmazeError`, `TvmazeBadRequest`, `TvmazeForbidden`, `TvmazeUnavailable`, `TvmazeIncomplete`.
* **Why it is shared:** TVmaze limits requests per IP address, so every EIDR program on a machine is one client. `tvmaze_pacer` never goes under 0.55 s between requests, whatever a caller asks, because in the pacer's shared mode the last caller's interval sets the next start.
* **A failure is never an answer.** Only a 404 is "not found" (`found` false). A request that cannot be completed raises `TvmazeUnavailable`; no method returns `None`. A 403 raises `TvmazeForbidden` at once and is not retried. An embed that did not come back raises `TvmazeIncomplete`. Redirects are not followed, except the documented lookup redirect within the API host.
* **Raw answers, by ruling** (eidr-core with eidr-metadata-sources, 2026-12-27; its `docs/FIELD-ALLOWLIST.md`, "Transport layers"): this layer returns the whole response for a consumer's own working store or transient use. Nothing from it reaches an EIDR record except through the consumer's own allow-list filter. Fact methods, when added, return allow-listed fields only. The layer keeps no store of response bodies shared between consumers.
* **What a consumer could notice:** nothing changes for existing code. BMR-Intake is asked to move its two scripts onto this client; until it has, its scripts and eidr-tvmaze's ingest must not run at the same time.

### 0.122.0 (2026-12-24)

* **compare-spec 2.41.0: an Unresolved AUTO row never proposes a ruled-out match** (De-Dupe UI's question on 2.40.0, ruled by eidr-core; from BMR-Review's branch `auto-unresolved-2026-12-24`; numbered and executed by eidr-core). No value is added or moved (78; the digest is 2.37.0's). **No code in `eidr_core` changes.** In BMR-Review's engine a row held at `Unresolved: candidate unavailable` proposes the vendor's match only when that match is the record that could not be loaded; when the vendor's match was scored and ruled out by the Edit/Manifestation boolean, it proposes nothing. `specs/compare-spec.md`, history entry 26.
* **Golden corpus 132 -> 133.** Added: `edit-unloadable-candidate-auto-never-proposes-the-ruled-out-match` (`case`).
* **Four fixtures have new IDs, because the old ones had invalid check characters:** `crosstype-family-gate-ineligible` (parents `...0021-0000-C` -> `-6`, `...0022-0000-8` -> `-B`; candidate `...0022-0001-K` -> `-9`), `full-date-beyond-bands-falls-to-year-level` (`...0012-0000-B` -> `-1`), `tie-break-evidence-decides-between-duplicates` (`...0006-A` -> `-I`, `...0007-B` -> `-G`), `tie-break-identical-evidence-falls-back-to-id` (`...0008-C` -> `-E`, `...0009-D` -> `-C`). Verdicts, scores and winners are unchanged; a port that validates IDs now takes the family gate's "different Family ID" path in the first. **A port that hard-codes any of these IDs in its own tests must update them.**
* **New rule for the corpus** (`specs/golden-pairs.md` section 6): every EIDR ID in a fixture has a valid check character. `tests/test_golden_pair_ids.py` enforces it.
* **What a consumer could notice:** nothing on real data. Measured by BMR-Review: no row of audit rounds 1 to 15 moves.

### 0.121.0 (2026-12-24)

* **compare-spec 2.40.0: two edges of 2.39.0's Edit/Manifestation rule, and fixtures for five of its paths** (De-Dupe UI S-61; from BMR-Review's branch `s61-2026-12-24`; numbered and executed by eidr-core). No value is added or moved (78; the digest is 2.37.0's). **No code in `eidr_core` changes.** In BMR-Review's engine the near-miss floor no longer surfaces a candidate the boolean ruled out, and a row whose scored candidates are all ruled out beside one that could not be loaded is `Unresolved: candidate unavailable` (it was a Review proposing the ruled-out record). `specs/compare-spec.md`, history entry 25.
* **Golden corpus 127 -> 132.** Added: `edit-unloadable-candidate-keeps-a-rejected-row-open`, `edit-bod-reject-with-different-details-gets-no-floor`, `edit-bod-reject-with-identical-details-keeps-the-floor`, `manifestation-parent-differs-is-different` (all `case`) and `edit-terminal-search-says-why-a-close-find-was-rejected` (`recovery_pool`). Corrected: `edit-review-band-rival-of-another-cut-is-rejected`, whose other cut's ID had an invalid check character (`10.5240/FEED-0001-0002-0003-0007-B` is now `...0007-G`); no other fixture moves beyond its `spec_version` stamp.
* **Two fixture-format options** (`specs/golden-pairs.md` sections 4 and 5): a `case` fixture may list `unresolved` IDs, offered after the candidates and loadable by nobody; a `recovery_pool` fixture may carry `creation_type`, `tamr_kind` (default `NOMATCH`) and `invariants` in the case vocabulary, and only then does its `expected` gain the case keys. A loader that rejects unknown keys must learn them.
* **What a consumer could notice:** nothing on real data so far. Measured by BMR-Review: no Edit or Manifestation row of audit rounds 1 to 15 has an unloadable candidate, and 0 of 9,128 rows move. A port must pass the five new fixtures.

### 0.120.0 (2026-12-24)

* **`bmr_io.fix_shared_strings` also declares `xmlns:r` on the root of a worksheet that has hyperlinks** (proposed by BMR-Intake, 2026-12-24). openpyxl declares the prefix on each `<hyperlink>`; the C# BMR tool's EPPlus 3.1.2 rewrites those elements with a bare `r:id` and no declaration, so the sheet in its `.modified.xlsx` is not well-formed and Excel's repair opens it empty, with no error from the tool. Found on both Delta match workbooks (346 and 115 links).
* **What a consumer could notice:** a workbook with hyperlinks that passes through `fix_shared_strings` (directly, or through `write_sheet`, `subset_rows` or `fill_column`) now has the declaration on each such sheet's root. A sheet without hyperlinks gets no declaration. A workbook that had no inline strings but has hyperlinks is now rewritten (it was left untouched); its shared-strings table is not rebuilt. **If you add hyperlinks with your own openpyxl save AFTER the shared writer ran, call `fix_shared_strings` again as the last step**, or the links are exposed as before.

### 0.119.0 (2026-12-24)

* **compare-spec 2.39.0: the Edit/Manifestation boolean, "any difference is sufficient difference"** (operator, 2026-12-23; from BMR-Review's branch `edit-boolean-2026-12-23`; numbered and executed by eidr-core). No value is added or moved (78; the digest is 2.37.0's). **No code in `eidr_core` changes.** The rule is in BMR-Review's engine: EditInfo (or ManifestationInfo) with Version Language and Approximate Length is compared for every same-type candidate that BOD did not reject. Any difference rejects the candidate, whatever BOD scored; identical details leave BOD's verdict as it is and never promote a Review. A value missing on both sides is identical; a value on one side only is a difference. Made-for Region joins the Edit key. Manifestations get a comparator; their track block never decides alone. It replaces the rules of 2026-09-08 (boolean only on a BOD Accept) and 2026-09-17 (an Edit asserting no EditInfo is held). `specs/compare-spec.md`, history entry 24, has the keys and the porting rules.
* **Golden corpus 119 -> 127.** `edit-info-absent-holds-for-review` is **withdrawn**. Nine `case` fixtures are added: `edit-info-on-one-side-only-is-a-difference`, `edit-info-missing-on-both-sides-is-identical`, `edit-review-band-rival-of-another-cut-is-rejected`, `edit-made-for-region-differs-rejects`, `edit-identical-details-do-not-promote-a-bod-review`, `manifestation-info-differs-rejects`, `manifestation-identical-details-hold-for-review`, `manifestation-same-track-block-matches`, `manifestation-track-block-on-one-side-holds-for-review`. One existing snapshot moves in its notes and reason only: `own-parent-with-a-common-alt-id-is-never-auto-matched`.
* **Fixture format addition** (`specs/golden-pairs.md` section 2): a record may carry `made_for_regions` (list of strings) and `digital_xml` (a Manifestation's track block as XML text). A loader that rejects unknown keys must learn both; one that ignores them fails two of the new fixtures.
* **What a consumer could notice:** Edit and Manifestation rows only. Measured by BMR-Review on audit rounds 3 to 15 (8,857 rows): 42 rows move, 39 of them to `Accept: sole match` with the same ID; wrong clears among the reviewed rows stay at 5. Labelled corpora and the drift guard are unchanged. `specs/dedupe-worklist.md` changes one example, wording only.

### 0.118.0 (2026-12-20)

* **compare-spec 2.38.0: a row that would clear is looked up by Alt ID too** (operator, 2026-12-20: "Build only the narrower lookup"; from BMR-Review's branch `alt-id-sharer-2026-12-20`; numbered and executed by eidr-core). No value is added or moved (78; the digest is 2.37.0's). **No code in `eidr_core` changes.** The change is in BMR-Review's recovery: the registry lookup by the submission's own identity Alt IDs, which a row going to a reviewer has had since 2.33.0, now also runs for a row that would clear, and what it finds is scored by the existing rules. Nothing new holds a row.
* **Golden corpus 116 -> 119**, three `pair` fixtures for the edges of 2.37.0's rule (De-Dupe UI S-60): `episode-part-in-a-translation-only-is-not-held`, `season-part-shared-internal-title-only-stays-in-review`, `episode-part-shared-title-other-number-stays-in-review`. No existing fixture moves beyond its `spec_version` stamp.
* **What a consumer could notice:** on live runs with recovery, a few rows that cleared now go to review or clear to another record, where a record carrying the submission's Alt ID had never been scored. Measured by BMR-Review: NE4, 28 of 6,544 rows move from clear to held, with no new wrong clear and correct clears 256 -> 254; December episodic, 16 of 17,455 rows held and 163 clear as `Accept: stated match` where they cleared as `Agree`. **A port with no registry search** is unaffected apart from the three new fixtures.

### 0.117.0 (2026-12-20)

* **compare-spec 2.37.0: a one-sided part number no longer holds a Season or Episode that shares a title and its number** (operator, 2026-12-20: "Build the new Seasons and Episodes rule, but hold off on the new Series rule"; from BMR-Review's branch `part-same-title-2026-12-20`, T68 R1; numbered and executed by eidr-core). One value is added, `PART_AMBIGUOUS_SETTLED_BY_SAME_TITLE_AND_NUMBER` = true (78 values, a new digest in `tests/compare_spec_values_pin.json`).
* **No code in `eidr_core.compare` changes.** `cmp_titles` reports `part_ambiguous` as before. The rule is in the scorer that reads it (BMR-Review's): the Review cap is lifted when the two records also share an identical title (normalised; Internal titles do not count; system-generated titles do) and the same season or episode number. **A port of the scorer** (De-Dupe UI) applies the same two conditions before its cap; `specs/compare-spec.md` history entry 22 states them.
* **Golden corpus 115 -> 116** (`season-part-in-a-translation-only-is-not-held`, a `pair` fixture). No existing fixture moves beyond its `spec_version` stamp.
* **What a consumer could notice:** fewer Season and Episode rows held at Review where a sheet lists a title in several languages. Measured by BMR-Review: review queue 1,701 -> 1,455 on its 16k drift guard with no flip; 749 of 892 held December rows clear; labelled corpora unchanged. The Series rule for overlapping countries (T68 R2) is held by the operator and not built.

### 0.116.0 (2026-12-17)

* **BEHAVIOUR CHANGE in `swap`: a Compilation is the work itself at either level** (operator, 2026-12-16: "Compilations can be Abstraction or Performance, depending on the type of records they contain"; 666 of the registry's 1,673 Compilations are Performances; found by eidr-wikidata, whose Help Desk report listed two correct pairs as IDs to remove).
* **New `swap.is_work_level(structural_type, referent_type)`**: true for an Abstraction and for any Compilation. It is the one test to use wherever a program asks whether a source ID (IMDb, Wikidata) sits on a title record. Do not keep a local copy.
* **`swap.abstraction_ancestors` now stops at a valid Performance Compilation** as well as at a valid Abstraction, so an Edit or Manifestation under one gets it as its ancestor where it got None before. Its mirror query reads `content_core.referent_type` as a fourth column: a caller that fakes the mirror in a test must return it.
* **`swap.plan_swaps` takes `referent_types`** (keyword, optional): with it a Performance Compilation is KEEP; without it the answer is the old one, HELPDESK. **Every caller should pass it** (eidr-imdb's `plan_non_abstraction` does not yet).
* **What a consumer could notice:** rows for an Edit or Manifestation of a Performance Compilation move from the Help Desk path to a swap, and, once the caller passes `referent_types`, a source ID on a Performance Compilation is kept instead of being reported. `SWAP_NOTE` is unchanged.

### 0.115.0 (2026-12-16)

* **compare-spec 2.36.0: Alt ID domains that are declared equivalent are one Kind** (operator, 2026-12-16: "Treat wbd.com/MPM as equivalent to warnerbros.com/MPM"; from BMR-Review's branch `mpm-domains-2026-12-16`; numbered and executed by eidr-core). `$spec.version` 2.36.0; no value changed (77). `specs/compare-spec.md` history entry 21 has the rules.
* **BEHAVIOUR CHANGE in `compare.alt_source`** (and so in `cmp_alt_ids`, the per-item Alt ID marks and every caller that keys an Alt ID's Kind by it): the domain is keyed by `altidtool_io.domain_key`. The same value under `wbd.com/MPM` and `warnerbros.com/MPM` is now a common Alt ID, and two different values under them are a conflict, as inside one domain. A domain written as the Type with no Domain takes the same fold. Every other domain keys exactly as before.
* **For a program that compares Alt ID domains itself** (eidr-dq's duplicate checks, eidr-imdb, eidr-wikidata, De-Dupe UI): this is the release to adopt `domain_key` with, so that every program agrees. Compare by `domain_key(a) == domain_key(b)`; query the registry or the mirror with `equivalent_domains(domain)`, which gives every spelling; show `canonical_domain(domain)`. Rewrite no record.
* **Golden corpus 112 -> 115** (`alt-id-equivalent-domains-are-one-source`, `alt-id-equivalent-domains-other-number-conflicts`, `alt-id-equivalent-domains-are-a-common-alt-id`). **Discard vectors 58 -> 61** in `discard-rules.json` (its `version` is now 2.36.0): `family-equivalent-domain-shares-an-alt-id`, `family-equivalent-domain-other-number-is-not-shared`, `family-another-path-of-the-host-is-not-equivalent`. Line-and-work vectors unchanged (27).
* **What a consumer could notice:** rows with an MPM number. Measured by BMR-Review: 29 of 1,801 live audit rows with an MPM number move (4 no-matches become reviews, 1 row now clears, 8 propose another record), and of the 13 with a reviewer's answer none gets worse; 83,597 labelled rows do not move. Records without an MPM number are unaffected.

### 0.114.0 (2026-12-16)

* **`altidtool_io`: a declared list of equivalent Alt ID domains, and three accessors** (operator, 2026-12-16: "Treat wbd.com/MPM as equivalent to warnerbros.com/MPM. They are two different ways of expressing the same Alt ID [domain]."). `domain_key(domain)` is the key to compare by; `canonical_domain(domain)` the spelling to show (`warnerbros.com/MPM`); `equivalent_domains(domain)` every spelling, case-folded, for a SQL probe. The list is package data, `altidtool_io/equivalent_domains.json`, each group with its ruling; a vendored `altidtool_io` carries it.
* **Nothing compares differently yet.** This release adds the list and the accessors only. No function of eidr-core calls them: `compare.alt_source`, `kind_key` and the audits still compare the domain as stated. The scorer's fold ships with the compare-spec version that BMR-Review requests after adopting the accessors in its own comparisons (measured by it with a prototype: 29 of 1,801 audit rows with an MPM number change). A consumer that compares Alt ID domains itself (eidr-dq's duplicate checks, eidr-imdb, eidr-wikidata, De-Dupe UI) should plan to compare by `domain_key`, and adopt when that version is announced, so that every program changes together.
* **Rules that come with it:** compare as equal, rewrite no record; two different values under the two spellings are a conflict, as inside one domain; in a merge, a value the target already carries under an equivalent domain is not transferred again. Domains were and are compared trimmed and case-folded, so spellings that differ only in case need no entry.
* **What a consumer could notice:** nothing until it adopts. Additive.

### 0.113.0 (2026-12-16)

* **compare-spec 2.35.0** (the operator's ruling of 2026-12-16 on date titles, and De-Dupe UI's S-58; from BMR-Review's branch `s58-2026-12-16`; numbered and executed by eidr-core). `$spec.version` 2.35.0. No Python function, value (77) or vector changed. `specs/compare-spec.md` history entry 20 has the rules.
* **Rule 2's hold reaches a pair of date titles.** Two same-parent Episodes titled only by the same date, with different Distribution Numbers, are capped at 79.0 and never clear the row, with a common Alt ID or without one. This closes the case 2.34.0 left open (with a common Alt ID such a pair cleared at 94.7). Without a common Alt ID the assessment was already `Review`; it gains a note ending "shown for review, never an auto-match". Rules 3 and 5, pairs with the same number, and pairs with different date titles are untouched.
* **S-58: a row the registry search scored again keeps what the vendor said** (`tamr_kind`, `tamr_match_id`, `tamr_result`), and its reason begins with what is true: "Tamr found no match", "Nothing that Tamr offered is a credible match" or "Tamr offered no candidate". For a record the registry created, an offered ID that is now an alias of that same record is left out, with a note.
* **Golden corpus 110 -> 112.** New: `episode-same-date-title-other-number-common-alt-id-is-held`, `episode-same-date-title-other-number-is-held`. `episode-date-titles-same-date-different-number-presented` gains the note; every other snapshot changes its `spec_version` stamp only.
* **What a consumer could notice:** on measured data no assessment, proposal or candidate moves (BMR-Review: 83,597 labelled and drift rows, 6,974 audit rows, 1,653 live rows); 272 live rows get the vendor's kind back and 260 a corrected reason. A port must hold the date-title pair and may no longer report "Tamr found no match" for a row where Tamr answered.

### 0.112.0 (2026-12-16)

* **New module `registry_hold`: the hold file that keeps two programs from writing whole registry records at once** (design agreed with the four writing programs on 2026-12-15; the operator's scheduled sweep, D134 and D149). `acquire`, `update`, `release`, `current`, the context manager `holding`, the errors `Held` and `HoldError`, and `EXIT_HELD` (4). Standard library only and one file, so a vendoring consumer copies `registry_hold.py` alone. Default file `D:\Software\shared\registry-writes.hold`; `EIDR_REGISTRY_HOLD` or a `path` argument moves it.
* **The rules a consumer relies on:** the file is created in one exclusive step; a live holder is never replaced, by anyone; a program replaces only its OWN dead hold; a holder that cannot be checked (another host, an unreadable or half-written file) counts as alive; `release` removes only the caller's own hold. A dead hold of another program still holds, and `current()` shows it with `alive` False so the sweep can mail about it.
* **It is not an approval.** It says nothing about whether a run may write to production. The approval record of the same design (`write_approval`) is NOT built: it waits on the operator's answer to D153 (his D150 answer of 2026-12-16 says tools carry no approval checks).
* **What a consumer could notice:** nothing until it adopts the module. Additive.

### 0.111.0 (2026-12-16)

* **`language_codes`: the table is refreshed to LanguageCode's export of 2026-12-16** (commit `4f54285`, fingerprint `sha256:afc6e89ad9d0e0191f8e27c7bc195227bc20cc43c60ed2fffc54e729bf31a49a`; before: `sha256:561726f3...`). 8,912 EIDR codes (was 8,910), 1,516 equivalents, 441 deprecated codes (was 443). No function, signature or column changed.
* **The one data change: `ar-ES` and `ar-IT` are EIDR codes again** (operator D135, 2026-12-15: Arabic as spoken in Spain and in Italy; applied to the local and production Language registries on 2026-12-16). Since the export of 12-13 they resolved as deprecated, to `ar-xaa` (Andalusian Arabic) and `ar-sqr` (Siculo Arabic). Now `resolve("ar-ES")` is `eidr`, `ar-ES`. `ar-xaa` and `ar-sqr` stay valid codes and `xaa` / `sqr` still lead to them.
* **What a consumer could notice:** a program that rewrote `ar-ES` or `ar-IT` on a record between 12-13 and this release changed a valid code into another language's. None is known: no EIDR record carried either code. A cached copy of the old table gives the old answer until it is refreshed; compare `fingerprint()`.

### 0.110.0 (2026-12-16)

* **compare-spec 2.34.0** (the operator's ruling of 2026-12-15 on rule 2, and De-Dupe UI's S-57; from BMR-Review's branch `rule2-cap-2026-12-15`; numbered and executed by eidr-core). `$spec.version` 2.34.0. No Python function, value (77) or vector changed. `specs/compare-spec.md` history entry 19 has the rules.
* **Rule 2: mismatched Distribution Numbers without real titles never auto-match, whatever Alt IDs are common.** A candidate that rule 2 (`episode number`) would discard and that a common Alt ID keeps shown is capped at 79.0 and never clears the row, as under rule 6. It applies whenever rule 2 does, so also when one of the two Episodes has a real title; a pair of date titles stays rule 4's. **This reverses 0.109.1 for rule 2:** a port must cap rule 2 and must still not cap rules 3 to 5. New note text: "episode number: same parent, different Distribution Number (683 vs 684) and no title to tell them apart -- <ID>; shown for review only because they have a common Alt ID".
* **S-57: an ID that cannot be loaded never hides a candidate.** On a second scoring the Review cases are tested before the no-match close; an `Unresolved` row (no offered ID could be loaded) is looked up by Alt ID and gets the full registry search; the second scoring keeps followed aliases and their notes, the submission's own included; an Edit rejected on its details with a common Alt ID has its own reason text ("<ID> agrees with the submission on the base data and is rejected on its details (see the notes), but the two have a common Alt ID, so it is shown — confirm that it is another record, or match it.").
* **Golden corpus 108 -> 110.** New: `episode-number-common-alt-ids-never-auto-match`, `episode-real-title-other-number-still-auto-matches`. `episode-number-shared-altid-is-presented` gains the new note; every other snapshot changes its `spec_version` stamp only. No fixture for S-57 (the format cannot say that an ID cannot be loaded).
* **What a consumer could notice:** on measured data, nothing. BMR-Review found no candidate of the rule-2 shape in the December Wikidata batch, audit rounds 1 to 14 or the labelled and drift sets; one audit row moves from `Unresolved` to `Review` through the full search. A confirmed-pairs export made on 2.33.0 stands.

### 0.109.1 (2026-12-15)

* **compare-spec.md document 2.33.1, wording only** (`$spec` stays 2.33.0; no value, rule, fixture, vector or Python changed; nothing to port or re-pin). History entry 17 and the 0.108.0 entry below said that a candidate kept by a common Alt ID "never clears a row by itself". That holds for rule 1, rule 6, a relationship target and a low score. It does not hold for rules 2 to 5, where the exception is older than 2.33.0 and the candidate is scored normally: two Episodes of one parent with Distribution Numbers 5 and 6 and two Alt IDs in common give `Accept: sole match` at 94.7, which is intended (a true duplicate with a mistyped number). Entry 18 records it. **Who is affected:** only a port that read the old sentence as a rule and capped every such candidate at Review (found by BMR-Review; De-Dupe UI has the correction in BMR-Review's handoff).

### 0.109.0 (2026-12-15)

* **`bmr_map.row_from_record` / `row_from_blocks` no longer drop an Alt ID: a record's second IMDb ID or ISAN goes to an Alt ID group.** A named column (`IMDb`, `ISAN`, `V-ISAN` on Clips) holds one ID. Until now each further ID of that kind overwrote it, so the row kept only the LAST one and nothing was reported. 2,154 Stand-Alone and Episodic records carry more than one IMDb ID and 1,391 more than one ISAN (XML_to_JSON, mirror, 2026-12-15). A sheet built that way and sent back as a Modify would have removed the others from the record.
* **Which ID takes the named column:** one with no relation or `IsSameAs` first, any other relation next, `Deprecated` last; ties keep the record's order. The others follow the record's other Alt IDs as `Alt ID N` / `Domain N` (`IMDB` or `ISAN`) / `Relation N`, and come back through `record_from_row` as the same typed Alt IDs. An entry with no value neither takes the column nor displaces a real one (it used to be able to blank the column).
* **What a consumer could notice:** a row for such a record has one or more extra `Alt ID N` groups, and its named column may hold a different ID than before (the live one, where the last was Deprecated). A record with at most one IMDb ID and one ISAN gives exactly the row it gave before. A golden file that pinned the old row for a multi-ID record must be regenerated (XML_to_JSON).
* **Sheets written before this release still lack those IDs.** Do not send one back as a Modify without comparing it with the record; python-tools' ApplyModBaseTool refuses such a row since its commit 64356ae.

### 0.108.0 (2026-12-15)

* **compare-spec 2.33.0** (the operator's rulings of 2026-12-15, from BMR-Review's branch `family-line-alt-id-2026-12-15`; numbered and executed by eidr-core). `$spec.version` 2.33.0. No Python function, signature or comparator of `eidr_core.compare` changes, and **no value is added or moved**: `load_spec()` returns the same 77 values, and the values digest is 2.32.0's. The label set is unchanged. `specs/compare-spec.md` history entry 17 holds the rule as porting requirements.
* **A common Alt ID shows a candidate whatever rule or score would hide it.** Common means identity: the same Kind and value, relation `IsSameAs` or empty on both. Test it first; it overrides rule 6 (both halves), the explicit-relationship exclusion and the low threshold. Rules 1 to 5 and 7 already had the exception. A candidate brought back for rule 1, rule 6, a relationship or a low score is shown for review and never clears a row by itself; one brought back for rules 2 to 5 is scored normally and can clear it (corrected in 0.109.1).
* **Two things in 2.32.0 are withdrawn; a port must not carry them.** (1) Rule 6's hold: a same-type parent with no common Alt ID is simply not a candidate, and the row that was held now closes as `Disagree: all candidates rejected` and clears. (2) "A shared identity Alt ID does not override rule 6": it does. **De-Dupe UI:** do not port either; the rest of 2.32.0 (rule 7, `Accept: stated match`, the six values) stands.
* **New things a consumer can meet.** A row can be `Review` while its proposed candidate's own verdict is `Reject`. A shown candidate with a common Alt ID carries the additive key `common_alt_id: true`. A new reason text: "No candidate scores high enough to be a match, but <ID> has a common Alt ID with the submission, so it is shown whatever its score — confirm it is the same work, or reject it." Two new notes from BMR-Review's lookup by Alt ID on every row a reviewer sees: "registry looked up by Alt ID: N more candidate(s) with a common Alt ID" and "registry lookup by Alt ID FAILED, ...".
* **Golden corpus 99 -> 108.** Deleted: `own-parent-of-the-same-type-is-held`. Amended (4): `family-line-own-parent-is-never-a-match`, `family-line-descendant-of-the-match-is-not-a-rival`, `family-line-with-no-accept-presents-both`, `relationship-target-is-never-a-candidate`. New (10): the four `common-alt-id-*` and `related-alt-id-*` cases, `family-line-edit-of-the-match-with-a-common-alt-id-is-shown`, `relationship-target-with-a-common-alt-id-is-shown`, `family-line-common-alt-id-presents-the-parent`, `family-line-related-alt-id-is-not-common`, `own-parent-of-the-same-type-is-not-a-candidate`, `own-parent-with-a-common-alt-id-is-never-auto-matched`. The other 94 fixtures change their `spec_version` stamp only. No fixture key is new, so a strict-key loader needs no change.
* **New package data: `specs/discard_vectors/line-and-work-rules.json`, 27 cases for rules 6 and 7** (owed since 2.32.0). Each candidate states its verdict and confidence, because part of rule 6 and all of rule 7 read the score. The API Shim's `discard-rules.json` is unchanged (58). The threshold and the relationship exception are in the fixtures only.
* A confirmed-pairs export made before this version stands, but BMR-Review re-cuts its December review files on it: on that batch 533 rows gain a candidate, 33 now clear and 2 stop clearing.

### 0.107.0 (2026-12-15)

* **The mirror's table description (`db_schemas`, `eidr_mirror_db`) is version 2026.12.15: four new columns** (operator D129; MCP added and filled them on 2026-12-15). `content_associated_orgs.sort_name` and `content_associated_orgs_self.sort_name` (an Associated Org's `SortName`; 184 and 180 rows), `service_core.region` (4,084 rows) and `party_core.organization_id` (29,484 rows). All are `text`, nullable. Nothing was removed or renamed, so a reader that names its columns is unaffected; a reader that compares the whole contract (MCP's start-up check) must take this version.
* **`party_core.organization_id` is free text, not an identifier.** It holds `Party/PartyName/@organizationID` as registered: 28,886 of the 29,484 values are the words "Principal Agent", and only 8 look like a Party ID. Do not join on it.
* **`service_core.region` from the live feed is untested** (MCP): the feed has carried no Service transaction since 2026-03-20, so the attribute name there is assumed. The back-filled values, from the dump's `Region` element, are certain.
* `eidr_core.verdicts.resolve_row` annotates `row` as `dict[str, Any]` (it was a bare `dict`; python-tools' strict type check refused the vendored copy). No behaviour changes.

### 0.106.0 (2026-12-14)

* **`is_registry_fault` can be vendored alone.** It now lives in a new top-level module, `eidr_core.registry_fault` (standard library only, one public name), and `eidr_core.registry` re-exports it. A vendoring consumer lists `registry_fault` in its `vendor.toml`; the `registry` package itself is not vendorable, because of its client factory (python-tools' request of 2026-12-14).
* **Nothing changes for a consumer that installs the package.** `from eidr_core.registry import is_registry_fault` and the two `OperationStatus` properties are as in 0.105.0, with the same answers; a test compares the vendored copy with the installed property. The vendoring contract is unchanged (`vendor.SPEC_VERSION` does not move).
* `is_registry_fault` is no longer in `eidr_core.registry.operation_status.__all__`, where 0.105.0 had put it for a few hours; import it from `eidr_core.registry`.

### 0.105.0 (2026-12-14)

* **`eidr_core.registry.is_registry_fault(answer)`, and two properties on `OperationStatus`: `is_registry_fault` and `is_record_fault`.** A failed write is now one of two things. A registry fault (`5 / other error / net.cnri.eidr.SystemException: system error`, as production answered from 2026-12-14T19:01:37Z, or `2 / registry in read-only error`) means the record is sound and the same write goes through later. A record fault is everything else that is not success. `is_failure` is unchanged and still covers both.
* **What a consumer should change, in its own cycle:** wherever a failed verdict is reported as a rejected record (a Help Desk file, a "faulty record" list, a never-retry mark), test `is_record_fault` instead of `is_failure`, and put a registry fault on the retry path. In an `except` around a write call, use the function on the exception: the read-only answer arrives that way. A consumer with its own text match for this (LanguageTool's `runner.is_registry_fault`) replaces it with the shared one. Stop a run on a streak of registry faults; the limit is the consumer's.
* **One parse change, for a shape not yet seen:** an `<OperationStatus>` block with code 2 and a read-only type is now a verdict (a registry fault). It used to be skipped as pending, because code 2 is also the pending code, and would have read as "no verdict yet" until the caller's deadline. `Code 2 / pending`, and code 2 with any other type, are still no verdict.
* No other behaviour changes. An answer the function does not recognise is a record fault, as every failure was before.

### 0.104.0 (2026-12-13)

* **compare-spec 2.32.0** (the operator's rulings of 2026-12-13, from BMR-Review's branch `family-line-2026-12-13`; numbered and executed by eidr-core). `$spec.version` 2.32.0. No Python function, signature or comparator of `eidr_core.compare` changes; what changes is the spec's data and the conformance corpus. `specs/compare-spec.md` history entry 16 holds the rules as porting requirements.
* **Six new values, none moved:** `DIFFERENT_WORK_ANCHOR_MIN` 99.0, `DIFFERENT_WORK_YEAR_GAP` 2, `DIFFERENT_WORK_NAME_MAX` 0.70, `DIFFERENT_WORK_TITLE_MAX` 0.85, `STATED_ID_ACCEPT` true, `STATED_ID_SOURCES` (`cited`, `alias`; a tuple). `load_spec()` returns 77 values (was 71). The values digest moves for the first time since 2.29.0; a consumer that compares constants by value (De-Dupe UI) must take the six.
* **Two discard rules for a port to follow.** Rule 6, the family line: a record is never a match to its own ancestor or descendant (Parent ID, Family ID), and once a candidate scores Accept its ancestors and descendants are not its rivals; a shared identity Alt ID does not override it. Rule 7, another work: beside a match that shares an identity Alt ID, a Review-band candidate that is demonstrably another work is not shown. **Rule 6's hold is a default pending the operator's answer (work list D123):** a same-type parent that would have scored Accept or Review holds the row for a person instead of closing it as NO MATCH; it may come out in a later version.
* **A new assessment label, `Accept: stated match`.** The best candidate, at Accept with no auto-match gate fired, that is the EIDR ID the record's own source states (origin `cited` or `alias` only) clears the row. A consumer that tests the `Accept:` prefix needs no change; one that enumerates labels must add it (De-Dupe UI). BMR-Review's Wikidata verdict export names this basis `stated` in `Confirmed by`, after `human` and `rule`; a loader that maps the column (eidr-wikidata) must learn the value.
* **Golden corpus 84 -> 99:** fifteen `case` fixtures (`family-line-*`, `own-parent-of-the-same-type-is-held`, `different-work-*`, `stated-id-*`). Every existing fixture changes its `spec_version` stamp only. **Two new optional keys on a fixture's submitted record, `stated_eidr_id` and `stated_id_source`** (`specs/golden-pairs.md` section 2): a strict-key loader (S-43) fails on the `stated-id-*` fixtures until it knows them, which is the intended signal to a port.
* **Discard vectors unchanged (58).** Rules 6 and 7 have no language-neutral vectors yet; the API Shim's set gains them in a later version.

### 0.103.0 (2026-12-13)

* **`language_codes`: the table is refreshed to LanguageCode's export of 2026-12-13** (commit `61b6c86`, fingerprint `sha256:561726f3768325da3e0605dd4a058d3ef8849ffa6e7cd18ae677bf0d1728985c`; before: `sha256:cb6ab843...`). It carries the operator's Arabic table (D103, applied to the Language registry on 2026-12-13) and the `de-CH`/`gsw` separation (D95). 8,910 EIDR codes (was 8,912), 1,516 equivalents (was 1,518), 443 deprecated codes (was 406). No function, signature or column changed.
* **Six Arabic codes that answered nothing now answer.** `resolve` gave `ambiguous` for `acm`, `acq`, `afb`, `apc` and `ars`, and `mey` answered itself. Now: `acm` -> `ar-IQ`, `acq` -> `ar-acq`, `afb` -> `ar-afb`, `apc` -> `ar-apc`, `ars` -> `ar-ars`, `mey` -> `ar-MR`. A consumer that skipped these as ambiguous (eidr-dq skipped three uses of `apc` and `ars`) gets findings or replacements for them on its next run; re-count before comparing with an earlier report.
* **`mey` is no longer an EIDR code.** `is_eidr_code("mey")` is False and `generic_code("mey")` raises `ValueError`, as for any string that is not an EIDR code; `ar-MR` is the code. `ar-acm` is deprecated to `ar-IQ`, `ar-IT` to the new `ar-sqr` (Siculo Arabic) and `ar-ES` to the new `ar-xaa` (Andalusian Arabic); `ajp` is deprecated to `ar-apc`.
* **`de-CH` and `gsw` no longer meet in any scheme.** `resolve("de-CH", scheme="LMT")` gave `gsw`; it now gives `de-CH`. Until LMT publishes a record for Swiss German, `gsw` has no LMT row.
* **Only `sr-ME` is still marked ambiguous** (LMT's row says `sr-Latn-ME`; `sr-ME` is itself an EIDR code, so `resolve("sr-ME")` answers `sr-ME` as before). No string in this export is both ambiguous and not an EIDR code, so `resolve` returns `ambiguous` for nothing today; the status stays in `STATUSES` and a later export may use it again, so keep handling it.
* **`merge` (merge-rules 1.4.0, `merge.SPEC_VERSION` 1.4.0): a merge keeps a language Type and an org SortName the record holds** (operator, 2026-12-13: "We're deprecating the language type, so it's OK if it does not appear in the templates. For Merge, keep it if it already exists in the record (Merge does not silently delete data)."). Until now the reader dropped the deprecated `type` attribute of `OriginalLanguage` and `VersionLanguage` (about 190,000 records carry one) and the `SortName` of an `AssociatedOrg`, and `merged_xml` writes the whole record back, so every merge that changed something else deleted them from the registry. Now `merged_xml` keeps each Type on its entry, identified by code and mode, wherever the sheet lists that language and through rule 2's change of mode to Visual; a supplied Type is never written, so a language the merge adds has none; when copies of one (code, mode) differ in Type, the surviving entry keeps the first Type stated. Duplicate languages and empty elements are still dropped. A Type is not a field: no `Change` names it, and a record that differs from the row only by a Type is not changed. Fixtures 133 -> 139 in the new set `kept_data`, none moved; the values pin gains its 1.4.0 line with an unchanged digest; section 7 now reads named merged values with `record_from_xml(..., language_type=True)`. A consumer's conformance test that pins `spec_version` fails until it adopts 1.4.0, which is intended. **python-tools** vendors `merge` and `bmr_map`: its MergeTool keeps deleting both until it moves its vendoring pin to this release and re-runs `sync`, and its `spec_version` pin moves to 1.4.0 then (its own cycle, after this release is announced).
* **`bmr_map.record_from_xml(xml, *, language_type=False)`: a new keyword.** `True` also reads the deprecated language `type` attribute, as `_type` on the language entry; a typed language without a mode then becomes `{"value": code, "_type": t}` instead of a plain string. It is for a caller that writes the record back whole, as `merge` does. The default leaves the output exactly as before.
* **`record_from_xml` reads an AssociatedOrg's `SortName`.** The org entry gains a `SortName` key where the XML has one, and none where it does not. A consumer that compares org entries with a shape that has no SortName (a mirror export, a hand-built record) sees a difference on those orgs.
* **`row_from_blocks` / `row_from_record`: an IMDb ID on Edit, Manifestation and Clip goes to an Alt ID group.** Those templates have no `IMDb` column, so the ID went to a column the sheet does not have and `write_sheet` dropped it (and reported it). It is now the next `Alt ID N` / `Domain N` / `Relation N` group with Domain `IMDB`, in record order, like every other ID without a column of its own, and it comes back as the same IMDb Alt ID through `record_from_row` and `record_to_xml`. `PRODUCED_BASES` no longer lists `IMDb` / `IMDb Relation` for `edit`, `manifestation` and `clip`; a column guardrail on `PRODUCED_BASES | NEVER_PRODUCED` still passes, because those templates have no such column.
* **Known open fault, not fixed in this release:** a record with two IMDb Alt IDs (or two ISAN Alt IDs) keeps only the last one in a non-episodic or episodic row, and `write_sheet` does not report the other. Check such records by hand until a fix is ruled.

### 0.102.0 (2026-12-11)

* **`altidtool_io`: a seventh canonical action, `CLEAR_RELATION` (altidtool-format v1.8)** (ruled by eidr-core 2026-12-11 after eidr-imdb's request, operator D104: a Deprecated IMDb ID found to resolve has its Deprecated relation removed, and many such Alt IDs had no relation before). It removes the relation of one Alt ID, the target, in place: the Alt ID then has no relation. It requires `Content_ID` and the target as `SET_RELATION` does (`Id_Type`, `Value`; `Current_Domain` for Proprietary); the optional `Relation` column narrows the target as for the other targeted actions. A non-blank `New_Relation`, `New_Domain` or `New_Value` on it is refused, not ignored. `action_problem` (and so `format_action` / `write_actions`) judges the target with no relation, so a `ShortDOI` target is refused (`ALT_ID_SYSTEM_ASSIGNED`). The spec's expected applier outcomes: a target that already has no relation is nothing to change; a target not on the record is stale, not an error. No alias was added.
* **Existing action files parse exactly as before.** `SET_RELATION` still refuses a blank `New_Relation`; its error message now ends "to leave the Alt ID with no relation, use CLEAR_RELATION". `SET_RELATION_DEPRECATED` is unchanged. The unknown-action error lists seven canonical actions. The v1.6 line format and its readers are unchanged.
* **Order of adoption: an applier implements the action before a producer emits it** (python-tools' Alt ID applier first, then eidr-imdb writes it). A file holding `CLEAR_RELATION` is refused by `parse_actions` from 0.101.0 and earlier, and by python-tools' vendored copy (synced at 0.97.2) until it moves its vendoring pin to a commit with this release and re-runs `sync`. Each in its own cycle, after this release is announced.
* **altidtool-format rule 1, wording:** a blank relation on an input line states none and does not write a literal `IsSameAs`; a producer that means `IsSameAs` writes it, and removing the relation from an Alt ID already on the record is `CLEAR_RELATION`. Rule 1 itself is unchanged.

### 0.101.0 (2026-12-11)

* **New module `language_codes`: the EIDR language code for any code, offline** (operator D70, 2026-12-09: the Language API's EIDR code, or lacking one the canonical code, is the preferred code; `cmn`'s is `zh-cmn`). It packages LanguageCode's EIDR-code export (`exports/eidr-codes/`, export fingerprint `sha256:cb6ab843a9d3fa51eb5f7b619c12d5233443162dfb7fafcb5934924cbc4ca36d`, generated 2026-12-11; 8,912 languages, 1,518 equivalent rows, 406 deprecated rows) byte for byte and reads it. Names: `eidr_code(code)` (the EIDR code or None; a `pair_facts.EidrLanguage`), `resolve(code, *, scheme=None)` -> `Resolution(code, status, eidr_code, candidates)` with `STATUSES` `eidr`, `case`, `equivalent`, `deprecated`, `ambiguous`, `unknown`; `generic_code(eidr_code)` and `iso639_3(eidr_code)` (ValueError for a string that is not an EIDR code); `is_eidr_code(code)` (exact spelling); `eidr_code_map()` (lower-cased string -> EIDR code, for sweeps; equals `eidr_code` on every string); `fingerprint()`, `manifest()`; `LanguageCodesError` (a damaged packaged table, raised on first use). Lookups are case-insensitive and answer in EIDR's spelling; nothing is trimmed (`aa-DJ` stays `aa-DJ`, where `?out=EIDR` gave `aa`). Refreshed by the new `tools/sync_language_codes.py`, which checks every file against the export's manifest before replacing anything. Additive. Who waits for it: eidr-dq (NON_EIDR_LANGUAGE_CODE from `resolve`; GENERIC_LANGUAGE_WITH_DIALECT from `generic_code`), LanguageTool (a generic code beside a group member: `generic_code`), eidr-wikidata and eidr-imdb (`pair_facts.write(..., eidr_language=language_codes.eidr_code)`). Adopt in your own cycle, after this release is announced.
  * **Eight strings are marked ambiguous in this export, pending two operator rulings:** the six Arabic codes `acm`, `acq`, `afb`, `apc`, `ars` (BCP-47, and CLDR for `apc` and `ars`, give the `ar-<iso>` form, `ar-acm`; ISO_639-3 gives a country form, `ar-IQ`) and `mey` (ISO_639-3 gives `ar-EH`), plus `sr-ME` (LMT gives `sr-Latn-ME`) and `de-CH` (LMT gives `gsw`). `acm`, `acq`, `afb`, `apc` and `ars` resolve `ambiguous` and `eidr_code` gives None. `mey`, `sr-ME` and `de-CH` are EIDR codes themselves, so (per LanguageCode's README) they resolve to themselves, and only `resolve(code, scheme=...)` with the disagreeing scheme gives that scheme's row. **A refreshed table will follow** (Arabic codes and LMT's `de-CH`); its Changes entry will name what moved.
* **`pair_facts.COLUMNS` has 18 columns: `pair_reference` is the new last column** (eidr-core's ruling of 2026-12-09 on eidr-dq's proposal; shape by eidr-imdb; design section 10.7). `PairFacts.pair_reference: str = ""`. `<authority>:<reference>`, both parts non-empty and without surrounding spaces, never a `|`, tab, CR or LF: **required on `external` rows** (`jira:SUP-12345`), optional on `human` and `rule` rows (`bmr-review:<sheet file name>#<row>`; a reader wanting the row splits on the LAST `#`), and **empty on `import` rows**. `write` and `read` refuse every breach, naming the file, row and column. Changed in place, still "version 1": no pair-facts file has been written and no program has adopted the module, so this reaches nobody; a header of 17 columns is now refused. The section 3.6 example files gained the empty column.
* **Correction: the EIDR code is not the Language API's `/resolve/<code>?out=EIDR`.** `pair_facts`' docstring and this dictionary said it was (0.100.0, including that entry's eidr-wikidata bullet). `out=EIDR` is right only for the 477 of 8,912 languages with a row in the API's EIDR scheme; for the rest it trims to another language (`aa-DJ` -> `aa`) or answers 404 (LanguageCode's measurement). Writers pass `eidr_language=language_codes.eidr_code`. `write`'s refusal of a code without one EIDR code now says why it may have none (unknown, ambiguous, or deprecated without a single successor).

### 0.100.0 (2026-12-09)

* **`merge` (merge-rules 1.3.0, `merge.SPEC_VERSION` 1.3.0): a round row length never overrides an inherited length** (operator D67 "(a)", 2026-12-09). Which rows now behave differently: a record that holds no length of its own but inherits one (an Episode inheriting its Series' 30 minutes; the FullMetadata must be passed), where the row supplies a DIFFERENT length that is a whole multiple of 10 minutes (or unreadable) and is not flagged `AL:Pro;`. Until now that length was added as the record's own (an `add` of `approximate_length`, and the Movie/Short switch with it); now nothing is added and `skipped` carries a rule-15 entry on `approximate_length`. The same in add-only mode and under `replace=True`. Unchanged: a non-round differing length (still added as the record's own), a flagged one (still skipped), an identical one (still nothing), a length the record holds itself, and a record that inherits no length (a round length still fills it). Fixtures 129 -> 133, none moved. The values pin gains its 1.3.0 line with an unchanged digest. **python-tools** vendors `merge`, and its MergeTool test pins `spec_version`: that pin moves to 1.3.0 when it next re-vendors (its own cycle, after this release is announced); until then its vendored copy keeps 1.2.0's behaviour.
* **New module `pair_facts`: the OD-58 pair file** (operator D22 "(a)"; D64, D65, D70, D71 and D81 applied; design eidr-core-ops `designs/od58-pair-tsv-PROPOSAL.md`). A TSV per source (`pair-facts.<wikidata|imdb>.<date>.tsv`) with one row per confirmed (EIDR ID, source ID) pair: how it was confirmed (`pair_basis` `rule`, `human`, `external` or `import`), and the source's release date, length, original languages, countries of origin and directors, each Wikidata value with the items its statement cites. `write` refuses anything outside the format and never repairs; `read` refuses what `write` refuses; `latest` finds the newest file; `verify_facts` feeds `verify`. **Languages are EIDR codes only** (D70: `cmn` is written `zh-cmn`). eidr-core has no copy of the Language API's table, so `write` requires `eidr_language=`, the writer's own language authority (each writer already asks lang.eidr.org). Additive; nothing existing changes. **Adoption waits for this release's announcement**, then each program in its own cycle:
  * **eidr-wikidata** writes `out/pair-facts/pair-facts.wikidata.<date>.tsv` from its confirmed QID pairs (identity pairs only; `manual` as `human`, `BMR-Review` as `import`, `rule` as `rule` per D81) and its dump store, with lengths from `external.wikidata.duration_minutes` (D71), P364 languages mapped to EIDR codes by its language authority, asking the Language API's EIDR scheme (`/resolve/<code>?out=EIDR`: `cmn` -> `zh-cmn`, `yue` -> `zh-yue`); its `bmr/language.py` asks the bare endpoint today, which answers the native code (`cmn`) and calls `zh-yue` deprecated, and refs from P248 and P143. **No Wikidata file before its dump store keeps statement references**: an empty slot means unreferenced, and under D65 "(a)" that counts as independent of IMDb. Never an IMDb row.
  * **eidr-imdb** writes `out/pair-facts/pair-facts.imdb.<date>.tsv` from its own confirmed IMDb pairs only (none until its first BMR-Review read-back or bulk load, so its first files are a header only), with the D21 picks, and IMDb language codes converted to EIDR codes by a language authority it does not have today (its sheets pass IMDb's codes through, e.g. `cmn`): `write` refuses them.
  * **eidr-dq** reads with `latest` and `read` (missing file: a warning), follows aliases, compares per the design's section 4 with no source taken from the record's own Alt IDs, and applies D65 "(a)": a Wikidata value is independent of IMDb unless its slot cites `Q37312`. Whether `zh` on a record against `zh-cmn` from a source is a contradiction is still open with the operator; the file keeps both codes as given.

### 0.99.0 (2026-12-08)

Who receives portfolio mail, by the operator's ruling of 2026-12-08: "a
single email method with consistent keys, with the key values recorded
locally in their individual secrets files". Mail that requires an action
goes to support@eidr.org (it opens a Jira ticket), informational mail to
alerts@eidr.org (no ticket), and every mail carries Reply-To
alerts@eidr.org so the Help Desk sees that a ticket from support@ is
internal. Design and per-program adoption:
`D:\Software\eidr-core-ops\designs\notify-to-PROPOSAL.md`.

* **Three top-level secrets keys, the same names in every program's own
  file:** `HELPDESK_TO` (action required; expected support@eidr.org),
  `NOTIFY_TO` (informational; expected alerts@eidr.org) and `MAIL_REPLY_TO`
  (the Reply-To on both; expected alerts@eidr.org). Named
  `mail.HELPDESK_TO_KEY`, `mail.NOTIFY_TO_KEY`, `mail.REPLY_TO_KEY`. No
  address for any of them is in eidr-core's code.
* **New `mail.recipients(secrets, key)`** (list of addresses, file order)
  **and `mail.reply_to(secrets)`** (exactly one address). A string (commas or
  semicolons between addresses) or a list of strings. A missing, empty or
  malformed key raises `MailError` naming it; nothing falls back to another
  key, an environment variable or a built-in address. Call both once at
  start-up and stop if either raises.
* **New `reply_to=` on `mail.send` and `mail.build_message`** (optional,
  default None: nothing changes for a caller that does not pass it). On
  `send` it also sets the header on a prebuilt message; a prebuilt message
  that already has a Reply-To raises `TypeError` if `reply_to` is passed too.
* **The Help Desk digest** (`helpdesk.send_digest`, `python -m
  eidr_core.helpdesk send`) goes to the `HELPDESK_TO` key with Reply-To from
  `MAIL_REPLY_TO`. Both keys are read before the ledger; a missing one exits 1
  with the key named, and the ledger's errors wait for the next run. The
  `HELPDESK_TO` environment variable is no longer read. `send_digest` now
  requires `recipients=` and `reply_to=` (keyword-only); its only caller is
  the module's own command line. New `--reply-to` beside `--to`. A dry run
  without a loadable secrets file needs `--to` and `--reply-to`.
  **Before this release is installed where `HelpdeskDigest.bat` runs, the
  file it names (`D:\Software\LanguageTool\.secrets.json`) needs
  `MAIL_REPLY_TO`**, and `HELPDESK_TO` there should hold support@eidr.org
  under the ruling. Until then the daily digest exits 1 and sends nothing;
  no error is lost.
* **Removed: `helpdesk.INTERIM_TO` and `helpdesk.PRODUCTION_TO`.** The first
  held a personal address in a public repository, the second an address in
  code. No consumer imported either (scan of D:\Software, D:\MCP and
  D:\eidr-dq).
* **Deprecated: `helpdesk.default_recipients`**, removed in the next
  release. It warns and returns `mail.recipients(secrets,
  mail.HELPDESK_TO_KEY)`, so it no longer falls back to the environment
  variable or the interim address: a missing key raises `MailError`.
  `helpdesk.TO_KEY` stays, with `mail.HELPDESK_TO_KEY`'s value.
* **What each mail-sending program adds to its secrets file before it
  adopts** (adoption is each program's own later cycle, after this release
  is announced; order: the operator adds the new keys and keeps the old
  ones, the program switches its code, the operator removes the old keys):
  * eidr-dq: `NOTIFY_TO`, `MAIL_REPLY_TO`, and `HELPDESK_TO` if any of its
    mails is ruled to require an action; `admin.email` goes after its
    switch. Reports to registrants are untouched.
  * MCP (`D:\MCP\src\.secrets.json` and its AWS secret): `HELPDESK_TO`,
    `NOTIFY_TO`, `MAIL_REPLY_TO`; `smtp.alert_recipient`,
    `smtp.routine_recipient` and `smtp.admin_fallback` go after its switch.
  * eidr-imdb: `HELPDESK_TO` and `MAIL_REPLY_TO` (its ticket requires an
    action); it sends nothing informational.
  * The digest: see above.

### 0.98.0 (2026-12-08)

compare-spec 2.31.0 (the operator's two rulings of 2026-12-08, from
BMR-Review's branch `dates-episode-numbers-2026-12-08`, and FCR core-AR-04;
number and execution by eidr-core), the Distribution Number rule ported into
the comparator, and one addition for the Python BMR tool. **No weight or
value moves** (the values digest repeats 2.30.0's).

* **compare-spec 2.31.0.** `$spec.version` 2.31.0; corpus 80 -> 84 (four
  fixtures: `release-year-only-against-full-date-same-year-is-identical`,
  `release-year-only-one-year-apart-is-similar`,
  `episode-number-match-leaves-out-untitled-others`,
  `episode-separated-number-matches-in-any-order`). Two snapshots move, in
  `field_states.release_date` only: `basic-strong-match` (1999-03-31 against
  1999) `similar` -> `identical`, and
  `crosstype-unclassified-series-different-year-stays-ineligible` (2023
  against 2024) `mismatch` -> `similar`. Every other snapshot changes only its
  `spec_version` stamp. Discard vectors unchanged (58). A conformance test
  reading the corpus fails until its engine follows; BMR-Review's tree does
  at its 2.31.0 merge. `specs/compare-spec.md` history entry 15 holds the
  porting requirements.
* **`compare.cmp_distribution_number`: Distribution Numbers are alphanumeric
  strings.** Trimmed, case folded, leading zeros dropped, and with `/` or `-`
  the sub-numbers compared as a set in any order. Results that move: the
  same number in another case or with another separator, or with its
  sub-numbers in another order (`16a`/`16A`, `6a`/`6A`, `24a`/`24A`,
  `1-2`/`1/2`, `101/102`/`102 / 101`, `101/102`/`101-102`) scores 1.0
  (`number match`) where it scored 0.0; a number that is only `/` or `-` is
  absent (`None`) where it was compared (0.0, or 1.0 against itself). The
  0.5 cross-match through house sequence and alternate numbers reads each
  number the same way (`16A` meets `16a`, `2-1` meets `1/2`). `101/102`
  against `101` stays 0.0. Season sequence number and house sequence
  comparators are unchanged. No golden snapshot moves with it: BMR-Review's
  scorer already gave these pairs full credit through its local override,
  which it keeps in this merge and removes after the release.
* **New `compare.number_parts` and `compare.same_number`**, extracted from
  BMR-Review `discard.number_parts` / `same_number` (identical on 360,000
  pairs at extraction). BMR-Review's discard rules need the parts
  themselves (a generic-title test), which no comparator result carries, so
  it can now drop its own copy.
* **`compare.cmp_alt_ids` and the per-item Alt ID states: an entry with no
  Value is skipped** (FCR core-AR-04). None, empty or blank is neither a
  match nor a conflict. Before, two such entries under one namespace
  matched on the text `none` (quality 1.0, `matches` 1, feeding the alt-ID
  bonus and `ALT_CORROBORATION_STRONG_MIN`), and one against a valued entry
  counted a conflict; now `None` / 0 / 0 (`no shared source` when nothing
  else is shared), and a value-less candidate item is `neutral`. No fixture
  carries such an entry, and BMR-Review's record builders skip blank values;
  whether the mirror's `content_alternate_ids` holds any was not measured.
* **What De-Dupe UI must port** (history entry 15): the year-only
  `release_date` state (same year `identical`, one year apart `similar`, a
  year-only date on either side; this replaces 2.29.0's `similar` for a
  year against a full date of that year); the number rule wherever a number
  is compared (the comparator, the cross-match, discard rules 2 and 4, the
  generic-title test); rule 5, the number anchor (`episode number match`,
  note `N candidate(s) not shown (episode number match rule): ...`); and the
  value-less Alt ID skip in the comparator and the item states.
* **`year_vs_full_date_credit` stays unset** and no version is reserved for
  it (BMR-Review's T61 withdrawn); `cmp_release_date` still reads it only
  when present.
* **New `verdicts.format_candidates(candidates)`** for python-tools' Python
  BMR tool: the C# `Candidates Found` Notes line, `ID: <id> Score:<score>
  LowThreshold:<low> HighThreshold:<high>, ` per candidate (trailing `, `
  kept), `""` for none.

### 0.97.2 (2026-12-08)

Documentation only; no code changes. `specs/vendoring.md` is 1.1.4
(wording; the contract stays 1.1.0).

* **A vendoring consumer declares `<target>/** -text` in its
  `.gitattributes`.** `check` hashes the vendored files as they are on
  disk, and since 0.97.1 `sync` writes the commit's bytes. Without the
  rule a Windows checkout renders vendored schemas and CSV tables with
  CRLF, and the same commit passes `check` on one machine and fails on
  another. python-sdk already complies. python-tools adds the rule, moves
  its pin to 0.97.1 or later and re-runs `sync`.

### 0.97.1 (2026-12-08)

One fix to the vendoring tool, found by python-sdk. No library behaviour
changes and the vendoring contract (`vendor.SPEC_VERSION` 1.1.0) does not
move.

* **`vendor.sync` copies the pinned commit's bytes, not the working
  tree's.** On Windows, `core.autocrlf=true` checked package data (the
  `mddf_json` schemas) out with CRLF, so `MANIFEST.json` hashed bytes that
  git does not hold and `check` failed on every LF checkout of the
  consumer. `sync`, and so `check --resync`, now read module content from
  the commit's objects, with or without `--from`. Untracked and ignored
  files in a module directory are no longer copied. A consumer whose
  `check` passes in CI does nothing. One that vendors package data and
  syncs on Windows (python-sdk, python-tools) no longer needs an LF clone
  as a workaround, and moves its pin to 0.97.1 or later before the next
  `sync`. `specs/vendoring.md` is 1.1.3, wording only.

### 0.97.0 (2026-12-08)

Strict MDDF JSON (MovieLabs v9, `specs/mddf-json.md` 1.1.0), merge-rules
1.2.0 (the operator's decisions of 2026-12-06), four additions for the Python
BMR tool, and `altid_apply` removed. **No existing default output of
`mddf_json` changes for any EIDR document** (proved at release: every corpus
case and XML_to_JSON's 60 golden source documents, every existing function
and mode, old engine against new, byte for byte).

* **`mddf_json`: a DOCTYPE is refused** (python-sdk's finding). A document
  with a DOCTYPE or an entity declaration raises `MddfJsonError` in
  `xml_to_json`, `is_signed` and `embed_xml` before ElementTree parses it,
  which would have expanded its entities. Changes behaviour only for such
  (hostile) input; malformed XML still raises `ET.ParseError`.
* **`mddf_json`: v9's API profile.** `xml_to_json(profile="api")`: root
  removed with its attributes kept, no declarations, a foreign attribute
  keyed by its local name (`"_type"`, `"_schemaLocation"`) unless two would
  collide, an element with no content and no attributes left out; readings
  R-1 (a parent whose children were all left out is `{}`) and R-2 (`xsi:nil`
  alone is `null`). `embed=` (API profile only) writes named elements as XML
  strings. `json_to_xml(profile="api", root=..., embedded=...)` reads it back
  (`"_type"` becomes `xsi:type` where the schema type has no local `type`;
  a null is written `xsi:nil="true"`). Because of R-1, such JSON can need
  more than one round trip to settle. New `SPEC_VERSION = "1.1.0"` to store
  with strict JSON, and `SchemaSet.attribute_names`. The default
  (`profile="standalone"`) is unchanged.
* **`mddf_json`: the three settled v9 rules, both forms.** Wildcard content
  is translated without the schema (an element there is an array only when
  it repeats; one `ep:Notice` was `["n"]`, now `"n"`); mixed content raises
  `MddfJsonError` with a message to embed it (it was kept under `"value"`);
  `embed_xml` decodes bytes by the XML's own rules, drops a byte-order mark
  and rewrites a non-UTF-8 declaration to `encoding="UTF-8"` (R-3). No EIDR
  document has wildcard or mixed content.
* **`mddf_json`: `api=True` and `omit_namespaces` are deprecated**
  (`DeprecationWarning` naming `profile="api"`). They still write exactly the
  0.96.1 output, wildcard and mixed content included, and are removed in the
  release after next (planned 0.99.0). No consumer passes them.
* **Corpus:** `specs/mddf_json/cases-v9.json` and 30 new files (ten new
  cases, `.api-profile.json` for the three original ones, one XSD for the
  wildcard case). `cases.json` and every existing file are unchanged, so a
  conformance test over `cases.json` passes as before (with a
  `DeprecationWarning` if it calls `api=True`).
* **`merge` (merge-rules 1.2.0, `merge.SPEC_VERSION` 1.2.0).** Rule 15
  (OC-19): a supplied length that is a multiple of 10 minutes, or flagged
  `AL:Pro;`, never replaces; under `replace=True` any other differing
  supplied length replaces the record's own (and drops `AL:Pro;`); add-only
  still replaces only a length the record flags `AL:Pro;`, now under the same
  guard. Inherited values (OC-20, replacing "inherited counts as present"):
  a supplied value identical to the inherited one is not added; a differing
  one is added as the record's own: rule 15, the date rules 4 to 6 (an
  `add` where the rule holds against the inherited date), rule 2 (Mode) and
  rules 8 to 13, where a list field is filled only when the row also
  supplies every inherited value (else a skip says what it lacks); a child
  without FullMetadata is skipped as unknown by rules 8 to 13 too. Registrant
  Extra (OC-21): a final pair without `;` is read, every pair written ends
  with `;` (pinned). The base (OC-22): `current` must be the modification
  base (python-tools: GetModBaseTool); FullMetadata is for comparison only.
  Fixtures 117 -> 129, four expectations moved (merge-rules section 8). The
  values pin gains its 1.2.0 line with an unchanged digest.
* **`bmr_map.record_from_row`** ends a `Registrant Extra` with `;` when its
  final pair lacks one (OC-21); nothing else in the cell changes. New
  keyword `order="canonical" | "sheet"`: `"sheet"` keeps the sheet's order in
  every family and drops exact repeats (R-SHEET-25); the default is the
  sorted output as before.
* **`bmr_io.fill_cells`** (new): cells on any data tabs, one copy, by
  patching only those cells, so every other part of the workbook stays
  byte for byte (formula results included). `fill_column` is unchanged.
* **`bmr_io.read_column`** (new): one column with each cell's kind (text,
  number, date, time, bool, formula, error).
* **`verdicts`**: `CANDIDATES_FOUND`, `ERROR`, `NEW_REGISTRATION_NOTE`,
  `DUPLICATE_NOTE`, the BMR tool's fixed texts (R-SHEET-30).
* **`altid_apply` is removed** (deprecated in 0.96.0). Use python-tools'
  `eidr_tools.altid.AltIDApplier`. No tree imports it. `specs/vendoring.md`
  1.1.2 drops its row (wording only; contract 1.1.0).

### 0.96.1 (2026-12-05)

Packaging only; no code changed.

* **The `compare` extra installs on Python 3.10 again.** Its floor was
  `rapidfuzz>=3.14.6` since 0.88.1, and rapidfuzz 3.14.6 requires Python
  3.11, so `pip install "eidr-core[compare]"` failed on 3.10, this
  package's own floor. The extra now asks for `>=3.14.6` on 3.11 and later
  and `>=3.14.5` on 3.10. eidr-core's CI was red on its 3.10 job for every
  release in between; the operator's forwarded CI mail caught it. A
  consumer on 3.11 or later sees no change.

### 0.96.0 (2026-12-05)

Truststore consolidated in the SDK (core-CA-10), `altid_apply` deprecated, a
new `db_schemas.excluded_tables`. Additive except the one default below.

* **The `registry` extra now pulls `eidr[client,trust]>=1.4.0`** (was
  `eidr[client]>=1.2.0` plus `truststore>=0.10.4`; operator ruling
  2026-12-02: "Consolidate the truststore in the SDK"). truststore still
  arrives, now through the SDK's `trust` extra. An install through
  `eidr-core[registry]` now needs eidr 1.4.0 (on PyPI since 2026-12-05).
* **`get_registry_client(trust=)` defaults to `"auto"`** (was `"system"`);
  its type is now `Literal["auto", "certifi", "system"] | None`. `"auto"` is
  the SDK's own default: the OS trust store when truststore is installed,
  certifi otherwise. Through the `registry` extra nothing changes in effect
  (system trust, by the platform verifier). An install WITHOUT truststore
  moves from the OS store (the old forced `"system"`, through the standard
  library) to certifi, which fails behind TLS inspection; the factory then
  logs one WARNING per process on logger `eidr_core.registry` naming the fix
  (install `eidr-core[registry]` or `eidr[trust]`, or pass
  `trust="system"`; `trust=None` keeps the SDK default without the warning).
  eidr-dq (`eidr[client]` by hand, no truststore) is such an install today.
  Explicit `"system"` and `"certifi"` are honoured as before.
* **`get_registry_client` now raises `ValueError`**, before the SDK import,
  for `trust="system"` or `"certifi"` beside your own `transport_config`
  (it was ignored; set trust on the config) and for an unknown `trust`
  value. No consumer passes either (scan of 2026-12-05).
* **Gone:** the WARNING about a caller's `TransportConfig` on certifi (since
  SDK 1.4.0 a config defaults to `"auto"`, so certifi is always explicit),
  and the factory's feature detection of `TransportConfig(trust=)`.
  BMR-Review's `tests/test_resubmit_envelope.py` asserts the old default
  `"system"` by name and fails against 0.96.0 until it adopts.
* **For your other HTTPS**, use the SDK's `eidr.trust.inject()` at start-up
  (requests, urllib, Google clients) or `eidr.trust.ssl_context()` where a
  client takes a context; declare `eidr[trust]` and drop your own
  `truststore.inject_into_ssl()`. Adoption handoffs follow per program.
* **`eidr_core.altid_apply` is deprecated** and is removed in the release
  after 0.96.0. Importing it emits, once per process, `DeprecationWarning:
  eidr_core.altid_apply is deprecated and will be removed in the release
  after 0.96.0; use python-tools' eidr_tools.altid.AltIDApplier instead.`
  Its only consumer, eidr-imdb, moved on 2026-12-04. Never use it in new
  code.
* **New: `db_schemas.excluded_tables(database) -> frozenset[str]`**, the
  manifest's `excluded_tables` (empty when the key is absent). A program
  comparing the LIVE database's table list with a manifest's `tables` must
  subtract it, or the operator's scratch table `temp` reads as drift on
  every run (MCP's finding on 0.95.0); the dictionary says so at
  `load_manifest` and `assert_tables`. eidr-dq and LanguageTool: check any
  such comparison.
* Internal: the `type: ignore`s on `get_registry_client` are gone (SDK 1.4.0
  types `Client` as a class); no annotation a consumer reads changed.

### 0.95.0 (2026-12-04)

DB-schema contracts: db-schema-contracts.md v1.1 and three regenerated
contracts. No code or signature changed; `eidr_core.db_schemas` reads the new
manifests unchanged.

* **db-schema-contracts.md v1.1: operator scratch tables** (operator ruling
  2026-12-04). The operator's bulk-update table `public.temp`, never used by
  any program, is left out of the contracts (`manifest.json` `tables` and
  `schema.sql`) and out of the dump tool's `--check`, whether it is present in
  the live database or not. Each manifest now carries `excluded_tables`, a
  sorted list (`["temp"]` for the three databases below), returned by
  `load_manifest` like any other key. A program that named `temp` in
  `assert_tables` would now fail at startup; none does (scan of 2026-12-04).
* **`eidr_dq_db` 2026.12.03 -> 2026.12.04** (16 tables, was 18):
  `dq_inclusion_list_backup_20261124` removed (the operator dropped it),
  `temp` excluded, `dq_finding` gains `monthly_seen_count` (bigint, NOT NULL,
  default 0), `monthly_seen_month` (date) and `monthly_seen_run` (bigint),
  which eidr-dq added. `contract_version("eidr_dq_db")` returns `2026.12.04`.
* **`language_registry` 2026.12.03 -> 2026.12.04** (6 tables, was 7): `temp`
  excluded; nothing else changed.
* **`eidr_mirror_db` 2026.08.03-1 -> 2026.12.04** (48 tables, was 49): `temp`
  excluded; no column changed. `schema.sql` also loses the duplicate indexes
  `idx_content_provenance_content_id` and `idx_countries_self_cid` (dropped
  by the operator) and shows the lookup indexes
  `idx_content_alt_ids_lower_alt_id`, `idx_content_credits_lower_name` and
  `idx_content_credits_self_lower_name` (btree on `lower(...)`). The manifest
  carries no indexes, so `assert_tables` sees none of these; `CHANGES.md`
  names them.
* **`imdb_snapshot_db`** unchanged at 2026.11.24 (no `temp` table; its
  manifest has no `excluded_tables` key, which means nothing is excluded).

### 0.94.1 (2026-12-04)

Wording only; no code or value changed, no module moved.

* **compare-spec.md document 2.30.1** (`$spec` stays 2.30.0): history entry 14
  records that eidr-core 0.94.0's normalized-record v1.4 change to
  `ordering.is_shortdoi` is a port for the scoring engine (the Alt-ID
  comparator, the strong anchor, the auto-match blockers, the gate's identity
  route and the presentation skip call it) although compare-spec 2.30.0 moved
  no rule; entry 13's "nothing new to port" is scoped to the corpus addition.
  Rule recorded: a release outside compare-spec that changes a predicate the
  engine calls is named in this history as "no value moves; a port must
  follow" (De-Dupe UI's finding on 0.94.0, 2026-12-04). A consumer notices
  nothing at runtime; a port that follows the history has one more entry to
  read.

### 0.94.0 (2026-12-04)

Three spec versions (compare-spec 2.30.0, normalized-record v1.4,
altidtool-format v1.7), four new surfaces, one keyword-only change, typed
compare functions, and refactors with no observable change.

* **compare-spec 2.30.0** (De-Dupe UI S-52, ruled 2026-12-04). No rule or
  value moves (values digest as 2.29.0); every existing golden snapshot
  changes only its `spec_version` stamp. Corpus 77 -> 80 (45 `pair`, 34
  `case`, 1 `recovery_pool`): `basic-sole-accept-years-apart-auto-matches`,
  `episode-generic-title-not-scored-across-parents`,
  `episode-one-sided-date-title-stays-in-the-score`, three 2.29.0 rules no
  fixture pinned. Discard vectors 57 -> 58:
  `release-date-title-after-the-series-title-discarded`; the file's
  `version` is 2.30.0. The `year_vs_full_date_credit` reservation (and
  BMR-Review's T61, its value) moves from 2.30.0 to 2.31.0.
  `specs/compare-spec.md` history entry 13; a port that passes 2.29.0 passes
  these. A consumer whose conformance test pins the version sees 2.30.0;
  De-Dupe UI's regenerated engine vectors differ only in their
  `compare_spec_version` stamp.
* **normalized-record v1.4: `ordering.is_shortdoi` reads the Type.** A
  Proprietary ID with Domain `ShortDOI` is now an ordinary Proprietary ID:
  shown, compared by `compare.cmp_alt_ids` and the item states, written to a
  BMR row and kept in the star export. A Domain is read only when there is
  no Type (the BMR sheet shape, whose Domain column carries the type), so a
  sheet's `ShortDOI` is still a ShortDOI. Operator ruling 4 of 2026-12-02,
  step 3; ShortDOI measured no such record in production (2026-12-03). The
  signature is unchanged. Tests that pin the old domain form flip: ShortDOI
  `test_existing_shortdoi_by_type_or_domain`, XML_to_JSON
  `test_star_sort::test_shortdoi_is_excluded_from_star[entry1]`, BMR-Review
  `test_shared_altid_predicates[Proprietary-ShortDOI]`.
  `specs/altid-display-order.md` rule 1 follows.
* **Keyword-only booleans (FCR core-AM-18):**
  `ordering.title_bucket(title_class, *, is_resource=False)`,
  `ordering.title_sort_key(text, title_class=None, *, is_resource=False)`,
  `normalize.norm_title(s, *, strip_articles=True, trailing_articles=False)`.
  A positional boolean now raises TypeError; `title_class` stays
  positional. A survey of every consumer tree found no positional caller.
* **Added: `secrets_loader.get_section(secrets, name, *, required=(),
  defaults=None)`** (FCR imdbA-14): one section with defaults filled (into
  absent, None or `""` keys) and every missing required key named in one
  `SecretsError`; keys read exactly as written. For eidr-imdb's
  `get_db_config` and XML_to_JSON's `_validate` (optional adoption).
* **Added: `mddf_json.SchemaSet.enumeration(type_qname)`** (FCR x2jA-02):
  a type's `xs:enumeration` values in schema order, following `restriction
  base` through the set; `KeyError` for a name not in the set.
  `SchemaSet.types` (and `elements`, `groups`) are documented as public.
  `bmr_map` and `merge` read their Alt ID type and relation lists through it
  (same sets). XML_to_JSON's `standard_render._alt_id_types` can stop
  parsing `common.xsd` by path.
* **Added: `registry.await_operation_statuses`, `registry.AwaitedStatuses`
  and `registry.Stopper`** (FCR sdoiA-03, sdoiA-02(b); in `registry`, not
  `scripts`). The verdict poller ShortDOI and LanguageTool each wrote (2 s,
  x1.5, at most 30 s; deadline and stop checked before every poll; ten
  failed polls in a row end it; an authentication error ends it at once),
  returning the statuses in input order and why it ended; and their Ctrl-C
  class, which now restores the previous handler. Both stdlib only.
  `token_operation_status` is unchanged (its body is shared, not copied).
* **altidtool-format v1.7: the actions dialect** in `altidtool_io`:
  `AltIdAction`, `parse_actions`, `format_action`, `write_actions`,
  `action_problem`, `ACTION_COLUMNS`. A header-led TSV of edits (ADD,
  REMOVE one value, REMOVE_TYPE, REMOVE_DOMAIN, RETYPE, SET_RELATION),
  columns mapped by name, eidr-wikidata's column names and ten action names
  accepted (the original name appended to Note as ` [NAME]`). All 321,496
  rows of eidr-wikidata's action files on disk read unconverted. The v1.6
  line format and its readers are unchanged. python-tools reads it in its
  P2.
* **Typed compare functions.** Every public `eidr_core.compare` function
  is fully annotated (records `Any`; annotations only), so `mypy --strict`
  no longer reports a call into it as untyped. De-Dupe UI's
  `mypy --strict tools` now sees `FieldResult.quality` as `float | None`
  and `meta` as `dict | None` at three places in `gen_engine_vectors.py`.
* **Refactors with no observable change:** `compare.cmp_titles` (radon F 63
  -> B 7), `titles.title_similarity` (E 39 -> B 7), `parts_conflict` (D 29
  -> B 9) and `parse_part`'s cached body (C 18 -> B 6) split into private
  helpers. Same results, meta keys, detail text and knob-read order
  (golden 80/80 rewrite nothing, De-Dupe UI vectors byte-identical, a
  differential run of 420,000 comparisons with 0 differences). De-Dupe UI's
  `check_engine_sync` re-pins `compare/__init__.py` and `titles.py`.
* **Docs:** `specs/compare-spec.md` notes that nothing is interpolated
  across a gap in a `year_gap_credit` table (core-AR-02).

### 0.93.0 (2026-12-03)

The sixteen Full Code Review items that BMR-Review's challenge log of
2026-12-03 assigned to eidr-core. AM-04 and AM-05 (the `cmp_titles`
decomposition) still wait for De-Dupe UI.

* **Removed: `compare.nonlinear.aggregate` and `corroborate`**, with
  `aggregate`'s ignored `denom_basis` parameter. Neither had a caller
  anywhere; they were kept only while BMR-Review's `nonlinear` shim
  re-exported them by name (ruling 2026-10-18). BMR-Review deleted that shim
  (`d7c75a9`), which lapsed the condition; operator, 2026-12-02: "Remove
  them". Use `accumulate`. The module now exports only `accumulate`.
* **Added: `inheritance.BUILT_RECORD_ATTRS`**, the sorted tuple of record
  attributes `build_full_record` may assign on the record it returns
  (derived at import from `RECORD_ATTRS` plus `directors`, `actors` and
  `titles`), for BMR-Review's in-place copy-back (bmr-AA-19), which
  hard-codes `{"directors", "actors", "titles"}` beside `RECORD_ATTRS`. It
  equals that set today, so adopting it changes nothing. Worth knowing
  before adopting: neither it nor BMR-Review's copy-back includes
  `alt_ids`, so the self_defined stamps `build_full_record` puts on the
  built copy's Alt IDs never reach BMR-Review's object. That is existing
  behaviour, not a change.
* **`compare.validate_date_profile` reports more.** Year-table keys that are
  not contiguous (a gap between keys falls back to the legacy curve, so the
  table looks configured for it and is not). Keys are read as the engine
  reads them, so `"01"` is gap 1 and such a table is checked instead of
  raising KeyError or TypeError. A non-numeric credit is reported instead
  of raising. Scoring is unchanged.
* **`eidr_core.compare` no longer re-imports `norm_code` and `norm_title`.**
  They were kept importable from `compare` for old callers and were never in
  `__all__`; nothing reads them there. Import them from `eidr_core.normalize`.
* **Annotations only:** `compare.spec.load_spec`, `FieldResult.meta`, and
  `compare.states.band`, `field_states`, `field_not_counted` and
  `field_item_states`.
* **Refactors with no behaviour change:** organisation names normalised once
  per comparison instead of once per pair (`cmp_assoc_orgs` and the per-item
  organisation states, core-AP-04); title dates tokenised once per title
  instead of once per pair (core-AP-07); `_PART_WORD` lists `episode` once;
  the 0.85 same-title gate is the private `_SAME_TITLE_MIN`
  (`TITLE_BONUS_MIN_BEST`, also 0.85, stays a registered parameter);
  function-level imports hoisted to the top of `compare`; the date-token
  tuples annotated. Gate: BMR-Review's golden check 77/77 identical, De-Dupe
  UI's vectors byte-identical. De-Dupe UI's `check_engine_sync` re-pins
  `compare/__init__.py`, `titles.py` and `states.py` once.
* **Docs:** the authoring direction is recorded as ratified (operator,
  2026-12-02): BMR-Review's `config.py` is the authoring surface and its
  `regen_compare_spec.py` generates `compare-spec.json`, so `set_params`
  registration is the standing mechanism. `specs/compare-spec.md` 2.29.1
  (wording only; the `$spec` pin stays 2.29.0): its authoring rule notes the
  new contiguity check. `fuzzy`'s private names are described as internal
  spellings, not an import surface.

### 0.92.0 (2026-12-03)

* **Added: `external.failover.TRANSIENT_HTTP_STATUSES`** (frozenset of ints:
  429, 500, 502, 503, 504), the set the TMDb and Wikimedia clients already
  classify against, published because LanguageTool asked to replace its two
  local sets with it (Full Code Review core-CA-08; a second consumer).
  `TRANSIENT_HTTP_MARKERS` (the same values as strings) is unchanged. Not
  re-exported at the package level (the eight re-exports stay, CA-09).

### 0.91.1 (2026-12-03)

* **`helpdesk`: the 0.91.0 tolerance is removed.** `HELPDESK_TO` and
  `HELPDESK_LEDGER` are read exactly as documented: top-level keys of the
  secrets mapping, upper case, or the environment variables of the same
  name; nothing else. Operator, 2026-12-03: the secrets file was restructured
  to the documented shape instead, and LanguageTool's sample.secrets.json
  spells the key the same way; code that tolerates a problem under our own
  control is removed rather than kept.

### 0.91.0 (2026-12-03)

* **DB-schema contracts regenerated from the live databases** (operator,
  2026-12-03, with the atomic writer of eidr-core-ops' `dump_db_schema.py`).
  `eidr_dq_db` is at contract **2026.12.03**: table
  `dq_inclusion_list_backup_20261124` ADDED (eidr-dq's backup; it says
  whether it stays). `language_registry` is at **2026.12.03**: table `temp`
  lost five columns (LanguageCode's; it says whether the table belongs in
  the contract). `eidr_mirror_db` (2026.08.03-1) and `imdb_snapshot_db`
  (2026.11.24) were re-dumped unchanged apart from `generated_at`.
  `db_schemas.assert_tables` consumers of dq and language see the new
  versions; nothing was removed that a consumer asserts.
* **`helpdesk`: the `HELPDESK_TO` and `HELPDESK_LEDGER` secrets keys are
  read in any case and also from inside the `smtp` section** (the
  portfolio's secrets files spell keys in lower case; LanguageTool's
  sample.secrets.json writes `helpdesk_to`, and the operator placed it
  beside the SMTP keys). Top level wins over the section. The environment
  variables stay upper case. The digest for this workstation now goes to
  support@eidr.org (operator, 2026-12-03).
* `specs/db-schema-contracts.md` (wording only): the drift check's exit
  codes 2, 3 and 4 are named beside exit 1.

### 0.90.1 (2026-12-02)

* **failover decomposition (Full Code Review core-CM-05).**
  `external.call_with_failover` is split into private helpers, with the walk
  order kept in the public function (radon E (37) to B (9)); `http_status`
  and `_parse_retry_after` drop from C to B. No behaviour change: same
  signature and defaults, and the same verdicts, log messages, sleeps,
  jitter draws and clock reads in the same order (checked against the
  previous version over 20,000 randomised scenarios); the existing
  failover, wikimedia and tmdb tests are unchanged. Only a log format that
  prints `funcName` or `lineno` sees a difference: those now name the helper
  that logged.

### 0.90.0 (2026-12-02)

* **Full Code Review fixes, wave 2a.** This release implements nine more
  VERIFIED findings of eidr-core's Full Code Review packet (2026-12-02):
  the typing findings CM-01, BM-02, CM-03 and AA-11, the verdicts findings
  AA-13, AM-22 and AR-01, and the memoisation finding AP-01. The compare
  decomposition and the failover decomposition follow in their own
  releases. No spec changed, so no `SPEC_VERSION` moved. It is a minor
  release because `AssertedId` now compares by value, a public behaviour
  change.
* **`verdicts`.**
  * `AssertedId` is a frozen, slotted dataclass, with the same fields in the
    same order. It is immutable (assignment raises `FrozenInstanceError`)
    and compares and hashes by value; before, it compared by identity. No
    consumer assigned to or compared one (grep of five trees).
  * Added to `__all__`: `PROPOSED_MATCH_COLUMN`, `HUMAN_MATCH_COLUMN` and
    `DUPLICATE_IDS_COLUMN`, BMR-Review's other three verdict columns, so all
    five are declared the same way as `ASSESSMENT_COLUMN` and
    `HUMAN_REVIEW_COLUMN`. Their values are unchanged.
  * `read_asserted_id` and `resolve_row`'s check against `Assigned EIDR ID`
    compare sentinels trimmed and case-insensitively on both sides. A
    widened set with a capitalised value (`NO_ID_SENTINELS | {"Pending"}`)
    now matches; before, such a cell was reported INVALID.
* **Performance.** `normalize.norm_title` and `compare.titles.parse_part`
  are memoised, each through a private `functools.lru_cache` of 65,536
  entries. Outputs and golden pairs are byte-identical, and the De-Dupe UI
  vectors are identical. One record of five titles against 20 candidates
  went from 30.2 to 7.0 ms, and `norm_title` bodies run from 1,818 to 77.
  python-tools picks this up at its next vendor sync. Code that patches
  `normalize`'s article or alias tables, or `compare.titles`' part
  patterns, must call `normalize._norm_title_cached.cache_clear()` or
  `compare.titles._parse_part_cached.cache_clear()`.
  A non-`str` title is converted to `str` before the cache, so numbers and
  booleans keep their own results (`1`, `1.0` and `True` are equal as cache
  keys) and an unhashable cell never raises.
* **Typing (annotation only; no runtime change).**
  * Bare `dict` is widened or made precise: `secrets_loader.load_local`,
    `load_aws` and `load_secrets` (`dict[str, Any]`, `os.PathLike[str]`);
    `db_schemas.load_manifest` (`dict[str, Any]`) and `assert_tables`
    (`needs: Mapping[str, Sequence[str] | None]`);
    `registry.build_registry_credentials` and `get_registry_client`
    (`secrets: Mapping[str, Any] | None`); `verify.runtime_candidates`,
    `compare_runtime`, `compare_release_date` and
    `compare_year_arbitration` (`facts: Mapping[str, Any]`);
    `uri_mapping.load_entries`; `external.tmdb.TmdbClient`'s four methods;
    `external.wikimedia.action_api_json`, `sparql_request` and
    `sparql_select`; `external.wikidata.claims`.
  * `external.Entry`, the fact-dict alias, is `dict[str, Any]`.
  * `compare.titles.parse_part` is annotated
    `(raw: object, *, bare: bool = True) -> tuple[str, int] | None`.
  * `altid_audit.audit` and `audit_rows` type `client` against a private
    structural Protocol (the three batch methods, positional-only, so test
    fakes satisfy it as they are). `MirrorClient`'s `conn` stays `Any`, so
    no consumer needs a database driver's stubs.
  * eidr-dq's and eidr-wikidata's mypy runs see the new types.
  * `ids`, `altidtool_io` and `merge` join the per-module strict override in
    `pyproject.toml`. python-sdk vendors `ids` under `--strict`, and
    python-tools vendors all three; they already passed, and now this gate
    keeps them passing.
* **`registry`.** The `type: ignore` codes on `get_registry_client`'s SDK
  calls are corrected for both environments, with the SDK installed and
  without it.

### 0.89.0 (2026-12-02)

* **Full Code Review fixes.** This release implements the 73 VERIFIED
  findings of the Full Code Review (eidr-core's packet, 2026-12-02). The
  challenge log in eidr-core-ops lists them. One name is added; the rest
  are behaviour changes, a deprecation, speedups and tooling. No spec
  changed, so no `SPEC_VERSION` moved (vendor and merge included).
* **Added: `eidr_core.bmr_io.required_headers`** is now re-exported at
  package level (the same function as `eidr_core.bmr_io.subset`'s, whose
  dictionary section is folded into the `bmr_io` entry). BMRtoAltID can drop
  its `bmr_io.subset` imports; that path keeps working.
* **Deprecated: `inheritance.build_full_record(attrs=)`.** Passing it emits a
  `DeprecationWarning`, and a later minor release removes it. No consumer
  passes it; `RECORD_ATTRS` is the mapping.
* **`external.wikidata`.**
  * `claims` sorts deprecated statements last: preferred, then normal, then
    deprecated, in statement order within a rank; an unknown rank counts as
    normal. Before, only preferred moved forward.
  * `external_ids` therefore keeps the first (best-ranked) relation per value
    whatever the statement order. A deprecated twin listed before a normal
    statement of the same value no longer publishes it as `Deprecated`.
  * `imdb_qids`: a batch that fails on every endpoint logs one WARNING on
    `eidr_core.external.wikidata`, naming the batch (n/N) and its ID count.
    The return shape is unchanged.
* **`external`, `external.tmdb`, `external.wikimedia`, `external.failover`.**
  * `JsonFactCache`: a damaged cache file raises `ValueError` naming the path
    ("delete or repair it"). It never loads as empty.
  * `TmdbClient` (`facts`, `find_imdb`, `credits`, `bmr_facts`): a 200 whose
    body is torn (bad gzip, truncated read) or is not a JSON object is
    retried, then returned as status `error`. It used to be `found` with
    empty facts, which a `FactCache` then stored.
  * `wikimedia.action_api_json` and `sparql_request`: a JSON body that is
    not an object raises `ValueError` at the boundary (FATAL, no retry, for
    `action_api_json`), not an `AttributeError` in the caller.
  * `failover.RequestPacer` (shared mode): an unwritable lock file or default
    scope folder raises `PermissionError` naming the path. On a host where
    two OS users run EIDR programs, pass `scope_dir=` a directory every user
    can write. `TRANSIENT_HTTP_MARKERS` keeps its value, `("429", "500",
    "502", "503", "504")`, now derived from one private status set that
    the TMDb and Wikimedia clients share.
* **`secrets_loader`.** `load_secrets`'s fallback warning is logged on
  `eidr_core.secrets_loader` at WARNING, with the same `[secrets WARNING]`
  text. With no logging configured it still appears on stderr; a program
  that configures logging now gets it in its log. `load_local`, `load_aws`
  and `load_secrets` raise `SecretsError` naming the file or secret for a
  payload that is not a JSON object. `load_aws` gives the install hint only
  for an `ImportError`; a broken boto3 raises its own error.
* **`db_schemas`.** `load_manifest` and `contract_version` raise
  `ValueError` for a manifest that is not a JSON object (a packaging error).
  `contract_version` always returns `str`.
* **`registry`.** `OperationStatus.details` and `.type`, from
  `parse_operation_status` and `parse_operation_statuses`, are decoded text:
  `&amp;` becomes `&`, and numeric references are decoded too. `token` stays
  raw. A caller that unescaped these itself should stop.
* **`bmr_io`.**
  * `open_sheet` and `read_sheet` ignore the sheet's declared `<dimension>`
    (`ws.reset_dimensions()`, as `check_sheet` has done since 0.68.0), so a
    stale dimension no longer drops headers or rows. A header row that gives
    no headers logs a warning naming `header_row=`; it does not raise.
  * `write_sheet` / `WriteReport`: `expanded` no longer lists a family that
    could not be expanded (no anchor column). Its values are in `dropped`,
    as before.
  * `fix_shared_strings`: the table's `count` is the workbook's total `t="s"`
    references. Excel, openpyxl and EPPlus ignore it.
* **`altidtool_io`.** `parse_line` refuses an empty EIDR ID with
  `parse_edit_line`'s message. It returns columns verbatim, while
  `parse_edit_line` trims (owner ruling 2026-12-02).
  `multi_form_domains` is cached for the process lifetime;
  `multi_form_domains.cache_clear()` forces a re-read.
* **`altid_apply`.** In `apply_file`, a failed dry run that writes no report
  raises `ApplyRefused` naming the exit code and stderr. A failed submit
  with no report does not raise, because records may have been sent: it
  adds a warning to `warnings`, logs it, and leaves `entries` empty.
  Before, both read as an empty report and withheld every record as
  unreadable. `read_intended` trims each cell and refuses a malformed line
  as `path:line` with `ApplyRefused`.
* **`bmr_map`.** `row_from_blocks` and `row_from_record` read
  `SystemGenerated` `"1"` as true (the main title under
  `system_titles="drop"`). **`merge`** rule 3 reads the flag the same way,
  so a supplied title flagged `"false"` or `"0"` is no longer skipped as
  generated.
* **`mddf_json`.**
  * `SchemaSet` raises `ValueError` for a file that is not an XSD. It was an
    `AssertionError`, and under `python -O` nothing.
  * `xml_to_json` and `embed_xml` no longer honour a `str` input's declared
    encoding. A str declaring ISO-8859-1 keeps its characters (`é` became
    `Ã©`), and one declaring UTF-16 now parses. `bytes` are unchanged.
  * `eidr_schema`: python-sdk's bundle is the source of the XSDs; this set
    follows it.
* **`vendor`.** The Python 3.10 manifest fallback keeps a `#` inside quotes.
  The closure check reads imports from the `ast`, so a parenthesised
  `from eidr_core import (...)` is checked by name, and `sync` refuses a
  `.py` that does not parse as `file:line`. No `SPEC_VERSION` move.
* **`normalize`.** `alias_title`, `alias_name`, `norm_title` and
  `norm_name` raise `RuntimeError` at first use when `word_alias.csv` is
  missing. Before, aliasing switched off silently and every key shifted.
  Importing never fails on it.
* **Faster, same output.** `normalize.ascii_fold` (translate tables, exact
  ASCII fast paths) and `sanitize_field` (one translate pass). The
  compare/normalize regexes are compiled once at import. Also faster:
  `bmr_map`'s family layouts (cached per header set), `write_sheet`'s family
  counts, `subset_rows`, merge's fuzzy thresholds, `imdb_qids`'
  de-duplication and `import eidr_core`. Output is identical. EIDR MCP's
  `sanitize_field` copy agreement test is the cross-check.
* **Tooling.** `tools/gen_dictionary.py --write --usage` also reports the
  public names no scanned consumer imports (report only). `--check` refuses
  `--usage`.
* **Tests and CI only.** These change nothing a consumer runs:
  * conftest restores compare's params after every test (autouse).
  * the registry trust tests run without the SDK.
  * plain `mypy` also checks `tools/`, and CI runs it.
  * pytest is pinned exactly at `pytest==9.1.1`, per the portfolio rule (it
    was `>=9.0.3`).
* **Release notes.** The release notes that were comments at the top of
  `pyproject.toml` moved to `DICTIONARY-CHANGES-ARCHIVE.md`.
* **Vendored copies.** python-tools re-syncs its vendored copies (`bmr_io`,
  `bmr_map`, `merge`, `altidtool_io`, `mddf_json`, `inheritance`,
  `normalize`, `ids`) at its own pace. Until it does, those copies keep
  0.88.1 behaviour.

### 0.88.1 (2026-12-02)

* **Portfolio version alignment** (operator ruling 2026-12-02: "Upgrade
  everything to consistent versions across the portfolio"; the targets are
  in eidr-core-ops `PORTFOLIO-VERSIONS.md`). Packaging only, no code change.
  * Dev pins move to the portfolio pins: `ruff==0.16.7`, `mypy==2.3.1`,
    `pytest>=9.0.3` (a consumer that runs eidr-core's gate installs these).
  * Extras floors rise to the versions every interpreter now carries:
    `rapidfuzz>=3.14.6` (compare), `boto3>=1.43.93` (aws), `openpyxl>=3.1.5`
    (bmr), `truststore>=0.10.4` (registry). An install that already meets
    them is unchanged; an older environment is pulled up on reinstall.

### 0.88.0 (2026-12-02)

* **New module `eidr_core.mail`: one SMTP sender** (operator ruling
  2026-12-02, "Create a shared mail sender"; extracted from eidr-dq's
  `dq.emailing.Mailer` and eidr-imdb's `helpdesk.send`). `send(message |
  to/subject/body, *, config=None, dry_run=False)` returns the rendered
  message; `build_message` adds Cc and `(filename, content, mimetype)`
  attachments. Port 465 is implicit TLS, any other port STARTTLS when
  `starttls`; login only when both username and password are set;
  certificates against the system trust store; every failure is one
  `MailError` with the cause chained, and a refused recipient is a WARNING.
  No off switch for certificate verification and no recipients policy.
  Stdlib only. EIDR MCP keeps its own sender by ruling.
  * It reads the `smtp` secrets section with the keys eidr-dq and eidr-imdb
    already use (`host`, `port`, `username`, `password`, `starttls`,
    `from_addr`) plus two new optional keys, `timeout` (seconds, default
    30) and `ca_bundle` (a PEM file to trust instead of the system store).
    A missing section is a `MailError`, and `"false"` as a string is false.
  * Adoption, each in its own cycle: eidr-dq replaces `Mailer`'s
    connection code with `mail.send(mail.build_message(...),
    config=MailConfig.from_secrets(secrets))` (keeping its own
    `DQ_SMTP_*` names by building the config); eidr-imdb's `helpdesk.send`
    becomes `mail.send(message, config=MailConfig.from_secrets(secrets))`.
* **New module `eidr_core.helpdesk`: the shared daily "Record Validation
  Errors" Help Desk digest** (operator requirement 2026-12-02, for
  LanguageTool and ShortDOI). A program records each record the registry
  refuses for a validation error with `record_validation_error(eidr_id,
  message, source=...)`, one JSON line in one shared ledger (never raises
  for I/O). A daily scheduled `python -m eidr_core.helpdesk send` sends ONE
  email of the due IDs with their full error messages and reports an ID at
  most once per 7 UTC calendar days; a second run the same day sends only
  new, unsuppressed IDs, and the state is written only after a successful
  send. `--dry-run` shows the email and suppresses nothing.
  * Recipients: `HELPDESK_TO` (secrets key or environment variable), else
    an interim personal address (removed from the code in 0.99.0); the production address
    `support@eidr.org` is `PRODUCTION_TO`, switched on by setting
    `HELPDESK_TO` when the operator says so. The ledger path is
    `HELPDESK_LEDGER`, else `D:\Software\shared\validation_errors.jsonl` on
    Windows.
  * Adoption, each in its own cycle: LanguageTool and ShortDOI add one
    `helpdesk.record_validation_error(eidr_id, message,
    source="LanguageTool")` (or `"ShortDOI"`) where a modification fails
    validation, and the operator schedules `python -m eidr_core.helpdesk
    send` once a day.
* No other behaviour changed.

### 0.87.0 (2026-12-02)

* **compare-spec 2.29.0: one date rule for every creation type, the
  Episode title rules, and the `year_vs_full_date_credit` key** (operator
  rulings of 2026-11-30; built and measured on BMR-Review's
  `episode-title-rules-2026-11-30` branch; numbered and executed by
  eidr-core). Values move: `DATE_PROFILES` loses its `Episode` entry, so
  every type takes the Basic profile (an exact year-only pair scores 1.00,
  was 0.80 for Episodes), and `AUTOMATCH_YEAR_GAP` is removed with its
  auto-match blocker (far-apart dates diminish a score, never block a
  match). `tests/compare_spec_values_pin.json` pins the new digest.
  * `cmp_release_date` reads an optional profile key
    `year_vs_full_date_credit`: a year against a full date of the same year
    earns it (detail `same year (one side year only)`). Absent, as shipped,
    nothing changes; BMR-Review sets the value in its own cycle at 2.30.0.
    `validate_date_profile` reports a value outside
    `(year_gap_credit[1], year_gap_credit[0]]`.
  * Corpus: 77 fixtures (was 70): 7 new Episode title-rule fixtures, 2
    re-derived invariants, 10 results move (listed in the handoff).
    `golden-pairs.md` section 3 gains the `field_states` pair invariant.
  * `specs/discard_vectors/discard-rules.json`: 57 cases (was 46), each
    candidate may carry a `context`, and the expected rule names are the
    engine's own (`family`, `episode number`, `other parent`,
    `release date`); the file carries `version`.
  * `compare-spec.md` history entry 11 holds the porting requirements
    (rules 3 and 4, generic and date titles, the Episode<->Basic naming-title
    gate, the counted-title cap, the two `exact_states` changes).

### 0.86.0 (2026-11-29)

* **compare-spec 2.28.0: discard tokens and recovery** (De-Dupe UI S-50
  and S-51; numbered and executed by eidr-core from BMR-Review's branch).
  No value moves (digest as 2.27.0), and no fixture's result moves.
  * Discard title tokens keep combining marks with their word, so three
    Episode words (Hindi एपिसोड and भाग, Thai ตอนที่) can match. The
    direction is more discards.
  * A recovered row keeps the discard note of an offered candidate.
  * `specs/discard_vectors/discard-rules.json` has 46 cases (was 43).
  * `compare-spec.md` porting requirement 10 states both.
* **`mddf_json`: an element declared in two branches of a choice is no
  longer an array** (XML_to_JSON 2026-11-29; `specs/mddf-json.md` 1.0.1).
  The schema model summed the branches; a choice now takes the largest
  branch, and a sequence still adds.
  * An enumeration of all 924 content-model children of the bundled EIDR
    schemas found exactly two that change: `ClipInfo/Duration` and
    `ExtraObjectMetadata/CompositeInfo`. Each is now a single value, where
    it was a one-item array.
  * **Required for consumers that keep golden JSON:** XML_to_JSON's
    standard output changes for every Clip and every record with
    `CompositeInfo`, so regenerate those goldens.
  * python-tools' vendored `mddf_json` (pin `64e1c96`) keeps the old shape
    until its next re-vendor.


* **`multi_form_kinds.json` moved into `altidtool_io`** (python-tools ask
  3a). It is now `src/eidr_core/altidtool_io/multi_form_kinds.json`, that
  module's package data, so a vendored `altidtool_io` (and so a vendored
  `merge`) answers `multi_form_domains()` instead of raising RuntimeError.
  * The old path `src/eidr_core/specs/multi_form_kinds.json` is gone, and no
    copy is left. No consumer code read it by path.
  * Re-vendor from a pin at or after this release to pick it up.
  * The function and its answer are unchanged.
* **`normalize` and `codes` are held to `mypy --strict`** (python-tools ask
  3b), as five modules were in 0.80.0. The change is annotations only, with
  no behaviour change. Type checkers now see, for example,
  `parse_minutes(raw: object) -> float | None`,
  `parse_date(raw: object) -> tuple[int | None, tuple[int, int, int] | None]`
  and `sanitize_field(s: object) -> str`. With them, `merge` is strict-clean
  too.
* **`altidtool_io.offered_once` keeps the correctly spelled copy**
  (BMRtoAltID 2026-11-28, item 4). Among repeats whose relations differ only
  in case, it keeps the first copy whose relation is blank or exactly one of
  `ALT_ID_RELATIONS`, in the first occurrence's place. Before, it kept the
  first occurrence.
  * With `deprecated` then `Deprecated`, C5 and BMRtoAltID now write
    `Deprecated`; before, they wrote nothing.
  * With `isSameAs` then a blank relation, the blank line is written.
  * Merge's output is unchanged. Merge and C5 now agree on what is written
    in either column order, and `tests/test_merge.py` compares them.
  * Findings still differ by design: merge reports the miscased copy, while
    C5 drops it as a repeat.
* **`vendor sync` refuses a pin whose own tool implements another contract**
  (python-sdk 2026-11-28). This is the guard against re-syncing an old pin
  with a newer tool, which wrote a manifest the pinned tool in CI refused.
  * Exit 2, and nothing is written. `check --resync` meets the same refusal.
  * The contract stays 1.1.0: current pins and manifests are unaffected.
* **Wording-only spec edits bump a patch level** (operator ruling
  2026-11-29). Versions wired into code move only when what they guard
  changes. So vendoring is 1.1.1 with contract 1.1.0, altidtool-format is
  v1.6.1, and merge-rules is document 1.1.1 with engine 1.1.0. No consumer
  re-syncs.
  * `vendoring.md` adds that the pin and the contract move together, and
    corrects its section 7 rows.

### 0.84.0 (2026-11-29)

* **compare-spec 2.27.0: candidates that are never presented** (operator
  rulings 2026-11-28 and 2026-11-29; De-Dupe UI S-46, S-47; numbered and
  executed by eidr-core from BMR-Review's branch). No value moves (digest as
  2.26.0). Two discard rules decide which candidates are presented: a family
  mismatch with no common identity Alt ID, and same-parent Episodes told
  apart only by their numbers. A shared identity Alt ID overrides both. A
  discarded candidate never reaches the auto-match blockers, and discarding
  never raises the remaining candidate's verdict. `compare-spec.md` porting
  requirement 9 states all of it.
  * **Corpus 60 -> 70.** One snapshot moves:
    `family-unknown-different-parents-rejects` now reads No Match at 0.0,
    because the candidate it rejected is no longer presented.
  * **`specs/golden-pairs.md`:** four fixtures now carry `ancestry`. The
    block was removed from seven discard fixtures where it was inert, so
    that a loader ignoring the block still fails every fixture that has one.
  * **New package data:** `specs/discard_vectors/discard-rules.json`, the
    43 language-neutral discard vectors (S-46a, the API Shim's test set).
    Read it through `importlib.resources`.
* **`specs/dedupe-worklist.md` v2.1 (De-Dupe UI S-49), additive;
  `format_version` stays "2.0".** A §4 candidate gains `verdict`, the
  engine's final verdict, and a §6 `decision` line's `context` gains
  `verdict` beside `band`. `scoring.band` bands the score alone, so the two
  differ wherever the extra-info gate holds or rejects an Accept-scoring
  Edit or Manifestation. A consumer shows `verdict` and must never present
  `scoring.band` as the verdict. BMR-Review's `run_worklist.py` now emits it.

### 0.83.0 (2026-11-28)

* **`merge`: merge-rules 1.1.0 (operator rulings 2026-11-28).** The held
  items are shipped with their .NET causes fixed, or retired.
  `MergeOptions(replace=True)` no longer raises: it runs replace-class rules
  2 and 4 to 7, plus the title swap `post.1`. The swap exchanges the whole
  main title and alternate (text, `lang`, class) and decides on the
  record's OriginalLanguage. The .NET copied the text alone and checked
  Country of Origin. AddTitleClass runs by default as add rule `1a`: it
  copies a class onto a same-text title that has none and never overwrites
  one. SetStructuralType is retired and `HELD_RULES` is `()`.
* **`merge` rule 18.7** refuses a supplied ShortDOI
  (`ALT_ID_SYSTEM_ASSIGNED`), a relation outside the schema
  (`ALT_ID_INVALID_RELATION`) and a URI-unsafe Proprietary value
  (`ALT_ID_INVALID_VALUE`). It also applies the AMG and serial-ISAN
  corrections and reports each one in `skipped`. A date rule that `RD:Pro;`
  or an inherited date stops now reports a skip.
* **`merge` pre-process:** an edit made only by pre-process still makes a
  Modify. The operator ruled on 2026-11-28 that cleanup of data read from
  the registry or mirror is corrected in the registry. There are now 117
  fixtures and a new values-pin line. `merged_xml` is written in
  `record_from_xml`'s normal form, and that normalisation is not reported
  as a Change (documented in merge-rules 1.1).
* **`altidtool_io.emission_problem`** returns two new classes for lines it
  used to pass: `ALT_ID_SYSTEM_ASSIGNED` (a ShortDOI) and
  `ALT_ID_INVALID_RELATION` (a non-blank relation not spelled exactly as one
  of the schema's 13). C5 (`altid_audit`) and BMRtoAltID report both per Alt
  ID. New in `altidtool_io`:
  * `ALT_ID_RELATIONS`;
  * `offered_once(alts) -> (unique, split)`, shared by C5 and merge and a
    drop-in for BMRtoAltID's `extract.offered_once`;
  * `value_uri_problem` and `apply_altid_corrections`, extracted from
    eidr-wikidata's `bmr/validator.py`.
* **`altid_audit`:** `FINDING_CLASSES` gains the two classes. The
  `multi_form_domains=None` default ("unknown, so exempt") is kept and
  stays different from merge's. It is a documented choice, and BMRtoAltID
  pins it.
* **`uri_mapping.Resolvability` has a fifth field, `page`:** the `url` for
  `RESOLVES`, the landing page for `LANDING_PAGE`, otherwise None. Code that
  unpacks exactly four names must switch to attribute access (eidr-wikidata
  did so in `23cdad3`). `RESOLVES` means a URL can be built from the pattern,
  never that the page is the right one.
* **`external.tmdb.bmr_facts`** no longer repeats an English title that
  equals the original title ignoring case and whitespace (eidr-imdb D13).
  End Date only for Ended or Canceled is now the operator's confirmed
  ruling (2026-11-28).
* **`bmr_map.record_from_xml`** keys a Details domain `_domain` (was
  `Domain`), as `record_from_row` does. Rows are unchanged.
* **`bmr_io.SCHEMA_MAX["Alternate No."]` is 32** (`md-v28-eidr.xsd`), so
  `write_sheet` caps that family and refuses a higher cap.
  `open_sheet`/`read_sheet`: for duplicate headers, the last non-empty cell
  wins (behaviour unchanged, now ruled and pinned; audit #23).
* **Vendoring contract 1.1.0:** `check` also compares the package and
  refuses a 1.0.0 `MANIFEST.json`. Re-run `sync` at your pin.
* **Reserved compare knob `TITLE_STOPWORD_OVERLAP_NO_PARTIAL`** and a new
  `title_similarity(stopword_overlap_no_partial=...)` keyword. It is inert:
  not in compare-spec.json, and no score moves. It is for BMR-Review to
  measure.
* Changes entries before 0.70.0 have moved to `DICTIONARY-CHANGES-ARCHIVE.md`.
  `dictionary.changes(since)` with `since` older than the oldest entry kept
  now ends with the note that points there.

### 0.82.0 (2026-11-26)

* **New `merge` (S3; `specs/merge-rules.md` 1.0.0, landed from DRAFT):**
  `merge(current, supplied, options=None, *, full=None) -> ChangeReport`
  replaces the .NET BMR tool's Merge mode: a supplied record (XML or a
  `bmr_map.record_from_row` record) merged into the current registry record
  under the ruled rules; nothing to submit when nothing changes, else the
  Modify XML in schema order (`ChangeReport.merged_xml`). Pure and vendorable.
  `ChangeReport` (`changed`, `merged_xml`, `changes`, `conflicts`, `skipped`,
  `altid_lines`, `spec_version`, `as_dict()`); `Change`, `Conflict`, `Skip`;
  `MergeOptions(replace=False, altids_only=False, multi_form_domains=None)`.
* Every ruled rule, the pre-process steps, the Pro-flag rulings (2026-09-30)
  and "inherited counts as present" (2026-10-02) are in; pass FullMetadata for
  a child record. Field keys as ruled 2026-11-26 (`FIELD_KEYS`; Alt IDs
  `alt_id:<type>|<domain>`, with the normalized value). **Held rules are not
  shipped** (AddTitleClass, SetStructuralType, the post-process title
  overwrite, replace rules 2/4/5/6/7): `MergeOptions(replace=True)` raises
  `ValueError`. Caps, Alt ID types, patterns and relations come from the
  bundled schema. Rule 18 agrees with `altid_audit` (C5).
* 90 golden fixtures in `specs/merge_pairs/`; values pin
  `tests/merge_rules_values_pin.json`.
* **`altidtool_io` now defines `AltId`, `kind_key`, `is_audited`,
  `is_single_form`, `same_relation`, `IS_SAME_AS`** (moved from `altid_audit`
  so `merge` can be vendored; `altid_audit` re-exports them, so existing
  imports are unchanged).

### 0.81.0 (2026-11-26)

* **New `compare.states.field_item_states(rationale, submitted, candidate,
  cand_view, state_bands, creation_type=None)`** (S-41; placement ruled into
  eidr-core so both engines and both pages share one implementation): one
  comparison state per list item, index-aligned with the candidate's record
  view. Extracted from BMR-Review's `item_states.py`, same signature, output
  identical on all 332 record pairs of the corpus under four knob settings.
  Title item states read each pair through the title comparator's own
  similarity, so every title rule reaches them. Emit it as
  `scoring.field_item_states` only when non-empty.
* **`compare.titles.title_similarity` and `dates_ambiguous` gain
  `release_dates=None`** (compatible default).
* **New optional knob `TITLE_DATE_VS_RELEASE_DATE`, shipped inert** (operator
  approved 2026-11-26; reserved for compare-spec **2.26.0**, BMR-Review's
  measured cycle). With `TITLE_DATE_TOKENS` on, in an Episode/Season pair with
  a date in ONE title only, a title date that cannot be the other record's own
  full release date (either d/m order) scores 0.20 and is not date-ambiguous.
  Only release dates the record asserts count (not year-only, estimated, the
  1970-01-01 default, or inherited). Present, `cmp_titles` meta carries
  `date_differs_from_release_date`. Absent, every result is byte-identical.

### 0.80.0 (2026-11-26)

Handoffs of 2026-11-24/25 from eidr-imdb, eidr-wikidata, python-tools and
LanguageTool, built on the operator's instructions. compare-spec 2.24.0 and
2.25.0 landed in the same cycle (spec and corpus only; see `compare-spec.md`
porting requirements 7 and 8, and `golden-pairs.md` §2 and §3).

* **New `confirmed_pairs` (C6):** the append-only history of adjudicated
  source/EIDR pairs, confirmations AND rejections, for eidr-imdb and
  eidr-wikidata alike. `PairRecord`; `ddl()` / `ensure_table()` (one schema for
  PostgreSQL, DuckDB, SQLite; table `pair_verdicts`); `record` (a new verdict
  ends the one it supersedes with an ending row; nothing is edited or
  deleted); `end_pairs`; `in_force(at=)` (what we believed on a date);
  `history`; `is_confirmed`, `is_rejected`, `ever_rejected`; `follow_aliases`
  (through `lookup.resolve_aliases`, rows untouched); `pairs_from_verdicts`
  (C4 resolutions to pairs); `on_write=` runs the caller's hook (a backup)
  after the commit. Placeholders follow the driver's paramstyle.
* **New `altid_apply` (C7):** `apply_file` dry-runs an AltIDTool edit file by
  default, with the operator's guard of 2026-11-24: a record whose dry run
  removes a value that is neither re-added nor intended for it is withheld
  with a reason (pass `intended={}` for an add-only file). Kept from
  eidr-imdb's applier: the production gate, the staleness verdict, resume by
  record, `submitted: false` never applied. Differential-checked identical on
  eidr-imdb's files.
* **`altidtool_io.format_removal(eidr_id, alt_type, domain="")`:** writes the
  two removal forms spec v1.6 accepts and raises `ValueError` on every form it
  refuses, by deferring to `parse_edit_line`.
* **New `external.tmdb`:** `TmdbClient` (`find_imdb`, `facts`, `credits`,
  `bmr_facts`) on the failover chassis and a machine-wide pacer, extracted
  from eidr-dq and BMR-Review. The caller supplies the User-Agent; the API key
  never appears in log lines; only allow-listed fields come back.
* **New `uri_mapping`:** `UriMapping.resolvable(alt_type, domain, value) ->
  Resolvability(url, reason, kind, detail)`, extracted from eidr-wikidata. A
  Kind allowed without a URL gives `url` None, never an exception. No copy of
  the data lives here (R8): `load(path, fetch_fallback=fetch_published)`.
  Named types (IMDB) resolve, and the HTML entry wins over API entries (both
  differ from eidr-wikidata's `resolution_url`).
* **`altid_audit` (C5) follows the relation-aware vetting rulings of
  2026-11-24.** A value offered for one record under two relations is withheld,
  every copy, as `ALT_ID_RELATION_CONFLICT` (both used to be written); an exact
  repeat is written once. New `Research` / `RowAudit.research`: values withheld
  as two identity values of one Kind for one record, listed for the Help Desk.
  Unchanged but pinned: a value another record holds only under a non-identity
  relation, and any non-identity proposal, is never a duplicate.
* **`bmr_map.record_to_xml(record, *, view="SelfDefinedMetadata")`** and
  **`RecordXmlError`:** a standard record back to EIDR XML in schema order,
  inverting `record_from_xml` (Compilation and Service unsupported); a field
  the XML cannot carry raises, naming it. Extracted from XML_to_JSON's
  `standard_render.render_view_xml`. `bmr_map`'s vendoring closure now
  includes `mddf_json`.
* **`bmr_map`, `bmr_io`, `inheritance`, `ordering`, `mddf_json` are `mypy
  --strict` clean** (annotations only), enforced per module in CI. `ordering`'s
  keys return precise tuple types.
* **`normalize.norm_title(..., *, trailing_articles=False)`**: True moves a
  trailing article back to the front (`Matrix, The` -> `matrix`). Default
  byte-identical. **New `normalize.title_numbers(text)`** (digits and
  well-formed Roman numerals of two or more letters) and
  **`normalize.romanization_key(folded)`** (transliterations only).
* **New `scripts`** (`char_script`, `profile` -> `ScriptProfile`,
  `is_non_latin`, `UNSPACED`), from LanguageTool; needs the new `scripts`
  extra (regex). A Common/Inherited letter resolves through Script_Extensions
  (so the katakana long-vowel mark counts as kana). Which language a script
  implies stays in LanguageTool.

### 0.79.0 (2026-11-26)

* **`imdb_snapshot_db` contract 2026.11.24** (eidr-imdb's database, packaged
  under `specs/db_schemas/`): adds table `live_resolution` (`imdb_id` PK,
  `resolved_at`, `outcome`, `target_id`, `http_status`, `detail`), the results
  of resolving vanished IMDb IDs at imdb.com. `schema.sql` now also shows the
  primary keys the `public_*` tables already had. Additive: a consumer that
  declares no need for the new table sees no change.
* `normalize.sanitize_field`: docstring only. MCP retired `shortdoi_audit.py`
  on 2026-11-24, so one MCP copy remains and MCP's test is now
  `test_the_sanitize_field_copies_agree`.

### 0.78.0 (2026-11-24)

Operator ruling of 2026-11-24 (Rule B): follow the registry for an Episode
under a Season whose title the submitter supplied.

* **`inheritance.system_generated_title(..., series_title=None)`**,
  **`build_full_base(..., series_title=None)`** and
  **`build_full_record(..., series_title=None)`**: new keyword. Pass the
  Series' main title whenever the Episode's parent is a Season. When that
  Season's main title is user-supplied, the generated Episode title is
  `<Series>: <Season>: Episode <N>` (was `<Season>: Episode <N>`) or
  `<Series> [<date>]` (was `<Season> [<date>]`). A generated Season title is
  unaffected: it already holds the Series title. The title's language stays
  the Season's.
* A caller that passes nothing gets the old titles. Over the mirror's 811,618
  generated Episode titles, the builder with `series_title` matches 809,945;
  the 1,673 others are registry titles left stale by a later retitle or
  number (1,653 under a retitled Series).
* Adopt: XML_to_JSON's sheet path and BMR-Review's three
  `build_full_record` callers pass the Series title.

### 0.77.0 (2026-11-23)

Two title rules from BMR-Review's handoff of 2026-11-23, approved by the
operator the same day. Both ship INERT: no score moves until a registered
parameter source carries the knob. BMR-Review adds each in its own measured
cycle, at the compare-spec version reserved for it.

* **`TITLE_BONUS_MIN_BEST` (reserved 2.22.0, approved at 0.85).** In
  `compare.cmp_titles`, a best title pair below it gives the title quality of
  that pair alone, with no accumulation bonus. `nonlinear.accumulate` is
  unchanged.
* **`TITLE_DATE_TOKENS` (reserved 2.23.0, Episode/Season pairs only).** A date
  in a title is a date, not a compound title: equal dates compare the rest,
  different dates are the existing 0.20 conflict, one-sided dates compare the
  rest and set `meta["date_ambiguous"]`. New public names
  `compare.titles.date_tokens` and `compare.titles.dates_ambiguous`; new
  keyword `title_similarity(..., dates=False)`.
* `specs/compare-spec.md` documents both under "Shipped inert". With neither
  knob registered, `cmp_titles` returns exactly what 0.76.1 did (meta keys
  included).

### 0.76.1 (2026-11-23)

Documentation and spec only; no code behaviour changed. From XML_to_JSON's
handoff of 2026-11-17.

* **`normalized-record.md` §4.2 v1.3: the star export leaves out ShortDOI**
  (operator ruling 2026-11-17: "Exclude ShortDOI IDs from the star schema
  export"). It was kept there, as in every export. Star only: the canonical
  form and the standard JSON and XML outputs keep ShortDOI, and BMR sheets
  never carry it. XML_to_JSON already does this (`a450b51`).
* **`ordering.is_shortdoi`** names the star export as a permitted use; its
  docstring had said never to use it in an exporter.
* **`ordering.altid_star_key`** still filters nothing. Its text now says the
  caller drops ShortDOI with `is_shortdoi` before sorting, as the display
  rule already did.

### 0.76.0 (2026-11-16)

Two operator rulings of 2026-11-16. No new public name; one new keyword.

* **A dated Season's generated title holds the year.**
  `inheritance.system_generated_title` writes `<Series> [<year>]` for a
  Season without a Sequence Number, or `<Series> [<year>-<end year>]` when
  the Season's end date falls in another year (was the whole release date:
  `5Vor12 [2017-09-18]` where the registry has `5Vor12 [2017]`). New
  keyword `end_date`. `build_full_base` reads it from `extra["EndDate"]`
  and `build_full_record` from the record's `end_date` attribute; a caller
  that passes neither gets the year alone, which is wrong only for a
  Season whose end date falls in another year. Over the mirror's 88,808
  generated Season titles, all but 14 stale registry titles now match (534
  did not). Episode titles are unchanged. Known callers that do not pass
  the end date yet: XML_to_JSON's sheet path and BMR-Review's Tamr-audit
  path (its XML parser does not read `SeasonInfo/EndDate`); each adopts in
  its own cycle.
* **Golden pairs: `is_resource` marks the main title.** `specs/golden-pairs.md`
  now says it: the marked title is the ResourceName, every other title an
  alternate, and position never decides. The sixteen single-title records of
  the eight seed pairs gained `"is_resource": true`; no expectation changed
  (regenerated at compare-spec 2.21.0). A loader that already keeps the mark
  as given needs no change.

### 0.75.0 (2026-11-15)

Behaviour fixes from the operator's notes of 2026-11-15 and the MDDF JSON
step-3 findings. No new public name; a consumer will notice changed values
and one changed record shape.

* **Generated titles match the registry.** `inheritance.system_generated_title`
  returns title class `series numeric` for the two numbered forms and
  `series date` for the two bracket forms (was `season numeric` for every
  Episode, which is not in the schema's enumeration, and `series numeric` for
  a dated Season). Measured over every generated title in the mirror, 0
  exceptions. Both builders now give the generated title the IMMEDIATE
  parent's main-title language (`_lang` / `lang`), only when it has one; until
  now `build_full_base` wrote none, which the schema requires.
* **An alternate title stays an alternate** (operator: "if the main title is
  missing, you do not promote the Alternate"). The registry-JSON shape keeps
  the two title fields apart, as the XML does: `ResourceName` is the main
  title only, `AlternateResourceName` the alternates.
  * `bmr_map.record_from_row` and `record_from_xml` return alternates under
    `AlternateResourceName` (was: appended to the `ResourceName` list, so a
    blank Title, or a SelfDefined block with only an alternate, put that
    alternate where every reader takes the main title from).
  * `row_from_blocks` takes `Title` from ResourceName entry 0 only and never
    promotes an alternate; it reads `AlternateResourceName` and, for the
    older one-list shape, ResourceName entries 1..n.
  * `build_full_base` returns the split shape (a one-list input has its
    entries 1..n moved to `AlternateResourceName`), inherits or generates the
    main title only, keeps the child's own alternates, and never copies a
    parent's alternates (an Edit used to inherit the parent's whole list).
  * `has_user_supplied_title` looks at the main title only: an alternate no
    longer blocks inheritance or regeneration. For record objects with
    `is_resource`, the main title is the element so marked (BMR-Review's
    model defaults it to False, so a title built without it is an
    alternate). Provenance moves with it: an alt-only child's ResourceName is
    now `inherited` or `system`, not `self`.
  * `build_full_record` replaces only the main title and keeps the child's
    alternates; it inherits the parent's main title element only.
* **No empty elements, no duplicate values** (operator). `record_from_xml`
  no longer reads a Description or a Details element without text (the
  registry holds 1,351 and 1,525), drops a repeated class value (`Segment,
  Segment` on 9 Episodes), and keeps one language entry per (code, mode).
  `record_from_row` writes no Description that is only a language, no
  Details group without text, and no repeated class or region value.
* **A spreadsheet date cell is an xs:date**: `bmr_map` reads a midnight
  `datetime` cell as `2020-01-01` (was `2020-01-01 00:00:00`, which reached
  generated titles); any other `datetime` as `2020-01-01T21:25:00`.

### 0.74.0 (2026-11-13)

A generated Episode title carries the Episode's TimeSlot, as the
registry's does. Additive keyword; titles change only for Episodes that have
a TimeSlot and no Distribution Number.

* **`inheritance.system_generated_title(..., time_slot=None)`** (new
  keyword): the dated Episode form becomes `<Season Title> [<date> <HH:MM>]`
  when a slot is given. Measured on the mirror: all 158 Episodes with a
  TimeSlot have a generated title of that form, and none matched before; all
  158 match now.
* **`build_full_base`** reads `extra["TimeSlot"]`; **`build_full_record`**
  reads the `time_slot` attribute. BMR-Review's record class already has
  that attribute, so its generated titles for those Episodes move with this
  release. XML_to_JSON passes the slot in its own commit.

### 0.73.0 (2026-11-13)

No BMR sheet carries inherited data. The operator, 2026-11-13: "No inherited
data applies to all BMR spreadsheet generation" (extending the 2026-11-12
ruling made for XML_to_JSON's `--sheet-out`). **Breaking for a caller that
passes `source="full"`.**

* **`bmr_map.select_blocks` / `row_from_record`:** `source="full"` is
  withdrawn and raises `ValueError`. The keyword stays; `"self"` is the only
  value.
* **A record with no Self block** (a `type=Full` resolve result) now maps its
  Full block when that names no Parent, and raises `ValueError` when it
  names one. Before, `"self"` gave an empty row for it without a word.
* **`row_from_blocks`:** unchanged, but documented as taking self-defined
  blocks only; it cannot check what it is given.
* BMR-Review's four sheet builders, which passed `"full"`, move to the Self
  block in the same work cycle. On 3,000 real submissions that changes 2,189
  rows (Episodes, Edits, Seasons, Manifestations); every submission in the
  audit files carries both blocks.

### 0.72.0 (2026-11-13)

The star export lists IMDb first (operator ruling 2026-11-12, asked for by
XML_to_JSON's handoff of that date). `normalized-record.md` moves to v1.2.
Additive; no existing key changes its result.

* **`ordering.altid_star_key(id_type, kind, value)`** (new): IMDb first,
  then the collapsed Kind, then the value; ShortDOI kept. Replaces reading
  the IMDb rank out of `altid_display_key(...)[0]`, which used a display key
  on an export.
* **`ordering.is_imdb(id_type)`** (new): the one IMDb test. The display key
  now calls it; its results are unchanged.
* **`normalized-record.md` §4.2 v1.2:** IMDb-first was a display-only rule;
  it is now also the star export rule. Canonical and display orders are
  unchanged, and the standard JSON and XML outputs are still not sorted. No
  golden-pair expectation depends on Alt ID order, so the corpus is
  unchanged (`regen_golden_pairs.py --check`: 46 of 46 OK).

### 0.71.0 (2026-11-13)

* **`bmr_map` no longer writes `"SystemGenerated": "false"`** (behaviour
  change). `record_from_row` leaves the key out of every sheet title, and
  `record_from_xml` leaves it out of every `AlternateResourceName` and keeps
  it on a `ResourceName` only as `"true"` (from `systemGenerated="true"` or
  `"1"`). Operator, 2026-11-13: an empty or removed field is gone from the
  output, never a `false` or `null` placeholder. Every reader in the
  portfolio already tests for `"true"`, so a consumer notices only the
  missing key in its own output (XML_to_JSON's sheet-path JSON and star).

### 0.70.0 (2026-11-12)

* **New module `eidr_core.mddf_json`** (additive): XML <-> JSON under the
  MovieLabs MDDF JSON Encoding Best Practice, Draft 3 with EIDR's redline.
  `xml_to_json`, `json_to_xml`, `embed_xml`, `is_signed`, `dumps`,
  `eidr_schema`, `SchemaSet`. Arrays are decided per parent type from the
  bundled EIDR 2.7.0 schema set (with EIDR's md 2.8), so `md:DisplayName` in
  an org name and `Parent` are single where python-sdk's name list made them
  arrays. Signed XML is refused unless `allow_signed=True`.
* **New spec `specs/mddf-json.md` 1.0.0** and conformance corpus
  `src/eidr_core/specs/mddf_json/` (`cases.json`; per case `.xml`, `.json`,
  `.api.json`). XML_to_JSON, python-sdk and python-tools adopt it next; the
  star JSONL is excluded (locked).

### Before 0.70.0

Moved to `DICTIONARY-CHANGES-ARCHIVE.md` in the eidr-core repository
(0.43.0 to 0.69.1, with the pre-0.43.0 notes, including the release
notes that were comments at the top of `pyproject.toml` until 2026-12-02).

## Find it fast

| I need to... | Use | Read first |
|---|---|---|
| Check that a value is a well-formed EIDR Content ID, or say why it is not | `ids.is_valid_eidr_id`, `ids.fault` | syntax and checksum only, never registration |
| Find Content IDs in free text | `ids.find_content_ids` | |
| Tell a content, party, user or service DOI apart | `ids.category`, `ids.is_valid_party_id` and its siblings | |
| Make any live registry call, read or write | `registry.get_registry_client` | never construct `eidr.Client` yourself |
| Learn whether a registry write succeeded | `registry.token_operation_status`, `registry.parse_operation_status(es)` | `None` means no verdict yet, not failure |
| Wait for the verdicts on many submitted writes, with a deadline and Ctrl-C | `registry.await_operation_statuses`, `registry.Stopper` | stdlib only; a poll that raises is counted, not hidden |
| Load a program's secrets (`.secrets.json` or AWS) | `secrets_loader.load_secrets` (`load_local`, `load_aws`) | |
| Read one section of the secrets with required keys and defaults | `secrets_loader.get_section` | keys are read exactly as written; one `SecretsError` names every missing key |
| Class a new work Movie or Short by its length, or estimate a Movie's missing length | `length.movie_or_short`, `length.estimate`, `length.refusal`, `length.add_flag` | 45 minutes or more is a Movie; a Movie and a standalone TV program of a known kind are estimated; call in that order |
| Send an email | `mail.send`, `mail.build_message`; settings from the `smtp` secrets section | every failure is one `mail.MailError` |
| Decide who receives an email, and its Reply-To | `mail.recipients(secrets, mail.HELPDESK_TO_KEY or mail.NOTIFY_TO_KEY)`, `mail.reply_to(secrets)` | action required: `HELPDESK_TO`; informational: `NOTIFY_TO`; call once at start-up |
| Report a record the registry refused for a validation error to the Help Desk | `helpdesk.record_validation_error` | the daily digest (`python -m eidr_core.helpdesk send`) sends the mail, never your program |
| Call an external HTTP or SPARQL service with retries, Retry-After and failover | `external.call_with_failover`, `external.endpoint_chain`, `external.classify_sparql_error` | pass your own `cooldowns` and `outage_endpoints` across calls |
| Cache facts fetched from an external source | `external.FactCache` and its implementations | |
| Check a registered runtime or release date against an external fact | `verify.compare_runtime`, `verify.compare_release_date`, `verify.compare_year_arbitration` | |
| Normalize a title or a name for comparison | `normalize.norm_title`, `normalize.norm_name`, `normalize.cmp_key` | |
| Parse a date or a duration from registry text | `normalize.parse_date`, `normalize.parse_minutes`, `normalize.days_between` | |
| Read the `RD:Pro;` / `AL:Pro;` estimate flags | `normalize.parse_registrant_extra` | |
| Make text safe for TSV, CSV or PostgreSQL COPY | `normalize.sanitize_field` | |
| Normalize a country code (SU to SUHH) | `codes.normalize_country_code`; `normalize.norm_country` when comparing | |
| Compare two records field by field | `compare.COMPARATORS` and the `compare.cmp_*` functions, after `compare.set_params` | the full scorer and verdict layer live in BMR-Review |
| Load the compare-spec tuning values | `compare.spec.load_spec` | |
| Turn engine qualities into De-Dupe UI field states | `compare.states.field_states`, `compare.states.band`; per list item `compare.states.field_item_states` | |
| Parse a part number, or choose which titles to compare | `compare.titles.parse_part`, `compare.titles.select_titles`, `compare.titles.title_similarity` | |
| Build a child's full record (inheritance, system-generated titles) | `inheritance.build_full_record`, `inheritance.build_full_base`, `inheritance.is_absent` | |
| Sort titles or Alt IDs in canonical, display or star order | `ordering.title_sort_key`, `ordering.altid_canonical_key`, `ordering.altid_display_key`, `ordering.altid_star_key` | `specs/normalized-record.md` §4.2 |
| Read a BMR workbook, streamed or in memory | `bmr_io.open_sheet`, `bmr_io.read_sheet` | |
| Write a BMR workbook from records | `bmr_io.write_sheet`, `bmr_io.RepeatPlan` | |
| Copy chosen rows of a BMR sheet, or fill one column | `bmr_io.subset_rows`, `bmr_io.fill_column`; `bmr_io.check_sheet` first | |
| Resolve a BMR row's parent | `bmr_io.index_rows`, then `bmr_io.resolve_parent` or `bmr_io.parent_chain` | |
| Register a set of new records in bulk: what to match, what may be forced, what to hold | `bulk_registration.route`, `bulk_registration.write_workbooks`, `bulk_registration.last_match_of` | `specs/bulk-registration.md`; it sends nothing |
| Give one record the Alt IDs of several rows that are one work | `bulk_registration.combine_ids` | section 4a: one master row, the other rows' own IDs `Duplicate` |
| Read a record's children from the registry, live | `registry.read_children` | a failure raises, never an empty list |
| Route a creation type to its Template-22 template | `bmr_io.template_for_creation_type` | |
| Write or read an AltIDTool line | `altidtool_io.format_line`, `altidtool_io.write_lines`, `altidtool_io.parse_line`, `altidtool_io.parse_edit_line` | `specs/altidtool-format.md` |
| Write or read an Alt ID actions file (remove one value, retype, set or clear a relation, ...) | `altidtool_io.parse_actions`, `altidtool_io.write_actions`, `altidtool_io.action_problem` | `specs/altidtool-format.md`, actions dialect (v1.7; `CLEAR_RELATION` v1.8) |
| Know which Alt ID Kinds are exempt from rule 6 | `altidtool_io.multi_form_domains` | never keep your own copy of the list |
| Get a clickable URL for an Alt ID, or say why it has none | `uri_mapping.load`, then `UriMapping.resolvable` | for people only: never compare URLs to find duplicates (R8) |
| Find which script a title or name is written in | `scripts.profile`, `scripts.char_script`, `scripts.is_non_latin` | needs the `scripts` extra; which LANGUAGE a script implies is not here |
| Call TMDb: find by IMDb id, facts, full credits, BMR fields | `external.tmdb.TmdbClient` with `external.tmdb.credentials_from_secrets` | your own User-Agent; cut credits with `bmr_rows.cap_credits` for a sheet |
| Turn a language code into its EIDR code (`cmn` -> `zh-cmn`), or tell a case-only difference, an ambiguous or a deprecated code | `language_codes.eidr_code`, `language_codes.resolve`; `language_codes.eidr_code_map` for a sweep | never the Language API's `?out=EIDR` (wrong for most languages); `None` is never a guess |
| Find the generic code of a dialect or regional code (`zh-cmn` -> `zh`) | `language_codes.generic_code`, `language_codes.iso639_3` | which members count as dialects is your rule |
| Check that a database has the tables and columns you read | `db_schemas.assert_tables` | |
| Write or read the OD-58 pair file (one row of facts per confirmed pair, per source) | `pair_facts.write`, `pair_facts.latest`, `pair_facts.read`, `pair_facts.verify_facts` | EIDR language codes only (D70): pass `eidr_language=language_codes.eidr_code`; `pair_reference` is required on `external` rows |
| Keep confirmed and rejected source-ID / EIDR-ID pairs as history, and ask what held when | `confirmed_pairs.record`, `confirmed_pairs.in_force`, `confirmed_pairs.is_confirmed`, `confirmed_pairs.is_rejected` | append-only: end a verdict with `end_pairs`, never edit a row |
| List the values of an XSD enumeration (the Alt ID types, a relation type) | `mddf_json.eidr_schema().enumeration("{namespace}name")` (`SchemaSet.enumeration`) | never parse the bundled XSD files by path |
| Carry eidr-core code into a package that cannot depend on it | `python -m eidr_core.vendor` (`sync`, `check`) | `specs/vendoring.md` |

Names are relative to `eidr_core`. The **Used by.** line in each module
section comes from a scan of the consumer trees on the date of the
edition's Changes entry.

## Index

<!-- dict-index -->
| Name | Kind | Does |
|---|---|---|
| [`eidr_core.altid_audit.audit`](#audit) | function | Audits one record's Alt IDs: `audit_rows` over a single `AuditRow`. |
| [`eidr_core.altid_audit.audit_rows`](#audit_rows) | function | Audits rows in batches: aliases, identity lookups and the targets' existing Alt IDs are fetched once per batch, then each row is adjudicated. |
| [`eidr_core.altid_audit.is_audited`](#is_audited) | function | Says whether the Alt ID asserts identity, so the audit tests it. |
| [`eidr_core.altid_audit.is_single_form`](#is_single_form) | function | Every named type is single-form; a Proprietary Kind is unless its domain is exempt. |
| [`eidr_core.altid_audit.kind_key`](#kind_key) | function | The R8 identity of an Alt ID: Kind plus value, a blank domain matching only blank. |
| [`eidr_core.altid_audit.same_relation`](#same_relation) | function | Compares relations with blank and `IsSameAs` as one, otherwise case-insensitively. |
| [`eidr_core.altid_audit.AliasResolution`](#aliasresolution-class) | class | Where an asserted EIDR ID actually points. |
| [`eidr_core.altid_audit.AltId`](#altid-class) | class | One Alt ID as its source asserts it. |
| [`eidr_core.altid_audit.AuditRow`](#auditrow-class) | class | One row to audit: the record it claims and the Alt IDs it carries. |
| [`eidr_core.altid_audit.Finding`](#finding-class) | class | One thing the audit found. |
| [`eidr_core.altid_audit.MirrorClient`](#mirrorclient-class) | class | Batched, read-only mirror queries, three per batch. |
| [`eidr_core.altid_audit.MirrorError`](#mirrorerror-class) | class | Any failure talking to the mirror. |
| [`eidr_core.altid_audit.Research`](#research-class) | class | One rival value withheld under rule 6, as an entry for the Help Desk's research list (`RowAudit.research`; operator, 2026-11-24: "Keep the duplicate IDs out of the registry. |
| [`eidr_core.altid_audit.RowAudit`](#rowaudit-class) | class | The audit of one row. |
| [`eidr_core.altid_audit.ALT_ID_TABLES`](#alt_id_tables-constant) | constant | the two mirror tables of Alt IDs; `_self` is the default (Alt IDs are never inherited, so they hold the same values). |
| [`eidr_core.altid_audit.DEFAULT_BATCH_ALT_IDS`](#default_batch_alt_ids-constant) | constant | Alt IDs per mirror batch. |
| [`eidr_core.altid_audit.FINDING_CLASSES`](#finding_classes-constant) | constant | every class a `Finding` can carry. |
| [`eidr_core.altid_audit.INFO_CLASSES`](#info_classes-constant) | constant | the two informational classes: something learned, not something wrong. |
| [`eidr_core.altid_audit.IS_SAME_AS`](#is_same_as-constant) | constant | the identity relation's name; blank means the same. |
| [`eidr_core.altid_audit.MIRROR_NEEDS`](#mirror_needs-constant) | constant | the mirror tables and columns the client reads, for `db_schemas.assert_tables`. |
| [`eidr_core.altidtool_io.action_problem`](#action_problem) | function | Applies the emission checks to what the action WRITES: ADD the new Alt ID, RETYPE the Alt ID after the move (its type, `new_value` or `value`, `new_domain` or `domain`, its target relation), SET_RELATION the target with `new_relation`, CLEAR_RELATION the target with no relation (0.102.0; a ShortDOI target is refused). |
| [`eidr_core.altidtool_io.apply_altid_corrections`](#apply_altid_corrections) | function | Applies eidr-wikidata's corrections, verbatim (extracted 2026-11-28 from its `bmr/validator.py`): `AMG` gets its first character upper-cased (`v123` -> `V123`; the schema pattern `[VE]\d{1,9}` is case-sensitive), and an `ISAN` that is twelve characters once dashes and spaces are removed (a serial, which the ISAN type cannot hold) becomes `Proprietary` in domain `isan.org/serial`. |
| [`eidr_core.altidtool_io.canonical_domain`](#canonical_domain) | function | For display and for writing a NEW Alt ID. |
| [`eidr_core.altidtool_io.domain_key`](#domain_key) | function | Use it wherever two Alt IDs' domains are compared: `domain_key(a) == domain_key(b)`. |
| [`eidr_core.altidtool_io.emission_problem`](#emission_problem) | function | Checks a line against what the registry will take, in this order: `MISSING_ALT_ID_TYPE` (AltIDTool needs a Type), `ALT_ID_SYSTEM_ASSIGNED` (a `ShortDOI`, in any case: the registry assigns it and it must never be supplied; operator, 2026-11-28), `ALT_ID_INVALID_RELATION` (a non-blank relation, trimmed, that is not exactly one of `ALT_ID_RELATIONS`: `isSameAs` and a stray QID are both refused; 2026-11-28), then `NON_ASCII_VALUE` (its input is ASCII), naming the first offending field. |
| [`eidr_core.altidtool_io.equivalent_domains`](#equivalent_domains) | function | For a query that must find the domain as the registry stores it, for example `lower("domain") IN (...)`. |
| [`eidr_core.altidtool_io.format_action`](#format_action) | function | Composes one actions-file row and refuses (`ValueError`) anything the reader would refuse or read differently: an alias or unknown action, every refusal `parse_actions` makes, a non-blank field with no column in `columns` (a target `relation` needs `Relation`), a tab or line break inside a field, surrounding whitespace (the reader trims it), non-canonical or repeated column names, and an Alt ID `action_problem` rejects. |
| [`eidr_core.altidtool_io.format_line`](#format_line) | function | Composes one AltIDTool input line from its fields under the canonical variable-width rules. |
| [`eidr_core.altidtool_io.format_removal`](#format_removal) | function | Composes one removal line for an AltIDTool edit file, in one of the two forms spec v1.6 accepts, and raises ValueError for every other. |
| [`eidr_core.altidtool_io.identity_relation_sql`](#identity_relation_sql) | function | Returns the identity-relation test as a SQL condition for mirror queries. |
| [`eidr_core.altidtool_io.is_identity_relation`](#is_identity_relation) | function | Tests whether an Alt ID with this relation is an identity link (altidtool-format rule 1: a blank relation means `IsSameAs`). |
| [`eidr_core.altidtool_io.multi_form_domains`](#multi_form_domains) | function | Returns the Proprietary domains exempt from altidtool-format rule 6, read from the packaged `multi_form_kinds.json`. |
| [`eidr_core.altidtool_io.offered_once`](#offered_once) | function | The operator's rule of 2026-11-24 in one place: one Kind+value never sits on a record twice. |
| [`eidr_core.altidtool_io.parse_actions`](#parse_actions) | function | Reads the actions dialect (altidtool-format v1.7; `CLEAR_RELATION` since v1.8): the first non-blank line is the header, and columns are mapped by NAME in any order (`ACTION_COLUMNS` plus the optional `Relation`; the aliases `EIDR_ID`, `Type`, `Domain` and `Reason` stand for `Content_ID`, `Id_Type`, `Current_Domain` and `Note`). |
| [`eidr_core.altidtool_io.parse_edit_line`](#parse_edit_line) | function | Parses one AltIDTool edit-file line into an addition, a removal, or None for a blank or comment line. |
| [`eidr_core.altidtool_io.parse_line`](#parse_line) | function | Parses one 3-, 4- or 5-column AltIDTool addition line back into an AltIdRow. |
| [`eidr_core.altidtool_io.value_uri_problem`](#value_uri_problem) | function | The value checks of eidr-wikidata's `validate_alt_id`, extracted 2026-11-28 and verbatim in its order: empty, internal whitespace, a character not allowed unescaped in a URI (braces, square brackets, pipe, backslash, caret, backtick, angle brackets), entity-reference syntax (`Entity[`). |
| [`eidr_core.altidtool_io.write_actions`](#write_actions) | function | Writes the header and one row per action through `format_action`. |
| [`eidr_core.altidtool_io.write_lines`](#write_lines) | function | Writes rows to `path` as an AltIDTool input file (UTF-8, LF line endings, no header) and returns the count. |
| [`eidr_core.altidtool_io.AltIdAction`](#altidaction-class) | class | One edit of one record's Alt IDs, as a row of the actions dialect (altidtool-format v1.7). |
| [`eidr_core.altidtool_io.AltIdRemoval`](#altidremoval-class) | class | Represents one AltIDTool removal line, as returned by `parse_edit_line`. |
| [`eidr_core.altidtool_io.AltIdRow`](#altidrow-class) | class | Holds one AltIDTool addition line as a NamedTuple in column order. |
| [`eidr_core.altidtool_io.ACTION_COLUMNS`](#action_columns-constant) | constant | the canonical header of the actions dialect, in order: `Action`, `Content_ID`, `Id_Type`, `Value`, `Current_Domain`, `New_Domain`, `New_Value`, `New_Relation`, `Note` (ruled 2026-12-04; eidr-wikidata's names). |
| [`eidr_core.altidtool_io.ALT_ID_RELATIONS`](#alt_id_relations-constant) | constant | the relations `alternateIDRelationType` allows in the bundled EIDR 2.7.0 `common.xsd`, case-sensitive as the XSD is. |
| [`eidr_core.bmr_io.check_sheet`](#check_sheet) | function | Checks, without writing, whether `subset_rows` or `fill_column` would accept a sheet, and reports its columns. |
| [`eidr_core.bmr_io.count_family`](#count_family) | function | Returns how many numbered groups of a column family a header map carries, as the highest group number. |
| [`eidr_core.bmr_io.expand_family`](#expand_family) | function | Inserts columns so a family reaches `want` groups, writing the new header names on `header_row` (row 3 by default). |
| [`eidr_core.bmr_io.families_for`](#families_for) | function | Returns one template's column families, optionally narrowing which columns new groups add. |
| [`eidr_core.bmr_io.family_layout`](#family_layout) | function | Maps a repeating family's headers to `{group number: {member: header}}`, keeping the sheet's own group numbers. |
| [`eidr_core.bmr_io.fill_cells`](#fill_cells) | function | Python-tools' P1 for the Python BMR tool (0.97.0), which writes Assigned EIDR ID and Registration Errors & Notes on every data tab of a workbook in one pass (R-OUT-1, R-SHEET-5). |
| [`eidr_core.bmr_io.fill_column`](#fill_column) | function | Copies a BMR workbook and writes values into one column of one sheet, keyed by absolute sheet row number. |
| [`eidr_core.bmr_io.fix_shared_strings`](#fix_shared_strings) | function | Converts inline-string cells in every worksheet of an `.xlsx` to shared-string references, rewriting the file in place. |
| [`eidr_core.bmr_io.header_map`](#header_map) | function | Applies the shared header-row policy to a plain row of values, returning `{1-based column: trimmed header}`. |
| [`eidr_core.bmr_io.index_rows`](#index_rows) | function | Indexes sheet rows by Row ID so `resolve_parent` and `parent_chain` can look parents up. |
| [`eidr_core.bmr_io.max_counts`](#max_counts) | function | Returns the highest group number each family needs across mapped rows, keyed by family primary. |
| [`eidr_core.bmr_io.open_sheet`](#open_sheet) | function | Opens one BMR sheet for streaming reads, yielding the header map and a lazy iterator of numbered row dicts. |
| [`eidr_core.bmr_io.pad_groups`](#pad_groups) | function | Flattens one family's values to exactly `count` groups of `width` cells, padding missing groups with `fill`. |
| [`eidr_core.bmr_io.parent_chain`](#parent_chain) | function | Walks a row's parent references within the sheet, nearest parent first, returning one `ParentRef` per step. |
| [`eidr_core.bmr_io.read_column`](#read_column) | function | Python-tools' P2 (0.97.0): R-RESOLVE-3 must tell a 19-digit token typed as text from one Excel stored as a number (which has lost digits), and a value alone does not say which. |
| [`eidr_core.bmr_io.read_headers`](#read_headers) | function | Returns the header map `{1-based column: header}` of an open worksheet, using the shared `header_map` policy. |
| [`eidr_core.bmr_io.read_sheet`](#read_sheet) | function | Reads one BMR sheet fully into memory as a header map plus one `{header: value}` dict per data row. |
| [`eidr_core.bmr_io.required_headers`](#required_headers) | function | Returns the shipped headers whose absence makes a sheet not that template's data sheet: sheet mechanics plus required, never-inherited columns. |
| [`eidr_core.bmr_io.resolve_parent`](#resolve_parent) | function | Resolves one child row's `Parent EIDR/Row ID` cell, which holds an EIDR ID or a Row ID, into a `ParentRef`. |
| [`eidr_core.bmr_io.rightmost_in`](#rightmost_in) | function | Returns the rightmost column whose header is a family member name, bare or followed by a space. |
| [`eidr_core.bmr_io.subset_rows`](#subset_rows) | function | Copies a BMR workbook, keeping the header rows and only the chosen data rows of one sheet, in source order. |
| [`eidr_core.bmr_io.template_for_creation_type`](#template_for_creation_type) | function | Returns the Template-22 template key a creation type routes to, from the one shared routing table. |
| [`eidr_core.bmr_io.transplant`](#transplant) | function | Replaces the worksheet XML and shared strings in one `.xlsx` with another file's, keeping all its other parts. |
| [`eidr_core.bmr_io.write_sheet`](#write_sheet) | function | Writes mapped rows onto a copy of one Template-22 sheet, expanding column families, and reports what it could not place. |
| [`eidr_core.bmr_io.Family`](#family-class) | class | Describes one repeating column family on a Template-22 sheet: its primary, group-1 and new-group columns. |
| [`eidr_core.bmr_io.FillReport`](#fillreport-class) | class | Reports what `fill_column` wrote and what it found about the sheet's columns. |
| [`eidr_core.bmr_io.ParentRef`](#parentref-class) | class | Holds the outcome of resolving one `Parent EIDR/Row ID` cell; `bool(ref)` is True only when an EIDR ID was found. |
| [`eidr_core.bmr_io.RepeatPlan`](#repeatplan-class) | class | Accumulates union-max repeat-group counts across a set of records, with optional per-family minimums. |
| [`eidr_core.bmr_io.SheetCheck`](#sheetcheck-class) | class | Reports what `check_sheet` learned about a sheet's columns, without anything being written. |
| [`eidr_core.bmr_io.SubsetReport`](#subsetreport-class) | class | Reports what `subset_rows` wrote and what it found about the sheet's columns. |
| [`eidr_core.bmr_io.Template`](#template-class) | class | Describes one Template-22 content workbook: key, file name, data tab, column families and shipped header row. |
| [`eidr_core.bmr_io.TemplateMismatch`](#templatemismatch-class) | class | Signals that a sheet is not, or is no longer, a conforming Template-22 data sheet. |
| [`eidr_core.bmr_io.WriteReport`](#writereport-class) | class | Reports what `write_sheet` did, including what it could not place. |
| [`eidr_core.bmr_io.ASSIGNED_ID_COLUMN`](#assigned_id_column-constant) | constant | Header of the column holding a row's registered EIDR ID. |
| [`eidr_core.bmr_io.CREATION_TYPES`](#creation_types-constant) | constant | The schema's ten creation types without the `Create` prefix: Basic, Series, Season, Episode, Edit, Clip, Manifestation, Compilation, Interactive, Composite. |
| [`eidr_core.bmr_io.DATA_START`](#data_start-constant) | constant | 1-based first data row of every Template-22 sheet (rows 1-2 are the banner, row 3 the headers). |
| [`eidr_core.bmr_io.HEADER_ROW`](#header_row-constant) | constant | 1-based row carrying the column headers on every Template-22 sheet. |
| [`eidr_core.bmr_io.PARENT_COLUMN`](#parent_column-constant) | constant | Header of the parent reference column, which holds EITHER the parent's EIDR ID or the parent row's `Unique Row ID`. |
| [`eidr_core.bmr_io.ROW_ID_COLUMN`](#row_id_column-constant) | constant | Header of each row's own ID, the key `index_rows` indexes on and the column parent references name. |
| [`eidr_core.bmr_io.SCHEMA_MAX`](#schema_max-constant) | constant | Registry maximum group count per family, from the schema's `maxOccurs` (`common.xsd`; Alternate No. |
| [`eidr_core.bmr_io.SHEET_TO_TEMPLATE`](#sheet_to_template-constant) | constant | Data tab name to `TEMPLATES` key: `"Episodics"` to `episodic`, `"Stand-Alone Works"` to `non_episodic`, `"Edits"` to `edit`, `"Clips"` to `clip`, `"Manifestations"` to `manifestation`, `"Compilations"` to `compilation`. |
| [`eidr_core.bmr_io.TEMPLATES`](#templates-constant) | constant | The six Template-22 content templates as `Template` values, keyed `episodic`, `non_episodic`, `edit`, `clip`, `manifestation` and `compilation`. |
| [`eidr_core.bmr_map.administrators_of`](#administrators_of) | function | Finds Registrant and Metadata Authority where this record carries them. |
| [`eidr_core.bmr_map.creation_type_from_row`](#creation_type_from_row) | function | Decides the creation type a row describes. |
| [`eidr_core.bmr_map.header_base`](#header_base) | function | Strips the group number from a family column header, so template columns compare with `PRODUCED_BASES`. |
| [`eidr_core.bmr_map.record_from_row`](#record_from_row) | function | Builds the self-defined record a row describes. |
| [`eidr_core.bmr_map.record_from_xml`](#record_from_xml) | function | Builds the standard record (the shape XML_to_JSON builds from the mirror, which `row_from_record` takes) from registry XML, on the standard library's ElementTree, so `bmr_map` stays vendorable. |
| [`eidr_core.bmr_map.record_to_xml`](#record_to_xml) | function | Writes a standard record back to registry XML, through `mddf_json.json_to_xml`, so element order is the schema's by construction. |
| [`eidr_core.bmr_map.row_from_blocks`](#row_from_blocks) | function | Maps one record's blocks to one row under the documented defaults: the sheet Domain is an Alt ID's Domain, else its Type; `IMDB` to `IMDb` on the Abstraction templates, the only ones with that column, and to an `Alt ID N` group with Domain `IMDB` on Edit, Manifestation and Clip (until the 2026-12-13 fix it went to the missing `IMDb` column there and `write_sheet` dropped it); `ISAN` to `ISAN` (to `V-ISAN` on Clip), the rest to `Alt ID N` uncapped; `ResourceName` entry 0 is the main title and an alternate is never promoted into `Title` (0.75.0; alternates from `AlternateResourceName`, or ResourceName entries 1..n in the older one-list shape); Metadata Authority to the Party ID column only; credits from DisplayName, then Name, then value; episodic parent from EpisodeInfo over SeasonInfo over SeriesInfo; Manifestation `Digital` XML to `Operator's Notes` as one line; `Language Mode N` only from the template's own language family (Original Language on Abstraction templates, Version Language on Edit and Manifestation, none on Clip; 0.51.0). |
| [`eidr_core.bmr_map.row_from_record`](#row_from_record) | function | Maps a whole record with the documented defaults: exactly what XML_to_JSON's `--sheet-out` did per record, minus the `Unique Row ID` column and the echo of an unconvertible row, which stay with the caller. |
| [`eidr_core.bmr_map.select_blocks`](#select_blocks) | function | Picks the blocks a sheet is built from: `SelfDefinedMetadata`, so values the record does not define itself stay empty on the sheet. |
| [`eidr_core.bmr_map.RecordXmlError`](#recordxmlerror-class) | class | The error `record_to_xml` raises when the record holds a field it has no element for, or no block to write. |
| [`eidr_core.bmr_map.NEVER_PRODUCED`](#never_produced-constant) | constant | the template columns this module never writes, each for a stated reason: `Unique Row ID` (the caller's), `Assigned EIDR ID` and `Registration Errors & Notes` (the registry's and the reviewer's), `Metadata Authority` (the display name; only the Party ID column is written), `Operator's Notes` (written on Manifestation only). |
| [`eidr_core.bmr_map.PRODUCED_BASES`](#produced_bases-constant) | constant | per supported template, every header base the mapper can write (derived from a record that takes every branch and pinned by a test, together with the rule that every stock template column is here or in `NEVER_PRODUCED`). |
| [`eidr_core.bmr_map.SUPPORTED_TEMPLATES`](#supported_templates-constant) | constant | the template keys `row_from_blocks` writes; Compilation has a sheet but is refused. |
| [`eidr_core.bmr_rows.cap_credits`](#cap_credits) | function | Cuts credits for a BMR row (operator, 2026-10-18; the EIDR API takes at most 4 actors). |
| [`eidr_core.bmr_rows.chunk_rows`](#chunk_rows) | function | Splits rows into files of at most `limit` rows. |
| [`eidr_core.bmr_rows.join_notes`](#join_notes) | function | Joins the parts with `" \| "`, a `SWAPPED:` note moved first, because BMR-Review's control parses the opening of the cell. |
| [`eidr_core.bmr_rows.number_families`](#number_families) | function | Expands each family list to `"<Member> <n>"` columns and omits empty members, so the writer neither writes empty strings nor counts them toward the width. |
| [`eidr_core.bmr_rows.original_languages`](#original_languages) | function | Builds the Original Language family under the operator's 2026-10-17 ruling: the stated languages, de-duplicated, or `und` when none is known; mode Visual for a silent work, Audio otherwise; `zxx` only with `no_language_material`. |
| [`eidr_core.bmr_rows.registrant_party`](#registrant_party) | function | Returns the member party, or `EIDR_CATALOG_PARTY` for a non-member source such as Wikidata (operator, 2026-10-17). |
| [`eidr_core.bmr_rows.registry_ids_cell`](#registry_ids_cell) | function | De-duplicates, sorts and joins the IDs with `" \| "` (R1), so the cell does not change with query order. |
| [`eidr_core.bmr_rows.title_language`](#title_language) | function | Returns the stated language, `und` for a title without one, and nothing when there is no title. |
| [`eidr_core.bmr_rows.BMR_MAX_ACTORS`](#bmr_max_actors-constant) | constant | actors on a BMR row (the EIDR API's limit). |
| [`eidr_core.bmr_rows.BMR_MAX_DIRECTORS`](#bmr_max_directors-constant) | constant | directors on a BMR row. |
| [`eidr_core.bmr_rows.BMR_ROW_LIMIT`](#bmr_row_limit-constant) | constant | rows per file: the safe guideline for wide rows against the BMR tool's memory errors (operator, 2026-10-17); a default-template sheet can go to about 25,000. |
| [`eidr_core.bmr_rows.EIDR_CATALOG_PARTY`](#eidr_catalog_party-constant) | constant | the EIDR Catalog party, the Registrant for records from a source that is not an EIDR member. |
| [`eidr_core.bmr_rows.IMDB_PARTY`](#imdb_party-constant) | constant | IMDb's Party ID (IMDb is an EIDR member), the Registrant for IMDb-sourced records. |
| [`eidr_core.bmr_rows.NOTE_SEPARATOR`](#note_separator-constant) | constant | the one separator for Operator's Notes and the Registry EIDR ID(s) cell. |
| [`eidr_core.bmr_rows.REGISTRY_IDS_COLUMN`](#registry_ids_column-constant) | constant | R1's column of the EIDR records that carry the source ID. |
| [`eidr_core.bmr_rows.SOURCE_ASSERTED_COLUMN`](#source_asserted_column-constant) | constant | R1's column of the EIDR ID the source itself asserts (Wikidata P2704; empty for IMDb). |
| [`eidr_core.bmr_rows.UNCONFIRMED_ID_COLUMNS`](#unconfirmed_id_columns-constant) | constant | both R1 columns, in order, for `write_sheet`'s `extra_columns`. |
| [`eidr_core.bulk_registration.combine_ids`](#combine_ids) | function | Applies section 4a of `specs/bulk-registration.md` (operator, 2026-12-30): the source's own IDs of one row, the master row, are `IsSameAs`, one in each own domain; every other row's are `Duplicate`; and the rows' other Alt IDs are carried over with their relation. |
| [`eidr_core.bulk_registration.internal_duplicates`](#internal_duplicates) | function | Finds the rows of a set that may be one work (section 4): the same number under one parent, the same title with no differing date, or the same identity Alt ID. |
| [`eidr_core.bulk_registration.last_match_of`](#last_match_of) | function | Reads what the last Match named from the Assigned and Notes cells: `NO MATCH` gives an empty list, an EIDR ID that ID, `Candidates Found` every ID in the candidate line. |
| [`eidr_core.bulk_registration.resemblance`](#resemblance) | function | The comparison of section 4 on one pair. |
| [`eidr_core.bulk_registration.route`](#route) | function | Puts every row of a set on its route by `specs/bulk-registration.md`. |
| [`eidr_core.bulk_registration.write_workbooks`](#write_workbooks) | function | Writes the rows on `MATCH`, `CHECK` and `FORCED`, one route, level and template to a workbook, with the Assigned and Notes cells empty and each child's Parent cell holding its parent's EIDR ID. |
| [`eidr_core.bulk_registration.CombinedIds`](#combinedids-class) | class | The answer of `combine_ids`. |
| [`eidr_core.bulk_registration.DuplicateGroup`](#duplicategroup-class) | class | Rows of a set that may be one work. |
| [`eidr_core.bulk_registration.Judgement`](#judgement-class) | class | What Match, the audit and, where it held the row, a person concluded about one row. |
| [`eidr_core.bulk_registration.Plan`](#plan-class) | class | The answer of `route`. |
| [`eidr_core.bulk_registration.RegistryReader`](#registryreader-class) | class | The protocol `route` reads the registry through; you supply an object with these three methods, and a test supplies a fake. |
| [`eidr_core.bulk_registration.RoutedRow`](#routedrow-class) | class | One row's route. |
| [`eidr_core.bulk_registration.SourceId`](#sourceid-class) | class | One Alt ID of a row or a record, in a sheet's three columns. |
| [`eidr_core.bulk_registration.Workbook`](#workbook-class) | class | One workbook `write_workbooks` wrote. |
| [`eidr_core.bulk_registration.CHECK`](#check-constant) | constant | route: judged missing, and the final sheet needs its read-only Match. |
| [`eidr_core.bulk_registration.DEFERRED`](#deferred-constant) | constant | route: held, for the reason given. |
| [`eidr_core.bulk_registration.DONE`](#done-constant) | constant | route: it has its EIDR ID. |
| [`eidr_core.bulk_registration.DUPLICATE`](#duplicate-constant) | constant | route: settled as the same work as another row, which takes its IDs. |
| [`eidr_core.bulk_registration.FORCED`](#forced-constant) | constant | route: may be sent with forced accept. |
| [`eidr_core.bulk_registration.KNOWN_CHILD_PREFIX`](#known_child_prefix-constant) | constant | how the Unique Row ID begins of a row that only lists a registry child. |
| [`eidr_core.bulk_registration.MATCH`](#match-constant) | constant | route: ask the registry, then have the answer judged. |
| [`eidr_core.bulk_registration.MATCHED`](#matched-constant) | constant | verdict: the row is the record named. |
| [`eidr_core.bulk_registration.MISSING`](#missing-constant) | constant | verdict: the work is confirmed not to be in the registry. |
| [`eidr_core.bulk_registration.ROUTE_PROPERTY`](#route_property-constant) | constant | the document property that lets BMRTool run a workbook with forced accept (R-CREATE-12). |
| [`eidr_core.bulk_registration.ROUTES`](#routes-constant) | constant | every route, in working order. |
| [`eidr_core.bulk_registration.SPEC_VERSION`](#spec_version-constant) | constant | the version of `specs/bulk-registration.md` this module implements. |
| [`eidr_core.bulk_registration.UNDECIDED`](#undecided-constant) | constant | verdict: the candidates are not decided yet. |
| [`eidr_core.bulk_registration.WAITING`](#waiting-constant) | constant | route: its parent has no EIDR ID yet. |
| [`eidr_core.codes.country_list`](#country_list) | function | Normalises each code (`normalize_country_code`), drops blanks and repeats in order, and keeps `XX` only when it is the only code (register R1); no codes gives `["XX"]`. |
| [`eidr_core.codes.normalize_country_code`](#normalize_country_code) | function | Returns the EIDR form of one country code, rewriting a dissolved or renamed country's alpha-2 code to alpha-4. |
| [`eidr_core.codes.OBSOLETE_ALPHA2_TO_ALPHA4`](#obsolete_alpha2_to_alpha4-constant) | constant | The crosswalk from former ISO 3166-1 alpha-2 codes of dissolved or renamed countries to their ISO 3166-3 alpha-4 codes: SU to SUHH, YU to YUCS, CS to CSHH (Czechoslovakia, not Serbia and Montenegro's CSXX), DD to DDDE, BU to BUMM. |
| [`eidr_core.codes.UNKNOWN_COUNTRY`](#unknown_country-constant) | constant | the code for "country unknown"; only valid alone. |
| [`eidr_core.compare.alt_source`](#alt_source) | function | Returns the namespace key under which an Alt ID's value is compared: its casefolded domain, else its casefolded type. |
| [`eidr_core.compare.cmp_actors`](#cmp_actors) | function | Compares actors lists by greedy one-to-one name alignment; quality is matched strength over the smaller list's size. |
| [`eidr_core.compare.cmp_alt_ids`](#cmp_alt_ids) | function | Compares third-party identifiers per namespace: a shared value is identity evidence; disagreeing values in a shared namespace are a conflict. |
| [`eidr_core.compare.cmp_assoc_orgs`](#cmp_assoc_orgs) | function | Matches associated organisations one-to-one, by equal party ID (1.0) or fuzzy normalised name, then scores proportionally. |
| [`eidr_core.compare.cmp_countries`](#cmp_countries) | function | Compares country-of-origin codes as exact matches after `norm_country`, so SU and SUHH count as one country. |
| [`eidr_core.compare.cmp_directors`](#cmp_directors) | function | Compares directors lists by greedy one-to-one name alignment; quality is matched strength over the smaller list's size. |
| [`eidr_core.compare.cmp_distribution_number`](#cmp_distribution_number) | function | Compares episode distribution numbers by `same_number` (trimmed, case folded, leading zeros dropped, and with `/` or `-` the sub-numbers in any order; compare-spec 2.31.0), with half credit for a likely renumbering. |
| [`eidr_core.compare.cmp_end_date`](#cmp_end_date) | function | Compares series or season end dates at year precision with an exponential half-life decay. |
| [`eidr_core.compare.cmp_house_sequence`](#cmp_house_sequence) | function | Compares house sequence numbers as exact tokens after stripping whitespace and leading zeros, so `0415` equals `415`. |
| [`eidr_core.compare.cmp_length`](#cmp_length) | function | Compares durations leniently, taking the better of an absolute and a relative credit. |
| [`eidr_core.compare.cmp_original_language`](#cmp_original_language) | function | Compares original-language codes as exact matches on the primary subtag after `norm_lang`, so `en-US` equals `en`. |
| [`eidr_core.compare.cmp_release_date`](#cmp_release_date) | function | Scores two release dates by precision, comparing full dates by day distance and anything coarser by year gap. |
| [`eidr_core.compare.cmp_sequence_number`](#cmp_sequence_number) | function | Compares season sequence numbers as exact tokens after stripping whitespace and leading zeros, so `05` equals `5`. |
| [`eidr_core.compare.cmp_time_slot`](#cmp_time_slot) | function | Compares episode time slots as exact strings after stripping surrounding whitespace. |
| [`eidr_core.compare.cmp_titles`](#cmp_titles) | function | Compares two records' title lists with part and segment rules, greedy one-to-one alignment, and diminishing credit for extra matches. |
| [`eidr_core.compare.cmp_version_language`](#cmp_version_language) | function | Compares version-language codes as exact matches on the primary subtag after `norm_lang`, so `fr-CA` equals `fr`. |
| [`eidr_core.compare.date_profile`](#date_profile) | function | Returns the date-comparison profile for a pair: the shared creation type's `DATE_PROFILES` entry, else the `Basic` entry. |
| [`eidr_core.compare.fuzzy`](#fuzzy) | function | Returns the composed similarity of two normalised strings, the raw value the person, organisation and title comparators build on. |
| [`eidr_core.compare.number_parts`](#number_parts) | function | Splits a Distribution Number at `/` or `-` (spaces around the separator ignored), trims, case folds and drops leading zeros from each piece (`'0'` stays `'0'`), discards empty pieces and sorts the rest. |
| [`eidr_core.compare.same_number`](#same_number) | function | Tells whether two Distribution Numbers are the same number: `16a` = `16A`, `005` = `5`, `1-2` = `1/2`, `101/102` = `102 / 101` = `101-102`, and `101/102` != `101` (a different set of sub-numbers, never a subset match). |
| [`eidr_core.compare.set_params`](#set_params) | function | Registers the process-wide object from which every comparator reads its tuning constants (`NL_MODIFIER`, `NAME_MATCH_MIN`, `DATE_*`, `DUR_*`, ...). |
| [`eidr_core.compare.validate_date_profile`](#validate_date_profile) | function | Checks a date profile for authoring defects and returns them as messages rather than raising them. |
| [`eidr_core.compare.FieldResult`](#fieldresult-class) | class | Holds one comparator's result for one field: quality, readable detail, Alt-ID conflict count and optional metadata. |
| [`eidr_core.compare.COMPARATORS`](#comparators-constant) | constant | Maps each engine field name to its comparator for the 14 weighted fields; every function takes `(submitted, candidate)` and returns a `FieldResult`. |
| [`eidr_core.compare.DATE_PROFILE_DEFAULT`](#date_profile_default-constant) | constant | The `DATE_PROFILES` key `date_profile` uses when the two creation types differ, a type is missing, or a type has no profile of its own. |
| [`eidr_core.compare.nonlinear.accumulate`](#accumulate) | function | Returns the best quality plus a capped, diminishing bonus q_k * r^(k-1) for each further match k. |
| [`eidr_core.compare.spec.load_spec`](#load_spec) | function | Loads compare-spec.json and returns its constants as a `{NAME: value}` dict with Python container semantics restored. |
| [`eidr_core.compare.spec.spec_path`](#spec_path) | function | Returns the path of the packaged compare-spec.json, located through importlib.resources rather than a source-tree path. |
| [`eidr_core.compare.states.band`](#band) | function | Bands one quality into a UI state: identical from `identical_at`, similar from `similar_at`, else mismatch or neutral. |
| [`eidr_core.compare.states.field_item_states`](#field_item_states) | function | Builds the payload's per-item states (S-41): one comparison state per list item, aligned with the candidate's record view, keyed by UI field-manifest keys. |
| [`eidr_core.compare.states.field_not_counted`](#field_not_counted) | function | Lists fields that have a real quality but were not counted in the score, naming the affected side. |
| [`eidr_core.compare.states.field_states`](#field_states) | function | Builds the payload's `field_states` and `field_qualities` maps from an engine rationale, keyed by UI field-manifest keys. |
| [`eidr_core.compare.states.ui_field_key`](#ui_field_key) | function | Maps an engine field name to its De-Dupe UI field-manifest key, such as `title` to `titles`. |
| [`eidr_core.compare.titles.date_tokens`](#date_tokens) | function | Finds the dates in a title (0.77.0, BMR-Review's handoff of 2026-11-23): `d/m/y`, `d.m.y` and `d-m-y` with the same separator twice and a two- or four-digit year, `y-m-d`, and `m/d` after an English weekday (`Mon, 6/16`, removed with its weekday). |
| [`eidr_core.compare.titles.dates_ambiguous`](#dates_ambiguous) | function | True when any pair of titles (not only the best pair) has a date on exactly one side and the rest agrees (`title_similarity` with the Episode rules at least 0.85): the undated title may be any day's broadcast, so, like a one-sided part number, the pair should not reach Accept on the title. |
| [`eidr_core.compare.titles.is_internal`](#is_internal) | function | Returns True for a title with text whose class is `Internal` (case-insensitive, stripped) and that is not also system-generated. |
| [`eidr_core.compare.titles.parse_part`](#parse_part) | function | Parses a part number out of a title and returns the normalised base title with the part as an integer. |
| [`eidr_core.compare.titles.parts_ambiguous`](#parts_ambiguous) | function | Returns True when any title pair has a part number on exactly one side and the bases agree. |
| [`eidr_core.compare.titles.parts_conflict`](#parts_conflict) | function | Returns True when titles carry a distinguishing part signal: one base, different part numbers, or numbered against bare. |
| [`eidr_core.compare.titles.segments`](#segments) | function | Splits a compound title on `/` or `;` into normalised segments; returns None for a single-segment title. |
| [`eidr_core.compare.titles.select_titles`](#select_titles) | function | Chooses which titles to compare: the real ones if any exist, otherwise every title with text, flagged as fallback. |
| [`eidr_core.compare.titles.title_similarity`](#title_similarity) | function | Returns the similarity of two raw titles in [0, 1], applying part-number and segment rules before plain fuzzy matching. |
| [`eidr_core.compare.titles.COMBINATION_DIFFERS_QUALITY`](#combination_differs_quality-constant) | constant | Similarity `title_similarity(..., episodic=True)` returns when two compound titles are different segment combinations, or when an undelimited title does not hold every segment of a delimited one. |
| [`eidr_core.compare.titles.PART_AMBIGUOUS_QUALITY`](#part_ambiguous_quality-constant) | constant | Similarity `title_similarity(..., episodic=True)` returns when only one title carries a part number and the bases agree (>= 0.85), so the title alone cannot carry a pair to Accept. |
| [`eidr_core.confirmed_pairs.ddl`](#ddl) | function | Returns the one reference schema, portable across PostgreSQL, DuckDB and SQLite: TEXT and INTEGER columns, CHECK constraints on the vocabularies, times as fixed-width ISO-8601 UTC text, indexes on (source, source_id) and eidr_id, and a unique index on `ends_event` so the database refuses a second ending of one verdict. |
| [`eidr_core.confirmed_pairs.end_pairs`](#end_pairs) | function | Appends an ending row for every verdict in force on each key, without a replacement verdict: for a pair contradicted, merged, aliased or withdrawn. |
| [`eidr_core.confirmed_pairs.ensure_table`](#ensure_table) | function | Runs `ddl(table)` statement by statement (SQLite executes one at a time). |
| [`eidr_core.confirmed_pairs.ever_rejected`](#ever_rejected) | function | Answers "was it ever rejected" from the full history, including rejections a later confirmation superseded. |
| [`eidr_core.confirmed_pairs.follow_aliases`](#follow_aliases) | function | Resolves the stored EIDR IDs through `lookup.resolve_aliases` in one call and pairs each record with where its ID points now. |
| [`eidr_core.confirmed_pairs.history`](#history) | function | Reads the whole history: verdict rows joined to their ending rows (`ended_at`, `end_reason`, `end_run`). |
| [`eidr_core.confirmed_pairs.in_force`](#in_force) | function | The as-of query. |
| [`eidr_core.confirmed_pairs.is_confirmed`](#is_confirmed) | function | Answers "is this pair confirmed now" (or as of `at`). |
| [`eidr_core.confirmed_pairs.is_rejected`](#is_rejected) | function | The re-match gate for a reviewer's "not this record": True while the rejection holds; a later confirmation supersedes it and the answer becomes False. |
| [`eidr_core.confirmed_pairs.pairs_from_verdicts`](#pairs_from_verdicts) | function | Turns C4 verdicts into pair records. |
| [`eidr_core.confirmed_pairs.record`](#record) | function | Appends verdicts, in one transaction. |
| [`eidr_core.confirmed_pairs.PairRecord`](#pairrecord-class) | class | The one record type both consumers write and read. |
| [`eidr_core.confirmed_pairs.WriteResult`](#writeresult-class) | class | What one `record` or `end_pairs` call changed; also what `on_write` receives. |
| [`eidr_core.confirmed_pairs.DECIDERS`](#deciders-constant) | constant | who decided a verdict or an ending; `import` is for rows seeded from a list that kept no per-pair authority. |
| [`eidr_core.confirmed_pairs.DEFAULT_TABLE`](#default_table-constant) | constant | the table name every helper uses unless given `table=`. |
| [`eidr_core.confirmed_pairs.END_REASONS`](#end_reasons-constant) | constant | why a verdict stopped holding. |
| [`eidr_core.confirmed_pairs.VERDICTS`](#verdicts-constant) | constant | Reads TMDb credentials in eidr-dq's order: either environment variable wins; otherwise `bearer_token` and `api_key` from the `tmdb` section (the portfolio skeleton's block, `"tmdb": {"bearer_token": "..."}`). |
| [`eidr_core.db_schemas.assert_tables`](#assert_tables) | function | Checks that every table and column a consumer declares exists in the packaged schema contract. |
| [`eidr_core.db_schemas.contract_version`](#contract_version) | function | Returns the version string of a database's packaged schema contract. |
| [`eidr_core.db_schemas.excluded_tables`](#excluded_tables) | function | Returns the tables a database's contract deliberately does not cover, the operator's scratch tables (since 0.96.0). |
| [`eidr_core.db_schemas.load_manifest`](#load_manifest) | function | Loads and returns a database's packaged schema manifest as a dict. |
| [`eidr_core.db_schemas.table_columns`](#table_columns) | function | Returns the column names of one table as listed in the packaged contract. |
| [`eidr_core.db_schemas.DATABASES`](#databases-constant) | constant | The five database names that have a packaged contract. |
| [`eidr_core.dictionary.changes`](#changes) | function | Returns the dictionary's Changes entries, newest first, optionally only those after a version. |
| [`eidr_core.dictionary.lookup`](#lookup) | function | Returns the dictionary entry for a name, or the section for a module path. |
| [`eidr_core.dictionary.text`](#text) | function | Reads the dictionary shipped inside the installed package. |
| [`eidr_core.external.call_with_failover`](#call_with_failover) | function | Runs one request across an ordered endpoint chain, retrying, backing off, honouring Retry-After and failing over per your verdicts. |
| [`eidr_core.external.classify_sparql_error`](#classify_sparql_error) | function | Classifies a SPARQL exception into a failover verdict by matching its message text in a fixed order. |
| [`eidr_core.external.endpoint_chain`](#endpoint_chain) | function | Builds the ordered, de-duplicated endpoint list for `call_with_failover`: primary first, then fallbacks. |
| [`eidr_core.external.DictFactCache`](#dictfactcache-class) | class | Keeps fact entries in a plain in-memory dict, with no expiry and no persistence. |
| [`eidr_core.external.FactCache`](#factcache-class) | class | Defines the two-method cache interface that source clients and crosswalks take instead of a database connection. |
| [`eidr_core.external.JsonFactCache`](#jsonfactcache-class) | class | Persists fact entries in one JSON file, with an optional single expiry time and atomic whole-file writes. |
| [`eidr_core.external.NullFactCache`](#nullfactcache-class) | class | Implements `FactCache` by storing nothing and returning nothing, so every lookup becomes a fetch. |
| [`eidr_core.external.RequestPacer`](#requestpacer-class) | class | Paces requests: one at a time by default, 0.3 s apart, and 5 s after any request slower than 1 s (Wikimedia's rules for an unauthenticated client). |
| [`eidr_core.external.Entry`](#entry-constant) | constant | Type alias (`dict[str, Any]` since 0.90.0, a bare `dict` before; annotation only, the dicts themselves are unchanged) for one cached fact dict in the fact-dict contract: key "status" is "found", "not_found" or "error"; key "facts" may hold "runtime_minutes" (list of float), "episode_runtime_minutes" (list of float), "release_date" ("YYYY-MM-DD", earliest known), "release_date_precision" ("day", "month" or "year") and "label" (str); key "error" (str) is present when status is "error". |
| [`eidr_core.external.FATAL`](#fatal-constant) | constant | Verdict string a `classify` returns when no endpoint can help (authentication failure, malformed input): the walk stops at once and `call_with_failover` returns `(None, None, exc)`. |
| [`eidr_core.external.Key`](#key-constant) | constant | Type alias for a cache key: `(source, external_id)`, both strings, for example `("wikidata", "Q42")` as eidr-dq writes them. |
| [`eidr_core.external.NEXT_ENDPOINT`](#next_endpoint-constant) | constant | Verdict string for "this endpoint will not take this request" (for example a stricter SPARQL parser): move to the next endpoint at once, without remembering it, since it may still serve other requests. |
| [`eidr_core.external.OUTAGE`](#outage-constant) | constant | Verdict string for "this endpoint is down for the whole workload": move on at once and add it to `outage_endpoints`, so later calls sharing that set skip it instead of spending their retry budget. |
| [`eidr_core.external.RETRY`](#retry-constant) | constant | Verdict string for a transient failure (429 or 5xx class): retry the same endpoint after backoff (and any Retry-After wait), up to `max_retries` attempts in total. |
| [`eidr_core.external.failover.cooldown_remaining`](#cooldown_remaining) | function | Returns how many seconds remain before an endpoint may be called, according to a `cooldowns` memo. |
| [`eidr_core.external.failover.http_status`](#http_status) | function | Reads the HTTP status an exception carries from its attributes (urllib, requests, botocore, provider exceptions), never from text. |
| [`eidr_core.external.failover.is_bad_query_error`](#is_bad_query_error) | function | Tests whether a SPARQL exception is a query-syntax or bad-request error that retrying will not fix. |
| [`eidr_core.external.failover.is_outage_error`](#is_outage_error) | function | Tests whether an exception's text carries a known Wikidata Query Service outage signature. |
| [`eidr_core.external.failover.retry_after_seconds`](#retry_after_seconds) | function | Returns the Retry-After interval an exception carries, in seconds, from the delta-seconds or HTTP-date form. |
| [`eidr_core.external.failover.DEFAULT_MAX_RETRY_AFTER`](#default_max_retry_after-constant) | constant | Default `max_retry_after`, in seconds (10 minutes): the longest Retry-After or cooldown wait slept inside one call. |
| [`eidr_core.external.failover.DEFAULT_RATE_LIMIT_FLOOR`](#default_rate_limit_floor-constant) | constant | Default `rate_limit_floor`, in seconds: the wait before the next attempt on an endpoint that answered 429 or 503 without a Retry-After value (Wikimedia's "wait at least five seconds" rule, applied to 503 as well). |
| [`eidr_core.external.failover.OUTAGE_SIGNATURES`](#outage_signatures-constant) | constant | Message fragments, matched case-insensitively by `is_outage_error`, meaning a WDQS endpoint is rate-limiting the whole workload (observed verbatim in the 2026-05-09/10 WDQS outages). |
| [`eidr_core.external.failover.RATE_LIMIT_STATUSES`](#rate_limit_statuses-constant) | constant | HTTP statuses (429 Too Many Requests, 503 Service Unavailable) for which `call_with_failover` waits `rate_limit_floor` and records a cooldown when the exception carries no Retry-After value. |
| [`eidr_core.external.failover.TRANSIENT_HTTP_MARKERS`](#transient_http_markers-constant) | constant | Status-code substrings that make `classify_sparql_error` return `RETRY` when found anywhere in an exception's text (tested after the outage and bad-query checks). |
| [`eidr_core.external.failover.TRANSIENT_HTTP_STATUSES`](#transient_http_statuses-constant) | constant | The one status set the TMDb and Wikimedia clients classify against (public since 0.92.0, FCR core-CA-08); `TRANSIENT_HTTP_MARKERS` is the same set as strings for message matching. |
| [`eidr_core.external.failover.WIKIMEDIA_MIN_INTERVAL`](#wikimedia_min_interval-constant) | constant | Seconds between request starts under Wikimedia's 200-requests-a-minute limit; `RequestPacer`'s default `min_interval`. |
| [`eidr_core.external.failover.WIKIMEDIA_SLOW_PAUSE`](#wikimedia_slow_pause-constant) | constant | Seconds to wait after a request that took longer than `WIKIMEDIA_SLOW_REQUEST` (Wikimedia: "please wait 5 seconds"); `RequestPacer`'s default `slow_pause`. |
| [`eidr_core.external.failover.WIKIMEDIA_SLOW_REQUEST`](#wikimedia_slow_request-constant) | constant | A request slower than this many seconds counts as slow and triggers the pause; `RequestPacer`'s default `slow_threshold`. |
| [`eidr_core.external.tmdb.credentials_from_secrets`](#credentials_from_secrets) | function | Reads TMDb credentials in eidr-dq's order: either environment variable wins; otherwise `bearer_token` and `api_key` from the `tmdb` section (the portfolio skeleton's block, `"tmdb": {"bearer_token": "..."}`). |
| [`eidr_core.external.tmdb.tmdb_pacer`](#tmdb_pacer) | function | Builds a `RequestPacer` on the machine-wide TMDb scope: one request in flight across every EIDR program, `min_interval` apart, no slow-request pause (a Wikimedia rule, not TMDb's). |
| [`eidr_core.external.tmdb.TmdbAuthError`](#tmdbautherror-class) | class | Raised by every `TmdbClient` method on HTTP 401 (credentials missing, wrong or revoked), so a caller can switch TMDb off for the run with a clear message instead of reading every id as not found. |
| [`eidr_core.external.tmdb.TmdbClient`](#tmdbclient-class) | class | A read-only TMDb client; `kind` is one of `KINDS`. |
| [`eidr_core.external.tmdb.TmdbCredentials`](#tmdbcredentials-class) | class | Holds TMDb credentials. |
| [`eidr_core.external.tmdb.ALT_ID_DOMAINS`](#alt_id_domains-constant) | constant | the registry Alt ID Kind (Proprietary domain) for a TMDb movie or series id; `find_imdb` uses it. |
| [`eidr_core.external.tmdb.ENV_API_KEY`](#env_api_key-constant) | constant | the environment variable that overrides the secrets for a v3 key (eidr-dq's name). |
| [`eidr_core.external.tmdb.ENV_BEARER_TOKEN`](#env_bearer_token-constant) | constant | the environment variable that overrides the secrets for a v4 token (eidr-dq's name). |
| [`eidr_core.external.tmdb.KINDS`](#kinds-constant) | constant | the `kind` values the client takes. |
| [`eidr_core.external.tmdb.SECRETS_SECTION`](#secrets_section-constant) | constant | the secrets section `credentials_from_secrets` reads, with keys `bearer_token` and `api_key`. |
| [`eidr_core.external.tmdb.TMDB_API`](#tmdb_api-constant) | constant | the v3 API base; `TmdbClient(base_url=)` overrides it. |
| [`eidr_core.external.tmdb.TMDB_MIN_INTERVAL`](#tmdb_min_interval-constant) | constant | seconds between TMDb request starts across the machine: eidr-dq's 300 ms, about two orders of magnitude under TMDb's posted limit. |
| [`eidr_core.external.tmdb.TMDB_SCOPE`](#tmdb_scope-constant) | constant | the machine-wide `RequestPacer` scope every EIDR TMDb client shares, because TMDb counts requests per IP address. |
| [`eidr_core.external.tvmaze.tvmaze_pacer`](#tvmaze_pacer) | function | Builds a `RequestPacer` on the machine-wide TVmaze scope: one request in flight across every EIDR program, at least `min_interval` seconds apart and never under `TVMAZE_MIN_INTERVAL`. |
| [`eidr_core.external.tvmaze.TvmazeBadRequest`](#tvmazebadrequest-class) | class | Raised for HTTP 400: the request itself is wrong, for example an embed name TVmaze does not know. |
| [`eidr_core.external.tvmaze.TvmazeClient`](#tvmazeclient-class) | class | A read-only client for TVmaze's public API that returns raw answers. |
| [`eidr_core.external.tvmaze.TvmazeError`](#tvmazeerror-class) | class | The base class of every failure this client raises. |
| [`eidr_core.external.tvmaze.TvmazeForbidden`](#tvmazeforbidden-class) | class | Raised for HTTP 403: TVmaze refused this client. |
| [`eidr_core.external.tvmaze.TvmazeIncomplete`](#tvmazeincomplete-class) | class | Raised by `show` for a 200 whose `_embedded` lacks a part that was asked for, so a gap is never stored as an empty list. |
| [`eidr_core.external.tvmaze.TvmazeResponse`](#tvmazeresponse-class) | class | One whole answer from the API. |
| [`eidr_core.external.tvmaze.TvmazeUnavailable`](#tvmazeunavailable-class) | class | Raised when a request could not be completed: 429 or a 5xx that outlasted the retries, a timeout, a dropped connection, or a 200 whose body is torn or is not JSON. |
| [`eidr_core.external.tvmaze.OPTIONAL_EMBEDS`](#optional_embeds-constant) | constant | embeds TVmaze sends only when the thing exists, so `show` does not treat their absence as a gap. |
| [`eidr_core.external.tvmaze.TVMAZE_API`](#tvmaze_api-constant) | constant | the API base; `TvmazeClient(base_url=)` overrides it. |
| [`eidr_core.external.tvmaze.TVMAZE_MIN_INTERVAL`](#tvmaze_min_interval-constant) | constant | the shortest interval any pacer on the scope may use, and `tvmaze_pacer`'s default: just under TVmaze's published one request per 0.5 s (BMR-Intake's figure). |
| [`eidr_core.external.tvmaze.TVMAZE_SCOPE`](#tvmaze_scope-constant) | constant | the machine-wide `RequestPacer` scope every EIDR TVmaze client shares, because TVmaze counts requests per IP address. |
| [`eidr_core.external.wikidata.alternate_titles`](#alternate_titles) | function | Aliases then labels, de-duplicated with case and punctuation folded, the primary title excluded; never P2441 (a literal translation is not a title the work is known by). |
| [`eidr_core.external.wikidata.bmr_facts`](#bmr_facts) | function | Reads the entity into BMR fields. |
| [`eidr_core.external.wikidata.claims`](#claims) | function | Reads a property's statements under the package's rank rule; every other reader goes through it. |
| [`eidr_core.external.wikidata.duration_minutes`](#duration_minutes) | function | Approx Length from P2047, stated in minutes, seconds or hours, rounded to whole minutes. |
| [`eidr_core.external.wikidata.duration_seconds`](#duration_seconds) | function | Reads the same P2047 statement as `duration_minutes`, in exact seconds. |
| [`eidr_core.external.wikidata.external_ids`](#external_ids) | function | Reads an external identifier under the OD-43 rule (operator, 2026-10-18): normal and preferred statements are identity; a deprecated statement becomes `Deprecated` only when its P2241 reason says the identifier was retired (no longer resolves, redirects), and is dropped otherwise. |
| [`eidr_core.external.wikidata.imdb_qids`](#imdb_qids) | function | Resolves IMDb IDs to Wikidata items by P345, batched over `SPARQL_CHAIN`; the lowest QID wins a tie; a failed batch is skipped. |
| [`eidr_core.external.wikidata.item_ids`](#item_ids) | function | Reads the items a property names. |
| [`eidr_core.external.wikidata.label`](#label) | function | Reads one label. |
| [`eidr_core.external.wikidata.references`](#references) | function | Says where Wikidata got the value (stated in, imported from), so a caller can tell an IMDb-derived value from an independent one (OD-31). |
| [`eidr_core.external.wikidata.release_date`](#release_date) | function | Picks the Release Date: P577, then P580, then P571; within a property general statements before territory-specific ones, preferred before normal, deprecated never. |
| [`eidr_core.external.wikidata.title`](#title) | function | P1476, else the English label; the language as two letters, `und` when none. |
| [`eidr_core.external.wikidata.ReleaseDate`](#releasedate-class) | class | A picked Release Date and how it was picked. |
| [`eidr_core.external.wikidata.P_CAST_MEMBER`](#p_cast_member-constant) | constant | cast member. |
| [`eidr_core.external.wikidata.P_COUNTRY_OF_ORIGIN`](#p_country_of_origin-constant) | constant | country of origin. |
| [`eidr_core.external.wikidata.P_DEPRECATION_REASON`](#p_deprecation_reason-constant) | constant | reason for deprecated rank (the qualifier OD-43 reads). |
| [`eidr_core.external.wikidata.P_DIRECTOR`](#p_director-constant) | constant | director. |
| [`eidr_core.external.wikidata.P_DURATION`](#p_duration-constant) | constant | duration. |
| [`eidr_core.external.wikidata.P_IMPORTED_FROM`](#p_imported_from-constant) | constant | imported from (a reference). |
| [`eidr_core.external.wikidata.P_INCEPTION`](#p_inception-constant) | constant | inception. |
| [`eidr_core.external.wikidata.P_LANGUAGE_OF_WORK`](#p_language_of_work-constant) | constant | language of work or name (the fallback for P364). |
| [`eidr_core.external.wikidata.P_ORIGINAL_LANGUAGE`](#p_original_language-constant) | constant | original language. |
| [`eidr_core.external.wikidata.P_ORIGINAL_TITLE`](#p_original_title-constant) | constant | title (monolingual). |
| [`eidr_core.external.wikidata.P_PLACE_OF_PUB`](#p_place_of_pub-constant) | constant | place of publication (makes a date territory-specific). |
| [`eidr_core.external.wikidata.P_PRODUCTION_COMPANY`](#p_production_company-constant) | constant | production company. |
| [`eidr_core.external.wikidata.P_PUBLICATION_DATE`](#p_publication_date-constant) | constant | publication date. |
| [`eidr_core.external.wikidata.P_START_TIME`](#p_start_time-constant) | constant | start time. |
| [`eidr_core.external.wikidata.P_STATED_IN`](#p_stated_in-constant) | constant | stated in (a reference). |
| [`eidr_core.external.wikidata.RETIRED_ID_REASONS`](#retired_id_reasons-constant) | constant | the P2241 reasons that mean the identifier was retired, chosen by eidr-wikidata from a survey of 26,561 statements (92% kept). |
| [`eidr_core.external.wikimedia.action_api_json`](#action_api_json) | function | Sends one request under the rules and retries what is transient (maxlag, 429, 5xx, network errors) through `call_with_failover`, which honours `Retry-After` and a maxlag interval; `pacer.back_off` makes the next request wait too, whichever program sends it. |
| [`eidr_core.external.wikimedia.action_api_pacer`](#action_api_pacer) | function | Builds a `RequestPacer` on the machine-wide Action API scope: one request in flight across every EIDR program, 0.3 s apart, 5 s after a request slower than 1 s. |
| [`eidr_core.external.wikimedia.classify_action_api`](#classify_action_api) | function | Retries maxlag, 429, 5xx, network errors and timeouts; stops on anything else (a 400 for a bad request). |
| [`eidr_core.external.wikimedia.classify_sparql_http`](#classify_sparql_http) | function | Classifies a urllib SPARQL failure: the shared outage signatures first, then 429/5xx retry, 400/414 the next endpoint, 401/403 stop, transport failures retry, anything else the shared default. |
| [`eidr_core.external.wikimedia.sparql_pacer`](#sparql_pacer) | function | Builds a `RequestPacer` on the machine-wide SPARQL scope: one request in flight, at least 1 s between starts (QLever's QAC4), no slow pause. |
| [`eidr_core.external.wikimedia.sparql_request`](#sparql_request) | function | Sends one SPARQL request: GET or POST by host (`SPARQL_ENDPOINT_METHODS`), gzip asked for and decoded. |
| [`eidr_core.external.wikimedia.sparql_select`](#sparql_select) | function | Runs one SELECT across the chain, every attempt under the pacer (QLever's one-at-a-time, 1-s rule for every caller), and says which endpoint answered, so a caller can record what QLever served (OD-49 design ask). |
| [`eidr_core.external.wikimedia.user_agent`](#user_agent) | function | Builds the User-Agent AC1 requires; raises ValueError without a program, a version, or a contact that is an email address or a full URL. |
| [`eidr_core.external.wikimedia.MaxLag`](#maxlag-class) | class | A maxlag refusal raised as an error with `retry_after`, so the chassis waits it out instead of taking the refusal for data. |
| [`eidr_core.external.wikimedia.ACTION_API`](#action_api-constant) | constant | the Wikidata Action API. |
| [`eidr_core.external.wikimedia.ACTION_API_SCOPE`](#action_api_scope-constant) | constant | the pacer scope every EIDR Action API client shares (AC9). |
| [`eidr_core.external.wikimedia.GZIP_HEADERS`](#gzip_headers-constant) | constant | the header that asks for gzip (AC4). |
| [`eidr_core.external.wikimedia.MAXLAG_SECONDS`](#maxlag_seconds-constant) | constant | the `maxlag` value for non-interactive requests (AC4). |
| [`eidr_core.external.wikimedia.MIN_429_WAIT_SECONDS`](#min_429_wait_seconds-constant) | constant | the wait after a 429 or 503 with no `Retry-After` (AC3). |
| [`eidr_core.external.wikimedia.QLEVER_WIKIDATA_ENDPOINTS`](#qlever_wikidata_endpoints-constant) | constant | QLever's Wikidata endpoint on both hosts (cleared as a fallback, OD-49; never another QLever dataset, QAC2). |
| [`eidr_core.external.wikimedia.SPARQL_CHAIN`](#sparql_chain-constant) | constant | the SPARQL chain for `call_with_failover`: WDQS, then QLever only when WDQS fails for that request (QAC1). |
| [`eidr_core.external.wikimedia.SPARQL_ENDPOINT_METHODS`](#sparql_endpoint_methods-constant) | constant | the transport per endpoint host: QLever takes GET (it 308-redirects a POST), WDQS POST. |
| [`eidr_core.external.wikimedia.SPARQL_MIN_INTERVAL`](#sparql_min_interval-constant) | constant | seconds between SPARQL request starts, for every caller (QAC4). |
| [`eidr_core.external.wikimedia.SPARQL_PREFIXES`](#sparql_prefixes-constant) | constant | the PREFIX lines to prepend: WDQS predeclares them, QLever does not. |
| [`eidr_core.external.wikimedia.SPARQL_SCOPE`](#sparql_scope-constant) | constant | the machine-wide SPARQL pacer scope every EIDR program shares. |
| [`eidr_core.external.wikimedia.WDQS_ENDPOINT`](#wdqs_endpoint-constant) | constant | the Wikidata Query Service, the one default SPARQL endpoint (AC8; QLever is not cleared). |
| [`eidr_core.helpdesk.default_ledger`](#default_ledger) | function | Resolves the shared ledger's path: the secrets key `HELPDESK_LEDGER`, else the `HELPDESK_LEDGER` environment variable, else `D:\Software\shared\validation_errors.jsonl` on Windows and `~/.eidr/validation_errors.jsonl` elsewhere. |
| [`eidr_core.helpdesk.default_recipients`](#default_recipients) | function | Deprecated in 0.99.0 and removed in the next release: emits a `DeprecationWarning` and returns `mail.recipients(secrets, mail.HELPDESK_TO_KEY)`. |
| [`eidr_core.helpdesk.due_errors`](#due_errors) | function | Picks the errors a digest at `now` would report and groups them by ID. |
| [`eidr_core.helpdesk.main`](#main) | function | The command line, run as `python -m eidr_core.helpdesk`. |
| [`eidr_core.helpdesk.read_ledger`](#read_ledger) | function | Reads the whole ledger under its `<ledger>.lock` and parses each JSON line. |
| [`eidr_core.helpdesk.record_validation_error`](#record_validation_error) | function | Appends one JSON line to the shared ledger, creating the file and its directory as needed. |
| [`eidr_core.helpdesk.render_digest`](#render_digest) | function | Renders the digest body: a two-line header with the count, then per ID its number, the ID, "Reported by" (the sources), "Recorded" (one time, or the count with the first and last UTC times), and the latest full error message indented line by line, never cut. |
| [`eidr_core.helpdesk.send_digest`](#send_digest) | function | Sends ONE aggregate email of the due errors, then records the reported IDs in the state file. |
| [`eidr_core.helpdesk.state_path`](#state_path) | function | Names the digest's default state file for a ledger. |
| [`eidr_core.helpdesk.DueError`](#dueerror-class) | class | Holds one ID's due errors, grouped, as `due_errors` returns them and `render_digest` prints them. |
| [`eidr_core.helpdesk.DEFAULT_SUBJECT`](#default_subject-constant) | constant | the digest's subject, as the operator named the ticket. |
| [`eidr_core.helpdesk.DEFAULT_SUPPRESS_DAYS`](#default_suppress_days-constant) | constant | an ID is reported at most once per this many UTC calendar days (the operator's "not more than once per week"). |
| [`eidr_core.helpdesk.LEDGER_KEY`](#ledger_key-constant) | constant | the secrets key and the environment variable that name the ledger path. |
| [`eidr_core.helpdesk.TO_KEY`](#to_key-constant) | constant | `"HELPDESK_TO"`, the secrets key that names the digest's recipients; kept for callers that already pass it, with `mail.HELPDESK_TO_KEY`'s value, so the two cannot disagree. |
| [`eidr_core.ids.category`](#category) | function | Classifies a DOI into its EIDR ID family by prefix alone. |
| [`eidr_core.ids.check_character`](#check_character) | function | Computes the ISO 7064 Mod 37,36 check character for an EIDR suffix payload. |
| [`eidr_core.ids.fault`](#fault) | function | Returns the reason a Content ID is unsound, or `None` when it is sound. |
| [`eidr_core.ids.find_content_ids`](#find_content_ids) | function | Extracts every EIDR Content ID mentioned in free text, upper-cased and de-duplicated in order of appearance. |
| [`eidr_core.ids.is_valid_eidr_id`](#is_valid_eidr_id) | function | Tests whether a value is a well-formed, checksum-valid EIDR Content ID. |
| [`eidr_core.ids.is_valid_party_id`](#is_valid_party_id) | function | Tests whether a value matches the party DOI pattern `PARTY_ID_RE`. |
| [`eidr_core.ids.is_valid_service_id`](#is_valid_service_id) | function | Tests whether a value matches the service DOI pattern `SERVICE_ID_RE`. |
| [`eidr_core.ids.is_valid_user_id`](#is_valid_user_id) | function | Tests whether a value matches the user DOI pattern `USER_ID_RE`. |
| [`eidr_core.ids.ALPHABET`](#alphabet-constant) | constant | The ISO 7064 Mod 37,36 base-36 alphabet, digits then upper-case letters. |
| [`eidr_core.ids.CONTENT_ID_SEARCH_RE`](#content_id_search_re-constant) | constant | Compiled, case-insensitive, UNANCHORED Content ID shape for searching free text. |
| [`eidr_core.ids.CONTENT_ID_SUFFIX`](#content_id_suffix-constant) | constant | Regex source string (not compiled, case-explicit) for the part after `10.5240/`: five 4-hex groups and the check character. |
| [`eidr_core.ids.EIDR_CONTENT_ID_RE`](#eidr_content_id_re-constant) | constant | Compiled, case-insensitive, ANCHORED Content ID shape: `10.5240/`, five 4-hex groups, one check character. |
| [`eidr_core.ids.PARTY_ID_RE`](#party_id_re-constant) | constant | Compiled, anchored party DOI pattern: `10.5237/` plus `PARTY_ID_SUFFIX`. |
| [`eidr_core.ids.PARTY_ID_SUFFIX`](#party_id_suffix-constant) | constant | Regex source string (not compiled) for the part after `10.5237/`: `XXXX-XXXX` hex in either case, or the literal lower-case `superparty`. |
| [`eidr_core.ids.SERVICE_ID_RE`](#service_id_re-constant) | constant | Compiled, anchored service DOI pattern: `10.5239/` plus `SERVICE_ID_SUFFIX`. |
| [`eidr_core.ids.SERVICE_ID_SUFFIX`](#service_id_suffix-constant) | constant | Regex source string for the part after `10.5239/`: `XXXX-XXXX`, hex, either case, no check character. |
| [`eidr_core.ids.TOMBSTONE_ID`](#tombstone_id-constant) | constant | the content tombstone. |
| [`eidr_core.ids.USER_ID_RE`](#user_id_re-constant) | constant | Compiled, anchored user DOI pattern: `10.5238/` plus `USER_ID_SUFFIX`. |
| [`eidr_core.ids.USER_ID_SUFFIX`](#user_id_suffix-constant) | constant | Regex source string for the username after `10.5238/`: 3 to 32 characters from `0-9 a-z A-Z _ # . |
| [`eidr_core.inheritance.build_full_base`](#build_full_base) | function | Builds a child's full registry-JSON `BaseObjectData` from its self-defined one plus its parent's full one. |
| [`eidr_core.inheritance.build_full_record`](#build_full_record) | function | Builds a child's full record object from its self-defined one and its parent's full record, by the `build_full_base` policy. |
| [`eidr_core.inheritance.has_user_supplied_title`](#has_user_supplied_title) | function | Tells whether a ResourceName value's main title was supplied by the submitter. |
| [`eidr_core.inheritance.is_absent`](#is_absent) | function | Applies the portfolio's emptiness rule, deciding whether a value is absent for inheritance purposes. |
| [`eidr_core.inheritance.provenance`](#provenance) | function | Returns the per-field provenance map `build_full_record` attached to a record. |
| [`eidr_core.inheritance.system_generated_title`](#system_generated_title) | function | Builds the registry's system-generated title for a Season or Episode from the parent's title plus a number or a date. |
| [`eidr_core.inheritance.TitleConstructionError`](#titleconstructionerror-class) | class | Signals that a Season or Episode needed a generated title and the data could not build one. |
| [`eidr_core.inheritance.BUILT_RECORD_ATTRS`](#built_record_attrs-constant) | constant | The record attributes `build_full_record` may assign on the record it returns. |
| [`eidr_core.inheritance.CHILD_TYPES`](#child_types-constant) | constant | The only creation types that inherit at all. |
| [`eidr_core.inheritance.INHERITABLE_FIELDS`](#inheritable_fields-constant) | constant | The 12 canonical `BaseObjectData` fields a child may inherit from its parent's full record. |
| [`eidr_core.inheritance.NEVER_INHERITED`](#never_inherited-constant) | constant | Fields a child never inherits, listed explicitly so none is re-added by mistake. |
| [`eidr_core.inheritance.RECORD_ATTRS`](#record_attrs-constant) | constant | Default map from canonical EIDR field name to record attribute name for `build_full_record`. |
| [`eidr_core.inheritance.TITLE_EXEMPT_TYPES`](#title_exempt_types-constant) | constant | The child types that never inherit the parent's title and get a system-generated one instead. |
| [`eidr_core.inheritance.TITLE_INHERITING_TYPES`](#title_inheriting_types-constant) | constant | The child types that inherit the parent's ResourceName verbatim. |
| [`eidr_core.language_codes.eidr_code`](#eidr_code) | function | `resolve(code).eidr_code`. |
| [`eidr_core.language_codes.eidr_code_map`](#eidr_code_map) | function | The bulk form of `eidr_code`, built once: every string the table holds (EIDR codes, equivalents, canonical codes, deprecated codes) that has a single answer, keyed in lower case. |
| [`eidr_core.language_codes.fingerprint`](#fingerprint) | function | The export's `registry_fingerprint`, a sha256 over the LanguageCode registry rows it was generated from. |
| [`eidr_core.language_codes.generic_code`](#generic_code) | function | The export's `generic_eidr_code`: the EIDR code of the head of the language's group (`zh-cmn`, `zh-yue`, `cmn-Hans` -> `zh`; `ar-EG` -> `ar`; `en-US` -> `en`; `de-CH` -> `de`). |
| [`eidr_core.language_codes.is_eidr_code`](#is_eidr_code) | function | An exact, case-sensitive membership test (`en-US` True, `en-us` False). |
| [`eidr_core.language_codes.iso639_3`](#iso639_3) | function | The export's `iso639_3`: from the primary language subtag of the language's BCP 47 code, a three-letter subtag as it is, a two-letter one through the registry (`en` -> `eng`, `zh-cmn` -> `cmn`, `ar-EG` -> `arz`, `ar-IQ` -> `acm`). |
| [`eidr_core.language_codes.manifest`](#manifest) | function | The export's `manifest.json`: `generated`, `registry_fingerprint`, `generator`, `generator_commit`, `api_version`, `schemes`, `rulings` (the operator rulings the data reflects), `derivations` (how `generic_eidr_code` and `iso639_3` are derived) and `files` (each TSV's `rows` and `sha256`). |
| [`eidr_core.language_codes.resolve`](#resolve) | function | Says what the table holds for the string and why. |
| [`eidr_core.language_codes.LanguageCodesError`](#languagecodeserror-class) | class | A RuntimeError raised on the first lookup (never at import) when the packaged files are missing, are not UTF-8 LF tab-separated text with the expected headers and field counts, or do not match the manifest's sha256 and row counts. |
| [`eidr_core.language_codes.Resolution`](#resolution-class) | class | A frozen dataclass. |
| [`eidr_core.language_codes.STATUSES`](#statuses-constant) | constant | `eidr`: an EIDR code in EIDR's spelling; `case`: differs from its EIDR code only in case (eidr-dq does not report it); `equivalent`: a different code for the same language; `deprecated`: see `candidates` for the successors; `ambiguous`: the schemes disagree, never chosen (skip with a warning); `unknown`: in no file. |
| [`eidr_core.length.add_flag`](#add_flag) | function | Appends the flag after one space, the way `merge` writes Registrant Extra, unless the text already contains it. |
| [`eidr_core.length.episode_estimate`](#episode_estimate) | function | What an Episode of that genre tends to run (operator, 2026-12-30). |
| [`eidr_core.length.estimate`](#estimate) | function | For a root record only. |
| [`eidr_core.length.movie_or_short`](#movie_or_short) | function | A Movie or Short of `MOVIE_MIN_MINUTES` or more is a Movie, a shorter one a Short; exactly 45 minutes is a Movie. |
| [`eidr_core.length.refusal`](#refusal) | function | Returns None at once when `has_parent` is true (since 0.131.0): a child inherits or adopts its parent's length, and the `und`/`XX` rule is for root records. |
| [`eidr_core.length.seconds_timecode`](#seconds_timecode) | function | Writes a length in seconds as the sheet's timecode: 21.36 gives `00:00:21.36`, 9 gives `00:00:09`. |
| [`eidr_core.length.series_slot`](#series_slot) | function | An average of 22 minutes or less (`SERIES_UNROUNDED_MAX`) comes back as it is, in whole minutes and never under 1 (operator, 2026-12-31; since 0.133.0). |
| [`eidr_core.length.under_30_seconds`](#under_30_seconds) | function | For a stated length under `SECONDS_LENGTH_BELOW`: returns `seconds_timecode(seconds)` when the type is in `SECONDS_LENGTH_REFERENTS` (Short, Supplemental, Web), and None for every other type, where the caller goes on as for a work with no stated length (`estimate`, then `refusal`). |
| [`eidr_core.length.EARLY_YEARS`](#early_years-constant) | constant | estimated minutes for a Movie by release year, every year from 1900 through 1925 (2, 4, 6 through 1905, 10 through 1907, 20 through 1913, 25 through 1915, 30 through 1917, 40 through 1922, 45 through 1924, 50 for 1925). |
| [`eidr_core.length.EPISODE_ESTIMATES`](#episode_estimates-constant) | constant | what an Episode tends to run, in minutes, by genre (operator, 2026-12-30). |
| [`eidr_core.length.ESTIMATED_REFERENTS`](#estimated_referents-constant) | constant | the Referent Types of a root record that may CARRY an estimated length: Movie, TV and, since 0.132.0, Series. |
| [`eidr_core.length.MOVIE_DEFAULT_MINUTES`](#movie_default_minutes-constant) | constant | the estimate for a Movie released after 1925 or with no known year. |
| [`eidr_core.length.MOVIE_MIN_MINUTES`](#movie_min_minutes-constant) | constant | the length in minutes from which a work is a Movie and not a Short, inclusive. |
| [`eidr_core.length.PROVISIONAL_FLAG`](#provisional_flag-constant) | constant | the Registrant Extra marker for an estimated length. |
| [`eidr_core.length.SECONDS_LENGTH_BELOW`](#seconds_length_below-constant) | constant | below this many seconds a length is written in seconds and never rounded to whole minutes. |
| [`eidr_core.length.SECONDS_LENGTH_REFERENTS`](#seconds_length_referents-constant) | constant | the Referent Types on which a length under 30 seconds is kept; on any other type it is not used. |
| [`eidr_core.length.SERIES_SLOTS`](#series_slots-constant) | constant | the lengths an estimated Series length is rounded to (operator, 2026-12-30). |
| [`eidr_core.length.SERIES_UNROUNDED_MAX`](#series_unrounded_max-constant) | constant | the longest average, in minutes, that `series_slot` leaves as it is (operator, 2026-12-31). |
| [`eidr_core.length.TV_ESTIMATES`](#tv_estimates-constant) | constant | estimated minutes for a standalone TV program with no stated length, by kind (operator, 2026-12-30): a TV movie 90, a TV special 60. |
| [`eidr_core.lookup.claimants`](#claimants) | function | Returns every record that carries the value as an identity Alt ID (relation blank or IsSameAs), with its live status and alias resolution. |
| [`eidr_core.lookup.claimants_of`](#claimants_of) | function | The batched form of `claimants`: one identity query, one status query and one alias walk for the whole batch. |
| [`eidr_core.lookup.live_status`](#live_status) | function | Reads the mirror's current status in one query. |
| [`eidr_core.lookup.resolve_alias`](#resolve_alias) | function | `resolve_aliases` for one ID. |
| [`eidr_core.lookup.resolve_aliases`](#resolve_aliases) | function | Follows each chain breadth-first, with one query per level rather than one per ID, and says why each one stopped: `live`, `tombstoned` (it reached `ids.TOMBSTONE_ID`, so the record was deleted), `cycle`, `missing` (an ID on the chain has no record; the mirror holds 8 dangling aliases) or `exceeded`. |
| [`eidr_core.lookup.seasons_under`](#seasons_under) | function | R9's lookup-first step. |
| [`eidr_core.lookup.AliasResult`](#aliasresult-class) | class | Where an EIDR ID points, the IDs on the way, and why the chain stopped there. |
| [`eidr_core.lookup.Claimant`](#claimant-class) | class | A record carrying a source ID as an identity Alt ID. |
| [`eidr_core.lookup.OUTCOMES`](#outcomes-constant) | constant | why an alias chain stopped: only `live` names a usable record. |
| [`eidr_core.mail.build_message`](#build_message) | function | Builds a plain-text `EmailMessage` with Subject, From, To, optional Cc and optional attachments. |
| [`eidr_core.mail.load_config`](#load_config) | function | Loads secrets and returns their mail config. |
| [`eidr_core.mail.recipients`](#recipients) | function | Reads the addresses under one top-level secrets key. |
| [`eidr_core.mail.reply_to`](#reply_to) | function | Reads `MAIL_REPLY_TO` by the same rules and with the same errors as `recipients`, and raises `MailError` unless it holds exactly one address. |
| [`eidr_core.mail.send`](#send) | function | Sends one message over SMTP and returns it rendered as text. |
| [`eidr_core.mail.MailConfig`](#mailconfig-class) | class | Holds where and how to send. |
| [`eidr_core.mail.MailError`](#mailerror-class) | class | Signals any failure to configure or send: secrets that cannot be loaded, a missing `smtp` section, a non-numeric port or timeout, a message without recipients, or any SMTP, network or TLS error. |
| [`eidr_core.mail.DEFAULT_FROM_ADDR`](#default_from_addr-constant) | constant | the From address when the `smtp` section has no `from_addr` (eidr-dq's default). |
| [`eidr_core.mail.DEFAULT_HOST`](#default_host-constant) | constant | the SMTP server when the section has no `host`: Amazon SES us-west-2 (eidr-dq's default). |
| [`eidr_core.mail.DEFAULT_PORT`](#default_port-constant) | constant | the SMTP port when the section has no `port`: submission, upgraded by STARTTLS. |
| [`eidr_core.mail.DEFAULT_SECRET_NAME`](#default_secret_name-constant) | constant | the AWS Secrets Manager name `load_config` asks for when no local file is named and `AWS_SECRET_ID` is unset; no program owns it yet, it is the name to create when the shared senders move to AWS. |
| [`eidr_core.mail.DEFAULT_TIMEOUT`](#default_timeout-constant) | constant | the socket timeout in seconds when the section has no `timeout`. |
| [`eidr_core.mail.HELPDESK_TO_KEY`](#helpdesk_to_key-constant) | constant | the top-level secrets key for mail that requires an action (it opens a Help Desk ticket); expected value support@eidr.org. |
| [`eidr_core.mail.IMPLICIT_TLS_PORT`](#implicit_tls_port-constant) | constant | the SMTPS port: TLS from the first byte, no STARTTLS; every other port starts in clear text. |
| [`eidr_core.mail.NOTIFY_TO_KEY`](#notify_to_key-constant) | constant | the top-level secrets key for informational or advisory mail that requires no action (no ticket); expected value alerts@eidr.org. |
| [`eidr_core.mail.REPLY_TO_KEY`](#reply_to_key-constant) | constant | the top-level secrets key for the Reply-To on every mail of both kinds; expected value alerts@eidr.org. |
| [`eidr_core.mail.SECRETS_SECTION`](#secrets_section-constant) | constant | the secrets section holding the mail keys, shared with eidr-dq and eidr-imdb. |
| [`eidr_core.mddf_json.dumps`](#dumps) | function | `json.dumps` with the corpus's fixed settings, so two consumers produce identical bytes. |
| [`eidr_core.mddf_json.eidr_schema`](#eidr_schema) | function | Loads common, api-common, api, service, md-v28-eidr, doi, doiavs and iso3166a2. |
| [`eidr_core.mddf_json.embed_xml`](#embed_xml) | function | Keeps the XML's text, white space included, so a signature over it still verifies. |
| [`eidr_core.mddf_json.is_signed`](#is_signed) | function | Parses the document and looks for `{http://www.w3.org/2000/09/xmldsig#}Signature` at any depth. |
| [`eidr_core.mddf_json.json_to_xml`](#json_to_xml) | function | Writes children in schema order, a null element as `<X/>`, a null attribute as `x=""`, `"value"` as text, `_xmlns` keys as declarations; numbers and booleans as their text. |
| [`eidr_core.mddf_json.xml_to_json`](#xml_to_json) | function | Applies the XML->JSON rules of `specs/mddf-json.md` (1.1.0, MovieLabs v9, `SPEC_VERSION`): local-name keys, `_attr`, declarations on the declaring element, wildcard content translated without the schema (prefixed keys at every depth, an array only where an element repeats in its parent; since 0.97.0, before which a wildcard element took the wildcard's maxOccurs), strings, trimming of space/tab/CR/LF, null for empty, `value` with attributes, xsi:nil, arrays by effective maxOccurs in the parent type (xsi:type honoured), schemaLocation/namespace version agreement. |
| [`eidr_core.mddf_json.MddfJsonError`](#mddfjsonerror-class) | class | A `ValueError` subclass: the message names the element or key and the rule. |
| [`eidr_core.mddf_json.MddfJsonWarning`](#mddfjsonwarning-class) | class | A `UserWarning` subclass, so callers can filter or escalate it. |
| [`eidr_core.mddf_json.SchemaSet`](#schemaset-class) | class | Reads complexType, sequence/choice/all, group refs, element refs, xs:any, complexContent extension (base first) and restriction, simpleContent. |
| [`eidr_core.mddf_json.SignedXmlError`](#signedxmlerror-class) | class | A `MddfJsonError` subclass, so a caller can treat it apart from other failures. |
| [`eidr_core.mddf_json.SPEC_VERSION`](#spec_version-constant) | constant | the `specs/mddf-json.md` version this engine implements (0.97.0): 1.1.0 is MovieLabs' MDDF JSON Encoding Best Practice v1.0 DRAFT, Draft 3 (v9, 2026-11-30). |
| [`eidr_core.merge.merge`](#merge) | function | Reads both sides into the standard record shape (`bmr_map.record_from_xml`), runs the pre-process steps, rules 1 to 28 (with `1a`) and, under `options.replace`, the replace-class rules and the post-process title swap of merge-rules 1.4.0 in order on a copy of the current `SelfDefinedMetadata` (rule 18 alone under `altids_only`, which wins over `replace`), and writes the result with `bmr_map.record_to_xml`, so every element is in the schema's content-model order. |
| [`eidr_core.merge.spec_values_digest`](#spec_values_digest) | function | Hashes the values merge-rules pins per version: the two knobs, `RULES`, `HELD_RULES` and the `FIELD_KEYS` families. |
| [`eidr_core.merge.Change`](#change-class) | class | One edit made to the modification base, in the order the rules made it. |
| [`eidr_core.merge.ChangeReport`](#changereport-class) | class | What `merge` did: a contract from v1 (ruled 2026-09-23) that MergeTool's JSON output and eidr-wikidata's ledger read. |
| [`eidr_core.merge.Conflict`](#conflict-class) | class | A supplied value withheld and not written. |
| [`eidr_core.merge.MergeOptions`](#mergeoptions-class) | class | How to merge. |
| [`eidr_core.merge.Skip`](#skip-class) | class | A supplied value a rule declined. |
| [`eidr_core.merge.FIELD_KEYS`](#field_keys-constant) | constant | the field key of every report entry, family -> description (merge-rules section 5.1, ruled 2026-11-26: eidr-wikidata's proposal). |
| [`eidr_core.merge.FUZZY_THRESHOLD`](#fuzzy_threshold-constant) | constant | a fuzzy-compared text (titles, credit names) is different when the Levenshtein distance of the normalised strings is above this. |
| [`eidr_core.merge.FUZZY_THRESHOLD_ORG`](#fuzzy_threshold_org-constant) | constant | the same for org names (so Company and Co still match). |
| [`eidr_core.merge.HELD_RULES`](#held_rules-constant) | constant | the section 5 held items, (id, name). |
| [`eidr_core.merge.RULES`](#rules-constant) | constant | (id, .NET name, class) in the order the rules run: the pre-process steps (`pre.1`-`pre.7`), then rules 1 to 28 (`1a` after 1, 18a before 18), then `post.1`; class `skip` rules only report, class `replace` rules (2, 4 to 7, `post.1`) run only under `MergeOptions(replace=True)`. |
| [`eidr_core.merge.SPEC_VERSION`](#spec_version-constant) | constant | the merge-rules.md version this engine implements; eidr-core assigns it. |
| [`eidr_core.normalize.ascii_fold`](#ascii_fold) | function | Folds Latin diacritics and ligatures to ASCII so they do not count as differences. |
| [`eidr_core.normalize.cmp_key`](#cmp_key) | function | Builds the canonical comparison key; equal keys are treated as a match. |
| [`eidr_core.normalize.days_between`](#days_between) | function | Returns the absolute number of days between two `(year, month, day)` tuples. |
| [`eidr_core.normalize.nfkc`](#nfkc) | function | Applies Unicode NFKC normalisation, folding compatibility forms such as full-width letters and ligature code points. |
| [`eidr_core.normalize.norm_code`](#norm_code) | function | Normalises a country or language code for comparison, treating wildcard and unknown codes as absent. |
| [`eidr_core.normalize.norm_country`](#norm_country) | function | Normalises a country code for field comparison, adding the obsolete alpha-2 to alpha-4 crosswalk to `norm_code`. |
| [`eidr_core.normalize.norm_lang`](#norm_lang) | function | Reduces a language tag to its lower-case primary subtag for comparison. |
| [`eidr_core.normalize.norm_name`](#norm_name) | function | Normalises a personal or organisation name for comparison. |
| [`eidr_core.normalize.norm_title`](#norm_title) | function | Normalises a title for comparison, folding Unicode, case, punctuation, numerals and common word variants. |
| [`eidr_core.normalize.parse_date`](#parse_date) | function | Parses a date into a year and an optional `(year, month, day)` tuple. |
| [`eidr_core.normalize.parse_minutes`](#parse_minutes) | function | Parses a duration into minutes; the whole string must match one form, else `None` (never a partial parse). |
| [`eidr_core.normalize.parse_registrant_extra`](#parse_registrant_extra) | function | Reads the length and release-date estimate flags from a Registrant Extra value. |
| [`eidr_core.normalize.romanization_key`](#romanization_key) | function | Folds romanization-scheme differences out of a key, so two transliterations of one original compare equal. |
| [`eidr_core.normalize.sanitize_field`](#sanitize_field) | function | Makes a text value safe to carry through a TSV file or PostgreSQL COPY stream without changing what it says. |
| [`eidr_core.normalize.title_numbers`](#title_numbers) | function | Reads the numbers a title carries, Roman numerals past twelve included. |
| [`eidr_core.normalize.aliases.alias_name`](#alias_name) | function | Returns the canonical form of a personal or organisation name token. |
| [`eidr_core.normalize.aliases.alias_title`](#alias_title) | function | Returns the canonical form of a title or company token. |
| [`eidr_core.normalize.aliases.ORDINALS`](#ordinals-constant) | constant | Spelled ordinals `first` to `twelfth` (lower-case keys) mapped to the digit strings `'1'` to `'12'`. |
| [`eidr_core.ordering.altid_canonical_key`](#altid_canonical_key) | function | Returns the canonical sort key for one Alt ID: kind (Type, Domain), then value, all casefolded. |
| [`eidr_core.ordering.altid_collapsed_canonical_key`](#altid_collapsed_canonical_key) | function | Returns the canonical sort key for an Alt ID whose Type and Domain arrive as one Kind string. |
| [`eidr_core.ordering.altid_display_key`](#altid_display_key) | function | Returns the display sort key for one Alt ID: IMDb-typed entries first, then canonical kind and value. |
| [`eidr_core.ordering.altid_kind`](#altid_kind) | function | Returns the Alt ID kind composite (casefolded Type, casefolded Domain) used for grouping and sorting. |
| [`eidr_core.ordering.altid_star_key`](#altid_star_key) | function | Returns the star export order for Alt IDs (operator ruling 2026-11-12; `normalized-record.md` §4.2 v1.2): IMDb entries first, then by Kind, then by value. |
| [`eidr_core.ordering.ck`](#ck) | function | Returns the casefolded sort key for a value, treating None as an empty string. |
| [`eidr_core.ordering.is_imdb`](#is_imdb) | function | The one IMDb test behind both IMDb-first orders, `altid_display_key` and `altid_star_key`. |
| [`eidr_core.ordering.is_internal_class`](#is_internal_class) | function | Tests whether a Title Class is `Internal` (casefolded, exact match). |
| [`eidr_core.ordering.is_shortdoi`](#is_shortdoi) | function | Tests whether an Alt ID is a ShortDOI, by its Type, or by its Domain when it has no Type (stripped and casefolded since 0.47.0, exact match). |
| [`eidr_core.ordering.title_bucket`](#title_bucket) | function | Returns the three-bucket rank of a title: ResourceName, then non-Internal alternates, then Internal alternates. |
| [`eidr_core.ordering.title_sort_key`](#title_sort_key) | function | Returns the full title sort key: the three-bucket rank, then the casefolded text. |
| [`eidr_core.pair_facts.file_name`](#file_name) | function | Builds the one file name `write`, `read` and `latest` accept. |
| [`eidr_core.pair_facts.latest`](#latest) | function | Picks the newest `pair-facts.<source>.<date>.tsv` by the date in its name, ignoring other files and names whose date is not a real date. |
| [`eidr_core.pair_facts.read`](#read) | function | Reads and checks the whole file before returning anything, so a refusal never follows rows already used. |
| [`eidr_core.pair_facts.verify_facts`](#verify_facts) | function | `release_date` as an ISO date with `release_date_precision` `year`, `month` or `day` (`1994` becomes `1994-01-01` at year precision, so `verify.compare_release_date` compares years, never a padded 1 January), and `runtime_minutes` as a one-item list. |
| [`eidr_core.pair_facts.write`](#write) | function | Checks every row first and raises `PairFactsError` (file, row, column) on the first breach, so a refused write leaves nothing behind and the previous file stands; never repairs a value. |
| [`eidr_core.pair_facts.PairFacts`](#pairfacts-class) | class | One row of the file. |
| [`eidr_core.pair_facts.PairFactsError`](#pairfactserror-class) | class | A ValueError naming the file, row and column of the breach, so a reader can report it without parsing the message. |
| [`eidr_core.pair_facts.COLUMNS`](#columns-constant) | constant | the 18 header names of version 1, in order, `pair_reference` last (0.101.0); equal to `PairFacts._fields`. |
| [`eidr_core.pair_facts.EidrLanguage`](#eidrlanguage-constant) | constant | the type of the language check `write` takes (`Callable[[str], str \| None]`): the EIDR code for a code, or None when there is none. |
| [`eidr_core.pair_facts.PAIR_BASES`](#pair_bases-constant) | constant | how a pair was confirmed: `rule` (an automatic match confirmed by the BMR-Review audit; `Accept: sole match` counts, D81), `human` (a reviewer in BMR-Review), `external` (a human review outside BMR-Review, loaded in bulk, D64), `import` (one of the two BMR-Review routes, not recorded which). |
| [`eidr_core.pair_facts.SOURCES`](#sources-constant) | constant | the two producers' source names, as `confirmed_pairs` spells them. |
| [`eidr_core.registry.await_operation_statuses`](#await_operation_statuses) | function | Polls every token still without a verdict, in order, pass after pass, until each has one, the deadline passes, `stopped()` is true, the breaker trips, or a fatal error is raised. |
| [`eidr_core.registry.build_registry_credentials`](#build_registry_credentials) | function | Builds SDK `Credentials` from a project secrets dict, falling back to the SDK's own credential discovery. |
| [`eidr_core.registry.get_registry_client`](#get_registry_client) | function | Builds the configured SDK `Client` that every portfolio program must use for live registry calls. |
| [`eidr_core.registry.is_registry_fault`](#is_registry_fault) | function | Separates "the registry could not take a sound write" from "the registry rejected the record". |
| [`eidr_core.registry.parse_operation_status`](#parse_operation_status) | function | Extracts the registry's verdict on one write from a status-lookup body; None means no verdict yet. |
| [`eidr_core.registry.parse_operation_statuses`](#parse_operation_statuses) | function | Extracts every operation verdict from a paged status-lookup body, skipping blocks that still say pending. |
| [`eidr_core.registry.read_children`](#read_children) | function | Reads a record's children live (GetChildren). |
| [`eidr_core.registry.token_operation_status`](#token_operation_status) | function | Polls a live SDK write token and returns the registry's real verdict, or None when there is none yet. |
| [`eidr_core.registry.AwaitedStatuses`](#awaitedstatuses-class) | class | The result of `await_operation_statuses`: a NamedTuple, so it unpacks as `statuses, ended, error`. |
| [`eidr_core.registry.Child`](#child-class) | class | One child of a record, as GetChildren lists it. |
| [`eidr_core.registry.OperationStatus`](#operationstatus-class) | class | Holds the registry's reached verdict on one submitted write: code, type, details and token. |
| [`eidr_core.registry.RegistryUnreadable`](#registryunreadable-class) | class | Raised when the registry gave no answer that can be used. |
| [`eidr_core.registry.Stopper`](#stopper-class) | class | Ctrl-C for a long run: `with Stopper() as stopper:` installs a SIGINT handler and puts the previous one back on exit. |
| [`eidr_core.registry.CODE_PENDING`](#code_pending-constant) | constant | The registry's in-block "still processing" code (observed 2026-10-01 on sandbox1 as Code 2 / Type pending). |
| [`eidr_core.registry.CODE_SUCCESS`](#code_success-constant) | constant | The registry's only success code. |
| [`eidr_core.registry.DEFAULT_REGISTRY`](#default_registry-constant) | constant | Default `registry` for `get_registry_client`: Sandbox 2, which mirrors the production schema and is safe to write to. |
| [`eidr_core.registry_hold.acquire`](#acquire) | function | Creates the file in one exclusive step, so two programs cannot both find it absent. |
| [`eidr_core.registry_hold.current`](#current) | function | Reads the file and looks up the holder's process. |
| [`eidr_core.registry_hold.hold_path`](#hold_path) | function | The caller's path wins, then `EIDR_REGISTRY_HOLD`, then `DEFAULT_PATH`. |
| [`eidr_core.registry_hold.holding`](#holding) | function | Use it around the part of a run that writes. |
| [`eidr_core.registry_hold.release`](#release) | function | Removes the file only when this process wrote it, so a run that never got the hold can call it on its way out. |
| [`eidr_core.registry_hold.update`](#update) | function | Rewrites only `expected_end`, through a file beside the hold and a rename, so a reader never sees half a file. |
| [`eidr_core.registry_hold.Held`](#held-class) | class | Raised by `acquire` and `holding`. |
| [`eidr_core.registry_hold.Hold`](#hold-class) | class | A frozen record of the file plus what was found about its writer. |
| [`eidr_core.registry_hold.HoldError`](#holderror-class) | class | Catch it to treat every hold failure alike; `Held` is the subclass for "someone else has it". |
| [`eidr_core.registry_hold.DEFAULT_PATH`](#default_path-constant) | constant | Where the portfolio's programs meet. |
| [`eidr_core.registry_hold.ENV_VAR`](#env_var-constant) | constant | Set it to move the hold file for every program at once, for example in a test. |
| [`eidr_core.registry_hold.EXIT_HELD`](#exit_held-constant) | constant | Agreed with LanguageTool on 2026-12-15 for programs run by the sweep: 0 fine, 1 some records failed, 2 fatal, 3 stopped early on a failing registry or network, 4 held. |
| [`eidr_core.scripts.char_script`](#char_script) | function | Returns the Unicode script of one letter (`str.isalpha()`); digits, punctuation, symbols, spaces and combining marks are `None`. |
| [`eidr_core.scripts.is_non_latin`](#is_non_latin) | function | Tests whether most of a string's letters are in a script other than Latin, through `profile` (so NFKC first: full-width `ＡＫＩＲＡ` is Latin). |
| [`eidr_core.scripts.profile`](#profile) | function | Profiles the scripts of a string after NFKC normalisation, counting each letter by `char_script` and merging Hiragana and Katakana as `'Kana'`. |
| [`eidr_core.scripts.ScriptProfile`](#scriptprofile-class) | class | Holds what `profile` found in one string. |
| [`eidr_core.scripts.UNSPACED`](#unspaced-constant) | constant | Scripts written without spaces between words, so a length in words means nothing: `profile` counts their letters as tokens (and Kana's too). |
| [`eidr_core.secrets_loader.get_section`](#get_section) | function | Reads one section of a loaded secrets dict, applies defaults and checks the required keys, raising one `SecretsError` that names the section. |
| [`eidr_core.secrets_loader.load_aws`](#load_aws) | function | Fetches one secret from AWS Secrets Manager and parses it as JSON. |
| [`eidr_core.secrets_loader.load_local`](#load_local) | function | Reads a local secrets JSON file, tolerating trailing commas before `}` or `]`. |
| [`eidr_core.secrets_loader.load_secrets`](#load_secrets) | function | Loads a program's secrets in the portfolio order: explicit path, local-mode flag, then AWS with local fallback. |
| [`eidr_core.secrets_loader.SecretsError`](#secretserror-class) | class | Signals that secrets could not be loaded: missing or invalid local file, missing boto3, or an AWS failure. |
| [`eidr_core.swap.abstraction_ancestors`](#abstraction_ancestors) | function | Walks up `edits`, `manifestations` and `clips` `parent_id` from each record's parent to the first Abstraction, and returns it only if its status is `valid`. |
| [`eidr_core.swap.is_work_level`](#is_work_level) | function | Answers "does this record stand for the work itself?", the question behind every swap decision. |
| [`eidr_core.swap.plan_swaps`](#plan_swaps) | function | Decides each claim: KEEP for an Abstraction, an unknown type or a verified claim; SWAP with the ancestor otherwise, when there is one; HELPDESK when there is none. |
| [`eidr_core.swap.swap_note`](#swap_note) | function | Formats `SWAP_NOTE`. |
| [`eidr_core.swap.SWAP_NOTE`](#swap_note-constant) | constant | the fixed note form BMR-Review's "Swapped original" control parses. |
| [`eidr_core.uri_mapping.fetch_published`](#fetch_published) | function | Fetches the published copy in one request (gzip asked for and decoded), no retries: it is a fallback, so wrap it in `call_with_failover` if you want them. |
| [`eidr_core.uri_mapping.load`](#load) | function | eidr-imdb's stated order, "uri_mapping.json, falling back to ui.eidr.org": reads `path`; on OSError or ValueError logs a warning and calls `fetch_fallback`. |
| [`eidr_core.uri_mapping.load_entries`](#load_entries) | function | Reads and parses a mapping file (a UTF-8 byte-order mark is tolerated). |
| [`eidr_core.uri_mapping.Resolvability`](#resolvability-class) | class | The answer `UriMapping.resolvable` returns for one Alt ID. |
| [`eidr_core.uri_mapping.UriMapping`](#urimapping-class) | class | Indexes the entries by Alt ID type name (named-type entries: `IMDB`, `ISAN`, `DOI` ...) and by domain (Proprietary entries), case-insensitively as eidr-wikidata does. |
| [`eidr_core.uri_mapping.AUTHORITY_FILENAME`](#authority_filename-constant) | constant | the authority's file name (underscore), in eidr-wikidata's `data/`. |
| [`eidr_core.uri_mapping.LANDING_PAGE`](#landing_page-constant) | constant | reason: the Kind's template has no `{0}`, so every value links to one landing page; `url` is None. |
| [`eidr_core.uri_mapping.NO_TEMPLATE`](#no_template-constant) | constant | reason: the entry has no `uriTemplate` and is not marked `ui: false`, a shape eidr-wikidata does not approve (malformed or legacy). |
| [`eidr_core.uri_mapping.NO_URL`](#no_url-constant) | constant | reason: an "Allow without URL" Kind (`ui: false`, no template): approved by the operator, with no public page. |
| [`eidr_core.uri_mapping.NO_VALUE`](#no_value-constant) | constant | reason: the Kind is known but the value is empty. |
| [`eidr_core.uri_mapping.PUBLISHED_URL`](#published_url-constant) | constant | the copy the Web UI publishes; `fetch_published` reads it. |
| [`eidr_core.uri_mapping.REASONS`](#reasons-constant) | constant | every reason code `resolvable` can return. |
| [`eidr_core.uri_mapping.RESOLVES`](#resolves-constant) | constant | reason: the value has its own page, and `url` is it. |
| [`eidr_core.uri_mapping.UNKNOWN_KIND`](#unknown_kind-constant) | constant | reason: no entry for the Kind (or no type and no domain). |
| [`eidr_core.uri_mapping.VALUE_PATTERN`](#value_pattern-constant) | constant | reason: the value fails the Kind's `valuePattern`, so it is not a valid value of that Kind (iTunes values without `id`). |
| [`eidr_core.vendor.check`](#check) | function | Returns the drift problems between a vendored copy and its manifest; an empty list means clean. |
| [`eidr_core.vendor.load_manifest`](#load_manifest) | function | Reads and validates a consumer's `vendor.toml` into a Manifest. |
| [`eidr_core.vendor.sync`](#sync) | function | Replaces the consumer's target directory with the listed modules copied from the pinned commit, imports rewritten. |
| [`eidr_core.vendor.Manifest`](#manifest-class) | class | Holds the validated `[vendor]` table of a consumer's `vendor.toml`. |
| [`eidr_core.vendor.SyncReport`](#syncreport-class) | class | Reports what `sync` wrote: target directory, commit, eidr-core version and per-file hashes. |
| [`eidr_core.vendor.VendorError`](#vendorerror-class) | class | Signals that the manifest, the eidr-core source, or the vendored tree breaks the vendoring contract. |
| [`eidr_core.vendor.MANIFEST_FILE`](#manifest_file-constant) | constant | File name of the hash manifest that `sync` writes in the target directory and `check` reads. |
| [`eidr_core.vendor.SPEC_VERSION`](#spec_version-constant) | constant | Version of `specs/vendoring.md` this tool implements. |
| [`eidr_core.verdicts.clears_without_a_human`](#clears_without_a_human) | function | Applies BMR-Review's own no-review rule as three clauses: one of `TERMINAL_ASSESSMENTS`, or starting with `Skip`, or starting with `Accept:` (prefix tests, so a new verdict in those families needs no change). |
| [`eidr_core.verdicts.fill_map`](#fill_map) | function | Turns resolutions into what a sheet-fill step writes. |
| [`eidr_core.verdicts.format_candidates`](#format_candidates) | function | Writes the Registration Errors & Notes text of a `Candidates Found` row character for character as the C# Bulk Match Register writes it (`BMRLib/Data.cs`, the `Candidates Found` branch; python-bmr requirements R-MATCH-6), trailing comma and space included. |
| [`eidr_core.verdicts.read_asserted_id`](#read_asserted_id) | function | Reads an `Assigned EIDR ID` or decided-ID cell: empty or a sentinel is absent; anything else must be a valid EIDR Content ID, or it is invalid (a typo never degrades to "unassigned"). |
| [`eidr_core.verdicts.resolve_row`](#resolve_row) | function | Resolves one row: the human first (`Human Review` decides, `MATCH_NOT_LISTED` with no named record is UNRESOLVED, an unknown code is reported), then BMR-Review's three-clause rule, then the member check (role `member`), then the reviewer's `RELATION:` line (a line naming a different record holds the row). |
| [`eidr_core.verdicts.resolve_sheet`](#resolve_sheet) | function | Resolves every data row (stops at the first blank first column). |
| [`eidr_core.verdicts.reviewer_relation`](#reviewer_relation) | function | Reads BMR-Review's Relation control (its CONTRACT section 4). |
| [`eidr_core.verdicts.summarize`](#summarize) | function | Counts resolutions by status. |
| [`eidr_core.verdicts.trim`](#trim) | function | Normalises a cell for comparison. |
| [`eidr_core.verdicts.AssertedId`](#assertedid-class) | class | The three outcomes of reading an ID cell, kept distinct because they lead to different places. |
| [`eidr_core.verdicts.Resolution`](#resolution-class) | class | One row's resolution. |
| [`eidr_core.verdicts.ResolveStats`](#resolvestats-class) | class | Counts of one sheet's resolutions. |
| [`eidr_core.verdicts.ASSESSMENT_COLUMN`](#assessment_column-constant) | constant | the assessment column BMR-Review appends. |
| [`eidr_core.verdicts.CANDIDATES_FOUND`](#candidates_found-constant) | constant | The Assigned EIDR ID text for a row with candidates, as the C# Bulk Match Register writes it (R-SHEET-30, 0.97.0). |
| [`eidr_core.verdicts.DUPLICATE_IDS_COLUMN`](#duplicate_ids_column-constant) | constant | EIDR IDs the reviewer marked as duplicates of the match; read only for `DUPLICATES_MERGE` and carried as `merged_ids` on the `Resolution`. |
| [`eidr_core.verdicts.DUPLICATE_NOTE`](#duplicate_note-constant) | constant | The Registration Errors & Notes text for a row matched to an existing record, as the C# writes it (R-SHEET-30, 0.97.0). |
| [`eidr_core.verdicts.ERROR`](#error-constant) | constant | The Assigned EIDR ID text for a row that failed, as the C# writes it (R-SHEET-30, 0.97.0). |
| [`eidr_core.verdicts.HUMAN_MATCH_COLUMN`](#human_match_column-constant) | constant | the reviewer's chosen EIDR ID; when `Human Review` names a pick it wins over the proposal, which is then never used. |
| [`eidr_core.verdicts.HUMAN_REVIEW_COLUMN`](#human_review_column-constant) | constant | the reviewer's code column. |
| [`eidr_core.verdicts.NEW_REGISTRATION_NOTE`](#new_registration_note-constant) | constant | The Registration Errors & Notes text for a row with no match, as the C# writes it (R-SHEET-30, 0.97.0). |
| [`eidr_core.verdicts.NO_ID_SENTINELS`](#no_id_sentinels-constant) | constant | the BMR tool's cell values meaning "no EIDR ID" (operator 2026-08-26). |
| [`eidr_core.verdicts.NO_MATCH`](#no_match-constant) | constant | the value BMR-Review writes for "no registry record is right". |
| [`eidr_core.verdicts.NOTES_COLUMN`](#notes_column-constant) | constant | the reviewer's notes column, read only for its first `RELATION:` line. |
| [`eidr_core.verdicts.PROPOSED_MATCH_COLUMN`](#proposed_match_column-constant) | constant | BMR-Review's proposed-match column, the EIDR ID the assessment proposes; read for the verdict only when the assessment clears without a human. |
| [`eidr_core.verdicts.STATUSES`](#statuses-constant) | constant | every status a resolution can carry: CONFIRMED, NO_MATCH, UNRESOLVED, NEEDS_REVIEW, NOT_CLEARED, INVALID. |
| [`eidr_core.verdicts.TERMINAL_ASSESSMENTS`](#terminal_assessments-constant) | constant | clause one of the no-review rule; not the list of clearing verdicts. |
| [`eidr_core.verify.compare_release_date`](#compare_release_date) | function | Compares a registered release date or year with an external release-date fact, honouring the fact's precision. |
| [`eidr_core.verify.compare_runtime`](#compare_runtime) | function | Compares a registered runtime with the closest external runtime, within the larger of two tolerances. |
| [`eidr_core.verify.compare_year_arbitration`](#compare_year_arbitration) | function | Reports which of a record's two disagreeing date fields an external release date supports. |
| [`eidr_core.verify.parse_iso_date`](#parse_iso_date) | function | Parses the leading YYYY-MM-DD date from a value, returning None instead of raising. |
| [`eidr_core.verify.runtime_candidates`](#runtime_candidates) | function | Collects every comparable runtime in a fact set as floats in minutes, including series episode runtimes. |
<!-- /dict-index -->

## `eidr_core.altidtool_io`

<!-- dict-module:eidr_core.altidtool_io -->
Source `src/eidr_core/altidtool_io/__init__.py`. Public names: 19 functions, 3 classes, 2 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The one implementation of the EIDR AltIDTool input-file line format: tab-separated `EIDR_ID, Type, Value[, Domain][, Relation]`, UTF-8, no header, 3 to 5 columns wide. It was extracted on 2026-08-04 from eidr-wikidata `bmr/altidtool.py` (the production feed generator) so that every producer composes lines the same way and every reader parses them the same way. Since spec v1.1 it also reads AltIDTool edit files (removal lines and `//` comments). Since v1.4 it also hosts the declared list of Proprietary domains exempt from rule 6 (`multi_form_domains`). Since v1.7 (0.94.0) it also reads and writes the actions dialect, a header-led TSV of edits (`AltIdAction`, `parse_actions`, `format_action`, `write_actions`, `action_problem`, `ACTION_COLUMNS`); v1.8 (0.102.0) adds the seventh action, `CLEAR_RELATION`.

**Use it when.** You are in one of these situations:
* You write a file for the AltIDTool. Compose each line with `format_line`, or write the whole file with `write_lines`.
* You read back an additions-only file that a portfolio producer wrote: `parse_line`.
* You read an AltIDTool edit file that may hold removals, blank lines or `//` comments: `parse_edit_line`.
* You write a REMOVAL line for an edit file: `format_removal`. It writes only the two forms spec v1.6 accepts and raises on every other.
* You apply altidtool-format rule 6 (a second `IsSameAs` value of one Kind is a conflict) and need the Kinds exempt from it: `multi_form_domains()`.
* You need C5's per-Alt-ID identity vocabulary in vendorable code: `AltId`, `kind_key`, `is_audited`, `is_single_form`, `same_relation`, `IS_SAME_AS` are defined here since 2026-11-26 (moved from `altid_audit`, which re-exports them, so they are documented under `eidr_core.altid_audit`). The merge engine needed them and must vendor; `altid_audit` cannot.
* You decide whether a line can be written (`emission_problem`), or drop a source's exact repeats and find its values offered under two relations (`offered_once`): both are the one implementation C5 and merge share.
* You validate or correct Alt ID values the way eidr-wikidata does: `value_uri_problem` and `apply_altid_corrections`, extracted from its `bmr/validator.py` on 2026-11-28.
* You read or write an actions file (a TSV with a header: ADD, REMOVE one value, REMOVE_TYPE, REMOVE_DOMAIN, RETYPE, SET_RELATION, CLEAR_RELATION): `parse_actions`, `write_actions` / `format_action`, and `action_problem` for the emission verdict per row. eidr-wikidata's remediation files (`registry_remediation_actions.tsv`, `altid_ruling_actions*.tsv`) read unconverted; python-tools' AltIDTool reads the dialect beside v1.6 lines.

**Do not use it when.** The job is one of these:
* Do not reimplement the line format (an f-string with `\t`, a fixed-5 writer, trailing tabs). Call `format_line` or `write_lines`, and `format_removal` for a removal line. The empty-Domain placeholder and "Relation only when non-empty" rules are easy to get wrong.
* Do not keep a local copy of the multi-form domain list. Call `multi_form_domains()`.
* Other formats: MCP's `eidrtoaltid.py` extract report (it has a header and its own columns) and BMR-Review's de-dupe outputs are not this format. (Remediation action TSVs are, since v1.7: the actions dialect.)
* Do not tell the two dialects apart by anything but the header: a file whose first line is a header naming an `Action` column is the actions dialect, any other is v1.6 lines.
* Do not read an edit file with `parse_line`. It refuses removals (1 or 2 columns, or an empty Value) and `//` comments with a `ValueError` (since 0.68.0 for the empty-Value and comment cases). Use `parse_edit_line`.
* Content validation beyond the above: nothing here checks EIDR ID syntax (use `eidr_core.ids`), whether a domain belongs on a named type, or a value against its type's schema pattern (merge rule 18.7 reads the schema for that). `value_uri_problem` checks URI safety only.
* Vendoring: the module vendors on its own again since 0.45.1 (`multi_form_domains` reads its data through the parent package, not a literal `files("eidr_core")`), and `tests/test_vendor.py` guards it.

**Used by.**
<!-- dict-usedby:eidr_core.altidtool_io -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `domain_key`, `equivalent_domains`, `is_identity_relation`
* **BMR-Review**: `domain_key`, `equivalent_domains`, `identity_relation_sql`, `is_identity_relation`
* **BMRtoAltID**: `multi_form_domains`, `offered_once`
* **eidr-dq**: `canonical_domain`, `domain_key`, `identity_relation_sql`, `is_identity_relation`
* **eidr-imdb**: `AltIdAction`, `format_line`, `format_removal`, `is_identity_relation`, `parse_actions`, `parse_edit_line`, `parse_line`, `write_actions`
* **eidr-tvmaze**: `action_problem`, `AltIdAction`, `write_actions`, (the module)
* **eidr-wikidata**: `ALT_ID_RELATIONS`, `AltIdRow`, `apply_altid_corrections`, `canonical_domain`, `format_line`, `identity_relation_sql`, `is_identity_relation`, `multi_form_domains`, `parse_line`, `value_uri_problem`
* **python-tools**: (vendors the module, pin `5daffa7`)
<!-- /dict-usedby -->

**Specs.** `specs/altidtool-format.md` v1.6 fixes the column layout, the removal lines (v1.1, narrowed in v1.6), the identity and relation rules 1-6, and the multi-form exemption. `src/eidr_core/altidtool_io/multi_form_kinds.json` holds the exempt list, with the measurement or operator ruling behind each entry.

### `format_line`

<!-- dict:eidr_core.altidtool_io.format_line -->
```python
def format_line(eidr_id: str, alt_type: str, value: str, domain: str = "", relation: str = "") -> str
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | Column 1: the EIDR Content ID (`10.5240/...`) of the record that receives the Alt ID. Written as given, not validated. |
| `alt_type` | `str` | required | Column 2: a named Alt ID type (`IMDB`, `ISAN`, ...) or `Proprietary`. Written as given. |
| `value` | `str` | required | Column 3: the identifier value. Written as given; a tab or newline inside it breaks the line. |
| `domain` | `str` | `""` | Column 4: the altIdDomain for `Proprietary` rows. Leave `""` for named types. Any non-empty string is written, whatever the type. |
| `relation` | `str` | `""` | Column 5. `""` means IsSameAs and nothing is written. A non-empty value (`Deprecated`, `IsEntirelyContainedBy`) is written, after an empty Domain placeholder when `domain` is `""`. |

**Returns** `str` -- One line with no trailing newline: 3 columns (no domain, no relation), 4 columns (domain, no relation), or 5 columns (relation present; column 4 empty when there is no domain).
<!-- /dict -->

**Does.** Composes one AltIDTool input line from its fields under the canonical variable-width rules. Pure, with no I/O, and never raises for string input. It validates and escapes nothing, and an explicit `"IsSameAs"` relation is written as given (pass `""` to leave the column off).

### `multi_form_domains`

<!-- dict:eidr_core.altidtool_io.multi_form_domains -->
```python
def multi_form_domains() -> frozenset[str]
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

No parameters.

**Returns** `frozenset[str]` -- Lowercased, whitespace-stripped Proprietary domains exempt from rule 6. At 0.43.0: `decellc.com`, `mediafilm.ca`, `pbs.org`. Named types never appear.
<!-- /dict -->

**Does.** Returns the Proprietary domains exempt from altidtool-format rule 6, read from the packaged `multi_form_kinds.json`. Compare a Kind's domain, lowercased, against the set; a listed Kind may legitimately hold several `IsSameAs` values. The result is cached for the process lifetime (since 0.89.0; it read the file on every call), and `multi_form_domains.cache_clear()` forces a re-read. A missing file raises RuntimeError naming it and is not cached; a malformed one raises json.JSONDecodeError or KeyError. An entry is listed on a `measured` or an operator-`ruled` basis, but callers get one set either way.

**Notes.** Calling it per row is cheap since the cache. Never copy the list into a consumer. The file sits inside the `altidtool_io` package and is found through the module's own name (moved from `specs/` on 2026-11-29), so a vendored copy synced from a commit that carries it answers with the same list; a copy synced from an older pin cannot call it.

### `parse_edit_line`

<!-- dict:eidr_core.altidtool_io.parse_edit_line -->
```python
def parse_edit_line(line: str) -> AltIdRow | AltIdRemoval | None
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `line` | `str` | required | One line of an AltIDTool edit file. Trailing `\r` and `\n` are stripped, the line is split on tabs, and each column is whitespace-trimmed. |

**Returns** `AltIdRow | AltIdRemoval | None` -- An `AltIdRow` for an addition (3-5 columns with a non-empty Value). An `AltIdRemoval` for one of the two valid removals: a named type (`ID<TAB>IMDB`, or three columns with an empty Value) or one Proprietary domain (`ID<TAB>Proprietary<TAB><TAB>Domain`). `None` for a blank line or one whose first non-space characters are `//`.
<!-- /dict -->

**Does.** Parses one AltIDTool edit-file line into an addition, a removal, or None for a blank or comment line. Raises ValueError when column 1 (the EIDR ID) is empty, the line has more than 5 columns, or (since 0.69.0, spec v1.6, operator ruling 2026-10-19) the line would remove ALL of a record's Alt IDs (`ID`, `ID<TAB>`, `ID<TAB><TAB>`, a Domain or Relation with no Type), names Proprietary without a Domain, gives a Domain on a named-type removal, gives a Relation on any removal, or gives a Value with no Type. Unlike `parse_line` it trims each column, so the two parsers can return different strings for the same addition line.

**Notes.** Before 0.69.0 an empty Type meant "remove every Alt ID" and `ID<TAB>Proprietary<TAB><TAB>Domain` removed every Proprietary Alt ID whatever its domain; both are now refused or scoped as above. A caller applying a Proprietary removal must match the domain as well as the type (`AltIdRemoval.domain`).

### `parse_line`

<!-- dict:eidr_core.altidtool_io.parse_line -->
```python
def parse_line(line: str) -> AltIdRow
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `line` | `str` | required | One AltIDTool line of 3, 4 or 5 tab-separated columns. Trailing `\r` and `\n` are stripped; nothing else is trimmed. |

**Returns** `AltIdRow` -- The row, with missing trailing columns set to `""`. Column text is kept exactly as found, surrounding spaces included.
<!-- /dict -->

**Does.** Parses one 3-, 4- or 5-column AltIDTool addition line back into an AltIdRow. Raises ValueError for any other column count, which catches blank lines, 1- or 2-column removals and `//` comments with fewer than 2 tabs. It also accepts the retired BMRtoAltID fixed-5 dialect with empty trailing columns. Since 0.68.0 it also raises ValueError for an empty or whitespace-only Value (spec v1.1 reads that line as a removal) and for a line whose first column starts with `//` (a comment). Since 0.89.0 it also refuses an empty or whitespace-only EIDR ID, with `parse_edit_line`'s message ("no EIDR ID in column 1"). A malformed but non-empty EIDR ID is still returned as found. Columns come back verbatim, untrimmed, so `format_line(*parse_line(line)) == line` for any line it accepts; `parse_edit_line` trims each column, so the two differ on a padded line (owner ruling 2026-12-02).

**Notes.** Before 0.68.0 an empty-Value line came back as an `AltIdRow` with `value=""`, and a `//` comment holding 2 to 4 tabs as a row with `eidr_id` starting `//`; a caller that relied on that now gets ValueError. Use `parse_edit_line` for any file that may contain removals or comments.

### `write_lines`

<!-- dict:eidr_core.altidtool_io.write_lines -->
```python
def write_lines(path: str | os.PathLike[str], rows: Iterable[AltIdRow | tuple[str, ...]]) -> int
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str]` | required | File to write. It is opened for writing, so an existing file is overwritten. The parent directory must already exist. |
| `rows` | `Iterable[AltIdRow \| tuple[str, ...]]` | required | Rows in `format_line` argument order: `AltIdRow` objects, or plain tuples of 3 to 5 strings `(eidr_id, alt_type, value[, domain[, relation]])`. A generator works. |

**Returns** `int` -- The number of lines written. An empty `rows` returns 0 and still leaves an empty file.
<!-- /dict -->

**Does.** Writes rows to `path` as an AltIDTool input file (UTF-8, LF line endings, no header) and returns the count. Each row is unpacked into `format_line`. A tuple with fewer than 3 or more than 5 items raises TypeError at that row, leaving a partly written file.

### `AltIdRemoval` (class)

<!-- dict:eidr_core.altidtool_io.AltIdRemoval -->
```python
class AltIdRemoval(NamedTuple)
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | EIDR ID of the record whose Alt IDs are removed (column 1). |
| `alt_type` | `str` | `""` | Type whose Alt IDs are removed (`IMDB`, ..., or `Proprietary` with a `domain`). `parse_edit_line` never returns `""` since 0.69.0 (remove-all is refused); the default exists for compatible construction. |
| `domain` | `str` | `""` | For a Proprietary removal, the one domain whose Alt IDs are removed (since 0.69.0); `""` for a named-type removal. |
<!-- /dict -->

**Does.** Represents one AltIDTool removal line, as returned by `parse_edit_line`. Portfolio producers never emit removals; the python-tools `AltIDTool` reads them. This module has no formatter for removals.

### `AltIdRow` (class)

<!-- dict:eidr_core.altidtool_io.AltIdRow -->
```python
class AltIdRow(NamedTuple)
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | EIDR Content ID that receives the Alt ID (column 1). |
| `alt_type` | `str` | required | Named Alt ID type or `Proprietary` (column 2). |
| `value` | `str` | required | The identifier value (column 3). |
| `domain` | `str` | `""` | altIdDomain for `Proprietary` rows (column 4). `""` for named types. |
| `relation` | `str` | `""` | Relation (column 5). `""` means IsSameAs. |
<!-- /dict -->

**Does.** Holds one AltIDTool addition line as a NamedTuple in column order. The field order matches `format_line`, so `format_line(*row)` composes the line and `write_lines` accepts rows directly. `parse_line` and `parse_edit_line` return it.

### `identity_relation_sql`

<!-- dict:eidr_core.altidtool_io.identity_relation_sql -->
```python
def identity_relation_sql(column: str = "relation") -> str
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `column` | `str` | `"relation"` | The column to test: a plain identifier, optionally table-qualified (`a.relation`). Anything else raises `ValueError`, since this builds SQL text. |

**Returns** `str` -- `(<column> IS NULL OR <column> = '' OR <column> = 'IsSameAs')`, parenthesised so it can be ANDed safely.
<!-- /dict -->

**Does.** Returns the identity-relation test as a SQL condition for mirror queries. It compares `IsSameAs` exactly, as the mirror stores it; the Python `is_identity_relation` also folds case and whitespace. Use it instead of writing the condition by hand: a NULL-only form hid 69.6% of IMDb identity links on 2026-09-23.

**When not to use.** A query meant to ride one of the mirror's partial identity indexes (whose predicate is `relation IS NULL OR relation = 'IsSameAs'`) must repeat that predicate verbatim, because the extra `= ''` term falls outside such an index. The term matches nothing today (0 empty relations since MCP's 2026-09-23 repair). But check the plan before relying on it: the portfolio's identity lookup by Alt ID value (`altid_audit.MirrorClient.lookup_alt_ids`, `lookup.claimants_of`) is driven by the plain `alt_id` index whatever the predicate's wording (BMRtoAltID, EXPLAIN ANALYZE on the live mirror, 2026-10-16), so no measured query rides the partial index. Queries keyed on `content_id` are safe with this helper, which is what BMR-Review's and eidr-dq's are.

### `is_identity_relation`

<!-- dict:eidr_core.altidtool_io.is_identity_relation -->
```python
def is_identity_relation(relation: object) -> bool
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `relation` | `object` | required | An Alt ID's relation as read: `None`, a string, or any value (it is converted with `str()`). |

**Returns** `bool` -- True for `None`, an empty or whitespace-only value, or `IsSameAs` in any case; False for every other relation.
<!-- /dict -->

**Does.** Tests whether an Alt ID with this relation is an identity link (altidtool-format rule 1: a blank relation means `IsSameAs`). It is the one Python definition; `compare.cmp_alt_ids` uses it since 0.47.0. Do not write `relation in ("", "IsSameAs")` again: the copies across the portfolio are where this went wrong.

### `emission_problem`

<!-- dict:eidr_core.altidtool_io.emission_problem -->
```python
def emission_problem(row: AltIdRow, *, source: str = "") -> tuple[str, str] | None
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `row` | `AltIdRow` | required | The line to check. |
| `source` | `str` | `""` (keyword-only) | Where the Alt ID came from (a BMR sheet's column header); when given, a missing-Type detail names that column's Domain. |

**Returns** `tuple[str, str] | None` -- `(error_class, detail)`, or None when the line can be written.
<!-- /dict -->

**Does.** Checks a line against what the registry will take, in this order: `MISSING_ALT_ID_TYPE` (AltIDTool needs a Type), `ALT_ID_SYSTEM_ASSIGNED` (a `ShortDOI`, in any case: the registry assigns it and it must never be supplied; operator, 2026-11-28), `ALT_ID_INVALID_RELATION` (a non-blank relation, trimmed, that is not exactly one of `ALT_ID_RELATIONS`: `isSameAs` and a stray QID are both refused; 2026-11-28), then `NON_ASCII_VALUE` (its input is ASCII), naming the first offending field. The source's defects come before the transport's limit. Extracted from BMRtoAltID's `emit.py` (C5 item 13), because every producer of the format needs it; C5, BMRtoAltID and merge rule 18.7 all refuse through it, so they cannot disagree. Run it before `format_line`; the audit already does. Since 2026-11-28 it returns a class for lines it passed before (a ShortDOI; a relation outside the schema): a caller that maps classes to report columns needs the two new ones.

### `format_removal`

<!-- dict:eidr_core.altidtool_io.format_removal -->
```python
def format_removal(eidr_id: str, alt_type: str, domain: str = "") -> str
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | Column 1: the EIDR ID of the record losing the Alt IDs. Refused when empty, padded, starting with `//`, or holding a tab or line break. |
| `alt_type` | `str` | required | Column 2: a named type (`IMDB`, `ISAN`, ...) or `Proprietary` (any case). Refused when empty: a removal with no Type would remove every Alt ID on the record. |
| `domain` | `str` | `""` | Column 4, for `Proprietary` only, and required there: the domain whose Proprietary Alt IDs go. Refused on a named type. |

**Returns** `str` -- One line with no trailing newline: `ID<TAB>Type` for a named type, `ID<TAB>Proprietary<TAB><TAB>Domain` for one Proprietary domain.
<!-- /dict -->

**Does.** Composes one removal line for an AltIDTool edit file, in one of the two forms spec v1.6 accepts, and raises ValueError for every other. The verdict comes from `parse_edit_line`: the writer composes the line, parses it back, and refuses it unless it reads back as exactly `AltIdRemoval(eidr_id, alt_type, domain)`, so the writer and the parser cannot disagree. A refused form raises with the parser's own reason (a remove-all, Proprietary with no Domain, a Domain on a named type). It also refuses a tab, CR or LF inside any field (which would change the line's columns or split it), padding the parser would trim, and an ID starting with `//` (which the parser takes for a comment). Stdlib only; the vendored copy carries it.

### `apply_altid_corrections`

<!-- dict:eidr_core.altidtool_io.apply_altid_corrections -->
```python
def apply_altid_corrections(alt_type: str, value: str, domain: str = "") -> tuple[str, str, str]
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `alt_type` | `str` | required | The Alt ID Type as supplied (`AMG`, `ISAN`; anything else passes through). |
| `value` | `str` | required | The value as supplied. |
| `domain` | `str` | `""` | The domain; returned unchanged unless the ISAN correction sets one. |

**Returns** `tuple[str, str, str]` -- `(alt_type, value, domain)`, corrected or unchanged.
<!-- /dict -->

**Does.** Applies eidr-wikidata's corrections, verbatim (extracted 2026-11-28 from its `bmr/validator.py`): `AMG` gets its first character upper-cased (`v123` -> `V123`; the schema pattern `[VE]\d{1,9}` is case-sensitive), and an `ISAN` that is twelve characters once dashes and spaces are removed (a serial, which the ISAN type cannot hold) becomes `Proprietary` in domain `isan.org/serial`. Everything else comes back unchanged. A caller must report a correction where a human sees it: merge rule 18.7 applies it before validating and records it in `skipped` under the supplied key. eidr-wikidata still runs its own copy; adopting this one is its next step.

### `offered_once`

<!-- dict:eidr_core.altidtool_io.offered_once -->
```python
def offered_once(alts: Iterable[AltId]) -> tuple[list[AltId], frozenset[tuple[str, str, str]]]
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `alts` | `Iterable[AltId]` | required | The Alt IDs one source offers for one record, in source order. |

**Returns** `tuple[list[AltId], frozenset[tuple[str, str, str]]]` -- `(unique, split)`: the Alt IDs with exact repeats dropped (the first copy whose relation the registry accepts as written is kept, in the first occurrence's place; the first occurrence when none is), and the `kind_key`s offered under more than one relation.
<!-- /dict -->

**Does.** The operator's rule of 2026-11-24 in one place: one Kind+value never sits on a record twice. A repeat under the same relation (blank and `IsSameAs` are one; other names fold case) is one Alt ID. Of repeats whose relations differ only in case, the copy kept is the first that `emission_problem` would accept (blank, or spelled exactly as in `ALT_ID_RELATIONS`), so `deprecated`, `Deprecated` keeps `Deprecated` in either column order (2026-11-29; before, the first occurrence was kept, the emission check refused it, and C5 wrote nothing where merge wrote `Deprecated`). Under two relations the source contradicts itself, and the caller withholds EVERY copy of each Kind+value in `split` (`ALT_ID_RELATION_CONFLICT`). A blank value is never in `split`: the emission or schema check refuses it anyway. Use it instead of writing the loop: it was three drifting copies (C5's private `_unique`, merge rule 18's inline block, BMRtoAltID's `extract.offered_once`) until 2026-11-28; C5 and merge call it now, and the return shape is BMRtoAltID's so it can switch unchanged.

### `value_uri_problem`

<!-- dict:eidr_core.altidtool_io.value_uri_problem -->
```python
def value_uri_problem(value: str) -> str | None
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `value` | `str` | required | The Alt ID value; trimmed before the checks. |

**Returns** `str | None` -- the reason as prose (`empty value`, `internal whitespace ...`, `invalid URI characters ...`, `entity reference syntax ...`), or None when the value is safe.
<!-- /dict -->

**Does.** The value checks of eidr-wikidata's `validate_alt_id`, extracted 2026-11-28 and verbatim in its order: empty, internal whitespace, a character not allowed unescaped in a URI (braces, square brackets, pipe, backslash, caret, backtick, angle brackets), entity-reference syntax (`Entity[`). Merge rule 18.7 applies it to Proprietary values only, as `ALT_ID_INVALID_VALUE`; do not apply it to a named type, which its schema pattern governs (a SICI-style DOI legitimately holds `<` and `>`). eidr-wikidata's domain policies (excluded domains, a Wikidata property as domain) are not part of it.

### `ALT_ID_RELATIONS` (constant)

<!-- dict:eidr_core.altidtool_io.ALT_ID_RELATIONS -->
Defined in `src/eidr_core/altidtool_io/__init__.py`.

**Value** `ALT_ID_RELATIONS: frozenset[str] = frozenset({ "ContainsAllOf", "ContainsPartOf", "DepictsEvent", "Deprecated", "Duplicate...` -- the relations `alternateIDRelationType` allows in the bundled EIDR 2.7.0 `common.xsd`, case-sensitive as the XSD is. A literal so the module vendors; `tests/test_altidtool_io.py` asserts it equals the enumeration merge reads. A blank relation is not in it and means `IsSameAs`.
<!-- /dict -->

### `action_problem`

<!-- dict:eidr_core.altidtool_io.action_problem -->
```python
def action_problem(action: AltIdAction) -> tuple[str, str] | None
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `action` | `AltIdAction` | required | An action, as `parse_actions` returns it. |

**Returns** `tuple[str, str] | None` -- `(error_class, detail)` for the first check the written Alt ID fails, or None (always None for a removal).
<!-- /dict -->

**Does.** Applies the emission checks to what the action WRITES: ADD the new Alt ID, RETYPE the Alt ID after the move (its type, `new_value` or `value`, `new_domain` or `domain`, its target relation), SET_RELATION the target with `new_relation`, CLEAR_RELATION the target with no relation (0.102.0; a ShortDOI target is refused). `emission_problem` first (`MISSING_ALT_ID_TYPE`, `ALT_ID_SYSTEM_ASSIGNED` for ShortDOI, `ALT_ID_INVALID_RELATION`, `NON_ASCII_VALUE`), then `value_uri_problem` on a new Proprietary value, as `ALT_ID_INVALID_VALUE` (merge's class for it). `parse_actions` does not run it, so a tool can withhold one record and go on; `format_action` refuses what it rejects. New in 0.94.0 (altidtool-format v1.7).

### `format_action`

<!-- dict:eidr_core.altidtool_io.format_action -->
```python
def format_action(action: AltIdAction, columns: Sequence[str] = ACTION_COLUMNS) -> str
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `action` | `AltIdAction` | required | The edit to write. Its `action` must be canonical (aliases are read, never written). |
| `columns` | `Sequence[str]` | `ACTION_COLUMNS` | Canonical column names, in the order to write: `ACTION_COLUMNS`, or that plus `Relation`. Write the header as `"\t".join(columns)`. |

**Returns** `str` -- the row's cells joined by tabs, without a newline.
<!-- /dict -->

**Does.** Composes one actions-file row and refuses (`ValueError`) anything the reader would refuse or read differently: an alias or unknown action, every refusal `parse_actions` makes, a non-blank field with no column in `columns` (a target `relation` needs `Relation`), a tab or line break inside a field, surrounding whitespace (the reader trims it), non-canonical or repeated column names, and an Alt ID `action_problem` rejects. So `parse_actions([header, line])` yields exactly `action` whenever this returns. New in 0.94.0 (altidtool-format v1.7).

### `parse_actions`

<!-- dict:eidr_core.altidtool_io.parse_actions -->
```python
def parse_actions(lines: Iterable[str]) -> Iterator[AltIdAction]
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `lines` | `Iterable[str]` | required | The file's lines, header first, with or without their terminators (an open text file works; LF and CRLF are both read). |

**Returns** `Iterator[AltIdAction]` -- the actions in file order, one per non-blank row; a generator, so a refusal raises when its row is reached.
<!-- /dict -->

**Does.** Reads the actions dialect (altidtool-format v1.7; `CLEAR_RELATION` since v1.8): the first non-blank line is the header, and columns are mapped by NAME in any order (`ACTION_COLUMNS` plus the optional `Relation`; the aliases `EIDR_ID`, `Type`, `Domain` and `Reason` stand for `Content_ID`, `Id_Type`, `Current_Domain` and `Note`). Cells are trimmed; a UTF-8 BOM before the header and blank lines are ignored; a short row reads its missing cells as empty. eidr-wikidata's ten action names are aliases: the action comes back canonical and the original name is appended to `note` in square brackets after a space (`AlloCiné (P1265) [CASE_FIX]`); `ADD_ALTID`'s `New_Value`/`New_Domain` become `value`/`domain`, and `SET_RELATION_DEPRECATED` sets `Deprecated`. Raises `ValueError` naming the line for: no `Action` column (the message says a v1.6 line file goes to `parse_edit_line`), no `Content_ID`, an unknown or repeated column, more cells than the header, an unknown action, a field the action needs that is empty or has no column, a field it does not take, and v1.6's refusals (no remove-all, no Proprietary removal without a domain). Emission is not checked here: ask `action_problem`. New in 0.94.0.

### `write_actions`

<!-- dict:eidr_core.altidtool_io.write_actions -->
```python
def write_actions(path: str | os.PathLike[str], actions: Iterable[AltIdAction]) -> int
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str]` | required | The file to write (UTF-8, LF; replaced if it exists). |
| `actions` | `Iterable[AltIdAction]` | required | The actions to write, in order. |

**Returns** `int` -- the number of actions written.
<!-- /dict -->

**Does.** Writes the header and one row per action through `format_action`. The columns are `ACTION_COLUMNS`, with `Relation` after `Current_Domain` only when some action carries a target relation, so a file that needs none has exactly the canonical header. Every row is composed before the file is opened, so a refused action raises `ValueError` and nothing is written. `parse_actions` reads the file back to the same actions. New in 0.94.0.

### `AltIdAction` (class)

<!-- dict:eidr_core.altidtool_io.AltIdAction -->
```python
class AltIdAction(NamedTuple)
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `action` | `str` | required | Canonical: `ADD`, `REMOVE`, `REMOVE_TYPE`, `REMOVE_DOMAIN`, `RETYPE`, `SET_RELATION` or `CLEAR_RELATION` (0.102.0). |
| `eidr_id` | `str` | required | `Content_ID`: the record edited. |
| `alt_type` | `str` | `""` | `Id_Type`: the Alt ID type. |
| `value` | `str` | `""` | `Value`: the target's value, or the value ADD adds. |
| `domain` | `str` | `""` | `Current_Domain`: the target's domain, or the domain ADD adds (Proprietary only). |
| `relation` | `str` | `""` | `Relation`: narrows a target to that relation; blank matches any. Never set on ADD. |
| `new_domain` | `str` | `""` | `New_Domain`: RETYPE's new domain (Proprietary only). |
| `new_value` | `str` | `""` | `New_Value`: RETYPE's new value; blank keeps the value. |
| `new_relation` | `str` | `""` | `New_Relation`: ADD's relation (blank is IsSameAs), or the relation SET_RELATION sets (never blank). CLEAR_RELATION takes none. |
| `note` | `str` | `""` | `Note`: free text, never sent to the registry; an aliased action's original name is appended as ` [NAME]`. |
<!-- /dict -->

**Does.** One edit of one record's Alt IDs, as a row of the actions dialect (altidtool-format v1.7). A NamedTuple in the style of `AltIdRow`: the record, the Alt ID, then what changes. The TARGET of REMOVE, RETYPE, SET_RELATION and CLEAR_RELATION is `(alt_type, domain, value)`, compared case-insensitively, narrowed to `relation` when that is not blank. CLEAR_RELATION (v1.8, 0.102.0) removes the target's relation in place: the Alt ID then has no relation. What each action requires and refuses is in the spec's table; `parse_actions` and `format_action` enforce it. New in 0.94.0.

### `ACTION_COLUMNS` (constant)

<!-- dict:eidr_core.altidtool_io.ACTION_COLUMNS -->
Defined in `src/eidr_core/altidtool_io/__init__.py`.

**Value** `ACTION_COLUMNS: tuple[str, ...] = ( "Action", "Content_ID", "Id_Type", "Value", "Current_Domain", "New_Domain", "New_Valu...` -- the canonical header of the actions dialect, in order: `Action`, `Content_ID`, `Id_Type`, `Value`, `Current_Domain`, `New_Domain`, `New_Value`, `New_Relation`, `Note` (ruled 2026-12-04; eidr-wikidata's names). The optional `Relation` column is not in it; `write_actions` adds it after `Current_Domain` when needed.
<!-- /dict -->

### `canonical_domain`

<!-- dict:eidr_core.altidtool_io.canonical_domain -->
```python
def canonical_domain(domain: object) -> str
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `domain` | `object` | required | An Alt ID domain as the registry or a sheet states it. `None` and blank are accepted. |

**Returns** `str` -- The canonical spelling of the domain's group (`warnerbros.com/MPM`), or the input trimmed and otherwise unchanged.
<!-- /dict -->

**Does.** For display and for writing a NEW Alt ID. It keeps case, so it is not a comparison key; compare with `domain_key`. It does not mean existing records should be rewritten: the ruling is "compare as equal".

### `domain_key`

<!-- dict:eidr_core.altidtool_io.domain_key -->
```python
def domain_key(domain: object) -> str
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `domain` | `object` | required | An Alt ID domain as the registry or a sheet states it. `None` and blank are accepted. |

**Returns** `str` -- The comparison key. `""` for `None` or blank.
<!-- /dict -->

**Does.** Use it wherever two Alt IDs' domains are compared: `domain_key(a) == domain_key(b)`. A domain in no group gives its own trimmed, case-folded form, which is how the portfolio compared domains before, so adopting it changes nothing for any other domain. The groups are declared in `equivalent_domains.json` beside the module, each with the operator's ruling; today there is one, `wbd.com/MPM` = `warnerbros.com/MPM` (operator, 2026-12-16). Fold at comparison, not when a record is normalized: a record keeps the domain the registry states, because the review page shows it and a merge writes it. With the fold, two different values under the two spellings disagree as two values under one domain do.

### `equivalent_domains`

<!-- dict:eidr_core.altidtool_io.equivalent_domains -->
```python
def equivalent_domains(domain: object) -> tuple[str, ...]
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `domain` | `object` | required | An Alt ID domain as the registry or a sheet states it. `None` and blank are accepted. |

**Returns** `tuple[str, ...]` -- The group's spellings, case-folded, canonical first; a 1-tuple for a domain in no group; `()` for blank.
<!-- /dict -->

**Does.** For a query that must find the domain as the registry stores it, for example `lower("domain") IN (...)`. A probe by the canonical form alone would miss every record registered under the other spelling (about 9,900 under `wbd.com/MPM` on 2026-12-15).

## `eidr_core.bmr_io`

<!-- dict-module:eidr_core.bmr_io -->
Source `src/eidr_core/bmr_io/__init__.py`. Public names: 24 functions, 9 classes, 9 constants (declared by `__all__`). Some are defined in, and also importable from: `src/eidr_core/bmr_io/subset.py`, `src/eidr_core/bmr_io/writer.py`.
<!-- /dict-module -->

**Purpose.** The one shared implementation for reading, writing and editing EIDR BMR workbooks: the Template-22 `.xlsx` sheets the BMR tool registers from. It holds the workbook surgery (extracted 2026-08-03 from eidr-wikidata `bmr/writer.py`, replacing a copy in BMR-Review that had drifted), the reader half (2026-08-06; the streaming `open_sheet` was contributed by BMRtoAltID), parent-reference resolution, the Template-22 facts and the writer composition (2026-09-11, from eidr-wikidata, with BMR-Review as second consumer), and the row-subset copy (2026-09-11, for BMRtoAltID). It is shared because several projects read or write these sheets and their private copies drifted: header scans that stopped at the first blank cell, family pairing that shifted companion columns, and routing tables that disagreed on Compilation.

**Use it when.**
* You read a BMR sheet: `open_sheet` (streaming, with absolute row numbers) or `read_sheet` (materialized); `read_headers` or `header_map` for the header row alone.
* You pair the columns of a repeating family (`Alternate Title N` with `Alt Title Language N`, and so on): `family_layout`.
* You resolve `Parent EIDR/Row ID`: build an index with `index_rows`, then call `resolve_parent` or `parent_chain`.
* You write rows onto a Template-22 sheet: map each row to `{column name: value}` in your project, route it with `template_for_creation_type`, then call `write_sheet`.
* You send some rows of an existing BMR sheet onward (`subset_rows`), write one column back into a sheet (`fill_column`), or want to know first whether a sheet conforms (`check_sheet`; `required_headers` lists the columns it requires).
* You flatten records into a wide repeat-group layout: `RepeatPlan` plus `pad_groups`.

**Do not use it when.**
* You are deciding WHAT a row says: field mapping, value trimming, blank sentinels, the "." to Proprietary domain split, ShortDOI filtering, IMDb/ISAN singleton promotion, sheet auto-detection. That is consumer policy and stays in your project.
* You need a Service template sheet: `TEMPLATES` deliberately leaves it out.
* Your sheet's headers are not on row 3 (a workbook round-tripped through review). Find the header row yourself, then pass `header_row=` to `open_sheet` / `read_sheet` / `read_headers`, or call `header_map` on that row. `check_sheet`, `subset_rows`, `fill_column`, `write_sheet` and `expand_family` all assume row 3.
* Do not reimplement a header scan, a numbered-family regex, a `Parent EIDR/Row ID` lookup, a creation-type routing table or a zip-level worksheet swap. Call `header_map` / `read_headers`, `family_layout` / `count_family`, `resolve_parent`, `template_for_creation_type`, `transplant`.
* Do not rebuild a subset of a BMR sheet from parsed records. Copy it with `subset_rows`, which cannot lose a column you never parsed.

**Used by.**
<!-- dict-usedby:eidr_core.bmr_io -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `DATA_START`, `families_for`, `fix_shared_strings`, `HEADER_ROW`, `write_sheet`, (the module)
* **BMR-Review**: `families_for`, `header_map`, `index_rows`, `read_headers`, `resolve_parent`, `template_for_creation_type`, `write_sheet`
* **BMRtoAltID**: `ASSIGNED_ID_COLUMN`, `check_sheet`, `DATA_START`, `family_layout`, `fill_column`, `HEADER_ROW`, `open_sheet`, `required_headers`, `ROW_ID_COLUMN`, `SHEET_TO_TEMPLATE`, `subset_rows`, `TemplateMismatch`, `TEMPLATES`
* **eidr-dq**: `pad_groups`, `RepeatPlan`
* **eidr-imdb**: `DATA_START`, `HEADER_ROW`, `TEMPLATES`, `write_sheet`
* **eidr-tvmaze**: `read_sheet`, `write_sheet`, (the module)
* **eidr-wikidata**: `count_family`, `DATA_START`, `expand_family`, `families_for`, `family_layout`, `fix_shared_strings`, `HEADER_ROW`, `pad_groups`, `read_headers`, `read_sheet`, `RepeatPlan`, `rightmost_in`, `SCHEMA_MAX`, `transplant`, `write_sheet`
* **python-tools**: (vendors the module, pin `5daffa7`)
* **XML_to_JSON**: `DATA_START`, `HEADER_ROW`, `index_rows`, `read_headers`, `read_sheet`, `resolve_parent`, `SHEET_TO_TEMPLATE`, `template_for_creation_type`, `TEMPLATES`, `write_sheet`
<!-- /dict-usedby -->

**Specs.** No versioned spec governs this module. `specs/merge-rules.md` (DRAFT) makes `SCHEMA_MAX` (as `write_sheet` uses it) the per-family caps of the planned merge engine, never the .NET tool's hardcoded caps, and requires the planned B5 mapper to read families sparsely, as `family_layout` does. `specs/vendoring.md` 1.1.0 section 6 notes that a vendored `bmr_io.read_sheet` still needs openpyxl. `specs/merge-rules.md` also plans for python-tools' `MergeTool` to vendor `bmr_io` (S4), and since 0.49.0 it is vendorable: the comments that named its own package are reworded, and `resolve_parent` needs `ids` vendored with it (list both).

### `check_sheet`

<!-- dict:eidr_core.bmr_io.check_sheet -->
```python
def check_sheet(src_xlsx: str, sheet_name: str) -> SheetCheck
```

Defined in `src/eidr_core/bmr_io/subset.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `src_xlsx` | `str` | required | Path of the BMR workbook to check. A missing file raises `FileNotFoundError`. |
| `sheet_name` | `str` | required | Data tab name exactly as `SHEET_TO_TEMPLATE` spells it (`"Episodics"`, `"Stand-Alone Works"`, ...). It selects the template; any other name raises `TemplateMismatch`. |

**Returns** `SheetCheck` -- the template key resolved from the tab name, the row-3 header map, the extra columns and the missing optional columns. Nothing is written.
<!-- /dict -->

**Does.** Checks, without writing, whether `subset_rows` or `fill_column` would accept a sheet, and reports its columns. Raises `TemplateMismatch` when the tab name is not a Template-22 data sheet, the workbook has no such tab, or a required column (see `required_headers`) is missing from row 3; raises `FileNotFoundError` for a missing file. Opens the file read-only and needs openpyxl (the `bmr` extra); the sheet's declared `<dimension>` is discarded first (since 0.68.0), so a sheet with none, or a stale one, is judged on its real header row as `subset_rows` judges it. It runs the same conformance function as `subset_rows` and `fill_column`, so a sheet that passes here passes their conformance check too; their own argument checks (an unknown `column` or `blank_columns` name) still apply.

### `count_family`

<!-- dict:eidr_core.bmr_io.count_family -->
```python
def count_family(headers: dict[int, str], primary: str) -> int
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `headers` | `dict[int, str]` | required | Header map `{column: header text}`, as `read_headers` returns it. |
| `primary` | `str` | required | The family's primary column name without a number, e.g. `"Alternate Title"`. |

**Returns** `int` -- the highest group number present (a bare `primary` header counts as 1); 0 when the family is absent.
<!-- /dict -->

**Does.** Returns how many numbered groups of a column family a header map carries, as the highest group number. Gaps do not lower the count: headers `Alt ID 1` and `Alt ID 3` give 3. A header that starts with `primary` and a space but has a non-integer suffix (`Associated Org Role 1` for primary `Associated Org`) is ignored.

### `expand_family`

<!-- dict:eidr_core.bmr_io.expand_family -->
```python
def expand_family(ws: Any, primary: str, anchor_members: list[str], insert_members: list[str], want: int, headers: dict[int, str], *, header_row: int = HEADER_ROW) -> None
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `ws` | `Any` | required | Open openpyxl worksheet (not read-only); modified in place. |
| `primary` | `str` | required | Family primary column; `count_family` on it gives the current group count. |
| `anchor_members` | `list[str]` | required | Every column group 1 carries, without numbers. New groups go after the rightmost column matching any of them. |
| `insert_members` | `list[str]` | required | Columns each new group adds, in order; each is written as `"{member} {n}"`. |
| `want` | `int` | required | Target group count. Nothing happens when it is not above the current count. |
| `headers` | `dict[int, str]` | required | Header map for `ws`; updated in place to match the inserted columns. |
| `header_row` | `int` | `HEADER_ROW` (keyword-only) | Row the new header names are written to (since 0.68.0). Pass the row `headers` was read from; the default is the template's row 3. |

**Returns** `None` -- the worksheet and `headers` are changed in place.
<!-- /dict -->

**Does.** Inserts columns so a family reaches `want` groups, writing the new header names on `header_row` (row 3 by default). New groups of `len(insert_members)` columns are packed one after another, starting right after the rightmost anchor column. If no anchor column exists it logs a warning and returns without raising. Before 0.68.0 the headers always went to row 3, whatever row the sheet's real headers were on.

**Notes.** Prefer `write_sheet`, which sizes and expands every family from the rows and reports what grew. An incomplete `anchor_members` lands new groups too far left (see `Family`).

### `families_for`

<!-- dict:eidr_core.bmr_io.families_for -->
```python
def families_for(template: str, *, insert_members: Mapping[str, Sequence[str]] | None = None) -> list[Family]
```

Defined in `src/eidr_core/bmr_io/writer.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `template` | `str` | required | A `TEMPLATES` key: `"episodic"`, `"non_episodic"`, `"edit"`, `"clip"`, `"manifestation"` or `"compilation"`. Anything else raises `KeyError`. |
| `insert_members` | `Mapping[str, Sequence[str]] \| None` | `None` (keyword-only) | Per-family override of the columns each new group adds, keyed by family primary. Each value must be a subset of that family's anchor members and must include the primary. `None` means no overrides. |

**Returns** `list[Family]` -- the template's families in template order, overrides applied; a new list on every call.
<!-- /dict -->

**Does.** Returns one template's column families, optionally narrowing which columns new groups add. Raises `KeyError` for an unknown template key, and `ValueError` when an override names a family not on the template, names a column outside that family, or leaves out the primary column. Pass the result to `write_sheet(families=...)`; eidr-wikidata uses it to leave `Alt Title Class` and `Relation` out of groups 2 and up.

### `family_layout`

<!-- dict:eidr_core.bmr_io.family_layout -->
```python
def family_layout(header_names: Iterable[str], members: Sequence[str]) -> dict[int, dict[str, str]]
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `header_names` | `Iterable[str]` | required | Header texts to scan, e.g. `headers.values()` or a row dict's keys. Compared exactly, not trimmed. |
| `members` | `Sequence[str]` | required | The family's column names without numbers, e.g. `["Alternate Title", "Alt Title Language", "Alt Title Class"]`. |

**Returns** `dict[int, dict[str, str]]` -- `{group number: {member: actual header text}}`. Groups with no matching header, and members missing from a group, are absent (sparse).
<!-- /dict -->

**Does.** Maps a repeating family's headers to `{group number: {member: header}}`, keeping the sheet's own group numbers. A bare member name counts as group 1; `"Member N"` (whitespace, then digits) is group N and wins over the bare form for group 1. Gaps are kept, so a blank group 1 cannot shift group 2's companion columns. Pair companions by group number first, and only then densify into a list if you need one.

### `fill_column`

<!-- dict:eidr_core.bmr_io.fill_column -->
```python
def fill_column(src_xlsx: str, dst_xlsx: str, sheet_name: str, column: str, values: Mapping[int, object]) -> FillReport
```

Defined in `src/eidr_core/bmr_io/subset.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `src_xlsx` | `str` | required | Path of the BMR workbook to copy. Must exist; never modified. |
| `dst_xlsx` | `str` | required | Output path. Overwritten by the copy; deleted if the call fails after copying (a refusal before the copy, such as an unknown tab name or a missing source, leaves an existing file alone). Must differ from `src_xlsx` (`shutil.SameFileError` otherwise). |
| `sheet_name` | `str` | required | Data tab name from `SHEET_TO_TEMPLATE`; selects the template for the conformance check. |
| `column` | `str` | required | Exact row-3 header of the column to fill, e.g. `"Assigned EIDR ID"`. A name not on the sheet raises `ValueError`. |
| `values` | `Mapping[int, object]` | required | `{absolute sheet row number: value}`, using the row numbers `open_sheet` yields. Values are written as given; `None` clears the cell. `int` keys, or digit strings. |

**Returns** `FillReport` -- rows filled, requested row numbers that are not data rows, and the conformance findings.
<!-- /dict -->

**Does.** Copies a BMR workbook and writes values into one column of one sheet, keyed by absolute sheet row number. Every row is kept and no other column is changed; this is not a subset. Raises `TemplateMismatch` (unknown tab name, tab missing, required column missing), `FileNotFoundError` (missing source) or `ValueError` (unknown column); any failure after the copy deletes `dst_xlsx`. Row numbers below `DATA_START` or past the sheet's last row are listed in `rows_absent` and not written.

**Notes.** The workbook is re-saved by openpyxl and `transplant` swaps in every worksheet of that save, so formula cells keep their formula text but lose their cached values until Excel re-saves the file (a `data_only=True` reader sees `None`). Keys of `values` are converted with `int()` once (since 0.67.0), so a digit-string key such as `"5"` works; a non-numeric string raises `ValueError`.

### `fix_shared_strings`

<!-- dict:eidr_core.bmr_io.fix_shared_strings -->
```python
def fix_shared_strings(xlsx_path: str) -> None
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `xlsx_path` | `str` | required | Path of the `.xlsx` to rewrite in place. |

**Returns** `None` -- the file is rewritten in place, or left untouched when no worksheet has an inline-string cell or an undeclared hyperlink prefix.
<!-- /dict -->

**Does.** Converts inline-string cells in every worksheet of an `.xlsx` to shared-string references, rewriting the file in place. The EPPlus-based BMR tool needs shared strings. It also declares `xmlns:r` on the root of every worksheet that has hyperlinks and lacks it (since 0.120.0). Existing shared strings keep their indices but are re-emitted as plain text (rich-text runs are flattened), and the `[Content_Types].xml` entry for the shared-strings part is added if missing. Writes to a temp file in the same directory, then replaces the original.

**Notes.** If an existing `xl/sharedStrings.xml` fails to parse, it raises `ValueError` and leaves the file untouched (since 0.67.0; it used to rebuild the table from the inline strings, pointing existing shared-string cells at the wrong entries). When the file has no `xl/sharedStrings.xml` (an openpyxl save writes none), the part it creates gets both a `[Content_Types].xml` entry and a relationship in `xl/_rels/workbook.xml.rels` (since 0.67.0; it used to get no relationship). `write_sheet`, `subset_rows` and `fill_column` already call this; call it yourself only after your own openpyxl save plus `transplant`. The rebuilt table's `count` attribute is the workbook's total number of `t="s"` references, cells that were already shared included (since 0.89.0; it counted only the cells this pass converted). Excel, openpyxl and EPPlus ignore it. The `xmlns:r` step exists because openpyxl declares the prefix on each `<hyperlink>` while the C# BMR tool's EPPlus 3.1.2 rewrites those as `<hyperlink ref=".." r:id=".."/>` with no declaration: its `.modified.xlsx` is then not well-formed, Excel's repair opens the sheet empty, and the tool reports no error. A sheet without hyperlinks gets no declaration, and a workbook that needs only the prefix keeps its shared-strings table untouched. If you write hyperlinks with your own openpyxl save into a workbook meant for the C# tool, call this afterwards.

### `header_map`

<!-- dict:eidr_core.bmr_io.header_map -->
```python
def header_map(values: Iterable[Any]) -> dict[int, str]
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `values` | `Iterable[Any]` | required | The cell values of one row, left to right, e.g. a tuple from `iter_rows(values_only=True)`. Non-string values are converted with `str()`. |

**Returns** `dict[int, str]` -- `{1-based integer column: trimmed header text}`; `None`, empty and whitespace-only cells are left out.
<!-- /dict -->

**Does.** Applies the shared header-row policy to a plain row of values, returning `{1-based column: trimmed header}`. A blank cell is skipped without ending the scan, and the columns after it keep their true indices. Keys are integers, never column letters, so `[m[c] for c in sorted(m)]` gives sheet order even past column Z. Use it when you located the header row yourself; BMR-Review finds it by searching for `Unique Row ID`.

**Notes.** Two cells with the same text keep separate keys; if you invert the map to `{name: column}`, the rightmost one wins.

### `index_rows`

<!-- dict:eidr_core.bmr_io.index_rows -->
```python
def index_rows(rows: Iterable[Mapping[str, Any]], row_id_column: str = ROW_ID_COLUMN) -> dict[str, Mapping[str, Any]]
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rows` | `Iterable[Mapping[str, Any]]` | required | Row mappings `{header: value}`, as `read_sheet` or `open_sheet` yield them. |
| `row_id_column` | `str` | `ROW_ID_COLUMN` | Header that holds each row's own ID; default `"Unique Row ID"`. |

**Returns** `dict[str, Mapping[str, Any]]` -- `{trimmed, casefolded Row ID: row mapping}`. Rows with no Row ID are left out; the mappings are the originals, not copies.
<!-- /dict -->

**Does.** Indexes sheet rows by Row ID so `resolve_parent` and `parent_chain` can look parents up. Keys are `str(value).strip().casefold()`, so a reference `"s0007"` finds row `"S0007"`. A duplicate Row ID keeps the first row, so a later row cannot capture children that already point at the earlier one.

**Notes.** Always build the index with this function: `resolve_parent` looks up the casefolded reference, so an index keyed by the original text misses every Row ID that has an uppercase letter (such as `S0007`) or surrounding spaces.

### `max_counts`

<!-- dict:eidr_core.bmr_io.max_counts -->
```python
def max_counts(rows: Iterable[Mapping[str, Any]], families: Sequence[Family]) -> dict[str, int]
```

Defined in `src/eidr_core/bmr_io/writer.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rows` | `Iterable[Mapping[str, Any]]` | required | Mapped rows `{column name: value}` whose family columns are already numbered (`"Domain 4"`). |
| `families` | `Sequence[Family]` | required | Families to count, e.g. from `families_for`. A column counts toward a family when its member name is in that family's `anchor_members`. |

**Returns** `dict[str, int]` -- `{family primary: highest group number holding a non-empty value}`; families with no such value are absent.
<!-- /dict -->

**Does.** Returns the highest group number each family needs across mapped rows, keyed by family primary. Any member column counts: `"Domain 4"` alone means four `Alt ID` groups. `None` and `""` values are ignored (a whitespace-only string counts), and only `"<member> <digits>"` names with a single space count; a bare member name does not.

**Notes.** `write_sheet` calls this itself; you need it only to plan a layout without writing.

### `open_sheet`

<!-- dict:eidr_core.bmr_io.open_sheet -->
```python
def open_sheet(path: str, sheet_name: str, *, header_row: int = HEADER_ROW, data_start: int = DATA_START, stop: str | None = None) -> Iterator[tuple[dict[int, str], Iterator[tuple[int, dict[str, object]]]]]
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str` | required | Path of the `.xlsx` to read. openpyxl's own error propagates for a missing or unreadable file. |
| `sheet_name` | `str` | required | Exact tab name. A missing tab raises `ValueError` listing the tabs found. |
| `header_row` | `int` | `HEADER_ROW` (keyword-only) | 1-based row holding the headers. Pass the discovered row for a sheet whose headers moved off row 3. |
| `data_start` | `int` | `DATA_START` (keyword-only) | 1-based first data row. |
| `stop` | `str \| None` | `None` (keyword-only) | End-of-data rule. `None`: read to the end, skipping blank rows. `"blank_first_col"`: stop at the first row whose column A is empty or whitespace. `"blank_row"`: stop at the first row with no value under any header. `"skip_blank_first_col"` (0.47.0): not a stop -- skip any row whose column A is empty or whitespace and keep reading. Anything else raises `ValueError` before the file is opened. |

**Returns** `Iterator[tuple[dict[int, str], Iterator[tuple[int, dict[str, object]]]]]` -- a context manager yielding `(headers, rows)`. `headers` is `{1-based column: header}`; `rows` lazily yields `(absolute sheet row number, {header: value})` and works only inside the `with` block.
<!-- /dict -->

**Does.** Opens one BMR sheet for streaming reads, yielding the header map and a lazy iterator of numbered row dicts. Use it as `with open_sheet(path, tab) as (headers, rows):`; leaving the block closes the workbook, which on Windows releases the file lock that would otherwise block Excel. The file is opened read-only with `data_only=True`, so a formula cell gives its cached value (`None` if never calculated). Values are raw and untrimmed (str, int, float, datetime, ...); empty cells, `""` values and columns without a header are absent from each dict. The sheet's declared `<dimension>` is ignored (`ws.reset_dimensions()` before reading, since 0.89.0, as `check_sheet` has done since 0.68.0), so a stale or missing dimension no longer truncates rows or columns. A header row that yields no headers logs a warning naming `header_row=`, and the sheet then yields no rows (since 0.89.0); it does not raise, because multi-tab readers open tabs that legitimately have none.

**Notes.** Duplicate headers: the last NON-EMPTY cell wins (eidr-core ruling 2026-11-28, audit #23). Of two columns with the same header (after trimming), a row's value is the rightmost one that holds a value; an empty cell never overwrites a value to its left. A reader that takes the last cell even when empty disagrees on the same sheet, so do not mix the two. Row numbers jump over blank rows that `stop=None` skipped. Keep them: they are what `subset_rows` and `fill_column` take, and what an operator sees in Excel. Needs openpyxl (the `bmr` extra); importing `eidr_core.bmr_io` does not.

### `pad_groups`

<!-- dict:eidr_core.bmr_io.pad_groups -->
```python
def pad_groups(items: Sequence[Any], count: int, width: int, fill: str = "") -> list[Any]
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `items` | `Sequence[Any]` | required | One record's groups for one family: each a tuple or list of `width` cells, or a single value when `width` is 1. |
| `count` | `int` | required | Number of groups to emit, usually `RepeatPlan.get(family)`. |
| `width` | `int` | required | Cells per group. |
| `fill` | `str` | `""` | Value put in every cell of a missing group. |

**Returns** `list[Any]` -- a flat list of exactly `count * width` cells.
<!-- /dict -->

**Does.** Flattens one family's values to exactly `count` groups of `width` cells, padding missing groups with `fill`. Raises `ValueError` when a tuple or list item has the wrong number of cells, or when a single value is given with `width` other than 1. Items beyond `count` are dropped without warning, so size `count` with `RepeatPlan` over the same records first.

### `parent_chain`

<!-- dict:eidr_core.bmr_io.parent_chain -->
```python
def parent_chain(row: Mapping[str, Any], index: Mapping[str, Mapping[str, Any]], *, parent_column: str = PARENT_COLUMN, assigned_id_column: str = ASSIGNED_ID_COLUMN, row_id_column: str = ROW_ID_COLUMN, max_depth: int = 16) -> list[ParentRef]
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `row` | `Mapping[str, Any]` | required | The child row mapping whose ancestry to walk. |
| `index` | `Mapping[str, Mapping[str, Any]]` | required | Row index built by `index_rows` over the same sheet. |
| `parent_column` | `str` | `PARENT_COLUMN` (keyword-only) | Header of the parent reference cell. |
| `assigned_id_column` | `str` | `ASSIGNED_ID_COLUMN` (keyword-only) | Header holding each row's registered EIDR ID. |
| `row_id_column` | `str` | `ROW_ID_COLUMN` (keyword-only) | Header of the starting row's own ID; used only to seed cycle detection. |
| `max_depth` | `int` | `16` (keyword-only) | Most parent links followed; at this limit the walk ends quietly with what it has. |

**Returns** `list[ParentRef]` -- one ref per step, nearest parent first; empty when the row's parent cell is blank.
<!-- /dict -->

**Does.** Walks a row's parent references within the sheet, nearest parent first, returning one `ParentRef` per step. The walk goes on through in-sheet parent rows, including ones that already have an Assigned EIDR ID. It stops after the first ref that names no row (the cell held an EIDR ID, or the reference is unresolved), at a blank parent cell, at a cycle, or after `max_depth` steps. On a cycle, the ref that closes the loop is included as the last element.

**Notes.** To stop at the nearest buildable ancestor, test `bool(ref)` on each element yourself.

### `read_headers`

<!-- dict:eidr_core.bmr_io.read_headers -->
```python
def read_headers(ws: Any, header_row: int = HEADER_ROW) -> dict[int, str]
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `ws` | `Any` | required | Open openpyxl worksheet, normal or read-only. A read-only one believes the sheet's declared `<dimension>`: call `ws.reset_dimensions()` first to read past a stale one. |
| `header_row` | `int` | `HEADER_ROW` | 1-based row holding the headers; pass the discovered row for a round-tripped sheet. |

**Returns** `dict[int, str]` -- `{1-based integer column: trimmed header}`, blank cells skipped (the `header_map` policy).
<!-- /dict -->

**Does.** Returns the header map `{1-based column: header}` of an open worksheet, using the shared `header_map` policy. It reads `header_row` with `iter_rows` (since 0.68.0), so a read-only worksheet with no `<dimension>` works (it raised TypeError) and a row past the end gives `{}`. For a file path rather than an open worksheet, use `open_sheet` or `read_sheet`.

### `read_sheet`

<!-- dict:eidr_core.bmr_io.read_sheet -->
```python
def read_sheet(path: str, sheet_name: str, *, header_row: int = HEADER_ROW, data_start: int = DATA_START, stop: str | None = None) -> tuple[dict[int, str], list[dict[str, object]]]
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str` | required | Path of the `.xlsx` to read. |
| `sheet_name` | `str` | required | Exact tab name; a missing tab raises `ValueError`. |
| `header_row` | `int` | `HEADER_ROW` (keyword-only) | 1-based header row, as in `open_sheet`. |
| `data_start` | `int` | `DATA_START` (keyword-only) | 1-based first data row. |
| `stop` | `str \| None` | `None` (keyword-only) | End-of-data rule: `None`, `"blank_first_col"`, `"blank_row"` or `"skip_blank_first_col"`, exactly as in `open_sheet`. |

**Returns** `tuple[dict[int, str], list[dict[str, object]]]` -- `(headers, rows)`: `headers` as in `open_sheet`; `rows` is a list of `{header: value}` dicts, one per data row, without row numbers.
<!-- /dict -->

**Does.** Reads one BMR sheet fully into memory as a header map plus one `{header: value}` dict per data row. It is a `list()` over `open_sheet`, so the header policy, value handling and stop rules are identical. Row numbers are not returned; use `open_sheet` when you need them or when the sheet is large (a 60k-row, 500-column sheet is multi-GB here). For a header that appears twice, the last non-empty cell wins, as in `open_sheet`. As there, the declared `<dimension>` is ignored and an empty header map logs a warning (since 0.89.0).

### `resolve_parent`

<!-- dict:eidr_core.bmr_io.resolve_parent -->
```python
def resolve_parent(row: Mapping[str, Any], index: Mapping[str, Mapping[str, Any]], *, parent_column: str = PARENT_COLUMN, assigned_id_column: str = ASSIGNED_ID_COLUMN) -> ParentRef
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `row` | `Mapping[str, Any]` | required | The child row mapping `{header: value}`. |
| `index` | `Mapping[str, Mapping[str, Any]]` | required | Row index built by `index_rows` (casefolded keys). |
| `parent_column` | `str` | `PARENT_COLUMN` (keyword-only) | Header of the parent reference cell; default `"Parent EIDR/Row ID"`. |
| `assigned_id_column` | `str` | `ASSIGNED_ID_COLUMN` (keyword-only) | Header holding the parent row's registered ID; default `"Assigned EIDR ID"`. |

**Returns** `ParentRef` -- resolved (`eidr_id` set), deferred (`row` set, no `eidr_id`), unresolved (`unresolved` True), or an empty `ParentRef()` when the parent cell is blank.
<!-- /dict -->

**Does.** Resolves one child row's `Parent EIDR/Row ID` cell, which holds an EIDR ID or a Row ID, into a `ParentRef`. A checksum-valid EIDR Content ID (`eidr_core.ids.is_valid_eidr_id`) is used as written; anything else is looked up in `index` as a Row ID. A found row supplies its `Assigned EIDR ID` only when that is a valid ID, so a sentinel such as `NO MATCH` gives a deferred ref. A mistyped ID with a bad check character is looked up as a Row ID and normally comes back unresolved, rather than passing downstream as a parent that cannot exist.

**Notes.** Only `bool(ref)` (an EIDR ID was found) licenses building a full record (operator ruling 2026-09-03). Never drop or rewrite the parent cell of a deferred or unresolved row; a later pass resolves it.

### `rightmost_in`

<!-- dict:eidr_core.bmr_io.rightmost_in -->
```python
def rightmost_in(headers: dict[int, str], members: list[str]) -> int | None
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `headers` | `dict[int, str]` | required | Header map `{column: header text}`. |
| `members` | `list[str]` | required | Family member names without numbers. |

**Returns** `int | None` -- the highest column whose header equals a member, or starts with a member followed by a space; `None` when nothing matches.
<!-- /dict -->

**Does.** Returns the rightmost column whose header is a family member name, bare or followed by a space. Matching is by prefix, not by number, so member `"Associated Org"` also matches `"Associated Org Role 1"`. `expand_family` uses it to decide where new groups go.

### `subset_rows`

<!-- dict:eidr_core.bmr_io.subset_rows -->
```python
def subset_rows(src_xlsx: str, dst_xlsx: str, sheet_name: str, keep_rows: Iterable[int], *, blank_columns: Sequence[str] = ()) -> SubsetReport
```

Defined in `src/eidr_core/bmr_io/subset.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `src_xlsx` | `str` | required | BMR workbook to copy rows from. Must exist; never modified. |
| `dst_xlsx` | `str` | required | Output path. Overwritten by the copy; deleted if the call fails after copying (a refusal before the copy, such as an unknown tab name, a header-row number or a missing source, leaves an existing file alone). Must differ from `src_xlsx` (`shutil.SameFileError` otherwise). |
| `sheet_name` | `str` | required | Data tab name from `SHEET_TO_TEMPLATE`; it selects the template (there is no `template=` parameter). |
| `keep_rows` | `Iterable[int]` | required | Absolute sheet row numbers to keep, as `open_sheet` yields them. Order and duplicates do not matter; a number below `DATA_START` raises `ValueError`. |
| `blank_columns` | `Sequence[str]` | `()` (keyword-only) | Header names whose values are cleared in the kept rows, e.g. `("Assigned EIDR ID", "Registration Errors & Notes")` for a fresh BMR-Review assessment. A name not on the sheet raises `ValueError`. |

**Returns** `SubsetReport` -- rows kept, requested rows past the end of the sheet, per-column blank counts, and the conformance findings.
<!-- /dict -->

**Does.** Copies a BMR workbook, keeping the header rows and only the chosen data rows of one sheet, in source order. Kept rows are written values-only into the same columns, packed from `DATA_START`, and the rows after them are deleted so the sheet's size matches the subset. Raises `TemplateMismatch` (unknown tab name, tab missing, required column missing), `ValueError` (header-row numbers, unknown `blank_columns`) or `FileNotFoundError`; any failure after the copy deletes `dst_xlsx`. Requested rows past the source's last row go to `rows_missing` instead of raising.

**Notes.** Cell formatting does not travel with a moved row, and a kept row that is blank in the source is a blank row in the output. The workbook is re-saved by openpyxl and transplanted, so formula cells keep their text but lose their cached values until Excel re-saves the file. A formula in a moved row keeps its text verbatim, so its relative references are not adjusted (`=A6` moved from row 6 to row 4 still reads `A6`). Copy, do not construct: this is the sanctioned way to pass BMR rows on.

### `template_for_creation_type`

<!-- dict:eidr_core.bmr_io.template_for_creation_type -->
```python
def template_for_creation_type(creation_type: str) -> str | None
```

Defined in `src/eidr_core/bmr_io/writer.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `creation_type` | `str` | required | An EIDR creation type such as `"Episode"`, or the schema spelling `"CreateEpisode"`. Surrounding whitespace is ignored; matching is case-sensitive. |

**Returns** `str | None` -- the `TEMPLATES` key for that type, or `None` for `Interactive` and `Composite`, which have no Template-22 sheet.
<!-- /dict -->

**Does.** Returns the Template-22 template key a creation type routes to, from the one shared routing table. Basic goes to `non_episodic`; Series, Season and Episode to `episodic`; Edit, Clip, Manifestation and Compilation each to their own template. Anything that is not a creation type raises `ValueError`, including `None`, `""`, a lowercase name and a referent type such as `"Movie"`, so a mis-sourced type cannot silently land in the "no template" bucket.

### `transplant`

<!-- dict:eidr_core.bmr_io.transplant -->
```python
def transplant(template_xlsx: str, edited_xlsx: str) -> None
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `template_xlsx` | `str` | required | The container to keep, OVERWRITTEN in place. Pass a copy of the template or source workbook, never the original. |
| `edited_xlsx` | `str` | required | The openpyxl-saved file whose worksheet XML (and shared strings, if it has them) replaces the container's. Not modified. |

**Returns** `None` -- `template_xlsx` is rewritten in place.
<!-- /dict -->

**Does.** Replaces the worksheet XML and shared strings in one `.xlsx` with another file's, keeping all its other parts. Workbook structure, styles, macros and relationships all come from `template_xlsx`, which is how they survive an openpyxl save. Worksheets are paired by TAB NAME, read from each workbook's own index (since 0.68.0; before, by part path), and a tab present in only one file is not exchanged. Writes to a temp file in the same directory, then replaces `template_xlsx`.

**Notes.** Pairing by part path, before 0.68.0, gave a tab the wrong tab's content when the template numbered its parts out of tab order (openpyxl saves them in tab order); on 2026-10-02 the shipped templates and all 462 readable workbooks under `D:\BMR` were in tab order, so no real file was affected. A template tab with no namesake in the edited file keeps its own XML, but its text cells then index the edited shared-string table. `write_sheet`, `subset_rows` and `fill_column` already call it.

### `write_sheet`

<!-- dict:eidr_core.bmr_io.write_sheet -->
```python
def write_sheet(template_path: str, sheet_name: str, rows: Iterable[Mapping[str, Any]], out_path: str, *, families: Sequence[Family] | None = None, caps: Mapping[str, int | None] | None = None, extra_columns: Sequence[str] = (), strict: bool = False) -> WriteReport
```

Defined in `src/eidr_core/bmr_io/writer.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `template_path` | `str` | required | Path of the Template-22 `.xlsx` to start from (eidr-core does not ship these files). Never modified; a missing file raises `FileNotFoundError`. |
| `sheet_name` | `str` | required | Data tab to write, e.g. `"Episodics"`. Must exist in the template (`ValueError`); with `families=None` it must also be a `SHEET_TO_TEMPLATE` key. |
| `rows` | `Iterable[Mapping[str, Any]]` | required | Rows already mapped to `{exact header text: value}`, family members already numbered (`"Alternate Title 2"`). Read once; written from `DATA_START` in order. |
| `out_path` | `str` | required | Output path; overwritten if it exists. |
| `families` | `Sequence[Family] \| None` | `None` (keyword-only) | Families to expand. `None` uses the sheet's own from `TEMPLATES`; pass `families_for(key, insert_members=...)` to apply your own policy. |
| `caps` | `Mapping[str, int \| None] \| None` | `None` (keyword-only) | Your expansion ceilings, keyed by family primary, each at or below `SCHEMA_MAX`. A key not in `SCHEMA_MAX`, a cap above it, or `None` for a bounded family raises `ValueError`. `None` means the schema maxima. |
| `extra_columns` | `Sequence[str]` | `()` (keyword-only) | Header names appended after the template's last column, following one blank separator column; their values come from the rows under the same names. A name already on the sheet raises `ValueError`. |
| `strict` | `bool` | `False` (keyword-only) | `True` raises `ValueError` when any non-empty value has no column on the sheet; `False` counts it in `WriteReport.dropped`. |

**Returns** `WriteReport` -- rows written, families expanded, families capped, and values dropped for lack of a column.
<!-- /dict -->

**Does.** Writes mapped rows onto a copy of one Template-22 sheet, expanding column families, and reports what it could not place. The sequence: copy the template, expand each family to the highest group any row uses (up to its cap), append `extra_columns`, clear every row from `DATA_START` down, write each value by header name, save, `transplant` into the copy, then `fix_shared_strings`. `None` and `""` values leave the cell blank. Needs openpyxl (the `bmr` extra).

**Notes.** Any failure after the copy (missing tab, duplicate extra column, `strict=True`) removes `out_path` (since 0.67.0), as `subset_rows` and `fill_column` do; it used to leave an unmodified template copy that read as a finished sheet. Caps limit expansion only: a value in a group the template already ships is written even when that group is above your cap (it shows in `capped`, not in `dropped`). Decide what each row says, and which template it goes to, in your own mapper. A family the template has no anchor column for cannot be expanded: its values land in `dropped`, and since 0.89.0 `WriteReport.expanded` no longer lists it.

### `Family` (class)

<!-- dict:eidr_core.bmr_io.Family -->
```python
class Family(NamedTuple)
```

Defined in `src/eidr_core/bmr_io/writer.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `primary` | `str` | required | Column whose numbered copies `count_family` counts; also the key for `SCHEMA_MAX`, `caps=` and `max_counts`. |
| `anchor_members` | `tuple[str, ...]` | required | Every column group 1 carries, without numbers. Finds the insertion point, and tells `max_counts` which columns belong to the family. Must be complete. |
| `insert_members` | `tuple[str, ...]` | required | Columns each new group adds. Equal to `anchor_members` in the shipped families; `families_for` lets you narrow it but requires it to keep `primary`. |
<!-- /dict -->

**Does.** Describes one repeating column family on a Template-22 sheet: its primary, group-1 and new-group columns. Take families from `TEMPLATES[key].families` or `families_for` rather than building them by hand. An incomplete `anchor_members` makes new groups land too far left and pushes the missing column rightward (eidr-wikidata, 2026-05-09).

### `FillReport` (class)

<!-- dict:eidr_core.bmr_io.FillReport -->
```python
@dataclass
class FillReport
```

Defined in `src/eidr_core/bmr_io/subset.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str` | required | The output file written (`dst_xlsx`). |
| `template` | `str` | required | `TEMPLATES` key resolved from the tab name. |
| `sheet` | `str` | required | The tab that was filled. |
| `rows_filled` | `int` | required | Number of `values` entries written. |
| `rows_absent` | `list[int]` | `field(default_factory=list)` | Requested row numbers below `DATA_START` or past the sheet's last row, ascending; not written. |
| `extra_columns` | `list[str]` | `field(default_factory=list)` | Sheet headers not on the shipped template, in sheet order; left as they are. |
| `missing_optional` | `list[str]` | `field(default_factory=list)` | Shipped optional headers the sheet lacks, in template order; reported, not refused. |
<!-- /dict -->

**Does.** Reports what `fill_column` wrote and what it found about the sheet's columns. It is returned only on success; a refusal or failure raises instead.

### `ParentRef` (class)

<!-- dict:eidr_core.bmr_io.ParentRef -->
```python
@dataclass(frozen=True)
class ParentRef
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `raw` | `str` | `""` | The parent cell as written, trimmed; `""` when the cell was blank. Keep it for diagnostics and later passes. |
| `eidr_id` | `str \| None` | `None` | The parent's EIDR ID: the cell itself when it is a valid ID, otherwise the referenced row's valid `Assigned EIDR ID`; `None` when there is neither. |
| `row` | `Mapping[str, Any] \| None` | `None` | The parent's row mapping when the cell named a row found in the index; `None` otherwise. |
| `unresolved` | `bool` | `False` | True when the cell is not a valid EIDR ID and names no row in the index. |

| Method | Signature | Purpose |
|---|---|---|
| `deferred` | `def deferred() -> bool` (property) | True when `row` is set but there is no `eidr_id`: the parent is in the sheet but not registered yet. Keep the parent cell verbatim and retry on a later pass. |
<!-- /dict -->

**Does.** Holds the outcome of resolving one `Parent EIDR/Row ID` cell; `bool(ref)` is True only when an EIDR ID was found. That is the single case that licenses building a full record (operator ruling 2026-09-03). A deferred ref (`ref.deferred`) is not an error but is not buildable either; an unresolved ref is a broken reference; an empty `ParentRef()` (`raw == ""`) means the row has no parent.

**Notes.** eidr-core 0.23.0 made a deferred ref truthy and told callers to build from the in-sheet row; that guidance was withdrawn. Read `if ref:` as "may I build?", not "did I find anything?".

### `RepeatPlan` (class)

<!-- dict:eidr_core.bmr_io.RepeatPlan -->
```python
class RepeatPlan
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(minimums: Mapping[str, int] \| None = None)` | Creates an empty plan. `minimums`: per-family floors that `finalize` applies, e.g. `{"Director": 2, "Actor": 4}`; `None` means none. The mapping is copied. |
| `bump` | `def bump(family: str, n: int \| None) -> None` | Records that one record needs `n` groups of `family`, keeping the largest seen. `n` is converted with `int()`; `None` is ignored. |
| `finalize` | `def finalize() -> None` | Applies `minimums` (adding families that were never bumped) and raises every recorded family to at least 1. Call once after the last `bump`; calling again changes nothing. |
| `get` | `def get(family: str, default: int = 1) -> int` | Returns the group count for `family`, never below 1. `default`: used when the family was never recorded. Minimums count only after `finalize`. |
<!-- /dict -->

**Does.** Accumulates union-max repeat-group counts across a set of records, with optional per-family minimums. Use it to size a wide layout so every record fits, then emit each record with `pad_groups(items, plan.get(family), width)`. The counts are in the public `counts` dict and the floors in `minimums`.

### `SheetCheck` (class)

<!-- dict:eidr_core.bmr_io.SheetCheck -->
```python
@dataclass
class SheetCheck
```

Defined in `src/eidr_core/bmr_io/subset.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `template` | `str` | required | `TEMPLATES` key resolved from the tab name. |
| `sheet` | `str` | required | The tab that was checked. |
| `headers` | `dict[int, str]` | required | Row-3 header map `{1-based column: header}`, by the `header_map` policy. |
| `extra_columns` | `list[str]` | `field(default_factory=list)` | Headers not on the shipped template, in sheet order. |
| `missing_optional` | `list[str]` | `field(default_factory=list)` | Shipped optional headers the sheet lacks, in template order. |
<!-- /dict -->

**Does.** Reports what `check_sheet` learned about a sheet's columns, without anything being written. It is returned only when the sheet conforms; a non-conforming sheet raises `TemplateMismatch` instead.

### `SubsetReport` (class)

<!-- dict:eidr_core.bmr_io.SubsetReport -->
```python
@dataclass
class SubsetReport
```

Defined in `src/eidr_core/bmr_io/subset.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str` | required | The output file written (`dst_xlsx`). |
| `template` | `str` | required | `TEMPLATES` key resolved from the tab name. |
| `sheet` | `str` | required | The tab that was subset. |
| `rows_kept` | `int` | required | Number of data rows written to the output. |
| `rows_missing` | `list[int]` | `field(default_factory=list)` | Requested row numbers past the source sheet's last row, ascending; skipped, not an error. |
| `blanked` | `dict[str, int]` | `field(default_factory=dict)` | `{column: number of non-empty values cleared}` for each `blank_columns` name, zeros included. |
| `extra_columns` | `list[str]` | `field(default_factory=list)` | Source headers not on the shipped template, in sheet order; copied as they are. |
| `missing_optional` | `list[str]` | `field(default_factory=list)` | Shipped optional headers the source lacks, in template order; reported, not refused. |
<!-- /dict -->

**Does.** Reports what `subset_rows` wrote and what it found about the sheet's columns. It is returned only on success; a refused or failed subset raises, and any copy it had already made is deleted.

### `Template` (class)

<!-- dict:eidr_core.bmr_io.Template -->
```python
class Template(NamedTuple)
```

Defined in `src/eidr_core/bmr_io/writer.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `key` | `str` | required | The `TEMPLATES` key, e.g. `"episodic"`. |
| `filename` | `str` | required | File name of the shipped workbook, e.g. `"EIDR_Episodic_Template-22.xlsx"`. eidr-core does not ship the file; consumers keep their own copy. |
| `sheet` | `str` | required | Data tab name, e.g. `"Episodics"`. |
| `families` | `tuple[Family, ...]` | required | Column families in template left-to-right order. |
| `headers` | `tuple[str, ...]` | `()` | The data sheet's row-3 headers as shipped, in order. Empty only for a caller-built `Template`. |
<!-- /dict -->

**Does.** Describes one Template-22 content workbook: key, file name, data tab, column families and shipped header row. Read these from `TEMPLATES` instead of hard-coding tab names or header lists. `headers` is the reference for `check_sheet`, `subset_rows` and `fill_column`: only the subset that `required_headers` returns must be present (exact text); other shipped columns may be missing (reported), and extra columns and expanded families are allowed.

### `TemplateMismatch` (class)

<!-- dict:eidr_core.bmr_io.TemplateMismatch -->
```python
class TemplateMismatch(ValueError)
```

Defined in `src/eidr_core/bmr_io/subset.py`.
<!-- /dict -->

**Does.** Signals that a sheet is not, or is no longer, a conforming Template-22 data sheet. `check_sheet`, `subset_rows` and `fill_column` raise it for an unknown tab name, a tab missing from the workbook, or missing required columns. It subclasses `ValueError`, so catch it first if you also catch `ValueError`. `write_sheet` raises a plain `ValueError` for an unknown tab instead.

### `WriteReport` (class)

<!-- dict:eidr_core.bmr_io.WriteReport -->
```python
@dataclass
class WriteReport
```

Defined in `src/eidr_core/bmr_io/writer.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str` | required | The output file written (`out_path`). |
| `rows` | `int` | required | Number of rows written, including rows whose values were all empty. |
| `expanded` | `dict[str, int]` | `field(default_factory=dict)` | `{family primary: group count now on the sheet}` for each family that grew. |
| `capped` | `dict[str, int]` | `field(default_factory=dict)` | `{family primary: groups the rows asked for}` where that exceeded the effective cap. |
| `dropped` | `dict[str, int]` | `field(default_factory=dict)` | `{column name: number of non-empty values that had no column on the sheet}`. |
<!-- /dict -->

**Does.** Reports what `write_sheet` did, including what it could not place. Check `dropped` after every write: with `strict=False`, a value whose column is not on the sheet is skipped and only counted here (and in a log line). Since 0.89.0 `expanded` lists only a family whose group count actually grew; a family that could not be expanded (no anchor column) is no longer listed there.

### `ASSIGNED_ID_COLUMN` (constant)

<!-- dict:eidr_core.bmr_io.ASSIGNED_ID_COLUMN -->
Defined in `src/eidr_core/bmr_io/__init__.py`.

**Value** `ASSIGNED_ID_COLUMN = "Assigned EIDR ID"` -- Header of the column holding a row's registered EIDR ID. `resolve_parent` reads the parent row's ID from it; non-ID text such as `NO MATCH` or `Candidates Found` counts as no ID.
<!-- /dict -->

### `CREATION_TYPES` (constant)

<!-- dict:eidr_core.bmr_io.CREATION_TYPES -->
Defined in `src/eidr_core/bmr_io/writer.py`.

**Value** `CREATION_TYPES: frozenset[str] = frozenset({ "Basic", "Series", "Season", "Episode", "Edit", "Clip", "Manifestation", "C...` -- The schema's ten creation types without the `Create` prefix: Basic, Series, Season, Episode, Edit, Clip, Manifestation, Compilation, Interactive, Composite. These (or `Create` plus one) are what `template_for_creation_type` accepts; Interactive and Composite have no template.
<!-- /dict -->

### `DATA_START` (constant)

<!-- dict:eidr_core.bmr_io.DATA_START -->
Defined in `src/eidr_core/bmr_io/__init__.py`.

**Value** `DATA_START = 4` -- 1-based first data row of every Template-22 sheet (rows 1-2 are the banner, row 3 the headers).
<!-- /dict -->

### `HEADER_ROW` (constant)

<!-- dict:eidr_core.bmr_io.HEADER_ROW -->
Defined in `src/eidr_core/bmr_io/__init__.py`.

**Value** `HEADER_ROW = 3` -- 1-based row carrying the column headers on every Template-22 sheet. A sheet round-tripped through review may have moved it; the readers take `header_row=` for that.
<!-- /dict -->

### `PARENT_COLUMN` (constant)

<!-- dict:eidr_core.bmr_io.PARENT_COLUMN -->
Defined in `src/eidr_core/bmr_io/__init__.py`.

**Value** `PARENT_COLUMN = "Parent EIDR/Row ID"` -- Header of the parent reference column, which holds EITHER the parent's EIDR ID or the parent row's `Unique Row ID`. Resolve it with `resolve_parent`; never treat it as an EIDR ID alone.
<!-- /dict -->

### `ROW_ID_COLUMN` (constant)

<!-- dict:eidr_core.bmr_io.ROW_ID_COLUMN -->
Defined in `src/eidr_core/bmr_io/__init__.py`.

**Value** `ROW_ID_COLUMN = "Unique Row ID"` -- Header of each row's own ID, the key `index_rows` indexes on and the column parent references name.
<!-- /dict -->

### `SCHEMA_MAX` (constant)

<!-- dict:eidr_core.bmr_io.SCHEMA_MAX -->
Defined in `src/eidr_core/bmr_io/writer.py`.

**Value** `SCHEMA_MAX: dict[str, int \| None] = { "Original Language": 32, "Alternate Title": 128, "Country of Origin": 32, "Associated...` -- Registry maximum group count per family, from the schema's `maxOccurs` (`common.xsd`; Alternate No. from EIDR's redefinition of SequenceInfo in the bundled `md-v28-eidr.xsd`, maxOccurs 32, not md-v2.8's unbounded), keyed by family primary; `None` means unbounded. Original Language 32, Alternate Title 128, Country of Origin 32, Associated Org 16, Alt ID unbounded, Director 2, Actor 4, Season Class unbounded, Episode Class unbounded, Edit Class 8, Made for Region 8, Edit Details 8, Version Language 64, Manif Class 8, Manif Details 8, Metadata Authority 4, Alternate No. 32. These are `write_sheet`'s default caps, and `caps=` may only lower them. Director and Actor are facts for mappers, not expandable families.
<!-- /dict -->

### `SHEET_TO_TEMPLATE` (constant)

<!-- dict:eidr_core.bmr_io.SHEET_TO_TEMPLATE -->
Defined in `src/eidr_core/bmr_io/writer.py`.

**Value** `SHEET_TO_TEMPLATE: dict[str, str] = {t.sheet: k for k, t in TEMPLATES.items()}` -- Data tab name to `TEMPLATES` key: `"Episodics"` to `episodic`, `"Stand-Alone Works"` to `non_episodic`, `"Edits"` to `edit`, `"Clips"` to `clip`, `"Manifestations"` to `manifestation`, `"Compilations"` to `compilation`. A tab not listed is not a Template-22 data sheet.
<!-- /dict -->

### `TEMPLATES` (constant)

<!-- dict:eidr_core.bmr_io.TEMPLATES -->
Defined in `src/eidr_core/bmr_io/writer.py`.

**Value** `TEMPLATES: dict[str, Template] = { "episodic": Template( "episodic", "EIDR_Episodic_Template-22.xlsx", "Episodics", (_OR...` -- The six Template-22 content templates as `Template` values, keyed `episodic`, `non_episodic`, `edit`, `clip`, `manifestation` and `compilation`. The Service template is deliberately absent. Treat it as read-only; `SHEET_TO_TEMPLATE` is computed from it once at import.
<!-- /dict -->

### `required_headers`

<!-- dict:eidr_core.bmr_io.required_headers -->
```python
def required_headers(template: str) -> tuple[str, ...]
```

Defined in `src/eidr_core/bmr_io/subset.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `template` | `str` | required | A `TEMPLATES` key such as `"non_episodic"`. Anything else raises `KeyError`. |

**Returns** `tuple[str, ...]` -- the required header names, in shipped row-3 order.
<!-- /dict -->

**Does.** Returns the shipped headers whose absence makes a sheet not that template's data sheet: sheet mechanics plus required, never-inherited columns. Every template requires `Unique Row ID`, `Operator's Notes`, `Assigned EIDR ID` and `Registration Errors & Notes`. Stand-Alone Works and Compilations add the root base fields (Structural Type, Mode, Referent Type, Title, Title Language, Original Language 1, Release Date, Country of Origin 1, Publication Status, Approx Length); Episodics add only `Parent EIDR/Row ID`; Edits, Clips and Manifestations add the parent plus their mandatory creation-type columns. Every other shipped column is optional: reported when missing, never refused. Use it to build a test fixture or to explain a `TemplateMismatch` to an operator; to check a real file, call `check_sheet`, which applies it together with the tab and header-row checks.

**Notes.** The creation-type columns: Edits require Edit Use, Color Type, In 3D, Description, Approx Length and Release Date; Clips require Component Mode, Start Time and Content Duration; Manifestations require Manif Class 1. `Registrant` is never required, because the BMR tool supplies it from its Configuration tab. The two-tier rule (operator ruling 2026-09-11: a column that is optional in the registry, or that a child record can inherit, may be empty or missing) lives here, so do not keep your own list of required BMR columns. Defined in `eidr_core.bmr_io.subset` (added 2026-09-11 for BMRtoAltID) and re-exported from `eidr_core.bmr_io` since 0.89.0, which is why that submodule no longer has a section of its own: import it from `eidr_core.bmr_io`. BMRtoAltID can drop its `eidr_core.bmr_io.subset` import; that path keeps working.

### `fill_cells`

<!-- dict:eidr_core.bmr_io.fill_cells -->
```python
def fill_cells(src_xlsx: str, dst_xlsx: str, values: Mapping[str, Mapping[str, Mapping[int, object]]]) -> dict[str, FillReport]
```

Defined in `src/eidr_core/bmr_io/subset.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `src_xlsx` | `str` | required | The source workbook; never modified. |
| `dst_xlsx` | `str` | required | Where the copy goes; written only when everything succeeded. |
| `values` | `Mapping[str, Mapping[str, Mapping[int, object]]]` | required | `{sheet tab: {column header: {absolute row: value}}}`; a value is `str`, `int`, `float`, `bool` or `None` (empties the cell). Row keys may be ints or numeric strings. |

**Returns** `dict[str, FillReport]` -- one `FillReport` per sheet: `rows_filled` (rows written), `rows_absent` (keys outside the data area, not written), `extra_columns`, `missing_optional`.
<!-- /dict -->

**Does.** Python-tools' P1 for the Python BMR tool (0.97.0), which writes Assigned EIDR ID and Registration Errors & Notes on every data tab of a workbook in one pass (R-OUT-1, R-SHEET-5). Copies the package and patches only the target cells in the worksheet XML: no openpyxl round trip, so styles, validations, widths, frozen panes, other tabs and formula cells' stored results stay byte for byte (R-SHEET-32, R-ACC-8; `fill_column` loses stored results). A target cell keeps its style. Text is appended to the workbook's shared-string table (existing indexes unchanged); a workbook without one gets text inline and `fix_shared_strings` builds the table, converting inline text on every tab. Each sheet passes `check_sheet`'s conformance rules. Raises `ValueError` for a column not on the header row, text over 32,767 characters, a character XML cannot carry, or overwriting the master cell of a shared or array formula; `TypeError` for another value type (say whether a date is text). Overwriting a formula drops `calcChain.xml`, which Excel rebuilds. `fill_column` is unchanged; moving it onto this writer would change its output for its callers, so that waits for a ruling.

### `read_column`

<!-- dict:eidr_core.bmr_io.read_column -->
```python
def read_column(path: str, sheet_name: str, column: str, *, header_row: int = HEADER_ROW, data_start: int = DATA_START, stop: str | None = None) -> list[tuple[int, object, str]]
```

Defined in `src/eidr_core/bmr_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str` | required | The workbook. |
| `sheet_name` | `str` | required | The tab. |
| `column` | `str` | required | The header text, exactly as on the header row; it must occur once. |
| `header_row` | `int` | `HEADER_ROW` (keyword-only) | The header row (row 3 on Template-22). |
| `data_start` | `int` | `DATA_START` (keyword-only) | The first data row. |
| `stop` | `str \| None` | `None` (keyword-only) | `None` (every row), `"blank_first_col"` (stop at the first row whose column A is empty, R-SHEET-6) or `"skip_blank_first_col"`. |

**Returns** `list[tuple[int, object, str]]` -- `[(row number, value, kind)]` in sheet order, blank cells left out; `value` as `open_sheet` gives it (a formula's cached result), `kind` one of `text`, `number`, `date`, `time`, `bool`, `formula`, `error`.
<!-- /dict -->

**Does.** Python-tools' P2 (0.97.0): R-RESOLVE-3 must tell a 19-digit token typed as text from one Excel stored as a number (which has lost digits), and a value alone does not say which. Recognising the token stays with the caller. Opens the workbook twice (values, then formulas) in read-only mode and closes both before returning, so it returns a list rather than the lazy iterator proposed (no `with` block, no lock left on the file).

## `eidr_core.codes`

<!-- dict-module:eidr_core.codes -->
Source `src/eidr_core/codes/__init__.py`. Public names: 2 functions, 2 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Country-code rules that every portfolio program must apply the same way. EIDR's convention is ISO 3166-1 alpha-2 for countries that exist, ISO 3166-3 alpha-4 for dissolved ones, UN M49 numbers for regions, and `XX` for unknown. So the alpha-2 code of a dissolved country (Wikidata P297 gives `SU` for the USSR) is always wrong for EIDR and is rewritten to alpha-4 (`SUHH`). The crosswalk used to be duplicated in eidr-wikidata and BMR-Review and is now single-homed here (register R1).

**Use it when.** You handle country codes in one of these ways:
* You take country codes from an outside source (Wikidata, a BMR sheet, an API) and need them in the EIDR code set.
* You compare two country codes or code lists and `SU` must equal `SUHH`.

**Do not use it when.** You need something else:
* Year-aware validity ("was this code valid in 1965?"): this rewrite ignores years. Use a `dq_country_validity` reader, such as eidr-wikidata's `bmr/country.py` CountryValidator. That reader is not shared yet (the module docstring plans it here), so a second project that needs it should propose extracting it rather than write another.
* A source's private codes (IMDb `XWG`, `XYU`): those belong in the source adapter's own table (eidr-imdb `mapping.py`).
* Language codes. `su` is the language Sundanese, and this function would turn it into `SUHH`.
* A Serbia and Montenegro record coded `CS`: it always becomes `CSHH` (Czechoslovakia).
* For field comparison, `eidr_core.normalize.norm_country` already applies this rewrite (and casefolds, and drops `XX`). `eidr_core.normalize.canon_country` is this same function under another name.
* Do not reimplement the SU to SUHH map, or add entries in a consumer. Add them to `OBSOLETE_ALPHA2_TO_ALPHA4` here.

**Used by.**
<!-- dict-usedby:eidr_core.codes -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `normalize_country_code`, `OBSOLETE_ALPHA2_TO_ALPHA4`
* **eidr-imdb**: `country_list`
* **eidr-wikidata**: `normalize_country_code`
* **python-tools**: (vendors the module, pin `5daffa7`)
<!-- /dict-usedby -->

**Specs.** `specs/compare-spec.md` says country codes compare through the SU = SUHH crosswalk. The golden pair `src/eidr_core/specs/golden_pairs/country-codeset-su-suhh.json` pins it for every engine.

### `normalize_country_code`

<!-- dict:eidr_core.codes.normalize_country_code -->
```python
def normalize_country_code(code: str | int | None) -> str
```

Defined in `src/eidr_core/codes/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `code` | `str \| int \| None` | required | One country code in any case, surrounding whitespace allowed. `None` or `""` gives `""`. An int is taken as an M49 region code and zero-padded to three digits (`19` -> `"019"`, since 0.68.0; it raised AttributeError). |

**Returns** `str` -- The code stripped and uppercased, with an obsolete alpha-2 code replaced by its alpha-4 code (`SU` to `SUHH`, `YU` to `YUCS`, `CS` to `CSHH`, `DD` to `DDDE`, `BU` to `BUMM`). `""` for empty input.
<!-- /dict -->

**Does.** Returns the EIDR form of one country code, rewriting a dissolved or renamed country's alpha-2 code to alpha-4. Every other code is only stripped and uppercased: active alpha-2 codes, alpha-4 codes, M49 numbers and `XX`. It does not check that the code exists. Pure and independent of year.

### `OBSOLETE_ALPHA2_TO_ALPHA4` (constant)

<!-- dict:eidr_core.codes.OBSOLETE_ALPHA2_TO_ALPHA4 -->
Defined in `src/eidr_core/codes/__init__.py`.

**Value** `OBSOLETE_ALPHA2_TO_ALPHA4: dict[str, str] = { "SU": "SUHH", # U.S.S.R., dissolved 1991 "YU": "YUCS", # Yugoslavia (SFR), dissolved ...` -- The crosswalk from former ISO 3166-1 alpha-2 codes of dissolved or renamed countries to their ISO 3166-3 alpha-4 codes: SU to SUHH, YU to YUCS, CS to CSHH (Czechoslovakia, not Serbia and Montenegro's CSXX), DD to DDDE, BU to BUMM. Keys and values are uppercase. Read it, never mutate it: `normalize_country_code` uses this dict, so a change applies to the whole process. New entries are added in eidr-core.
<!-- /dict -->

### `country_list`

<!-- dict:eidr_core.codes.country_list -->
```python
def country_list(codes: Iterable[str | int | None] | None) -> list[str]
```

Defined in `src/eidr_core/codes/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `codes` | `Iterable[str \| int \| None] \| None` | required | Country codes from a source, any case. |

**Returns** `list[str]` -- the Country of Origin values.
<!-- /dict -->

**Does.** Normalises each code (`normalize_country_code`), drops blanks and repeats in order, and keeps `XX` only when it is the only code (register R1); no codes gives `["XX"]`. Identical to eidr-wikidata's `CountryValidator.validate_list` on its XX rule; eidr-imdb wrote XX beside real codes until 2026-10-17.

### `UNKNOWN_COUNTRY` (constant)

<!-- dict:eidr_core.codes.UNKNOWN_COUNTRY -->
Defined in `src/eidr_core/codes/__init__.py`.

**Value** `UNKNOWN_COUNTRY = "XX"` -- the code for "country unknown"; only valid alone.
<!-- /dict -->

## `eidr_core.compare`

<!-- dict-module:eidr_core.compare -->
Source `src/eidr_core/compare/__init__.py`. Public names: 22 functions, 1 class, 2 constants (declared by `__all__`). Some are defined in, and also importable from: `src/eidr_core/compare/_params.py`, `src/eidr_core/compare/titles.py`, `src/eidr_core/normalize/__init__.py`.
<!-- /dict-module -->

**Purpose.** The portfolio's one field-comparator library (layer L2 of unified-scoring.md): each `cmp_*` function compares one field of two EIDR records and returns a `FieldResult` with a continuous quality and, for Alt IDs, a conflict count. It was extracted from BMR-Review `eidr_dedup_score/compare.py` on 2026-07-28, so BMR-Review's scorer, its golden-pair evaluator and De-Dupe UI's conformance-vector generator all score through the same code. The compare-spec tuning constants are not hardcoded: comparators read them lazily from the object a consumer registers with `set_params`. The title-rule thresholds and quality constants in `titles` are the exception: they are module constants.

**Use it when.**
* You need the per-field quality of an EIDR-versus-EIDR candidate pair: dedup scoring, work-list payloads, golden-pair evaluation, conformance vectors.
* You are building a scorer: iterate `COMPARATORS` for the weighted fields and call `cmp_alt_ids` separately for the conflict signal.
* You author or load `DATE_PROFILES` and want them checked (`validate_date_profile`).

**Do not use it when.**
* Comparing an EIDR record with an external fact (Wikidata, IMDb, TMDb). Use `eidr_core.verify`: release-date precision makes that a different engine, and eidr-wikidata's tests assert its primitives never leak in here.
* You want the record-level score, band or verdict. That is BMR-Review's scorer (L3); this module returns field qualities only.
* You only need normalisation (`norm_title`, `parse_date`, ...). Import it from `eidr_core.normalize`; the same functions are reachable here only because this module imports them. `norm_code` and `norm_title` are not among them since 0.93.0 (the re-imports kept for old callers were dropped).
* Do not reimplement the title or Alt-ID rules (part numbers, segments, the system-generated drop, the Alt-ID namespace, relation and ShortDOI rules). Call `cmp_titles`, `titles.title_similarity` or `cmp_alt_ids`; to change a rule, propose it here.

**Used by.**
<!-- dict-usedby:eidr_core.compare -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `cmp_alt_ids`, `COMPARATORS`, `FieldResult`, `set_params`
* **De-Dupe UI**: `alt_source`, `cmp_alt_ids`, `cmp_distribution_number`, `cmp_length`, `cmp_release_date`, `cmp_titles`, `FieldResult`, `fuzzy`
<!-- /dict-usedby -->

**Specs.**
* `specs/compare-spec.md` and `src/eidr_core/specs/compare-spec.json` (2.20.0): the constants the comparators read, `DATE_PROFILES`, and the definition of a common Alt ID (Kind, Value, identity relation; ShortDOI skipped).
* `specs/unified-scoring.md`: the L1/L2/L3 layering that makes this the single comparator library.
* `specs/normalized-record.md` section 4.1: Internal and system-generated titles are diminished, never ignored (the `INTERNAL_TITLE_DISCOUNT` mechanism).
* `specs/golden-pairs.md`: the corpus that pins comparator output across Python and JavaScript.

### `alt_source`

<!-- dict:eidr_core.compare.alt_source -->
```python
def alt_source(a: Any) -> str | None
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | An Alt-ID object with `id_type` and `domain` attributes; either may be None or empty. |

**Returns** `str | None` -- `str` namespace key (stripped, casefolded), or `None` for an opaque registry ID with no domain.
<!-- /dict -->

**Does.** Returns the namespace key under which an Alt ID's value is compared: its casefolded domain, else its casefolded type. Opaque types (Proprietary, Baseline, Other, EIDR, empty) without a domain give `None`: they are not cross-source identifiers. Beyond trimming and casefolding nothing is canonicalised, so `themoviedb.org/movie` and `themoviedb.org/tv` are different keys and a bare `themoviedb.org` matches neither. When a domain is present the type is ignored, so `IMDB` + `imdb.com` and `Proprietary` + `imdb.com` share one key.

**Since 0.115.0** (compare-spec 2.36.0) the key is `altidtool_io.domain_key` of the domain, or of the type when the type names the source: a domain on the declared list of equivalent domains keys as its group, so `wbd.com/MPM` and `warnerbros.com/MPM` give `warnerbros.com/mpm`. Nothing off that list is folded.

**Notes.** It does not skip ShortDOIs; `cmp_alt_ids` does that itself. BMR-Review's `scorer._shares_any_alt_id` reuses this function for its relation-agnostic test; reuse it rather than writing a second key function.

### `cmp_actors`

<!-- dict:eidr_core.compare.cmp_actors -->
```python
def cmp_actors(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with a `actors` list of objects carrying `.display` (the BMR-Review `CanonicalRecord` / `Name` shape). |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"actor"`: quality in [0, 1], or `None` (detail `absent`) when either side has no named entry.
<!-- /dict -->

**Does.** Compares actors lists by greedy one-to-one name alignment; quality is matched strength over the smaller list's size. Names go through `norm_name` ("Last, First" becomes "first last"), then fuzzy similarity: space-insensitive equality is 1.0, otherwise the larger of rapidfuzz `token_set_ratio` and `WRatio`. A pair below `NAME_MATCH_MIN` (0.80 at compare-spec 2.20.0) scores 0, so different people earn no partial credit. The result is capped at 1.0: people use proportional credit, not `accumulate`, so two 4-name lists sharing one name score 0.25, while a 1-name list matched inside a 4-name list scores 1.0.

**Notes.** Needs registered parameters (`NAME_MATCH_MIN`), else RuntimeError. Entries with an empty `display` are ignored on both sides.

### `cmp_alt_ids`

<!-- dict:eidr_core.compare.cmp_alt_ids -->
```python
def cmp_alt_ids(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with an `alt_ids` list of objects carrying `id_type`, `domain`, `value`, `relation`. |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"alt_id"`: quality from `accumulate` over matched namespaces (1.0 each), `conflict` = number of shared namespaces whose values do not overlap, `meta={"matches": n}`. Quality is `None` when no namespace is shared or every shared one conflicts.
<!-- /dict -->

**Does.** Compares third-party identifiers per namespace: a shared value is identity evidence; disagreeing values in a shared namespace are a conflict. Entries are dropped first when they are ShortDOIs (an alias of the EIDR ID), opaque registry IDs (`alt_source` gives None), or carry a non-identity relation (anything but missing, empty or `IsSameAs`, tested per entry), and since 0.98.0 when they have no Value (None, empty or blank; FCR core-AR-04, compare-spec 2.31.0): such an entry is neither a match nor a conflict, where two of them under one namespace used to match on the text `none`. Values compare stripped and casefolded; a namespace counts as matched when any value overlaps, so a shared IMDb ID is not cancelled by a second, unshared one. This is the only comparator that produces a negative signal.

**Notes.** Not in `COMPARATORS`: call it separately and read `conflict` and `meta["matches"]` (BMR-Review's scorer does, for the conflict penalty and the corroboration count). Quality `None` with `conflict > 0` is a normal result. The namespace is `alt_source`'s key (domain, else type). That is the same rule as "id_type AND domain equal": the registry gives a domain only with type Proprietary (operator, 2026-10-19). A record that breaks that rule (an IMDB Alt ID with a domain) is keyed on its domain. No registered parameters are needed unless a namespace matches (`accumulate`). Since 0.47.0 its relation and ShortDOI tests are the shared `altidtool_io.is_identity_relation` and `ordering.is_shortdoi`.

### `cmp_assoc_orgs`

<!-- dict:eidr_core.compare.cmp_assoc_orgs -->
```python
def cmp_assoc_orgs(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with an `assoc_orgs` list of objects carrying `name` and `party_id` (either may be None). |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"assoc_org"`: quality in [0, 1], or `None` (detail `absent`) when either list is empty.
<!-- /dict -->

**Does.** Matches associated organisations one-to-one, by equal party ID (1.0) or fuzzy normalised name, then scores proportionally. For each submitted org, in list order, the best remaining candidate org is taken if it reaches `NAME_MATCH_MIN`; quality is matched strength over the smaller list's length, capped at 1.0. The denominator counts every listed org, including ones with neither a name nor a party ID. Matching is greedy in submitted-list order, unlike people and titles, which take the best-scoring pair first across both lists.

### `cmp_countries`

<!-- dict:eidr_core.compare.cmp_countries -->
```python
def cmp_countries(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object whose `countries` is a list of objects carrying `.code`. |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"country"`: quality from `accumulate` (1.0 per matched code, so two matches give 1.75 at compare-spec values, up to 1 + `FIELD_BONUS_CAP`), or `None` (detail `absent`) when either side has no usable code.
<!-- /dict -->

**Does.** Compares country-of-origin codes as exact matches after `norm_country`, so SU and SUHH count as one country. `norm_country` casefolds, drops wildcards such as XX, and applies the obsolete alpha-2 to alpha-4 crosswalk. Each submitted code consumes at most one equal candidate code; the matches feed `accumulate`, so one match scores 1.0 and each further match adds a diminishing bonus. Do not swap in `norm_code`: that would break SU/SUHH equivalence, which BMR-Review's `tests/test_country_normalization.py` pins.

### `cmp_directors`

<!-- dict:eidr_core.compare.cmp_directors -->
```python
def cmp_directors(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with a `directors` list of objects carrying `.display` (the BMR-Review `CanonicalRecord` / `Name` shape). |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"director"`: quality in [0, 1], or `None` (detail `absent`) when either side has no named entry.
<!-- /dict -->

**Does.** Compares directors lists by greedy one-to-one name alignment; quality is matched strength over the smaller list's size. Names go through `norm_name` ("Last, First" becomes "first last"), then fuzzy similarity: space-insensitive equality is 1.0, otherwise the larger of rapidfuzz `token_set_ratio` and `WRatio`. A pair below `NAME_MATCH_MIN` (0.80 at compare-spec 2.20.0) scores 0, so different people earn no partial credit. The result is capped at 1.0: people use proportional credit, not `accumulate`, so two 4-name lists sharing one name score 0.25, while a 1-name list matched inside a 4-name list scores 1.0.

**Notes.** Needs registered parameters (`NAME_MATCH_MIN`), else RuntimeError. Entries with an empty `display` are ignored on both sides.

### `cmp_distribution_number`

<!-- dict:eidr_core.compare.cmp_distribution_number -->
```python
def cmp_distribution_number(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with `distribution_number`, `house_sequence`, `alt_numbers` (list of tuples whose first item is a number) and `release_date`. |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"distribution_number"`: 1.0, 0.5 or 0.0, or `None` (detail `absent`) when either side has no distribution number.
<!-- /dict -->

**Does.** Compares episode distribution numbers by `same_number` (trimmed, case folded, leading zeros dropped, and with `/` or `-` the sub-numbers in any order; compare-spec 2.31.0), with half credit for a likely renumbering. The same number scores 1.0 (`number match`); a number with no sub-number (empty, blank, a bare `/` or `-`) is absent. Unequal numbers score 0.5 when any number from {distribution number, house sequence, alternate numbers} is the same number (by `number_parts`) across the records, or when both carry identical full (day-level) release dates; otherwise 0.0. A mismatch is a real 0, not absence, so it stays in the scorer's denominator.

**Notes.** Needs no registered parameters. Until 0.98.0 the comparison was exact string equality after stripping, so `21A` and `21a`, or `1-2` and `1/2`, scored 0.0; BMR-Review's scorer covered that with a local override (`_episode_number_is_source_variance`), which it removes after this release.

### `cmp_end_date`

<!-- dict:eidr_core.compare.cmp_end_date -->
```python
def cmp_end_date(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with `end_date` (raw string in any `normalize.parse_date` form). |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"end_date"`: 1.0 for the same year, else 0.5 ** (year gap / `DATE_YEAR_HALFLIFE_YEARS`); `None` (detail `absent`) when either year is unparseable.
<!-- /dict -->

**Does.** Compares series or season end dates at year precision with an exponential half-life decay. Month and day are ignored, and the quality never goes negative. It reads `DATE_YEAR_HALFLIFE_YEARS` (4.0 at compare-spec 2.20.0), so a 4-year gap scores 0.5; `DATE_PROFILES` do not apply here.

### `cmp_house_sequence`

<!-- dict:eidr_core.compare.cmp_house_sequence -->
```python
def cmp_house_sequence(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with `house_sequence` (string or number). |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"house_sequence"`: 1.0 or 0.0, or `None` (detail `absent`) when either side is missing.
<!-- /dict -->

**Does.** Compares house sequence numbers as exact tokens after stripping whitespace and leading zeros, so `0415` equals `415`. Boolean: 1.0 or 0.0, no partial credit. Needs no registered parameters.

### `cmp_length`

<!-- dict:eidr_core.compare.cmp_length -->
```python
def cmp_length(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with `length_minutes` (number or string such as `78`, `PT1H18M`, `01:18:00`) and `length_estimated` (bool, the AL:Pro flag). |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"length"`: quality in (0, 1], or `None` (detail `absent`) when either duration is missing, unparseable or zero.
<!-- /dict -->

**Does.** Compares durations leniently, taking the better of an absolute and a relative credit. Absolute credit is 0.5 ** (minute difference / `DUR_ABS_HALFLIFE_MIN`), with the half-life multiplied by `DUR_ESTIMATED_LENIENCY` when either side is estimated; relative credit is shorter / longer. It never goes negative: 90 against 100 minutes scores 0.9 (the relative credit).

### `cmp_original_language`

<!-- dict:eidr_core.compare.cmp_original_language -->
```python
def cmp_original_language(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object whose `original_languages` is a list of objects carrying `.code`. |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"original_language"`: quality from `accumulate` (1.0 per matched code, so two matches give 1.75 at compare-spec values, up to 1 + `FIELD_BONUS_CAP`), or `None` (detail `absent`) when either side has no usable code.
<!-- /dict -->

**Does.** Compares original-language codes as exact matches on the primary subtag after `norm_lang`, so `en-US` equals `en`. Wildcards (`und`, `xx`, `zz`) count as absent. Matches feed `accumulate`: one match scores 1.0, further matches add a diminishing bonus.

### `cmp_release_date`

<!-- dict:eidr_core.compare.cmp_release_date -->
```python
def cmp_release_date(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with `release_date` (raw string: `YYYY`, `YYYY-MM`, `YYYY-MM-DD...`, `M/D/YYYY`), `date_estimated` (bool, the RD:Pro flag) and `creation_type`. |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"release_date"`: quality in [0, 1], never negative, or `None` (detail `absent`) when either year is unparseable. `detail` is `exact` for identical full dates (except 1970-01-01, which is an epoch suspect).
<!-- /dict -->

**Does.** Scores two release dates by precision, comparing full dates by day distance and anything coarser by year gap. With `DATE_PROFILES` registered, full dates use the profile's `full_date_bands` and, beyond the last band, its year table keyed on the larger of the calendar year gap and the distance-equivalent gap (at least 1), clamped to the last band; year-level pairs use `year_gap_credit` and `year_gap_floor`. Without profiles, or when a table cannot answer, the legacy half-life curves (`DATE_FULL_HALFLIFE_DAYS`, `DATE_YEAR_HALFLIFE_YEARS*`) apply. Epoch suspects (year-only 1970, or 1970-01-01) get the `DATE_EPOCH_*` credits instead of a full match and a floor on a mismatch.

**Notes.** When either date is estimated, every distance is divided by `DATE_ESTIMATED_LENIENCY` (never below 1) before the lookup, on every path (since 0.69.0, compare-spec 2.21.0; it multiplied the year credit, so at 2.0 an estimated one-year Episode gap scored 1.0, above the 0.80 of a year match). Fractional year gaps interpolate between table entries, and the result is capped at the gap-0 credit, so an estimated pair never outscores an exact one and a larger gap never scores higher. With the shipped value 2.0, a pair one year apart scores 0.855 estimated against 0.71 plain (the Basic profile; the Episode profile was removed at compare-spec 2.29.0, when the operator made one date rule apply to every type). Since 0.87.0 a profile may carry `year_vs_full_date_credit`: a year against a full date of the same year, neither side an epoch suspect, earns that credit with detail `same year (one side year only)`; absent, both forms of a same-year pair earn `year_gap_credit[0]` as before. The key is inert as shipped, and since compare-spec 2.31.0 no version is reserved for it: the operator ruled on 2026-12-08 that the same year is an exact match, so BMR-Review's T61 (0.95) is withdrawn. ` est` appears in the detail only when the flag changed the score. A month-precision date (`YYYY-MM`) compares at year level; an impossible full date compares at year level (0.68.0).

### `cmp_sequence_number`

<!-- dict:eidr_core.compare.cmp_sequence_number -->
```python
def cmp_sequence_number(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with `sequence_number` (string or number). |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"sequence_number"`: 1.0 or 0.0, or `None` (detail `absent`) when either side is missing.
<!-- /dict -->

**Does.** Compares season sequence numbers as exact tokens after stripping whitespace and leading zeros, so `05` equals `5`. Boolean, no partial credit, no registered parameters needed.

### `cmp_time_slot`

<!-- dict:eidr_core.compare.cmp_time_slot -->
```python
def cmp_time_slot(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with `time_slot`. |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"time_slot"`: 1.0 or 0.0, or `None` (detail `absent`) when either side is None or empty.
<!-- /dict -->

**Does.** Compares episode time slots as exact strings after stripping surrounding whitespace. It is case-sensitive and keeps leading zeros, unlike the number comparators: `A` and `a` differ. A whitespace-only value is not absent: it is compared, and scores 0.0 against a real slot. Needs no registered parameters.

### `cmp_titles`

<!-- dict:eidr_core.compare.cmp_titles -->
```python
def cmp_titles(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object with a `titles` list (objects with `text`, optional `system_generated`, `title_class`) and optional `creation_type`. |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"title"`: quality from `accumulate` over the aligned pairs (above 1.0 when several titles match), or `None` with `meta={}` when a side has no title text or both sides hold only fallback titles. Otherwise `meta` has `best_sim`, `part_conflict`, `part_base_match`, `part_ambiguous`, plus `internal_title_used` when the Internal knob is registered, `date_ambiguous` when `TITLE_DATE_TOKENS` is registered (0.77.0), and `date_differs_from_release_date` when `TITLE_DATE_VS_RELEASE_DATE` is registered.
<!-- /dict -->

**Does.** Compares two records' title lists with part and segment rules, greedy one-to-one alignment, and diminishing credit for extra matches. Real titles are preferred (`select_titles`): system-generated and, by default, Internal titles are fallback only, and the field is dropped when both sides fall back. Pair similarity is `titles.title_similarity`, with the episode rules on only when both records are Episode or Season. With `INTERNAL_TITLE_DISCOUNT` registered (a number in (0, 1]; compare-spec 2.20.0 sets 0.8), Internal titles are included, every pair touching one is multiplied by it, and an Internal pair counts only as the best aligned pair, never as an accumulation bonus; any other non-None value raises ValueError. Two more optional knobs (0.77.0; inert until registered, reserved for compare-spec 2.22.0 and 2.23.0): `TITLE_BONUS_MIN_BEST`, a number in (0, 1], makes the title quality the best pair alone when that pair is below it (detail `no bonus, weak best`); `TITLE_DATE_TOKENS`, a bool, turns on `title_similarity(dates=True)` for Episode/Season pairs, reads the part checks on the titles with their dates removed, and adds `date_ambiguous` to the meta (detail `date-ambiguous`). A fourth, `TITLE_DATE_VS_RELEASE_DATE` (a bool; shipped inert after compare-spec 2.25.0, operator approved 2026-11-26), acts with `TITLE_DATE_TOKENS` on an Episode/Season pair: each record's release date, when it is a full date the record asserts (not estimated, not a 1970-01-01 epoch default, not inherited or system by `inheritance.provenance`), is passed as `title_similarity(release_dates=...)` and `dates_ambiguous(release_dates=...)`, so a one-sided title date that cannot be the other record's day scores 0.20 and is not ambiguous; meta `date_differs_from_release_date`, detail `title date differs from release date`. A malformed value raises ValueError on the first comparison.

**Notes.** Needs registered parameters unless the field is dropped (`accumulate` reads `NL_MODIFIER`, `FIELD_BONUS_CAP`). For an Episode or Season pair, a part number on one side only (`Show Part 2` vs `Show`) reports `part_ambiguous: True`, `part_conflict: False` (since 0.69.0, operator ruling 2026-10-19; it reported a conflict) and scores `PART_AMBIGUOUS_QUALITY` (0.70); different part numbers still conflict, and films are unchanged (`Rocky 2` vs `Rocky` conflicts). `titles.parts_conflict` itself keeps the film meaning. The detail strings `no real title to compare` and `system-generated titles only - ignored` are pinned by De-Dupe UI's spec audit; do not reword them casually.

### `cmp_version_language`

<!-- dict:eidr_core.compare.cmp_version_language -->
```python
def cmp_version_language(a: Any, b: Any) -> FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Any` | required | Submitted record: any object whose `version_languages` is a list of objects carrying `.code`. |
| `b` | `Any` | required | Candidate record, same shape as `a`. |

**Returns** `FieldResult` -- `FieldResult` with field `"version_language"`: quality from `accumulate` (1.0 per matched code, so two matches give 1.75 at compare-spec values, up to 1 + `FIELD_BONUS_CAP`), or `None` (detail `absent`) when either side has no usable code.
<!-- /dict -->

**Does.** Compares version-language codes as exact matches on the primary subtag after `norm_lang`, so `fr-CA` equals `fr`. Wildcards (`und`, `xx`, `zz`) count as absent. Matches feed `accumulate`: one match scores 1.0, further matches add a diminishing bonus.

### `date_profile`

<!-- dict:eidr_core.compare.date_profile -->
```python
def date_profile(a_ct: object, b_ct: object) -> Mapping[str, Any] | None
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a_ct` | `object` | required | Submitted record's creation type (`"Basic"`, `"Episode"`, ...); None or empty is allowed. |
| `b_ct` | `object` | required | Candidate record's creation type. |

**Returns** `Mapping[str, Any] | None` -- `dict` profile with `year_gap_credit`, `year_gap_floor`, `full_date_bands`; or `None` when `DATE_PROFILES` is absent or empty, or holds neither the type nor `Basic`.
<!-- /dict -->

**Does.** Returns the date-comparison profile for a pair: the shared creation type's `DATE_PROFILES` entry, else the `Basic` entry. Cross-type pairs, a missing type and a type without its own profile all get `Basic` (`DATE_PROFILE_DEFAULT`). `None` signals a legacy configuration, and `cmp_release_date` then uses the flat half-life constants. Raises RuntimeError when no parameter source is registered at all.

**Notes.** Year keys may be int (authored in Python) or str (read back from JSON). `cmp_release_date` normalises them; if you index `year_gap_credit` yourself, normalise the keys to int first or a JSON-loaded profile silently misses every lookup.

### `set_params`

<!-- dict:eidr_core.compare.set_params -->
```python
def set_params(obj: Any) -> None
```

Defined in `src/eidr_core/compare/_params.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `obj` | `Any` | required | Any object whose attributes are the tuning constants: a config module, a class instance, or `types.SimpleNamespace(**load_spec())`. A plain dict does not work (attribute access only). `None` unregisters. |

**Returns** `None` -- registration only.
<!-- /dict -->

**Does.** Registers the process-wide object from which every comparator reads its tuning constants (`NL_MODIFIER`, `NAME_MATCH_MIN`, `DATE_*`, `DUR_*`, ...). Reads are lazy, so call it once at startup before the first scoring call; import order does not matter. Nothing is validated at registration: a missing constant raises AttributeError at the first comparator that reads it, and a comparator that reads a constant before any registration raises RuntimeError. A later call replaces the source for every caller in the process.

**Notes.** Optional attributes: `DATE_PROFILES` (absent means the legacy date curves) and `INTERNAL_TITLE_DISCOUNT` (absent means Internal titles stay fallback-only). `load_spec()` returns a dict, so wrap it: `set_params(types.SimpleNamespace(**load_spec()))`. BMR-Review registers `eidr_dedup_score.config` in its compare shim, and anything that imports that shim (De-Dupe UI's vector generator) inherits the registration.

### `validate_date_profile`

<!-- dict:eidr_core.compare.validate_date_profile -->
```python
def validate_date_profile(profile: Mapping[str, Any], name: str = "profile") -> list[str]
```

Defined in `src/eidr_core/compare/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `profile` | `Mapping[str, Any]` | required | One `DATE_PROFILES` entry: a dict with `year_gap_credit` ({gap: quality}, int or str keys), optional `year_gap_floor`, optional `full_date_bands` ([(max_days, quality), ...]). |
| `name` | `str` | `"profile"` | Label used as the prefix of every problem message, e.g. the creation type. |

**Returns** `list[str]` -- `list[str]` of problems; empty means the profile is sound.
<!-- /dict -->

**Does.** Checks a date profile for authoring defects and returns them as messages rather than raising them. It reports a year table that rises with distance, a floor above the last credit, and a last full-date band below the gap-1 credit (the band-to-year boundary would step up). Since 0.93.0 it also reports year keys that are not contiguous: a gap strictly between two keys has no answer in the table, so the engine falls back to the legacy curve for it, which looks configured and is not. Keys are read as the engine reads them (any key `int()` accepts, so `"01"` and `" 1"` are gap 1). A key `int()` rejects returns a single problem immediately, and so (since 0.93.0) does a credit `float()` rejects. Since 0.87.0 it also reports a `year_vs_full_date_credit` that is not a number or lies outside `(year_gap_credit[1], year_gap_credit[0]]` (or outside `(0, 1]` when the table lacks those keys): the mixed-precision credit must beat a year apart and never beat an exact year. Call it from tests or when loading a spec; scoring never calls it, and the clamp in `cmp_release_date` covers only the band-to-year step, so a non-monotonic year table scores exactly as authored.

**Notes.** Needs no registered parameters. The profiles shipped in compare-spec 2.20.0 validated clean, and the single Basic profile since 2.29.0 does; the docstring's remark that `Basic` fails by 0.01 describes 2.8.0. Before 0.93.0 a year key that parses as an integer but is not written canonically (`"01"`, `" 1"`) raised KeyError or TypeError instead of being checked, and a non-numeric credit raised. The 0.93.0 checks change no score.

### `FieldResult` (class)

<!-- dict:eidr_core.compare.FieldResult -->
```python
@dataclass
class FieldResult
```

Defined in `src/eidr_core/compare/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `field` | `str` | required | Engine field name: `title`, `director`, `actor`, `country`, `original_language`, `version_language`, `assoc_org`, `release_date`, `length`, `sequence_number`, `distribution_number`, `house_sequence`, `time_slot`, `end_date` or `alt_id`. Map it to a UI key with `states.ui_field_key`. |
| `quality` | `float \| None` | required | Continuous quality from 0 upward. `None` means not comparable (absent on a side, or titles dropped) and the scorer removes the field from the denominator. Accumulated fields (title, country, languages, alt_id) can exceed 1.0, up to 1 + `FIELD_BONUS_CAP`. |
| `detail` | `str` | `""` | Short readable explanation, e.g. `exact`, `4d apart`, `matches=1/2`, `absent`. Some strings are contract: BMR-Review's scorer tests for `exact` in the release-date detail, and De-Dupe UI's audit pins several. |
| `conflict` | `int` | `0` | Number of conflicting Alt-ID namespaces; only `cmp_alt_ids` sets it above 0. |
| `meta` | `dict[str, Any] \| None` | `None` | Extra structured output: `cmp_titles` fills `best_sim`, `part_conflict`, `part_base_match`, `part_ambiguous` (and `internal_title_used` with the knob), or `{}` when it drops the field; `cmp_alt_ids` fills `{"matches": n}`; the other comparators leave `None`. |
<!-- /dict -->

**Does.** Holds one comparator's result for one field: quality, readable detail, Alt-ID conflict count and optional metadata. A plain mutable dataclass with no methods and no validation. Read `quality is None` as "not comparable", never as 0.

### `COMPARATORS` (constant)

<!-- dict:eidr_core.compare.COMPARATORS -->
Defined in `src/eidr_core/compare/__init__.py`.

**Value** `COMPARATORS = { "title": cmp_titles, "director": cmp_directors, "actor": cmp_actors, "country": cmp_c...` -- Maps each engine field name to its comparator for the 14 weighted fields; every function takes `(submitted, candidate)` and returns a `FieldResult`. `alt_id` is deliberately absent: call `cmp_alt_ids` separately for its conflict count. Iterate this dict instead of hardcoding the field list, so a new comparator reaches every scorer.
<!-- /dict -->

### `DATE_PROFILE_DEFAULT` (constant)

<!-- dict:eidr_core.compare.DATE_PROFILE_DEFAULT -->
Defined in `src/eidr_core/compare/__init__.py`.

**Value** `DATE_PROFILE_DEFAULT = "Basic"` -- The `DATE_PROFILES` key `date_profile` uses when the two creation types differ, a type is missing, or a type has no profile of its own.
<!-- /dict -->

### `fuzzy`

<!-- dict:eidr_core.compare.fuzzy -->
```python
def fuzzy(a: str | None, b: str | None) -> float
```

Defined in `src/eidr_core/compare/titles.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `str \| None` | required | An already-normalised string (for example the output of `normalize.norm_title` or `norm_name`); empty or `None` scores 0.0. |
| `b` | `str \| None` | required | The other normalised string, the same way. |

**Returns** `float` -- `float` in [0, 1]: 1.0 when the strings are equal ignoring spaces, else `max(token_set_ratio, WRatio) / 100`.
<!-- /dict -->

**Does.** Returns the composed similarity of two normalised strings, the raw value the person, organisation and title comparators build on. It does not normalise its inputs and applies no part or segment rules (`titles.title_similarity` does). Public since 0.47.0 (De-Dupe UI S-35); the private names `compare._fuzzy`, `compare._title_base_ratio` and `titles._fuzzy` are internal spellings of it, not an import surface.

**Notes.** Needs the `compare` extra (rapidfuzz). Normalise first: on raw text, case and punctuation count as differences.

### `number_parts`

<!-- dict:eidr_core.compare.number_parts -->
```python
def number_parts(value: object) -> tuple[str, ...]
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `value` | `object` | required | A Distribution Number as the record holds it (a string, a number, or None). |

**Returns** `tuple[str, ...]` -- The non-empty sub-numbers, sorted: `'101/102'` and `'102 / 101'` give `('101', '102')`, `'016A'` gives `('16a',)`; `()` for None, empty, blank or a bare separator.
<!-- /dict -->

**Does.** Splits a Distribution Number at `/` or `-` (spaces around the separator ignored), trims, case folds and drops leading zeros from each piece (`'0'` stays `'0'`), discards empty pieces and sorts the rest. It is the one reading of a number that the comparator, the episodic cross-match and BMR-Review's discard rules share (compare-spec 2.31.0, operator ruling 2026-12-08: Distribution Numbers are alphanumeric strings, and separated sub-numbers match in any order). Extracted from BMR-Review `discard.number_parts`.

**Notes.** Use it when you need the parts themselves, as BMR-Review's generic-title test does (`Episode 102/101` says nothing but number `101/102`). To ask whether two numbers match, call `same_number`; to score them, `cmp_distribution_number`. Not for Season sequence numbers or house sequences on their own: their comparators are unchanged (whitespace and leading zeros only, case-sensitive, no separator rule).

### `same_number`

<!-- dict:eidr_core.compare.same_number -->
```python
def same_number(a: object, b: object) -> bool
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `object` | required | One Distribution Number (string, number or None). |
| `b` | `object` | required | The other Distribution Number. |

**Returns** `bool` -- True when both have at least one sub-number and their `number_parts` are equal; two empty numbers are False.
<!-- /dict -->

**Does.** Tells whether two Distribution Numbers are the same number: `16a` = `16A`, `005` = `5`, `1-2` = `1/2`, `101/102` = `102 / 101` = `101-102`, and `101/102` != `101` (a different set of sub-numbers, never a subset match). Exactly the case `cmp_distribution_number` scores 1.0. Extracted from BMR-Review `discard.same_number` (compare-spec 2.31.0), which its discard rules 2 and 4 and rule 5 (the number anchor) call; a test compares it with the comparator and the cross-match over a grid of spellings, and 360,000 pairs gave no difference from BMR-Review's copy at extraction.

**Notes.** No registered parameters needed. Use it, not your own string comparison, wherever a number decides something (a discard rule, a port of one): a case-sensitive or separator-blind comparison is the defect 2.31.0 fixed.

## `eidr_core.compare.nonlinear`

<!-- dict-module:eidr_core.compare.nonlinear -->
Source `src/eidr_core/compare/nonlinear.py`. Public names: 1 function (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Within-field aggregation of per-element match qualities, extracted from BMR-Review together with `compare`. `accumulate` is the live path: the best match earns full credit whatever the list lengths, and each further match adds a diminishing, capped bonus (`NL_MODIFIER`, 0.75 in the Rovi lineage; `FIELD_BONUS_CAP`). Its opportunity-count variants are gone: `opportunities()` was removed on 2026-09-10, and `aggregate` and `corroborate` (with `aggregate`'s ignored `denom_basis`) in 0.93.0 (2026-12-03), once BMR-Review's `nonlinear` shim no longer re-exported them.

**Use it when.**
* You write a comparator for a list-valued field and need the engine's within-field credit (titles, country and language codes, and Alt IDs all go through `accumulate`).
* You generate or check conformance vectors (De-Dupe UI does).

**Do not use it when.**
* You want a proportional "shared fraction" in [0, 1]. People and organisations use a private proportional rule inside `compare`, not this module.
* Do not reimplement the r^k series in a consumer; call `accumulate`, passing `r` and `bonus_cap` explicitly if you have no registered parameters.
* You want an opportunity-normalised score (matches over a count of slots). The module no longer has one: `aggregate` and `corroborate` were removed in 0.93.0; the engine has used `accumulate` instead.

**Used by.**
<!-- dict-usedby:eidr_core.compare.nonlinear -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `accumulate`, (the module)
* **De-Dupe UI**: `accumulate`
<!-- /dict-usedby -->

**Specs.** `specs/compare-spec.md` ("Scoring model") and compare-spec.json `values`: `NL_MODIFIER` (0.75) and `FIELD_BONUS_CAP` (1.0) at 2.20.0.

### `accumulate`

<!-- dict:eidr_core.compare.nonlinear.accumulate -->
```python
def accumulate(qualities: Iterable[float], r: float | None = None, bonus_cap: float | None = None) -> float
```

Defined in `src/eidr_core/compare/nonlinear.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `qualities` | `Iterable[float]` | required | Iterable of per-element match qualities (floats, normally 0 to 1); values of 0 or less are discarded. |
| `r` | `float \| None` | `None` | Decay ratio applied to each further match; `None` reads `NL_MODIFIER` from the registered parameters. |
| `bonus_cap` | `float \| None` | `None` | Maximum total bonus above the best match; `None` reads `FIELD_BONUS_CAP` from the registered parameters. |

**Returns** `float` -- `float` in [0, 1 + bonus_cap] for inputs in [0, 1]; 0.0 when no quality is positive.
<!-- /dict -->

**Does.** Returns the best quality plus a capped, diminishing bonus q_k * r^(k-1) for each further match k. Qualities are sorted descending, so k = 2 is the second-best match; one match out of a hundred scores the same as one out of one. At compare-spec values (r 0.75, cap 1.0) `[1.0, 1.0]` gives 1.75 and `[0.9, 0.8]` gives 1.5. Raises RuntimeError when a defaulted `r` or `bonus_cap` is needed and no parameters are registered, even for an empty list.

## `eidr_core.compare.spec`

<!-- dict-module:eidr_core.compare.spec -->
Source `src/eidr_core/compare/spec.py`. Public names: 2 functions (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Loader for `compare-spec.json`, the portfolio's single versioned tuning surface for match-candidate scoring (unified-scoring.md). It restores the Python semantics JSON loses: `set` / `frozenset` / `tuple` containers, and per-creation-type `WEIGHTS` in which `$alias` profiles share one dict object (tune Edit and Clip follows), plus the spec version and the `states` banding section. Since 2026-08-05 BMR-Review's `config.py` is the authoring surface and generates the JSON; this loader is the contract for every other reader.

**Use it when.**
* You need the engine's constants outside BMR-Review: golden-pair regeneration, a scoring service, conformance tooling, or `STATE_BANDS` for `states.field_states`.
* You generate the spec and want to round-trip it (BMR-Review's `regen_compare_spec.py` does).
* You need the packaged file's location (`spec_path`).

**Do not use it when.**
* You are tuning: edit BMR-Review's `config.py` and regenerate, never the JSON by hand.
* Do not read the engine constants with your own `json.load`: you lose the container types and the alias identity. Call `load_spec`.
* Do not pass its dict straight to `set_params`; wrap it in an attribute object first.

**Used by.**
<!-- dict-usedby:eidr_core.compare.spec -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `load_spec`, `spec_path`, (the module)
<!-- /dict-usedby -->

**Specs.** `specs/compare-spec.md` (structure and tuning workflow) and `src/eidr_core/specs/compare-spec.json` (sections `$spec`, `types`, `weights`, `values`, `states`, `rationale_schema`; version 2.33.0 on 2026-12-15). `rationale_schema` is not returned by `load_spec`.

### `load_spec`

<!-- dict:eidr_core.compare.spec.load_spec -->
```python
def load_spec(path: str | os.PathLike[str] | None = None) -> dict[str, Any]
```

Defined in `src/eidr_core/compare/spec.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str] \| None` | `None` | Spec file to read. `None` or empty: the `EIDR_COMPARE_SPEC` environment variable when set and non-empty, else the packaged file (`spec_path()`). |

**Returns** `dict[str, Any]` -- `{NAME: value}`: every `values` entry (containers rebuilt per `types`), plus `WEIGHTS`, `COMPARE_SPEC_VERSION` (str) and `STATE_BANDS` (the `states` section, `{}` if absent).
<!-- /dict -->

**Does.** Loads compare-spec.json and returns its constants as a `{NAME: value}` dict with Python container semantics restored. `WEIGHTS` maps creation type to `{"thresholds": tuple, "weights": dict}`, and an `$alias` entry is the same dict object as its target. Raises ValueError for an unknown container type or an alias whose target is not defined, KeyError for a missing `$spec.version` or a weights entry without `thresholds` / `weights`, and OSError or JSONDecodeError for an unreadable file. It reads the file on every call, caches nothing and does not check values (it does not run `validate_date_profile`).

**Notes.** Duplicate JSON keys are not detected: the last value wins (the docstring promised a duplicate-alias check until 0.68.0; there never was one). An alias to another alias loads only when the target alias comes earlier in `weights`; otherwise it raises ValueError. To register the result: `set_params(types.SimpleNamespace(**load_spec()))`.

### `spec_path`

<!-- dict:eidr_core.compare.spec.spec_path -->
```python
def spec_path() -> Path
```

Defined in `src/eidr_core/compare/spec.py`.

No parameters.

**Returns** `Path` -- Path to `eidr_core/specs/compare-spec.json` inside the installed package.
<!-- /dict -->

**Does.** Returns the path of the packaged compare-spec.json, located through importlib.resources rather than a source-tree path. The result is a plain filesystem `Path`, so it is readable in regular and editable installs, not from a zipped package. It ignores `EIDR_COMPARE_SPEC` and does not check that the file exists. Call `load_spec()` with no argument to honour the environment override.

## `eidr_core.compare.states`

<!-- dict-module:eidr_core.compare.states -->
Source `src/eidr_core/compare/states.py`. Public names: 5 functions (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Turns the engine's per-field continuous qualities into the De-Dupe UI's four comparison states (identical, similar, mismatch, neutral) and maps engine field names to UI field-manifest keys; `field_item_states` gives the same four states per list item, from the records. It implements the `states` section of compare-spec.json for payload producers building the per-candidate `scoring` object of dedupe-worklist.md section 4. Presentation only: it is never used in scoring.

**Use it when.**
* You build a work-list or Shim-mode scoring payload: `field_states` for `field_states` / `field_qualities`, `field_not_counted` for the optional `scoring.field_not_counted` map, `field_item_states` for the optional `scoring.field_item_states` map.
* You need the UI manifest key for an engine field (`ui_field_key`).

**Do not use it when.**
* You are in the UI: dedupe-worklist.md says the UI renders the payload's states and never recomputes them.
* You are scoring: the bands have no effect on the score.
* Do not hardcode 0.985 / 0.75 or the engine-to-UI key table in a consumer; pass the spec's `states` section and call `band` / `ui_field_key`.
* Do not keep a local copy of the per-item matching: `field_item_states` reads title pairs through the comparator's own similarity, so a copy misses every later title rule.

**Used by.**
<!-- dict-usedby:eidr_core.compare.states -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `band`, `field_item_states`, `field_not_counted`, `field_states`, `ui_field_key`, (the module)
* **De-Dupe UI**: `field_item_states`
<!-- /dict-usedby -->

**Specs.** `specs/dedupe-worklist.md` section 4 (payload shape, UI-manifest keys, states never recomputed by the UI); compare-spec.json `states` (defaults 0.985 / 0.75, empty `per_field`, `discriminative_fields` alt_id, release_date, length, edit_class, manifestation_class at 2.20.0); `specs/unified-scoring.md` (states are bands over q).

### `band`

<!-- dict:eidr_core.compare.states.band -->
```python
def band(quality: float | None, field: str, state_bands: Mapping[str, Any]) -> str
```

Defined in `src/eidr_core/compare/states.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `quality` | `float \| None` | required | Per-field quality (float, may exceed 1.0), or `None` for a field absent on a side. |
| `field` | `str` | required | ENGINE field name (`title`, `alt_id`, ...), not the UI key: per-field overrides and `discriminative_fields` are keyed by engine names. |
| `state_bands` | `Mapping[str, Any]` | required | The spec's `states` section (`load_spec()["STATE_BANDS"]` or BMR-Review `config.STATE_BANDS`): `default`, `per_field`, `discriminative_fields`. Missing parts fall back to 0.985 / 0.75 and no discriminative fields. |

**Returns** `str` -- `"identical"`, `"similar"`, `"mismatch"` or `"neutral"`.
<!-- /dict -->

**Does.** Bands one quality into a UI state: identical from `identical_at`, similar from `similar_at`, else mismatch or neutral. Below `similar_at` the state is `mismatch` only for a discriminative field and `neutral` for every other field. `None` is always `neutral`. Per-field thresholds override the defaults key by key.

### `field_not_counted`

<!-- dict:eidr_core.compare.states.field_not_counted -->
```python
def field_not_counted(rationale: Sequence[Mapping[str, Any]], creation_type: str | None = None) -> dict[str, str]
```

Defined in `src/eidr_core/compare/states.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rationale` | `Sequence[Mapping[str, Any]]` | required | Engine rationale rows (dicts with `field`, `quality`, `applicable`, `detail`); None or empty gives `{}`. |
| `creation_type` | `str \| None` | `None` | The pair's creation type; it only changes the key for `end_date` (Season gives `season_end_date`, anything else `series_end_date`). |

**Returns** `dict[str, str]` -- UI manifest key to `"submitted"`, `"candidate"` or `"both"`; empty when every row with a quality was counted.
<!-- /dict -->

**Does.** Lists fields that have a real quality but were not counted in the score, naming the affected side. That row shape comes from compare-spec 2.13.0 Guard 1b: an inherited or system-generated value that mismatched. The side is parsed from the `detail` suffix "not the record's own value on the <side> side", defaulting to `both`. Emit the map as `scoring.field_not_counted` only when non-empty, so payload `format_version` 2.0 stays valid.

**Notes.** A row with a quality and no `applicable` key counts as not counted (the test is falsiness), so always emit `applicable`.

### `field_states`

<!-- dict:eidr_core.compare.states.field_states -->
```python
def field_states(rationale: Sequence[Mapping[str, Any]], state_bands: Mapping[str, Any], creation_type: str | None = None) -> tuple[dict[str, str], dict[str, float | None]]
```

Defined in `src/eidr_core/compare/states.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rationale` | `Sequence[Mapping[str, Any]]` | required | Engine rationale rows (dicts with `field`, `quality`, ...); rows without a `field` are skipped, None gives empty maps. |
| `state_bands` | `Mapping[str, Any]` | required | The spec's `states` section, as for `band`; None is treated as `{}`. |
| `creation_type` | `str \| None` | `None` | The pair's creation type; it only changes the `end_date` key. |

**Returns** `tuple[dict[str, str], dict[str, float | None]]` -- `(states, qualities)`, both keyed by UI manifest key: states are `band` results, qualities the raw values (None kept).
<!-- /dict -->

**Does.** Builds the payload's `field_states` and `field_qualities` maps from an engine rationale, keyed by UI field-manifest keys. Banding uses the engine field name and the row's `quality` whatever `applicable` says, so a disagreement Guard 1b removed from the score still shows its glyph (operator ruling S-29 Option B, 2026-09-23). Pair it with `field_not_counted` to mark those rows. When two rows map to one key, the later row wins.

### `ui_field_key`

<!-- dict:eidr_core.compare.states.ui_field_key -->
```python
def ui_field_key(field: str, creation_type: str | None = None) -> str
```

Defined in `src/eidr_core/compare/states.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `field` | `str` | required | Engine rationale field name. |
| `creation_type` | `str \| None` | `None` | Used only for `end_date`: `Season` (case-insensitive, stripped) gives `season_end_date`; anything else, including None, gives `series_end_date`. |

**Returns** `str` -- UI field-manifest key; unknown names are returned unchanged.
<!-- /dict -->

**Does.** Maps an engine field name to its De-Dupe UI field-manifest key, such as `title` to `titles`. Renamed: title, country, assoc_org, length, alt_id, sequence_number, distribution_number, house_sequence, time_slot; other names (release_date, director, actor, original_language, version_language, edit_class) pass through. `end_date` splits by creation type into `season_end_date` or `series_end_date`.

### `field_item_states`

<!-- dict:eidr_core.compare.states.field_item_states -->
```python
def field_item_states(rationale: Sequence[Mapping[str, Any]], submitted: Any, candidate: Any, cand_view: Mapping[str, Any], state_bands: Mapping[str, Any], creation_type: str | None = None) -> dict[str, list[str]]
```

Defined in `src/eidr_core/compare/states.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rationale` | `Sequence[Mapping[str, Any]]` | required | Engine rationale rows (dicts with `field`, `quality`); a list field is emitted only when it has a row, and a `title` row with quality None (both sides system-generated only) makes every title neutral. |
| `submitted` | `Any` | required | The submitted record, as the comparators read it (`titles`, `directors`, `actors`, `countries`, `original_languages`, `version_languages`, `assoc_orgs`, `alt_ids`, `creation_type`); None gives `{}`. |
| `candidate` | `Any` | required | The candidate record, same shape; the states are for its items. None gives `{}`. |
| `cand_view` | `Mapping[str, Any]` | required | The candidate's record view (BMR-Review `render_record`): lists `titles`, `directors`, `actors`, `countries`, `languages`, `version_languages`, `assoc_orgs`, `alt_ids` in display order, each entry a list whose first element is the displayed text (a sort name and an organization's alternate names are their own entries), an `alt_ids` entry beginning `[value, id_type, domain, relation]`. Empty or None gives `{}`. |
| `state_bands` | `Mapping[str, Any]` | required | The spec's `states` section, as for `band`; None is treated as `{}`. |
| `creation_type` | `str \| None` | `None` | The pair's creation type, passed to `ui_field_key`. |

**Returns** `dict[str, list[str]]` -- `{manifest key: [state, ...]}`, each list as long as the view list and in its order; fields not compared or with an empty view list are absent.
<!-- /dict -->

**Does.** Builds the payload's per-item states (S-41): one comparison state per list item, aligned with the candidate's record view, keyed by UI field-manifest keys. The matching is the comparators' own, item by item. Titles: each candidate title's best match against every submitted title, through the same `select_titles` sets, Internal-title discount and pairwise similarity `cmp_titles` uses (so every title knob reaches the items), banded with the title bands and never `mismatch`; a title outside the compared set is `neutral`. Directors and actors: best `fuzzy` over normalised display names, zero below `NAME_MATCH_MIN`, never `mismatch`; a sort name carries its person's state. Organizations: equal party id, else name `fuzzy`; alternate names carry the organization's state. Countries and languages: `identical` when the normalised code is in the submission, else `neutral`. Alt IDs: `cmp_alt_ids`'s rule -- equal value under the same Kind (identity relation only) is `identical`; the submission naming the Kind with no equal value anywhere is `mismatch`; everything else, including an extra value under a Kind that already matched and any non-identity relation, is `neutral`. Where one view entry stands for several items, the strongest state wins (mismatch over identical over similar). Emit it as `scoring.field_item_states` only when non-empty (compare-spec 2.25.0, porting requirement 8).

**Notes.** Extracted from BMR-Review's `item_states.py`; output identical to it on every golden-pair record pair. Needs registered parameters (`NAME_MATCH_MIN`, the title knobs). It never changes q, the score, `field_states` or `field_not_counted`, and an item state may differ from its field's state (a second, unmatched director stays `neutral` under an `identical` field).

## `eidr_core.compare.titles`

<!-- dict-module:eidr_core.compare.titles -->
Source `src/eidr_core/compare/titles.py`. Public names: 9 functions, 2 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The one implementation of title matching: part-number parsing in several languages, order-independent segment titles, episode-only semantics, and the choice of which titles to compare (real versus system-generated or Internal). It was updated from BMR-Review's engine cycle on 2026-08-05, and BMR-Review's own `titles.py` is now a shim over it. `compare.cmp_titles` is built on it.

**Use it when.**
* You need the engine's pairwise similarity for two raw title strings (`title_similarity`), for example in an experiment or a verifier.
* You need to know whether titles carry a distinguishing part number (`parse_part`, `parts_conflict`, `parts_ambiguous`).
* You must pick the usable titles of a record (`select_titles`, `is_internal`).

**Do not use it when.**
* You want the field-level quality for two records: call `compare.cmp_titles`, which adds alignment, accumulation, the both-fallback drop and the Internal discount.
* You need display or canonical title order: use `eidr_core.ordering`.
* You only need a normalised title: use `eidr_core.normalize.norm_title`.
* Do not write your own part-number regexes or segment splitting; call `parse_part` / `segments`. Do not copy the private `_fuzzy` composite either: import the public `compare.fuzzy`, as De-Dupe UI's vector generator has since 0.47.0.

**Used by.**
<!-- dict-usedby:eidr_core.compare.titles -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `date_tokens`, `is_internal`, `parse_part`, `parts_conflict`, `segments`, `select_titles`, `title_similarity`
* **De-Dupe UI**: `COMBINATION_DIFFERS_QUALITY`, `date_tokens`, `dates_ambiguous`, `parse_part`, `PART_AMBIGUOUS_QUALITY`, `parts_conflict`, `segments`, `title_similarity`
* **LanguageTool**: `title_similarity`
<!-- /dict-usedby -->

**Specs.** `specs/normalized-record.md` section 4.1 (Internal and system-generated titles are diminished, never ignored; section 7 gap 1) and `specs/compare-spec.md` (part numbering is distinguishing). The thresholds and the two quality constants are hardcoded here, not in compare-spec.json; De-Dupe UI's conformance vectors pin them.

### `is_internal`

<!-- dict:eidr_core.compare.titles.is_internal -->
```python
def is_internal(t: Any) -> bool
```

Defined in `src/eidr_core/compare/titles.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `t` | `Any` | required | Title object with `text`, optional `system_generated` (bool) and optional `title_class` (str). |

**Returns** `bool` -- `bool`.
<!-- /dict -->

**Does.** Returns True for a title with text whose class is `Internal` (case-insensitive, stripped) and that is not also system-generated. Internal titles are machine translations (operator, 2026-09-30). A title flagged both ways counts as system-generated, which keeps the both-sides drop in `cmp_titles` intact.

**Notes.** `eidr_core.ordering.is_internal_class` tests the class alone, for display buckets. For comparison use this function, which also returns False for empty text and for system-generated titles.

### `parse_part`

<!-- dict:eidr_core.compare.titles.parse_part -->
```python
def parse_part(raw: object, *, bare: bool = True) -> tuple[str, int] | None
```

Defined in `src/eidr_core/compare/titles.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `raw` | `object` | required | Raw title (converted with `str()`); None or empty gives None. |
| `bare` | `bool` | `True` (keyword-only) | When True, a trailing number without a part word also counts (`Rocky 2`, `Rocky II`, `Ocean's Eight`); trailing 4-digit numbers are years and never count. |

**Returns** `tuple[str, int] | None` -- `(base, part)`: base normalised by `norm_title` (leading article dropped), part an `int`; or `None` when no part number is found.
<!-- /dict -->

**Does.** Parses a part number out of a title and returns the normalised base title with the part as an integer. Forms tried in order: `X (1 of 2)`; `X, Part 2` with part words in several languages (part, pt, teil, partie, parte, deel, del, chapter, kapitel, episode, folge, avsnitt, osa, book, vol, ...); postfix `X 3. del`; mid-title `X 2: Subtitle`; and, with `bare`, a trailing `X 2`. Number tokens are 1-2 digits with optional st/nd/rd/th, roman numerals i to xii, spelled one to twenty, or ordinals first to twelfth (the `of` form takes any digits). A number with no base title before it gives None (`3. del` alone).

**Notes.** With `bare` on, a title that is only a part word and a number (`Part 2`) parses as base `part`, part 2. Roman tokens beyond xii (`Show xiii`) give None. Annotated since 0.90.0 (annotation only). Memoised since 0.90.0 through a private `functools.lru_cache` of 65,536 entries keyed on the stripped `str(raw)` and `bare`, so `'x'` and `' x '` share an entry, and a falsy or unhashable cell is handled before the cache and never reaches it; results are unchanged. A test that patches the part regexes or `norm_title`'s tables must call `compare.titles._parse_part_cached.cache_clear()` (and `normalize._norm_title_cached.cache_clear()`).

### `parts_ambiguous`

<!-- dict:eidr_core.compare.titles.parts_ambiguous -->
```python
def parts_ambiguous(a_titles: Iterable[Any], b_titles: Collection[Any]) -> bool
```

Defined in `src/eidr_core/compare/titles.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a_titles` | `Iterable[Any]` | required | Submitted side's raw title STRINGS (not Title objects), as a list. |
| `b_titles` | `Collection[Any]` | required | Candidate side's raw title strings, as a list: it is iterated once per submitted title, so a generator is exhausted after the first. |

**Returns** `bool` -- `bool`.
<!-- /dict -->

**Does.** Returns True when any title pair has a part number on exactly one side and the bases agree. Bases agree at fuzzy similarity >= 0.85; the un-numbered title may be one part or all parts combined, so the pair should not reach Accept on the title. It checks every pair, not only the best-matching pair its docstring mentions. `cmp_titles` uses it only for episodic pairs with no part conflict.

### `parts_conflict`

<!-- dict:eidr_core.compare.titles.parts_conflict -->
```python
def parts_conflict(a_raws: Collection[Any], b_raws: Collection[Any]) -> bool
```

Defined in `src/eidr_core/compare/titles.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a_raws` | `Collection[Any]` | required | Submitted side's raw title strings, as a list (iterated more than once; a generator gives wrong answers); empty entries are ignored. |
| `b_raws` | `Collection[Any]` | required | Candidate side's raw title strings, as a list. |

**Returns** `bool` -- `bool`.
<!-- /dict -->

**Does.** Returns True when titles carry a distinguishing part signal: one base, different part numbers, or numbered against bare. Same base means fuzzy similarity >= 0.85; the bare-base test uses plain edit-distance ratio >= 0.92, so a short base cannot subset-match a longer unrelated title, and it applies only when the other side has no same-base numbered title. A bare title starting with a numeral token is also tried without it (`I miserabili` normalises to `1 miserabili`). `Rocky 2` vs `Rocky 3` and `Rocky 2` vs `Rocky` are conflicts; `Rocky 2` vs `Rocky 2` is not.

### `segments`

<!-- dict:eidr_core.compare.titles.segments -->
```python
def segments(raw: object) -> list[str] | None
```

Defined in `src/eidr_core/compare/titles.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `raw` | `object` | required | Raw title; None or empty gives None. |

**Returns** `list[str] | None` -- `list[str]` of normalised segments in original order, or `None` when there is no `/` or `;` or fewer than two non-empty segments.
<!-- /dict -->

**Does.** Splits a compound title on `/` or `;` into normalised segments; returns None for a single-segment title. Every `/` splits, so `AC/DC: Live` gives `['ac', 'dc live']`; `title_similarity` treats compound titles as combinations only when `episodic` is set. The result is a list and keeps duplicates (the docstring said "set" until 0.68.0).

### `select_titles`

<!-- dict:eidr_core.compare.titles.select_titles -->
```python
def select_titles(titles: Collection[Any], *, include_internal: bool = False) -> tuple[list[Any], bool]
```

Defined in `src/eidr_core/compare/titles.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `titles` | `Collection[Any]` | required | List (or other re-iterable collection) of title objects with `text`, optional `system_generated` and optional `title_class`. It is iterated twice, so a one-shot generator returns an empty fallback. |
| `include_internal` | `bool` | `False` (keyword-only) | When True, Internal-class titles count as real and the caller must discount them (`cmp_titles` does, with `INTERNAL_TITLE_DISCOUNT`); when False (default) they are fallback-only. |

**Returns** `tuple[list[Any], bool]` -- `(titles, used_fallback)`: the real titles and False, or, when there are none, every title with text and True (possibly an empty list).
<!-- /dict -->

**Does.** Chooses which titles to compare: the real ones if any exist, otherwise every title with text, flagged as fallback. Real means non-empty text, not system-generated, and (unless `include_internal`) not class Internal. The default keeps the pre-0.40.0 behaviour byte for byte; the switch exists because normalized-record.md section 4.1 says Internal titles are diminished, never ignored.

### `title_similarity`

<!-- dict:eidr_core.compare.titles.title_similarity -->
```python
def title_similarity(a_raw: Any, b_raw: Any, *, episodic: bool = False, dates: bool = False, release_dates: tuple[tuple[int, int, int] | None, tuple[int, int, int] | None] | None = None, stopword_overlap_no_partial: bool = False) -> float
```

Defined in `src/eidr_core/compare/titles.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a_raw` | `Any` | required | First raw title string. |
| `b_raw` | `Any` | required | Second raw title string. |
| `episodic` | `bool` | `False` (keyword-only) | Turns on the episode-only rules: compound titles are combinations (a different set gives 0.20) and a part number on one side only is ambiguous (0.70). Off by default because both rules are wrong for films. |
| `dates` | `bool` | `False` (keyword-only) | Reads a date in a title as a date before any other rule (0.77.0; see `date_tokens`). Acts only with `episodic=True`. Equal dates: the rest is compared. Different dates: `COMBINATION_DIFFERS_QUALITY`. One side dated: the rest is compared. Off by default; `cmp_titles` passes it when `TITLE_DATE_TOKENS` is registered true. |
| `release_dates` | `tuple[tuple[int, int, int] \| None, tuple[int, int, int] \| None] \| None` | `None` (keyword-only) | `(a_date, b_date)`: the full release date, `(y, m, d)` or None, of the record each title belongs to. Acts only with `dates` and `episodic`, and only when exactly one title is dated: if none of its dates can be the OTHER record's day (d/m or m/d reading; a two-digit year on its last two digits; a weekday `m/d` on month and day), the result is `COMBINATION_DIFFERS_QUALITY`. None is the 0.77.0 behaviour. `cmp_titles` passes it when `TITLE_DATE_VS_RELEASE_DATE` is registered true beside `TITLE_DATE_TOKENS`. |
| `stopword_overlap_no_partial` | `bool` | `False` (keyword-only) | RESERVED, NOT LANDED (no compare-spec version). True: a pair of normalised titles whose only shared tokens are stopwords (normalize's leading articles plus a short connector list) scores `token_set_ratio` alone, without WRatio's partial credit, in every fuzzy comparison here (flat, part bases, segments). False is the behaviour before it existed. `cmp_titles` passes it only when `TITLE_STOPWORD_OVERLAP_NO_PARTIAL` is registered true. |

**Returns** `float` -- `float` in [0, 1].
<!-- /dict -->

**Does.** Returns the similarity of two raw titles in [0, 1], applying part-number and segment rules before plain fuzzy matching. Same base (>= 0.85) with part numbers on both sides (bare trailing numbers count) gives 1.0 for the same part and 0.05 for different parts. Compound titles score 1.0 for the same segment set in any order; otherwise films get proportional credit (lifted to the flat full-token score when that reaches 0.85) and episodes get `COMBINATION_DIFFERS_QUALITY`, or 1.0 when an undelimited side holds every segment. Plain titles compare by `norm_title` and then max(token_set_ratio, WRatio), with space-insensitive equality scoring 1.0.

**Notes.** Pure: needs no registered parameters. Because of token_set_ratio, a title whose tokens are a subset of the other's scores 1.0 (`The Matrix` vs `The Matrix Reloaded`); that is the engine's behaviour, so do not "fix" it locally.

### `COMBINATION_DIFFERS_QUALITY` (constant)

<!-- dict:eidr_core.compare.titles.COMBINATION_DIFFERS_QUALITY -->
Defined in `src/eidr_core/compare/titles.py`.

**Value** `COMBINATION_DIFFERS_QUALITY = 0.20` -- Similarity `title_similarity(..., episodic=True)` returns when two compound titles are different segment combinations, or when an undelimited title does not hold every segment of a delimited one. A different combination is a different program (operator, 2026-09-01). Module constant: not in compare-spec.json and not settable through `set_params`.
<!-- /dict -->

### `PART_AMBIGUOUS_QUALITY` (constant)

<!-- dict:eidr_core.compare.titles.PART_AMBIGUOUS_QUALITY -->
Defined in `src/eidr_core/compare/titles.py`.

**Value** `PART_AMBIGUOUS_QUALITY = 0.70` -- Similarity `title_similarity(..., episodic=True)` returns when only one title carries a part number and the bases agree (>= 0.85), so the title alone cannot carry a pair to Accept. Module constant: not in compare-spec.json and not settable through `set_params`.
<!-- /dict -->

### `date_tokens`

<!-- dict:eidr_core.compare.titles.date_tokens -->
```python
def date_tokens(raw: object) -> tuple[list[_DateKey], str]
```

Defined in `src/eidr_core/compare/titles.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `raw` | `object` | required | A raw title. `None` reads as `''`. |

**Returns** `tuple[list[_DateKey], str]` -- `(dates, rest)`: a list of date keys in title order, and the title with them removed, separators trimmed from its edges and empty brackets dropped. `([], raw)` when there is no date.
<!-- /dict -->

**Does.** Finds the dates in a title (0.77.0, BMR-Review's handoff of 2026-11-23): `d/m/y`, `d.m.y` and `d-m-y` with the same separator twice and a two- or four-digit year, `y-m-d`, and `m/d` after an English weekday (`Mon, 6/16`, removed with its weekday). Day and month must be plausible in either order (both at most 31, one at most 12), and no digit, slash, dot or hyphen may touch the token, so `9/11` and `6/16` alone are not dates. A key is `('dmy', first, second, yy, yyyy)` (`yyyy` None for a two-digit year; `y-m-d` reordered, so `2026-08-13` and `13/08/2026` give the same key) or `('md', month, day)`. Nothing is interpreted: d/m and m/d are not told apart.

**Notes.** Pure. A version-like number with plausible parts (`Show 1.2.10`) is taken for a date; harmless when both titles carry it; on one side only it reads as a one-sided date.

### `dates_ambiguous`

<!-- dict:eidr_core.compare.titles.dates_ambiguous -->
```python
def dates_ambiguous(a_titles: Iterable[Any], b_titles: Iterable[Any], *, release_dates: tuple[tuple[int, int, int] | None, tuple[int, int, int] | None] | None = None) -> bool
```

Defined in `src/eidr_core/compare/titles.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a_titles` | `Iterable[Any]` | required | Raw title strings of one record. |
| `b_titles` | `Iterable[Any]` | required | Raw title strings of the other. |
| `release_dates` | `tuple[tuple[int, int, int] \| None, tuple[int, int, int] \| None] \| None` | `None` (keyword-only) | As for `title_similarity`: a one-sided pair whose title date cannot be the undated record's day is two different days, not ambiguous, and does not count. None changes nothing. |

**Returns** `bool` -- `bool`.
<!-- /dict -->

**Does.** True when any pair of titles (not only the best pair) has a date on exactly one side and the rest agrees (`title_similarity` with the Episode rules at least 0.85): the undated title may be any day's broadcast, so, like a one-sided part number, the pair should not reach Accept on the title. `cmp_titles` reports it as `meta["date_ambiguous"]` when `TITLE_DATE_TOKENS` is on (0.77.0). Pure.

## `eidr_core.db_schemas`

<!-- dict-module:eidr_core.db_schemas -->
Source `src/eidr_core/db_schemas/__init__.py`. Public names: 5 functions, 1 constant (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Consumer access to the schema contracts of the four portfolio PostgreSQL databases: the EIDR mirror, the DQ database, the language registry and the IMDb snapshot. The owners generate each contract from the live database and it ships inside eidr-core as `manifest.json`, `schema.sql` and `CHANGES.md` per database. The API is deliberately small, a startup assertion and four lookups with no typed models and no query layer (register 2.4). A reader then learns about a schema break at startup, with the contract version in the message, instead of from a SQL error halfway through a run.

**Use it when.** Your program reads one of the five databases:
* Call `assert_tables` once at startup, or in a test, listing exactly the tables and columns you read.
* Use `contract_version` when you need the contract's version for a log line or report, and `table_columns` for a table's column list.
* A database owner's drift check needs the published contract: `load_manifest` (MCP's schema validator does this). If it compares the live database's table list with the contract's `tables`, subtract `excluded_tables(db)` from the live side, or the operator's scratch table reads as drift on every run (since 0.96.0).

**Do not use it when.** You need one of these instead:
* What the LIVE database holds. These functions read the packaged contract and never connect, so a live database that changed without the contract being regenerated still passes. Live-versus-contract drift is caught by the owner's dump tool (`--check`, eidr-core-ops `tools/dump_db_schema.py`) and MCP's freshness warning.
* Column types or nullability. `assert_tables` checks names only; read `load_manifest` for types.
* Do not write your own `information_schema` probe to guard a reader. Declare what you read with `assert_tables`. An owner validating its own live database (MCP's code-owned `EXPECTED_SCHEMA`) is a different job.
* A database not in `DATABASES`. Adding one is a change to eidr-core (manifest plus tuple entry), requested here.
* The operator's scratch table `temp` (in the mirror, DQ and language databases). It is outside every contract by ruling (db-schema-contracts.md v1.1, 2026-12-04) and named in the manifest's `excluded_tables`; no program may depend on it.
* Vendoring: the module reads package data by the name `eidr_core`, so `eidr_core.vendor.sync` refuses it.

**Used by.**
<!-- dict-usedby:eidr_core.db_schemas -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `assert_tables`, `contract_version`, `DATABASES`, `load_manifest`, `table_columns`
* **eidr-dq**: `assert_tables`, `contract_version`, `load_manifest`, `table_columns`
* **eidr-imdb**: `assert_tables`, `load_manifest`
* **eidr-wikidata**: `assert_tables`, `contract_version`
* **MCP**: `load_manifest`
* **XML_to_JSON**: `assert_tables`, `load_manifest`
<!-- /dict-usedby -->

**Specs.** `specs/db-schema-contracts.md` (the approved pattern, the owners, the change workflow; v1.1 adds operator scratch tables). The contracts themselves are in `src/eidr_core/specs/db_schemas/<database>/`: `manifest.json` (the machine contract), `schema.sql`, `CHANGES.md`.

### `assert_tables`

<!-- dict:eidr_core.db_schemas.assert_tables -->
```python
def assert_tables(database: str, needs: Mapping[str, Sequence[str] | None]) -> None
```

Defined in `src/eidr_core/db_schemas/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `database` | `str` | required | One of `DATABASES`, for example `"eidr_mirror_db"`. Any other name raises KeyError. |
| `needs` | `Mapping[str, Sequence[str] \| None]` | required | `{table: [column, ...]}` naming only what this program reads. An empty list (or None) checks only that the table exists. |

**Returns** `None` -- Nothing. It returns normally when every declared table and column is in the contract.
<!-- /dict -->

**Does.** Checks that every table and column a consumer declares exists in the packaged schema contract. On any miss it raises RuntimeError naming every missing table and column, the database and the contract version. Raises KeyError for an unknown database. It reads only the packaged manifest (cached) and never connects to a database.

**Notes.** A subset check, not a comparison: a program that compares the LIVE database's whole table list with the contract (an owner's freshness check, as MCP runs) must subtract the manifest's `excluded_tables` from the live side, with `excluded_tables(db)` (since 0.96.0). MCP's check did not, and from 0.95.0 would have flagged the operator's scratch table `temp` on every start. The RuntimeError message names the packaged `src/eidr_core/specs/db_schemas/<db>/CHANGES.md` (since 0.68.0; it used to point to the repo-root `specs/`, which holds no db_schemas). Since 0.90.0 `needs` is typed `Mapping[str, Sequence[str] | None]` (bare `dict` before), so a read-only mapping or a tuple of columns type-checks; None per table was always accepted; annotation only, no runtime change.

### `contract_version`

<!-- dict:eidr_core.db_schemas.contract_version -->
```python
def contract_version(database: str) -> str
```

Defined in `src/eidr_core/db_schemas/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `database` | `str` | required | One of `DATABASES`. Any other name raises KeyError. |

**Returns** `str` -- The contract's date version, such as `"2026.08.03-1"` (the mirror at 0.43.0).
<!-- /dict -->

**Does.** Returns the version string of a database's packaged schema contract. Raises KeyError for an unknown database. Log it at startup so an operator can match a failure to a `CHANGES.md` entry. The result is always a `str` (since 0.89.0), and a manifest that is not a JSON object raises `ValueError`, as for `load_manifest`.

### `load_manifest`

<!-- dict:eidr_core.db_schemas.load_manifest -->
```python
def load_manifest(database: str) -> dict[str, Any]
```

Defined in `src/eidr_core/db_schemas/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `database` | `str` | required | One of `DATABASES`. Any other name raises KeyError. |

**Returns** `dict[str, Any]` -- The parsed `manifest.json`, with keys `database`, `version`, `generated_at`, `owner`, `source`, `excluded_tables` (since 0.95.0; absent in a manifest not regenerated since, meaning none) and `tables`. `tables` maps each table name (no schema prefix) to `{"columns": [{"name", "type", "nullable"}, ...]}`; `excluded_tables` is a sorted list of operator scratch tables the contract does not cover.
<!-- /dict -->

**Does.** Loads and returns a database's packaged schema manifest as a dict. Raises KeyError for a name not in `DATABASES`. The file is read once per process, and since 0.68.0 every call returns a fresh deep copy. A manifest that is not a JSON object raises `ValueError` naming the file, a packaging error (since 0.89.0).

**Notes.** Comparing the LIVE database's tables with this manifest's `tables`? Subtract `excluded_tables` from the live side first, or the operator's scratch table `temp` (in the mirror, DQ and language databases since 0.95.0) reads as drift on every run, as it would have in MCP's freshness check; `excluded_tables(db)` returns the set, empty when the key is absent (since 0.96.0). Before 0.68.0 every call returned the same cached dict, so a caller that mutated it changed the contract for every later caller, `assert_tables` included. `eidr_core.vendor.load_manifest` has the same name and is unrelated. Since 0.90.0 the return is typed `dict[str, Any]` (bare `dict` before); annotation only, no runtime change.

### `table_columns`

<!-- dict:eidr_core.db_schemas.table_columns -->
```python
def table_columns(database: str, table: str) -> list[str]
```

Defined in `src/eidr_core/db_schemas/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `database` | `str` | required | One of `DATABASES`. Any other name raises KeyError. |
| `table` | `str` | required | Table name as the contract lists it, with no schema prefix. A table not in the contract raises KeyError. |

**Returns** `list[str]` -- The table's column names, in contract order.
<!-- /dict -->

**Does.** Returns the column names of one table as listed in the packaged contract. Raises KeyError for an unknown database or a table the contract does not list. A new list on every call; reads the cached manifest.

### `DATABASES` (constant)

<!-- dict:eidr_core.db_schemas.DATABASES -->
Defined in `src/eidr_core/db_schemas/__init__.py`.

**Value** `DATABASES = ( "eidr_mirror_db", "eidr_dq_db", "language_registry", "imdb_snapshot_db", "tvmaze_db", )` -- The five database names that have a packaged contract. Every function in this module accepts exactly these names and raises KeyError for any other. The order has no meaning.
<!-- /dict -->

### `excluded_tables`

<!-- dict:eidr_core.db_schemas.excluded_tables -->
```python
def excluded_tables(database: str) -> frozenset[str]
```

Defined in `src/eidr_core/db_schemas/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `database` | `str` | required | One of `DATABASES`. Any other name raises KeyError. |

**Returns** `frozenset[str]` -- The manifest's `excluded_tables` as a set (`{"temp"}` for the mirror, DQ and language contracts at 2026.12.04), or an empty set when the manifest has no such key (`imdb_snapshot_db`, written before db-schema-contracts.md v1.1), which means nothing is excluded.
<!-- /dict -->

**Does.** Returns the tables a database's contract deliberately does not cover, the operator's scratch tables (since 0.96.0). A program that compares the LIVE database's table list with the contract's `tables` subtracts this set from the live side first: `live - excluded_tables(db)` against `set(load_manifest(db)["tables"])`. Reads the cached manifest and never connects.

**Notes.** Why it exists: MCP's startup freshness check compared every live mirror table with the contract's `tables` and, once 0.95.0 left `temp` out, would have reported it as drift on every start, a permanent false alarm that hides real drift (MCP's finding on 0.95.0, fixed in MCP on 2026-12-04). Reading the key by hand also means remembering that an absent key means none; the helper does that once. `assert_tables` needs nothing from it: a declared subset never names a scratch table.

## `eidr_core.dictionary`

<!-- dict-module:eidr_core.dictionary -->
Source `src/eidr_core/dictionary.py`. Public names: 3 functions (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Reads this dictionary from the copy shipped inside the installed
package, so an answer always describes the code the caller actually runs. A
session can look up one name instead of reading the whole file. Added in 0.46.0
(an operator-accepted suggestion). It imports nothing else from eidr-core and
needs no extra.

**Use it when.**
* Before you write a helper, check whether eidr-core already has one:
  `python -m eidr_core.dictionary <name>`, or `--index` to see every name.
* After you upgrade eidr-core, see what moved:
  `python -m eidr_core.dictionary --changes <the version you had>`.
* A tool or test needs an entry's text (`lookup`), or the whole dictionary
  (`text`).

**Do not use it when.**
* You cannot run Python, as in a chat session. Read the published
  `EIDR-CORE-DICTIONARY.md` instead.
* You want the signatures as data. Import the module and use `inspect`. This
  module returns Markdown meant for reading.

**Used by.**
<!-- dict-usedby:eidr_core.dictionary -->
No consumer imports it directly (scan of 2026-12-31).
<!-- /dict-usedby -->

### `changes`

<!-- dict:eidr_core.dictionary.changes -->
```python
def changes(since: str | None = None) -> str
```

Defined in `src/eidr_core/dictionary.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `since` | `str \| None` | `None` | A version such as `0.44.0`. Only entries for later versions are returned. `None` returns the whole Changes section. |

**Returns** `str` -- Markdown: the Changes section, or only the newer entries; `No changes after <since>.` when there are none.
<!-- /dict -->

**Does.** Returns the dictionary's Changes entries, newest first, optionally only those after a version. Versions compare numerically on their first three numbers, so `0.10.0` is newer than `0.9.0`.

### `lookup`

<!-- dict:eidr_core.dictionary.lookup -->
```python
def lookup(name: str) -> str | None
```

Defined in `src/eidr_core/dictionary.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `name` | `str` | required | A bare (`norm_title`), partial (`normalize.norm_title`) or full (`eidr_core.normalize.norm_title`) name, or a module path (`eidr_core.ids`). Surrounding whitespace is ignored. |

**Returns** `str | None` -- Markdown for the entry or module section; several entries separated by `---` when a bare name exists in more than one module; `None` when nothing matches or `name` is empty.
<!-- /dict -->

**Does.** Returns the dictionary entry for a name, or the section for a module path. An entry runs from its heading to the next heading; a module section runs to the next module.

### `text`

<!-- dict:eidr_core.dictionary.text -->
```python
def text() -> str
```

Defined in `src/eidr_core/dictionary.py`.

No parameters.

**Returns** `str` -- The whole dictionary as Markdown, identical to `DICTIONARY.md` at the root of the eidr-core commit that was installed.
<!-- /dict -->

**Does.** Reads the dictionary shipped inside the installed package. It is found through the package's own resources, so it works in a normal or editable install, not from a zipped one.

## `eidr_core.external`

<!-- dict-module:eidr_core.external -->
Source `src/eidr_core/external/__init__.py`. Public names: 3 functions, 5 classes, 6 constants (declared by `__all__`). Some are defined in, and also importable from: `src/eidr_core/external/failover.py`.
<!-- /dict-module -->

**Purpose.** The shared chassis for clients of outside data sources (Wikidata, TMDb, IMDb). It holds the fact-cache seam (the `FactCache` protocol plus three ready implementations), the fact-dict contract that providers return and `eidr_core.verify` consumes, and a re-export of the retry and endpoint-failover loop from `eidr_core.external.failover`. The cache half was extracted from eidr-dq `src/dq/external/cache.py` (register R13, 2026-08-06); the failover half came from eidr-wikidata. Stdlib only: nothing here imports a database driver or an HTTP library.

**Use it when.**
* A source client or identity crosswalk needs a cache: take a `FactCache` argument, never a database connection, so the code works over any store.
* You need a cache and have no database: `JsonFactCache` (one JSON file, optional expiry), `DictFactCache` (in memory), `NullFactCache` (no caching at all).
* You call an outside HTTP or SPARQL service and need retries, backoff, Retry-After handling and failover: `call_with_failover` with your own `attempt` and `classify`.
* You store or pass fetched facts: use the fact-dict shape `{"status": "found" | "not_found" | "error", "facts": {...}, "error": str}` so `eidr_core.verify` can read it (see `Entry`).

**Do not use it when.**
* You want a ready per-source client. Those are submodules, not this package: `eidr_core.external.wikimedia` and `eidr_core.external.wikidata` for Wikidata, `eidr_core.external.tmdb` for TMDb. IMDb's client is eidr-imdb's.
* Several processes or threads write one cache: `JsonFactCache` is single-writer. Implement `FactCache` over a database instead (eidr-dq's `DbFactCache` is the model).
* Do not write your own retry/backoff loop or Retry-After parser; call `call_with_failover` (a one-element endpoint list is fine for a single host) and `retry_after_seconds`.
* Do not invent another fact-dict shape. The cache and `eidr_core.verify` are two halves of one contract: change it here and in `verify` together, or not at all.

**Used by.**
<!-- dict-usedby:eidr_core.external -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **eidr-dq**: `call_with_failover`, `DictFactCache`, `endpoint_chain`, `Entry`, `FactCache`, `Key`, `NullFactCache`, `RequestPacer`, `RETRY`
* **eidr-imdb**: `call_with_failover`, `endpoint_chain`, `FATAL`, `NEXT_ENDPOINT`, `OUTAGE`, `RETRY`
* **eidr-tvmaze**: `RequestPacer`
* **eidr-wikidata**: `call_with_failover`, `classify_sparql_error`, `DictFactCache`, `endpoint_chain`, `FactCache`, `NEXT_ENDPOINT`, `NullFactCache`, `OUTAGE`, `RequestPacer`, `RETRY`
* **LanguageTool**: `call_with_failover`, `FATAL`, `RequestPacer`, `RETRY`
<!-- /dict-usedby -->

### `call_with_failover`

<!-- dict:eidr_core.external.call_with_failover -->
```python
def call_with_failover(endpoints: Sequence[str], attempt: Callable[[str], Any], classify: Callable[[Exception], str], *, max_retries: int = 5, backoff: float = 2.0, jitter: float = 0.5, delay_seconds: float = 0.0, outage_endpoints: set[str] | None = None, op_label: str = "", chunk_label: str = "", rate_limit_floor: float = DEFAULT_RATE_LIMIT_FLOOR, max_retry_after: float = DEFAULT_MAX_RETRY_AFTER, cooldowns: dict[str, float] | None = None) -> tuple[Any, str | None, Exception | None]
```

Defined in `src/eidr_core/external/failover.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `endpoints` | `Sequence[str]` | required | Endpoints (URLs, or any label your `attempt` understands), tried in order. Build it with `endpoint_chain`. A one-element list gives retry without failover. Empty: nothing is attempted. |
| `attempt` | `Callable[[str], Any]` | required | Called as `attempt(endpoint)`: performs ONE request and returns the parsed result. Must raise on any failure and must never return None (None is the "all endpoints exhausted" signal). |
| `classify` | `Callable[[Exception], str]` | required | Called as `classify(exc)` on each exception `attempt` raises; returns `RETRY`, `NEXT_ENDPOINT`, `OUTAGE` or `FATAL`. Any other string acts as `NEXT_ENDPOINT`. An exception raised by `classify` itself propagates to your caller. Use `classify_sparql_error` for SPARQL. |
| `max_retries` | `int` | `5` (keyword-only) | Attempts per endpoint, INCLUDING the first (5 = one try plus up to 4 retries). Below 1 raises ValueError (since 0.68.0; it slept any cooldown and attempted nothing). |
| `backoff` | `float` | `2.0` (keyword-only) | Base of the retry sleep, in seconds: before retry n (n = 1, 2, ...) the loop sleeps `backoff * 2**n + uniform(0, jitter)`, or the owed Retry-After or rate-limit wait if that is longer, so 4.0 to 4.5 s before the first retry with the defaults. Not capped by `max_retry_after`. |
| `jitter` | `float` | `0.5` (keyword-only) | Upper bound, in seconds, of the random amount added to each retry sleep. 0 disables it. |
| `delay_seconds` | `float` | `0.0` (keyword-only) | Pacing sleep, in seconds, before EVERY attempt including the first, on top of any retry sleep. 0 or less disables it. |
| `outage_endpoints` | `set[str] \| None` | `None` (keyword-only) | Cross-call outage memo, mutated in place: endpoints in it are skipped, and an `OUTAGE` verdict adds the endpoint. Pass one set to every call of a multi-chunk operation. None: a private set for this call only. |
| `op_label` | `str` | `""` (keyword-only) | Operation name used in log lines (`call` when empty). |
| `chunk_label` | `str` | `""` (keyword-only) | Chunk name appended to log lines in parentheses; empty adds nothing. |
| `rate_limit_floor` | `float` | `DEFAULT_RATE_LIMIT_FLOOR` (keyword-only) | Minimum wait, in seconds, before the next attempt on an endpoint whose exception has HTTP status 429 or 503 but no Retry-After value. Default 5.0 (Wikimedia's rule). |
| `max_retry_after` | `float` | `DEFAULT_MAX_RETRY_AFTER` (keyword-only) | Longest single Retry-After or cooldown wait, in seconds, slept inside one call (the exponential backoff is not capped by it). A Retry-After or cooldown longer than this makes the loop leave that endpoint for the rest of the call instead of sleeping. |
| `cooldowns` | `dict[str, float] \| None` | `None` (keyword-only) | Cross-call Retry-After memo, endpoint -> `time.monotonic()` deadline, mutated in place. Pass one dict to every call in an operation so a later call does not probe a cooling endpoint. None: waits are honoured only within this call. Never persist it across processes. |

**Returns** `tuple[Any, str | None, Exception | None]` -- `(result, endpoint_used, last_exception)`. Success: `(result, endpoint, None)`. A `FATAL` verdict: `(None, None, exc)`. Every endpoint exhausted or skipped: `(None, None, last_exc)`, where `last_exc` is the most recent exception, or None when no attempt was made at all (empty chain, every endpoint in `outage_endpoints` or cooling for longer than `max_retry_after`). Test `result is None` to detect failure, not the exception slot.
<!-- /dict -->

**Does.** Runs one request across an ordered endpoint chain, retrying, backing off, honouring Retry-After and failing over per your verdicts. Per verdict: `RETRY` retries the same endpoint after the backoff sleep or the Retry-After interval, whichever is longer; `NEXT_ENDPOINT` moves on at once; `OUTAGE` moves on and adds the endpoint to `outage_endpoints`; `FATAL` stops the whole walk. Any exception carrying a Retry-After interval (or a 429/503 status) is recorded in `cooldowns` whatever the verdict, and at the start of each endpoint a cooling one is skipped when a later endpoint is usable, otherwise its remaining window is slept, unless that window exceeds `max_retry_after`, in which case it is skipped too. Only `Exception` subclasses from `attempt` are caught; sleeps are blocking `time.sleep` calls, and every failure is logged as a WARNING (success on a fallback as INFO) on the `eidr_core.external.failover` logger.

**Notes.** An endpoint that was skipped or left is not revisited later in the same call. For a single host pass `[url]` rather than writing a parallel loop (eidr-dq's TMDb client does this). A provider whose transport hides response headers should set `exc.retry_after` (seconds) and an HTTP status as `exc.status` or `exc.code` on the exception it raises, so the Retry-After leg can see them.

### `classify_sparql_error`

<!-- dict:eidr_core.external.classify_sparql_error -->
```python
def classify_sparql_error(exc: Exception, *, retry_timeouts: bool = False) -> str
```

Defined in `src/eidr_core/external/failover.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `exc` | `Exception` | required | The exception a SPARQL `attempt` raised (typically from SPARQLWrapper). Only `str(exc)` is examined. |
| `retry_timeouts` | `bool` | `False` (keyword-only) | `True` makes a timeout (`TimeoutError`, or a message saying "timed out", "timeout", "WinError 10060" or "did not properly respond") `RETRY` instead of `NEXT_ENDPOINT`. Use it for a one-endpoint chain or one large query. Pass it with `functools.partial` when handing `classify` to `call_with_failover`. |

**Returns** `str` -- `OUTAGE` if `is_outage_error(exc)`; else `NEXT_ENDPOINT` if `is_bad_query_error(exc)`; else `RETRY` if the text contains 429, 500, 502, 503 or 504; else `NEXT_ENDPOINT`. Never `FATAL`.
<!-- /dict -->

**Does.** Classifies a SPARQL exception into a failover verdict by matching its message text in a fixed order. The order is deliberate: an outage message can contain "429" and a bad-query echo can contain anything, so both are tested before the status-code scan. The code scan is a plain substring test, so any matching digit run in the message counts. Pass it as `classify` for Wikidata Query Service and QLever endpoints; write your own `classify` for sources that report status codes (TMDb, S3).

### `endpoint_chain`

<!-- dict:eidr_core.external.endpoint_chain -->
```python
def endpoint_chain(primary: str | None, fallbacks: Iterable[str] | None = None) -> list[str]
```

Defined in `src/eidr_core/external/failover.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `primary` | `str \| None` | required | The first endpoint. None or blank is allowed and simply dropped. |
| `fallbacks` | `Iterable[str] \| None` | `None` | Further endpoints, in order; None and blank entries are dropped. Pass a list, not a bare string: a string is iterated character by character. |

**Returns** `list[str]` -- The endpoints in order, primary first, each stripped of surrounding whitespace, with blanks and exact duplicates removed. May be empty.
<!-- /dict -->

**Does.** Builds the ordered, de-duplicated endpoint list for `call_with_failover`: primary first, then fallbacks. Duplicates are compared exactly after stripping (no case folding, no trailing-slash normalisation), so `https://x/sparql` and `https://x/sparql/` both stay. Deciding which endpoints to use (config, environment, defaults) stays with the caller.

### `DictFactCache` (class)

<!-- dict:eidr_core.external.DictFactCache -->
```python
class DictFactCache
```

Defined in `src/eidr_core/external/__init__.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(initial: dict[Key, Entry] \| None = None) -> None` | `initial`: entries to start with, copied shallowly (later changes to your dict are not seen). None: start empty. |
| `load` | `def load(keys: list[Key], *, refresh: bool = False) -> dict[Key, Entry]` | Returns the stored entries among `keys`; missing keys are absent. `refresh`: when true returns `{}` (entries are kept). Nothing ever expires. |
| `store` | `def store(results: dict[Key, Entry]) -> None` | Adds or overwrites entries. The entry dicts are kept by reference, not copied. |
<!-- /dict -->

**Does.** Keeps fact entries in a plain in-memory dict, with no expiry and no persistence. Meant for tests and short-lived runs; everything is lost with the object.

### `FactCache` (class)

<!-- dict:eidr_core.external.FactCache -->
```python
@runtime_checkable
class FactCache(Protocol)
```

Defined in `src/eidr_core/external/__init__.py`.

| Method | Signature | Purpose |
|---|---|---|
| `load` | `def load(keys: list[Key], *, refresh: bool = False) -> dict[Key, Entry]` | Must return the live (unexpired) entries among `keys`; a missing or expired key is simply absent, which the caller reads as "fetch it". `refresh`: when true the implementation must return nothing, forcing a refetch. |
| `store` | `def store(results: dict[Key, Entry]) -> None` | Must persist the entries, overwriting any existing entry for the same key. |
<!-- /dict -->

**Does.** Defines the two-method cache interface that source clients and crosswalks take instead of a database connection. It is a structural `typing.Protocol`: any object with `load` and `store` qualifies, with no inheritance. Because it is `runtime_checkable`, `isinstance(x, FactCache)` works, but it only checks that the two methods exist, not their signatures. Expiry is the implementation's business (error entries may expire sooner than found ones, for example), and an implementation that keeps nothing is valid.

### `JsonFactCache` (class)

<!-- dict:eidr_core.external.JsonFactCache -->
```python
class JsonFactCache
```

Defined in `src/eidr_core/external/__init__.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(path: str \| os.PathLike[str], *, ttl_seconds: float \| None = None) -> None` | `path`: the JSON file, read now if it exists (missing means an empty cache; the file is created on the first `store`). `ttl_seconds`: entries stored more than this many seconds ago (wall clock) are invisible to `load`; None means never expire. A file that is not valid JSON raises `json.JSONDecodeError` here, and one in another shape usually raises `ValueError` or `TypeError` (an empty object `{}` loads as an empty cache). |
| `load` | `def load(keys: list[Key], *, refresh: bool = False) -> dict[Key, Entry]` | Returns the live entries among `keys`; missing or expired keys are absent. `refresh`: when true returns `{}` without deleting anything. |
| `store` | `def store(results: dict[Key, Entry]) -> None` | Stamps each entry with the current time, merges it in, and rewrites the WHOLE file atomically (writes `<path>.tmp`, then `os.replace`). Entries must be JSON-serialisable: a bad one raises `TypeError` and, since 0.68.0, leaves the file, the memory and the directory as they were (it used to leave a partial `<path>.tmp` and poison every later `store`). |
<!-- /dict -->

**Does.** Persists fact entries in one JSON file, with an optional single expiry time and atomic whole-file writes. A crash mid-store leaves the previous file intact. Expired entries are never purged: they stay in the file and are rewritten on every store, and one `ttl_seconds` applies to every status (found, not_found and error alike). Not safe for two writers at once (processes or threads); use a database-backed `FactCache` for that. A damaged cache file (not JSON, or not the stored shape) raises `ValueError` naming the path ("delete or repair it") when the cache is built (since 0.89.0); it never loads as empty, which would discard the stored facts.

**Notes.** Every `store` rewrites the whole file, so store a batch of results in one call rather than one key at a time on a large cache. Added in 0.35.0 for BMR-Review T25, which has not adopted it yet: it has had no code consumer since then, and is kept for BMR-Review's open T25 adoption (its OPEN_TASKS item) and as the on-disk `FactCache` implementation (Full Code Review 2026-12-02, kept by the bloat arbiter).

### `NullFactCache` (class)

<!-- dict:eidr_core.external.NullFactCache -->
```python
class NullFactCache
```

Defined in `src/eidr_core/external/__init__.py`.

| Method | Signature | Purpose |
|---|---|---|
| `load` | `def load(keys: list[Key], *, refresh: bool = False) -> dict[Key, Entry]` | Always returns `{}`, whatever `keys` and `refresh` are. |
| `store` | `def store(results: dict[Key, Entry]) -> None` | Discards the entries. |
<!-- /dict -->

**Does.** Implements `FactCache` by storing nothing and returning nothing, so every lookup becomes a fetch. Use it in tests, one-shot tools, or wherever a cache argument is required but persistence is not wanted.

### `Entry` (constant)

<!-- dict:eidr_core.external.Entry -->
Defined in `src/eidr_core/external/__init__.py`.

**Value** `Entry = dict[str, Any]` -- Type alias (`dict[str, Any]` since 0.90.0, a bare `dict` before; annotation only, the dicts themselves are unchanged) for one cached fact dict in the fact-dict contract: key "status" is "found", "not_found" or "error"; key "facts" may hold "runtime_minutes" (list of float), "episode_runtime_minutes" (list of float), "release_date" ("YYYY-MM-DD", earliest known), "release_date_precision" ("day", "month" or "year") and "label" (str); key "error" (str) is present when status is "error". The "facts" dict is what `eidr_core.verify`'s compare functions take.
<!-- /dict -->

### `FATAL` (constant)

<!-- dict:eidr_core.external.FATAL -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `FATAL = "fatal"` -- Verdict string a `classify` returns when no endpoint can help (authentication failure, malformed input): the walk stops at once and `call_with_failover` returns `(None, None, exc)`.
<!-- /dict -->

### `Key` (constant)

<!-- dict:eidr_core.external.Key -->
Defined in `src/eidr_core/external/__init__.py`.

**Value** `Key = tuple[str, str]` -- Type alias for a cache key: `(source, external_id)`, both strings, for example `("wikidata", "Q42")` as eidr-dq writes them.
<!-- /dict -->

### `NEXT_ENDPOINT` (constant)

<!-- dict:eidr_core.external.NEXT_ENDPOINT -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `NEXT_ENDPOINT = "next-endpoint"` -- Verdict string for "this endpoint will not take this request" (for example a stricter SPARQL parser): move to the next endpoint at once, without remembering it, since it may still serve other requests. Any unrecognised verdict string is treated the same way.
<!-- /dict -->

### `OUTAGE` (constant)

<!-- dict:eidr_core.external.OUTAGE -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `OUTAGE = "outage"` -- Verdict string for "this endpoint is down for the whole workload": move on at once and add it to `outage_endpoints`, so later calls sharing that set skip it instead of spending their retry budget.
<!-- /dict -->

### `RETRY` (constant)

<!-- dict:eidr_core.external.RETRY -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `RETRY = "retry"` -- Verdict string for a transient failure (429 or 5xx class): retry the same endpoint after backoff (and any Retry-After wait), up to `max_retries` attempts in total.
<!-- /dict -->

### `RequestPacer` (class)

<!-- dict:eidr_core.external.RequestPacer -->
```python
class RequestPacer
```

Defined in `src/eidr_core/external/failover.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(min_interval: float = WIKIMEDIA_MIN_INTERVAL, *, slow_threshold: float = WIKIMEDIA_SLOW_REQUEST, slow_pause: float = WIKIMEDIA_SLOW_PAUSE, max_concurrent: int = 1, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep, shared_scope: str \| None = None, scope_dir: str \| os.PathLike[str] \| None = None) -> None` | `min_interval`: seconds between request starts (0.3, Wikimedia's 200 a minute); `slow_threshold` / `slow_pause`: after a request longer than 1.0 s, wait 5.0 s; `max_concurrent`: requests in flight at once (1); `clock` / `sleep`: injectable for tests; `shared_scope` (0.61.0): a name (1-64 of `[A-Za-z0-9._-]`) that makes every pacer on the MACHINE with that name share the slots, the spacing, the slow pause and `back_off`, through OS file locks in `scope_dir` (default: the system temp directory); shared mode keeps time on the wall clock. `max_concurrent` below 1, or a bad scope name, raises `ValueError`. |
| `wait` | `def wait() -> None` | Blocks until the next request may start and claims that start; thread-safe. |
| `done` | `def done(duration: float) -> None` | Records a finished request; `duration` in seconds. Over `slow_threshold`, the next request waits `slow_pause`. |
| `back_off` | `def back_off(seconds: float) -> None` | Makes the next request wait at least `seconds` from now (a Retry-After, a `maxlag` answer); never shortens a wait. |
| `request` | `def request() -> Iterator[None]` | Context manager around ONE request: holds a concurrency slot, waits for the pace, runs the body, and records its duration even when the body raises. |
<!-- /dict -->

**Does.** Paces requests: one at a time by default, 0.3 s apart, and 5 s after any request slower than 1 s (Wikimedia's rules for an unauthenticated client). It holds its own state, and the caller decides its scope: one per client, or one shared by every client in the process when the rule is process-wide, or, with `shared_scope` (0.61.0), one pace for every process on the machine, for a rule that counts all of EIDR's programs as one client (Wikidata's AC9: eidr-wikidata's and BMR-Review's Action API clients). A process that dies holding a slot releases it, because the OS drops its file lock. No instance exists at import. Added in 0.47.0 for eidr-wikidata's Action API client and BMR-Review's Wikidata verifier, which each carried the same pacer.

**Notes.** Use it inside the `attempt` you pass to `call_with_failover`; on a 429 or `maxlag` answer also call `back_off(retry_after_seconds(exc))`, so the NEXT call waits as well as the retry. With `shared_scope`, the state and lock files live in a machine-wide folder by default; on a host where two OS users run EIDR programs, a lock file or default scope folder the current user cannot write raises `PermissionError` naming the path (since 0.89.0). Pass `scope_dir=` a directory every user of the scope can write. The default stays machine-wide on purpose: a per-user one would silently split one IP address's pacing between users.

## `eidr_core.external.failover`

<!-- dict-module:eidr_core.external.failover -->
Source `src/eidr_core/external/failover.py`. Public names: 5 functions, 9 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The retry, backoff, Retry-After and endpoint-failover loop shared by every outside-service client in the portfolio, plus the SPARQL error classifiers. It was extracted from eidr-wikidata's `_query_endpoints` (register R13, 2026-08-09) to replace three diverging retry loops. The chassis owns the loop; the caller owns the transport (`attempt`) and the meaning of errors (`classify`). Stdlib only. Import from `eidr_core.external.failover`: that is the canonical path and the only one that carries every name. The package `eidr_core.external` re-exports only the verdicts (`RETRY`, `NEXT_ENDPOINT`, `OUTAGE`, `FATAL`), `call_with_failover`, `classify_sparql_error`, `endpoint_chain` and `RequestPacer`, for compatibility with existing imports.

**Use it when.**
* A client calls an HTTP or SPARQL service and needs retries: wrap one request in `attempt`, write or reuse a `classify`, and call `call_with_failover`.
* You have several equivalent endpoints (WDQS plus QLever mirrors, for example): build the list with `endpoint_chain`.
* You run a multi-chunk or multi-batch job: share one `outage_endpoints` set and one `cooldowns` dict across all its calls.
* Your own code needs the Retry-After interval or the HTTP status an exception carries: `retry_after_seconds`, `http_status`.

**Do not use it when.**
* You need pacing between requests and reach for `delay_seconds`: that is only a sleep before each attempt of one call. For a concurrency cap, a minimum interval between requests and a pause after a slow one, use `RequestPacer` (in this module). Inter-batch sleeps stay with the batch loop that owns them.
* The source reports status codes rather than exception text: do not use `classify_sparql_error`; write a small `classify` of your own (eidr-dq's TMDb client and eidr-imdb's S3 client do).
* Do not hand-roll a retry loop, a Retry-After parser (delta-seconds and HTTP-date forms) or a local copy of `OUTAGE_SIGNATURES`; call `call_with_failover` (with `[url]` for a single host) and `retry_after_seconds`.

**Used by.**
<!-- dict-usedby:eidr_core.external.failover -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **eidr-imdb**: `DEFAULT_RATE_LIMIT_FLOOR`, `http_status`
* **eidr-wikidata**: `is_bad_query_error`, `is_outage_error`
* **LanguageTool**: `http_status`, `TRANSIENT_HTTP_STATUSES`, (the module)
<!-- /dict-usedby -->

### `cooldown_remaining`

<!-- dict:eidr_core.external.failover.cooldown_remaining -->
```python
def cooldown_remaining(cooldowns: dict[str, float] | None, endpoint: str) -> float
```

Defined in `src/eidr_core/external/failover.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `cooldowns` | `dict[str, float] \| None` | required | The memo passed as `call_with_failover(cooldowns=...)`: endpoint -> `time.monotonic()` deadline. None or empty: the result is 0. |
| `endpoint` | `str` | required | The endpoint to look up, spelled exactly as in the memo. |

**Returns** `float` -- Seconds still to wait (greater than 0), or 0.0 when there is no memo, no entry, or the entry has expired.
<!-- /dict -->

**Does.** Returns how many seconds remain before an endpoint may be called, according to a `cooldowns` memo. Side effect: an expired entry is removed from the dict. Deadlines are monotonic-clock values, meaningful only inside the process that wrote them.

### `http_status`

<!-- dict:eidr_core.external.failover.http_status -->
```python
def http_status(exc: BaseException) -> int | None
```

Defined in `src/eidr_core/external/failover.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `exc` | `BaseException` | required | Any exception. Only its attributes are read, never its message text. |

**Returns** `int | None` -- The first int found among `exc.code`, `exc.status`, `exc.status_code`, `exc.response.status_code` and `exc.response["ResponseMetadata"]["HTTPStatusCode"]` (botocore), in that order; booleans are ignored. None when none of them holds an int.
<!-- /dict -->

**Does.** Reads the HTTP status an exception carries from its attributes (urllib, requests, botocore, provider exceptions), never from text. Any int `code` attribute counts, so an exception that uses `code` for something other than an HTTP status yields that number. `call_with_failover` uses it to apply `rate_limit_floor` to a 429 or 503 that carries no Retry-After.

### `is_bad_query_error`

<!-- dict:eidr_core.external.failover.is_bad_query_error -->
```python
def is_bad_query_error(exc: Exception) -> bool
```

Defined in `src/eidr_core/external/failover.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `exc` | `Exception` | required | The exception to test. Only `str(exc)` is examined, ignoring case. |

**Returns** `bool` -- True if the text contains `QueryBadFormed`, `Invalid SPARQL query`, or both `bad request` and `sparql` (any case); otherwise False.
<!-- /dict -->

**Does.** Tests whether a SPARQL exception is a query-syntax or bad-request error that retrying will not fix. The right response is the next endpoint, not `FATAL`: WDQS predeclares common prefixes and QLever does not, so another endpoint's parser may accept the same query.

### `is_outage_error`

<!-- dict:eidr_core.external.failover.is_outage_error -->
```python
def is_outage_error(exc: Exception) -> bool
```

Defined in `src/eidr_core/external/failover.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `exc` | `Exception` | required | The exception to test. Only `str(exc)` is examined, ignoring case. |

**Returns** `bool` -- True if the text contains any entry of `OUTAGE_SIGNATURES`, ignoring case; otherwise False.
<!-- /dict -->

**Does.** Tests whether an exception's text carries a known Wikidata Query Service outage signature. Matching has been case-insensitive since 2026-08-27, so a sentence-initial or title-cased "WDQS outage" still matches. An outage means skip that endpoint for the whole operation, not retry it.

### `retry_after_seconds`

<!-- dict:eidr_core.external.failover.retry_after_seconds -->
```python
def retry_after_seconds(exc: BaseException, now: datetime | None = None) -> float | None
```

Defined in `src/eidr_core/external/failover.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `exc` | `BaseException` | required | An exception from your transport. Read in order: `exc.retry_after` (seconds, or a header string; set it when your transport hides headers), else the `Retry-After` header of `exc.headers` (urllib `HTTPError`), then of `exc.response.headers` (requests). Since 0.68.0 the response headers are also tried when `exc.headers` exists but has no usable Retry-After. |
| `now` | `datetime \| None` | `None` | Reference time for the HTTP-date form; None means the current UTC time. A naive datetime is taken as UTC (since 0.68.0; it raised `TypeError`). Exists for tests. |

**Returns** `float | None` -- The interval in seconds, never negative (a past date or a negative number gives 0.0), or None when no value is present or it cannot be parsed.
<!-- /dict -->

**Does.** Returns the Retry-After interval an exception carries, in seconds, from the delta-seconds or HTTP-date form. An explicit `exc.retry_after` wins even when it cannot be parsed (the result is then None; headers are not consulted). An HTTP-date without a time zone is taken as UTC. The header is read with `headers.get("Retry-After")`: case-insensitive for urllib and requests header objects, exact-case for a plain dict.

### `DEFAULT_MAX_RETRY_AFTER` (constant)

<!-- dict:eidr_core.external.failover.DEFAULT_MAX_RETRY_AFTER -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `DEFAULT_MAX_RETRY_AFTER = 600.0` -- Default `max_retry_after`, in seconds (10 minutes): the longest Retry-After or cooldown wait slept inside one call. A longer interval makes the call leave that endpoint; the `cooldowns` memo still keeps later calls off it until the interval passes.
<!-- /dict -->

### `DEFAULT_RATE_LIMIT_FLOOR` (constant)

<!-- dict:eidr_core.external.failover.DEFAULT_RATE_LIMIT_FLOOR -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `DEFAULT_RATE_LIMIT_FLOOR = 5.0` -- Default `rate_limit_floor`, in seconds: the wait before the next attempt on an endpoint that answered 429 or 503 without a Retry-After value (Wikimedia's "wait at least five seconds" rule, applied to 503 as well).
<!-- /dict -->

### `OUTAGE_SIGNATURES` (constant)

<!-- dict:eidr_core.external.failover.OUTAGE_SIGNATURES -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `OUTAGE_SIGNATURES = ( "wdqs outage", "Aggressively rate-limiting", )` -- Message fragments, matched case-insensitively by `is_outage_error`, meaning a WDQS endpoint is rate-limiting the whole workload (observed verbatim in the 2026-05-09/10 WDQS outages). Read it from here; do not keep a local copy.
<!-- /dict -->

### `RATE_LIMIT_STATUSES` (constant)

<!-- dict:eidr_core.external.failover.RATE_LIMIT_STATUSES -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `RATE_LIMIT_STATUSES = frozenset({429, 503})` -- HTTP statuses (429 Too Many Requests, 503 Service Unavailable) for which `call_with_failover` waits `rate_limit_floor` and records a cooldown when the exception carries no Retry-After value.
<!-- /dict -->

### `TRANSIENT_HTTP_MARKERS` (constant)

<!-- dict:eidr_core.external.failover.TRANSIENT_HTTP_MARKERS -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `TRANSIENT_HTTP_MARKERS = tuple(str(s) for s in sorted(TRANSIENT_HTTP_STATUSES))` -- Status-code substrings that make `classify_sparql_error` return `RETRY` when found anywhere in an exception's text (tested after the outage and bad-query checks). The value is `("429", "500", "502", "503", "504")`, derived since 0.89.0 from one private status set that the TMDb and Wikimedia clients read too, so the providers cannot drift.
<!-- /dict -->

### `WIKIMEDIA_MIN_INTERVAL` (constant)

<!-- dict:eidr_core.external.failover.WIKIMEDIA_MIN_INTERVAL -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `WIKIMEDIA_MIN_INTERVAL = 0.3` -- Seconds between request starts under Wikimedia's 200-requests-a-minute limit; `RequestPacer`'s default `min_interval`.
<!-- /dict -->

### `WIKIMEDIA_SLOW_PAUSE` (constant)

<!-- dict:eidr_core.external.failover.WIKIMEDIA_SLOW_PAUSE -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `WIKIMEDIA_SLOW_PAUSE = 5.0` -- Seconds to wait after a request that took longer than `WIKIMEDIA_SLOW_REQUEST` (Wikimedia: "please wait 5 seconds"); `RequestPacer`'s default `slow_pause`.
<!-- /dict -->

### `WIKIMEDIA_SLOW_REQUEST` (constant)

<!-- dict:eidr_core.external.failover.WIKIMEDIA_SLOW_REQUEST -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `WIKIMEDIA_SLOW_REQUEST = 1.0` -- A request slower than this many seconds counts as slow and triggers the pause; `RequestPacer`'s default `slow_threshold`.
<!-- /dict -->

### `TRANSIENT_HTTP_STATUSES` (constant)

<!-- dict:eidr_core.external.failover.TRANSIENT_HTTP_STATUSES -->
Defined in `src/eidr_core/external/failover.py`.

**Value** `TRANSIENT_HTTP_STATUSES = frozenset({429, 500, 502, 503, 504})` -- The one status set the TMDb and Wikimedia clients classify against (public since 0.92.0, FCR core-CA-08); `TRANSIENT_HTTP_MARKERS` is the same set as strings for message matching. A program with its own transient set (LanguageTool had two) compares `http_status(exc) in TRANSIENT_HTTP_STATUSES` instead.
<!-- /dict -->

## `eidr_core.ids`

<!-- dict-module:eidr_core.ids -->
Source `src/eidr_core/ids/__init__.py`. Public names: 8 functions, 11 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The one implementation of EIDR identifier syntax. It validates Content IDs (`10.5240/`) including the ISO 7064 Mod 37,36 check character, pattern-checks party (`10.5237/`), user (`10.5238/`) and service (`10.5239/`) DOIs (which carry no check character), classifies a DOI by prefix, and pulls Content IDs out of free text. It was accepted on 2026-08-26 from BMR-Review's proposal, seeded from its `validate_returned_ids.py`, and shared without waiting for a second consumer because the ID shape and the checksum are published standards: a local copy is a second chance to get them wrong silently (BMR-Review's first copy reported all 2,996 valid production IDs it checked as broken). It imports only `re`, so it is closed under imports and a package that cannot depend on eidr-core (python-sdk) can vendor it whole.

**Use it when.**
* You must decide whether a value is a real-looking EIDR Content ID: `is_valid_eidr_id` for yes or no, `fault` when a person needs the reason.
* You are pulling Content IDs out of a notes column, log line or error message: `find_content_ids`.
* You need to know which family a DOI belongs to (content, party, user, service): `category`.
* You validate party, service or user DOIs: `is_valid_party_id`, `is_valid_service_id`, `is_valid_user_id`.
* You validate only the part after the prefix: compose from `PARTY_ID_SUFFIX`, `SERVICE_ID_SUFFIX`, `USER_ID_SUFFIX`.
* You need synthetic test IDs with a correct check character: `check_character`.

**Do not use it when.**
* You need to know whether an ID is registered. Everything here is syntax and checksum only; a valid ID may not exist in the registry.
* The value carries a `doi:` prefix or is a DOI URL. `fault`, `is_valid_eidr_id` and `category` strip only whitespace, so strip the prefix first. `find_content_ids` does find `doi:10.5240/...` but not `https://doi.org/10.5240/...`.
* You need a ShortDOI or non-EIDR DOI check. Nothing here recognises them (for an alternate ID's type and domain, see `eidr_core.ordering.is_shortdoi`).
* Do not write a local `10.5240/` regex or a Mod 37,36 loop: call `is_valid_eidr_id`, `fault` or `find_content_ids`. A package that cannot depend on eidr-core vendors this module with `eidr_core.vendor` instead of copying it by hand: python-sdk does, and python-tools reaches it through the SDK rather than keeping a second copy.

**Used by.**
<!-- dict-usedby:eidr_core.ids -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `is_valid_eidr_id`
* **BMR-Review**: `category`, `check_character`, `fault`, `find_content_ids`, `is_valid_eidr_id`, `TOMBSTONE_ID`
* **BMRtoAltID**: `fault`
* **De-Dupe UI**: `ALPHABET`, `check_character`, `EIDR_CONTENT_ID_RE`, `is_valid_eidr_id`
* **eidr-dq**: `find_content_ids`
* **eidr-wikidata**: `EIDR_CONTENT_ID_RE`, `fault`, `find_content_ids`, `is_valid_eidr_id`, `TOMBSTONE_ID`, (the module)
* **python-sdk**: (vendors the module, pin `1a32e02`)
* **python-tools**: (vendors the module, pin `5daffa7`)
* **ShortDOI**: `fault`
* **XML_to_JSON**: `is_valid_eidr_id`
<!-- /dict-usedby -->

**Specs.** `specs/vendoring.md` fixes how python-sdk carries this module (`modules = ["ids"]`, closed under imports because it imports only `re`). `specs/golden-pairs.md` section 2 fixes that synthetic fixture IDs use the hex `FEED-` prefix with a correct check character where validity matters, because `is_valid_eidr_id` rejects the non-hex `GOLD-`.

### `category`

<!-- dict:eidr_core.ids.category -->
```python
def category(doi: str | None) -> str | None
```

Defined in `src/eidr_core/ids/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `doi` | `str \| None` | required | The value to classify. Any object is accepted; it is converted with `str()` and stripped of surrounding whitespace. `None` returns `None`. |

**Returns** `str | None` -- `'content'` (`10.5240/`), `'party'` (`10.5237/`), `'user'` (`10.5238/`) or `'service'` (`10.5239/`); `None` when `doi` is `None` or the stripped text does not start with one of those prefixes.
<!-- /dict -->

**Does.** Classifies a DOI into its EIDR ID family by prefix alone. The suffix is not checked: `10.5237/garbage` is still `'party'`, so pair it with `is_valid_party_id` (or `fault`) when well-formedness matters. A prefixed form such as `doi:10.5240/...` or a DOI URL returns `None`. Mirrors the SDK's `IDCategory` and never raises.

### `check_character`

<!-- dict:eidr_core.ids.check_character -->
```python
def check_character(payload: str) -> str
```

Defined in `src/eidr_core/ids/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `payload` | `str` | required | The suffix with hyphens removed and WITHOUT the check character: 20 hex characters for a Content ID. Either case. Any character outside 0-9 and A-Z (a hyphen included) raises `ValueError`. Length is not checked. |

**Returns** `str` -- One upper-case character from `ALPHABET` (0-9 or A-Z). An empty payload returns `'1'` rather than raising.
<!-- /dict -->

**Does.** Computes the ISO 7064 Mod 37,36 check character for an EIDR suffix payload. The register starts at 36, not 1; BMR-Review's first copy started at 1 and rejected essentially every valid ID. Use it to build test IDs or to name the expected character; to validate a whole ID, call `is_valid_eidr_id` or `fault`.

### `fault`

<!-- dict:eidr_core.ids.fault -->
```python
def fault(eidr_id: str | None) -> str | None
```

Defined in `src/eidr_core/ids/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str \| None` | required | The candidate Content ID. Converted with `str()` and stripped of surrounding whitespace; either case is accepted. No `doi:` or URL prefix is removed. |

**Returns** `str | None` -- `None` when the value is a well-formed Content ID whose check character validates; otherwise a human-readable reason. Never raises.
<!-- /dict -->

**Does.** Returns the reason a Content ID is unsound, or `None` when it is sound. The reasons distinguish a missing value (`None`), an empty one, a party, service or user ID given where a content ID was expected (with "(and malformed ...)" added when that ID is itself malformed), any other malformed shape, and a good shape whose check character does not validate (naming the expected and the found character). The split matters: a malformed ID usually means a parsing or transcription problem upstream, while a bad check character usually means a corrupted or fabricated value.

**Notes.** The reason text is for people, and it has changed before (party IDs got their own wording on 2026-09-10). Branch on `None` versus not-`None`, and use `category` when you need the family.

### `find_content_ids`

<!-- dict:eidr_core.ids.find_content_ids -->
```python
def find_content_ids(text: str | None, *, valid_only: bool = True) -> list[str]
```

Defined in `src/eidr_core/ids/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `text` | `str \| None` | required | Free text to search (a notes column, a log line, an error message). Converted with `str()`. `None` or empty returns `[]`. |
| `valid_only` | `bool` | `True` (keyword-only) | `True` keeps only IDs whose check character validates, so a typo is not handed on as a candidate. `False` returns every ID-shaped match, for example to report the bad ones with `fault`. |

**Returns** `list[str]` -- Content IDs in order of first appearance, upper-cased and de-duplicated; `[]` when none are found.
<!-- /dict -->

**Does.** Extracts every EIDR Content ID mentioned in free text, upper-cased and de-duplicated in order of appearance. Matching uses `CONTENT_ID_SEARCH_RE`, which refuses a match glued to a preceding letter, digit or `/`, or to a following letter, digit or hyphen. Party, service and user IDs are ignored.

**Notes.** An ID inside a URL path is NOT found, deliberately: `https://doi.org/10.5240/...` returns `[]` because the ID follows a `/` (operator, 2026-10-19: the only DOIs that matter are EIDR IDs and ShortDOIs, already handled; pinned by a test). Strip URL prefixes first if your text carries them. A resolver's REDIRECT URL also percent-encodes the slash after the prefix (`https://resolve.eidr.org/EIDR/object/10.5240%2F...`, measured by MCP 2026-10-02), so decode it (`urllib.parse.unquote`) as well. `doi:10.5240/...`, `id=10.5240/...` and `(10.5240/...)` are found.

### `is_valid_eidr_id`

<!-- dict:eidr_core.ids.is_valid_eidr_id -->
```python
def is_valid_eidr_id(eidr_id: str | None) -> bool
```

Defined in `src/eidr_core/ids/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str \| None` | required | The candidate Content ID, handled as in `fault`: stringified, whitespace-stripped, either case. `None` and empty return `False`. |

**Returns** `bool` -- `True` when the value is a syntactically sound Content ID whose check character validates; `False` otherwise.
<!-- /dict -->

**Does.** Tests whether a value is a well-formed, checksum-valid EIDR Content ID. It is exactly `fault(eidr_id) is None`, so call `fault` when you need to say why not. Party, service and user IDs return `False`; use `category` and the matching `is_valid_*_id` for those.

### `is_valid_party_id`

<!-- dict:eidr_core.ids.is_valid_party_id -->
```python
def is_valid_party_id(party_id: str | None) -> bool
```

Defined in `src/eidr_core/ids/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `party_id` | `str \| None` | required | The candidate party DOI. Stringified and whitespace-stripped; `None` or empty returns `False`. |

**Returns** `bool` -- `True` for `10.5237/XXXX-XXXX` (hex, either case) or the literal `10.5237/superparty`; `False` otherwise.
<!-- /dict -->

**Does.** Tests whether a value matches the party DOI pattern `PARTY_ID_RE`. Pattern check only: party IDs carry no check character, so a typo in the hex cannot be detected. The hex is case-insensitive but `superparty` must be lower-case, so `10.5237/SUPERPARTY` returns `False`: this tests schema validity as written (the XSD pattern is case-sensitive). The registry itself resolves any case of `superparty` to the lower-case ID (python-sdk, measured 2026-10-02), so it does not say which party a string names.

### `is_valid_service_id`

<!-- dict:eidr_core.ids.is_valid_service_id -->
```python
def is_valid_service_id(service_id: str | None) -> bool
```

Defined in `src/eidr_core/ids/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `service_id` | `str \| None` | required | The candidate service DOI. Stringified and whitespace-stripped; `None` or empty returns `False`. |

**Returns** `bool` -- `True` for `10.5239/XXXX-XXXX` (hex, either case); `False` otherwise.
<!-- /dict -->

**Does.** Tests whether a value matches the service DOI pattern `SERVICE_ID_RE`. Pattern check only; service IDs carry no check character. The schema writes the hex upper-case only, but lower-case is accepted on purpose because the registry treats hex as hex.

### `is_valid_user_id`

<!-- dict:eidr_core.ids.is_valid_user_id -->
```python
def is_valid_user_id(user_id: str | None) -> bool
```

Defined in `src/eidr_core/ids/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `user_id` | `str \| None` | required | The candidate user DOI. Stringified and whitespace-stripped; `None` or empty returns `False`. |

**Returns** `bool` -- `True` for `10.5238/` followed by a username of 3 to 32 characters from `0-9 a-z A-Z _ # . - ( )`; `False` otherwise.
<!-- /dict -->

**Does.** Tests whether a value matches the user DOI pattern `USER_ID_RE`. The username is free-form, so the pattern (schema 2.7.0 `userDOIType`) is the only check there is.

### `ALPHABET` (constant)

<!-- dict:eidr_core.ids.ALPHABET -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"` -- The ISO 7064 Mod 37,36 base-36 alphabet, digits then upper-case letters. A character's index is its value in `check_character`, and every check character is one of these.
<!-- /dict -->

### `CONTENT_ID_SEARCH_RE` (constant)

<!-- dict:eidr_core.ids.CONTENT_ID_SEARCH_RE -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `CONTENT_ID_SEARCH_RE = re.compile( r"(?<![0-9A-Z/])10\.5240/" + CONTENT_ID_SUFFIX + r"(?![0-9A-Z-])", re.I )` -- Compiled, case-insensitive, UNANCHORED Content ID shape for searching free text. It will not match when glued to a preceding letter, digit or `/` (so not inside a DOI URL), or to a following letter, digit or hyphen. Shape only, no checksum: `find_content_ids` adds the check and is what most callers want. De-Dupe UI's engine mirrors this rule in JavaScript, so treat the pattern as a cross-language fact.
<!-- /dict -->

### `EIDR_CONTENT_ID_RE` (constant)

<!-- dict:eidr_core.ids.EIDR_CONTENT_ID_RE -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `EIDR_CONTENT_ID_RE = re.compile(r"^10\.5240/" + CONTENT_ID_SUFFIX + r"$", re.I)` -- Compiled, case-insensitive, ANCHORED Content ID shape: `10.5240/`, five 4-hex groups, one check character. The check character ranges over 0-9A-Z, not only hex. Shape only; it does not verify the check character, so validate with `is_valid_eidr_id`. Match it against stripped text.
<!-- /dict -->

### `PARTY_ID_RE` (constant)

<!-- dict:eidr_core.ids.PARTY_ID_RE -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `PARTY_ID_RE = re.compile(r"^10\.5237/" + PARTY_ID_SUFFIX + r"$")` -- Compiled, anchored party DOI pattern: `10.5237/` plus `PARTY_ID_SUFFIX`. No `re.I` flag; the case rules live in the suffix. `is_valid_party_id` wraps it.
<!-- /dict -->

### `PARTY_ID_SUFFIX` (constant)

<!-- dict:eidr_core.ids.PARTY_ID_SUFFIX -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `PARTY_ID_SUFFIX = r"(?:[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}\|superparty)"` -- Regex source string (not compiled) for the part after `10.5237/`: `XXXX-XXXX` hex in either case, or the literal lower-case `superparty`. Exported so a validator of the bare suffix composes from it instead of parsing the anchored pattern; `PARTY_ID_RE` is built from the same string, so the two cannot drift.
<!-- /dict -->

### `SERVICE_ID_RE` (constant)

<!-- dict:eidr_core.ids.SERVICE_ID_RE -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `SERVICE_ID_RE = re.compile(r"^10\.5239/" + SERVICE_ID_SUFFIX + r"$")` -- Compiled, anchored service DOI pattern: `10.5239/` plus `SERVICE_ID_SUFFIX`. `is_valid_service_id` wraps it.
<!-- /dict -->

### `SERVICE_ID_SUFFIX` (constant)

<!-- dict:eidr_core.ids.SERVICE_ID_SUFFIX -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `SERVICE_ID_SUFFIX = r"[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}"` -- Regex source string for the part after `10.5239/`: `XXXX-XXXX`, hex, either case, no check character. Compose from it rather than parsing `SERVICE_ID_RE`.
<!-- /dict -->

### `USER_ID_RE` (constant)

<!-- dict:eidr_core.ids.USER_ID_RE -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `USER_ID_RE = re.compile(r"^10\.5238/" + USER_ID_SUFFIX + r"$")` -- Compiled, anchored user DOI pattern: `10.5238/` plus `USER_ID_SUFFIX`. `is_valid_user_id` wraps it.
<!-- /dict -->

### `USER_ID_SUFFIX` (constant)

<!-- dict:eidr_core.ids.USER_ID_SUFFIX -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `USER_ID_SUFFIX = r"[0-9a-zA-Z_#.\-()]{3,32}"` -- Regex source string for the username after `10.5238/`: 3 to 32 characters from `0-9 a-z A-Z _ # . - ( )`, transcribed from schema 2.7.0 `userDOIType`. python-sdk builds its user-ID check from this string.
<!-- /dict -->

### `CONTENT_ID_SUFFIX` (constant)

<!-- dict:eidr_core.ids.CONTENT_ID_SUFFIX -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `CONTENT_ID_SUFFIX = r"[0-9A-Fa-f]{4}(?:-[0-9A-Fa-f]{4}){4}-[0-9A-Za-z]"` -- Regex source string (not compiled, case-explicit) for the part after `10.5240/`: five 4-hex groups and the check character. `EIDR_CONTENT_ID_RE` and `CONTENT_ID_SEARCH_RE` are built from it (0.47.0, python-sdk), so a validator of a bare suffix composes from it as it can for party, service and user. Shape only: use `check_character` or `is_valid_eidr_id` for the checksum.
<!-- /dict -->

### `TOMBSTONE_ID` (constant)

<!-- dict:eidr_core.ids.TOMBSTONE_ID -->
Defined in `src/eidr_core/ids/__init__.py`.

**Value** `TOMBSTONE_ID = "10.5240/0000-0000-0000-0000-0000-X"` -- the content tombstone. A deleted record becomes an alias of it, and it is itself a valid record, so anything that follows an alias chain and then writes must test for it (`altid_audit` does since 0.55.0). The party tombstone, `10.5237/0000-0000`, is a different ID.
<!-- /dict -->

## `eidr_core.inheritance`

<!-- dict-module:eidr_core.inheritance -->
Source `src/eidr_core/inheritance/__init__.py`. Public names: 6 functions, 1 class, 7 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Builds the FULL record of a child record (Season, Episode, Edit, Clip, Manifestation) from its self-defined record plus its parent's full record: which fields inherit, the four system-generated Season and Episode title patterns, and a per-field provenance map (`self`, `inherited`, `system`). The rules are the operator's (2026-08-30), taken from the schema's `inheritedBaseObjectInfoGroup`, and the module states that nothing in the portfolio may reimplement, reinterpret or extend them, because inheritance must give the same full record through every code path. It was seeded from XML_to_JSON's exporter and shared with BMR-Review (register R13, accepted 2026-08-29). One policy sits behind two adapters: `build_full_base` for registry-JSON `BaseObjectData` dicts and `build_full_record` for record objects addressed by attribute; eidr-core imports neither consumer's model.

**Use it when.**
* You score, compare or export a child record. Compare the FULL form: a sparse self-defined child against a full registry candidate gets neither credit nor penalty on the fields it leaves empty.
* You decide whether a field is "present" for a merge rule that counts inherited values (`specs/merge-rules.md` section 4.2: rule 15 and rules 4 to 6).
* You need a Season or Episode system-generated title (`system_generated_title`), or need to know whether a title was user-supplied (`has_user_supplied_title`).
* You need the emptiness rule for "the record does not provide a value" (`is_absent`): `0` and `False` are values.
* You need to know whether a value was self-defined, inherited or system-generated (`provenance`, or the second item `build_full_base` returns).

**Do not use it when.**
* You only have the parent's SELF-defined record. Pass the parent's FULL record; inheritance is one hop, so build the parent first. Never walk to the tree root.
* The record is a Series, Compilation or other non-child type. The builders return Self as Full and ignore any parent, so calling is harmless but inherits nothing (`build_full_record` still stamps `self_defined` on elements and attaches a provenance map).
* You want `ExtraObjectMetadata`, `AlternateResourceName`, `Description`, `AlternateID`, `Administrators` or `RegistrantExtra` to flow down. They never inherit, by rule.
* Do not keep a local list of inheritable fields, a local emptiness test or local title patterns: import `INHERITABLE_FIELDS`, `is_absent` and `system_generated_title`. After a `TitleConstructionError`, use `exc.partial`; do not re-derive inheritance through a second path.

**Used by.**
<!-- dict-usedby:eidr_core.inheritance -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `build_full_record`, `BUILT_RECORD_ATTRS`, `provenance`, `TitleConstructionError`, (the module)
* **De-Dupe UI**: `system_generated_title`
* **python-tools**: (vendors the module, pin `5daffa7`)
* **XML_to_JSON**: `build_full_base`, `INHERITABLE_FIELDS`, `is_absent`, `TitleConstructionError`
<!-- /dict-usedby -->

**Specs.** `specs/merge-rules.md` section 4.2 (1.2.0, operator OC-20) fixes that a supplied value identical to an inherited one is not added and a differing one is added as the record's own (rules 2, 4 to 6, 8 to 13, 15), so the merge engine needs the full record this module builds. `specs/golden-pairs.md` fixes that a fixture record may carry a `provenance` block, which a loader must set on the attribute `provenance()` reads, and that a record without one is self-asserted.

### `build_full_base`

<!-- dict:eidr_core.inheritance.build_full_base -->
```python
def build_full_base(self_base: dict[str, Any], parent_base: dict[str, Any] | None, creation_type: str, extra: dict[str, Any] | None = None, *, series_title: str | None = None) -> tuple[dict[str, Any], dict[str, str]]
```

Defined in `src/eidr_core/inheritance/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `self_base` | `dict[str, Any]` | required | The child's SELF-defined `BaseObjectData` (registry JSON, canonical field names as keys). Deep-copied, never modified. `None` is treated as `{}`. |
| `parent_base` | `dict[str, Any] \| None` | required | The parent's FULL `BaseObjectData`, not its self-defined one. `None` or `{}` means no parent, and Self is returned as Full. |
| `creation_type` | `str` | required | The child's creation type, exact spelling (`'Season'`, `'Episode'`, ...). A type outside `CHILD_TYPES` returns Self as Full and ignores the parent. |
| `extra` | `dict[str, Any] \| None` | `None` | Title inputs only: `SequenceNumber` (Season), `DistributionNumber` (Episode), `ReleaseDate` (fallback for both; when non-empty it outranks the child's own `ReleaseDate`), `TimeSlot` (Episode, dated form; 0.74.0), `EndDate` (the Season's `SeasonInfo/EndDate`, dated form; 0.76.0). The numbers are read ONLY from here, never from `self_base`, so a missing `SequenceNumber` or `DistributionNumber` means the numbered pattern cannot fire. A missing or empty `ReleaseDate` falls back to the child's own `self_base["ReleaseDate"]`. |
| `series_title` | `str \| None` | `None` (keyword-only) | The Series' main title, when the parent is a Season (0.78.0). Used only when that Season's main title is user-supplied: the Episode is then `<Series>: <Season>: Episode <N>` or `<Series> [<date>]`, as the registry titles it. Pass it whenever the parent is a Season; without it such an Episode gets the pre-0.78.0 `<Season>: Episode <N>`, which does not match the registry. |

**Returns** `tuple[dict[str, Any], dict[str, str]]` -- `(full_base, provenance)`: a new dict, and a map from each field populated in the result to `'self'`, `'inherited'` or `'system'`. A system-generated ResourceName that was carried over rather than built here has no entry.
<!-- /dict -->

**Does.** Builds a child's full registry-JSON `BaseObjectData` from its self-defined one plus its parent's full one. For a Season or Episode without a user-supplied ResourceName it first generates the title from the number or date in `extra` (or the child's own `ReleaseDate`), then copies from the parent every `INHERITABLE_FIELDS` value the child lacks (per `is_absent`). Edit, Clip and Manifestation inherit the parent's ResourceName unless they carry a user-supplied one; Season and Episode never inherit it. Titles (0.75.0): the result keeps the main title in `ResourceName` and the child's own alternates in `AlternateResourceName` (a one-list input comes back split); only the parent's MAIN title (ResourceName entry 0) is used, for generation or inheritance, and a parent's alternates are never copied. Raises `TitleConstructionError`, after inheritance has run and with `partial` and `provenance` attached, when a Season or Episode title cannot be built (parent untitled, or the child has no number and no date of its own).

**Notes.** A Season or Episode with no number and no date of its own does NOT borrow the parent's date for its title; it raises, because every sibling would otherwise get the same title. The generated element is `{"Title": ..., "TitleClass": "series numeric" or "series date", "_lang": <the immediate parent's main-title language>, "SystemGenerated": "true"}`, with `_lang` left out when that title has none (0.75.0). `ExtraObjectMetadata` belongs to the caller and is not touched.

### `build_full_record`

<!-- dict:eidr_core.inheritance.build_full_record -->
```python
def build_full_record(self_rec: Any, parent_full: Any, creation_type: str | None = None, *, attrs: dict[str, str] | None = None, series_title: str | None = None) -> Any
```

Defined in `src/eidr_core/inheritance/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `self_rec` | `Any` | required | The child's self-defined record object, of any class, read and written by attribute. Deep-copied; the original is not modified. |
| `parent_full` | `Any` | required | The parent's FULL record object, with the same attribute names. `None` means no parent, and Self is returned as Full. |
| `creation_type` | `str \| None` | `None` | The child's creation type. `None` falls back to `self_rec.creation_type`. Only `CHILD_TYPES` inherit. |
| `attrs` | `dict[str, str] \| None` | `None` (keyword-only) | Map from canonical EIDR field name to attribute name. It REPLACES `RECORD_ATTRS` (no merge); `None` or `{}` means `RECORD_ATTRS`. Titles (`titles`), credits (`directors`, `actors`) and the title inputs use fixed attribute names, not this map. |
| `series_title` | `str \| None` | `None` (keyword-only) | The Series' main title, when the parent is a Season (0.78.0). Used only when that Season's main title is user-supplied: the Episode is then `<Series>: <Season>: Episode <N>` or `<Series> [<date>]`, as the registry titles it. Pass it whenever the parent is a Season; without it such an Episode gets the pre-0.78.0 `<Season>: Episode <N>`, which does not match the registry. |

**Returns** `Any` -- A deep copy of `self_rec` with inherited values filled in and the provenance map attached as the attribute `eidr_provenance` (read it with `provenance()`).
<!-- /dict -->

**Does.** Builds a child's full record object from its self-defined one and its parent's full record, by the `build_full_base` policy. Title inputs come from the child's `sequence_number`, `distribution_number`, `release_date`, (0.74.0) `time_slot` and (0.76.0) `end_date` attributes, each optional; a generated title is a deep copy of the parent's MAIN title element (the one marked `is_resource`, else the first; 0.75.0) with `text`, `title_class`, `system_generated=True`, `self_defined=False` and `is_resource=True` set where the class has them, so it takes that title's `lang`. Generation and inheritance replace the main title only and keep the child's own alternates; an inherited title is the parent's main title element only (0.75.0; the whole list, alternates included, until then). Elements of the list attributes get `self_defined` stamped (False when inherited, otherwise `not system_generated`, and an existing explicit False is kept), so running it again over an already-built cached record does not promote inherited values to self-defined. Raises `TitleConstructionError` as `build_full_base` does, after inheritance, with `partial` and `provenance` attached.

**Notes.** When the record has no `titles` attribute at all, title handling is skipped. `titles=None` is treated as untitled (since 0.68.0; it was skipped silently), so a title is generated or inherited, or `TitleConstructionError` raised, exactly as `build_full_base` does. A field whose attribute is missing on either record is skipped silently. If the object cannot take the `eidr_provenance` attribute (slotted or frozen), the map is dropped silently and `provenance()` returns `{}`. `attrs=` is deprecated (since 0.89.0): passing it emits a `DeprecationWarning`, and a later minor release removes it. No consumer passes it; `RECORD_ATTRS` is the mapping. Until then it still works, and a `ResourceName` entry in it is ignored (since 0.68.0): titles are built only by the title logic, so the parent's title no longer leaks into `exc.partial` and a system-generated title is no longer reported as `'self'`.

### `has_user_supplied_title`

<!-- dict:eidr_core.inheritance.has_user_supplied_title -->
```python
def has_user_supplied_title(titles: Any) -> bool
```

Defined in `src/eidr_core/inheritance/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `titles` | `Any` | required | A ResourceName value: a list or tuple of title elements, or one element. A registry-JSON dict is generated when its `SystemGenerated` value reads `true` after `str()`, strip and lower-casing (`'true'`, `'TRUE'` or the bool `True`); an object when its `system_generated` attribute is truthy. An absent value (per `is_absent`) returns `False`. |

**Returns** `bool` -- `True` when the MAIN title has text and is not system-generated; `False` when there is no main title, it has no text, or it is system-generated. The main title is entry 0 of a list of dicts, or for objects carrying `is_resource` the element so marked (entry 0 for objects without it).
<!-- /dict -->

**Does.** Tells whether a ResourceName value's main title was supplied by the submitter. Since 0.75.0 an alternate never counts (operator, 2026-11-15: an alternate must remain an alternate; the main title is inherited or generated); until then any non-generated element did, so `[generated, alternate]` was `True`. Only a user-supplied title blocks inheritance (Edit, Clip, Manifestation) or regeneration (Season, Episode). Anything unrecognised, including a bare string or a dict without `SystemGenerated`, counts as user-supplied, because preserving a title is the safe error.

### `is_absent`

<!-- dict:eidr_core.inheritance.is_absent -->
```python
def is_absent(value: Any) -> bool
```

Defined in `src/eidr_core/inheritance/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `value` | `Any` | required | Any field value. |

**Returns** `bool` -- `True` for `None`, an empty or whitespace-only string, or an empty `list`, `tuple`, `set` or `dict`; `False` for everything else, including `0`, `False` and empty containers of other types such as `frozenset()`.
<!-- /dict -->

**Does.** Applies the portfolio's emptiness rule, deciding whether a value is absent for inheritance purposes. It is policy, not a helper: a plain truthiness test would overwrite a real `0` or `False` with the parent's value and also refuse to inherit a legitimate `0`. Use it wherever "the record does not provide a value" must agree with what the builders decide.

### `provenance`

<!-- dict:eidr_core.inheritance.provenance -->
```python
def provenance(rec: Any) -> dict[str, str]
```

Defined in `src/eidr_core/inheritance/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rec` | `Any` | required | A record object, normally one returned by `build_full_record`. Its `eidr_provenance` attribute is read; a missing attribute is not an error. |

**Returns** `dict[str, str]` -- A copy of the map from canonical field name to `'self'`, `'inherited'` or `'system'`; `{}` when the record carries no map.
<!-- /dict -->

**Does.** Returns the per-field provenance map `build_full_record` attached to a record. An empty map means "unknown", never "self-defined"; per the golden-pairs spec such a record is self-asserted throughout and never earns an inherited-value exemption. Golden-pair loaders set the same attribute from a fixture's `provenance` block.

### `system_generated_title`

<!-- dict:eidr_core.inheritance.system_generated_title -->
```python
def system_generated_title(parent_title: str, creation_type: str, *, sequence_number: Any = None, distribution_number: Any = None, release_date: Any = None, time_slot: Any = None, end_date: Any = None, series_title: Any = None) -> tuple[str, str] | None
```

Defined in `src/eidr_core/inheritance/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `parent_title` | `str` | required | The parent's title text; for an Episode that is the Season's title, often itself generated. Stripped; empty or `None` returns `None`. |
| `creation_type` | `str` | required | `'Season'` or `'Episode'`, exact spelling. Any other value returns `None`. |
| `sequence_number` | `Any` | `None` (keyword-only) | Season number. Converted with `str()` and stripped; any non-empty value (`0` included) gives `Season <N>`. |
| `distribution_number` | `Any` | `None` (keyword-only) | Episode distribution number, handled the same way; gives `Episode <N>`. |
| `release_date` | `Any` | `None` (keyword-only) | Fallback when the number is empty. An Episode writes it verbatim as `[<date>]`; a Season writes only its leading four-digit year (0.76.0), and a date that does not start with one verbatim. Pass the child's OWN date, never an inherited one. |
| `time_slot` | `Any` | `None` (keyword-only) | Episode TimeSlot (0.74.0). On the dated Episode form only, its `HH:MM` goes inside the brackets: `[<date> <HH:MM>]` (`16:50:00` gives `16:50`). A value that does not read as `HH:MM[:SS]` is ignored. Never used on the numbered form or on a Season. |
| `end_date` | `Any` | `None` (keyword-only) | Season `SeasonInfo/EndDate` (0.76.0). On the dated Season form only: when its leading year differs from the release year, the brackets hold `[<year>-<end year>]`. An end year before the release year is kept as given (`[2022-2021]`; the registry has no such Season). Ignored when empty, when it has no leading year, when the release date has none, on the numbered form and on an Episode. |
| `series_title` | `Any` | `None` (keyword-only) | Episode only (0.78.0): the Series title to put in front. Given, the numbered form is `<Series>: <parent>: Episode <N>` and the dated form `<Series> [<date>]` (the parent's title left out). The builders pass it only when the parent's main title is user-supplied. Ignored for a Season and when empty. |

**Returns** `tuple[str, str] | None` -- `(title, title_class)`, with title_class `'series numeric'` for the numbered forms and `'series date'` for the bracket forms, Season and Episode alike (0.75.0; the registry's own classes); `None` when no pattern can fire.
<!-- /dict -->

**Does.** Builds the registry's system-generated title for a Season or Episode from the parent's title plus a number or a date. The patterns are `<Series Title>: Season <N>`, `<Series Title> [<year>]` (or `[<year>-<end year>]`; 0.76.0, e.g. `5Vor12 [2017]` for release date 2017-09-18), `<Season Title>: Episode <N>` and `<Season Title> [<date>]`, the last as `<Season Title> [<date> <HH:MM>]` when the Episode has a TimeSlot (all 158 such Episodes in the mirror, 2026-11-13). Under a Season whose title the submitter supplied, the registry titles an Episode from the Series too: `<Series>: <Season>: Episode <N>` or `<Series> [<date>]` (0.78.0, `series_title`; e.g. `America Reports: 2024: Episode 110` under the Season titled `2024`). `HouseSequence` is deliberately never consulted, because the registry's rules do not use it. Never raises; the builders turn a `None` into `TitleConstructionError`.

### `TitleConstructionError` (class)

<!-- dict:eidr_core.inheritance.TitleConstructionError -->
```python
class TitleConstructionError(ValueError)
```

Defined in `src/eidr_core/inheritance/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `partial` | `Any` | `None` | Set on the raised instance: the full base dict or record object with every inheritable field applied and no title: since 0.69.0 a stale system-generated title the child already carried is dropped too, and `provenance` has no `ResourceName` entry (operator ruling 2026-10-19). `None` on the class itself. |
| `provenance` | `dict[str, str] \| None` | `None` | Set on the raised instance: a copy of the provenance map for `partial`. `None` on the class itself. |
<!-- /dict -->

**Does.** Signals that a Season or Episode needed a generated title and the data could not build one. The operator's rule says this cannot happen, so it marks a data defect, not a normal branch; it subclasses `ValueError` and its message names the parent title, the numbers and the date it tried. Batch callers should catch it per record and either skip the row with the message as the reason or proceed with `exc.partial`, never re-derive inheritance another way.

### `CHILD_TYPES` (constant)

<!-- dict:eidr_core.inheritance.CHILD_TYPES -->
Defined in `src/eidr_core/inheritance/__init__.py`.

**Value** `CHILD_TYPES: frozenset[str] = frozenset({ "Season", "Episode", "Edit", "Clip", "Manifestation", })` -- The only creation types that inherit at all. Compilation is deliberately absent: it is a tree root with entries but no Parent ID. Both builders return Self as Full for any type not in this set.
<!-- /dict -->

### `INHERITABLE_FIELDS` (constant)

<!-- dict:eidr_core.inheritance.INHERITABLE_FIELDS -->
Defined in `src/eidr_core/inheritance/__init__.py`.

**Value** `INHERITABLE_FIELDS: frozenset[str] = frozenset({ "StructuralType", "Mode", "ReferentType", "ResourceName", # AlternateResour...` -- The 12 canonical `BaseObjectData` fields a child may inherit from its parent's full record. They are StructuralType, Mode, ReferentType, ResourceName, OriginalLanguage, VersionLanguage, AssociatedOrg, ReleaseDate, CountryOfOrigin, Status, ApproximateLength, Credits. Of the two title fields only ResourceName inherits. Import this set rather than keeping a local list.
<!-- /dict -->

### `NEVER_INHERITED` (constant)

<!-- dict:eidr_core.inheritance.NEVER_INHERITED -->
Defined in `src/eidr_core/inheritance/__init__.py`.

**Value** `NEVER_INHERITED: frozenset[str] = frozenset({ "ID", # identity "Administrators", # carries the Registrant — schema commen...` -- Fields a child never inherits, listed explicitly so none is re-added by mistake. They are ID (identity), Administrators (carries the Registrant), AlternateID (a parent's alt IDs are not the child's), AlternateResourceName (only the primary title inherits), Description and RegistrantExtra. All of `ExtraObjectMetadata` is also never inherited, but it is handled structurally, not listed here.
<!-- /dict -->

### `RECORD_ATTRS` (constant)

<!-- dict:eidr_core.inheritance.RECORD_ATTRS -->
Defined in `src/eidr_core/inheritance/__init__.py`.

**Value** `RECORD_ATTRS: dict[str, str] = { "StructuralType": "structural_type", "Mode": "mode", "ReferentType": "referent_type",...` -- Default map from canonical EIDR field name to record attribute name for `build_full_record`. Entries: StructuralType `structural_type`, Mode `mode`, ReferentType `referent_type`, OriginalLanguage `original_languages`, VersionLanguage `version_languages`, AssociatedOrg `assoc_orgs`, ReleaseDate `release_date`, CountryOfOrigin `countries`, ApproximateLength `length_minutes`, Status `status`. ResourceName and Credits are not in it; they use the fixed attributes `titles`, `directors` and `actors`. A naming convention, not an import of any consumer model.
<!-- /dict -->

### `TITLE_EXEMPT_TYPES` (constant)

<!-- dict:eidr_core.inheritance.TITLE_EXEMPT_TYPES -->
Defined in `src/eidr_core/inheritance/__init__.py`.

**Value** `TITLE_EXEMPT_TYPES: frozenset[str] = frozenset({"Season", "Episode"})` -- The child types that never inherit the parent's title and get a system-generated one instead. The builders branch on this set.
<!-- /dict -->

### `TITLE_INHERITING_TYPES` (constant)

<!-- dict:eidr_core.inheritance.TITLE_INHERITING_TYPES -->
Defined in `src/eidr_core/inheritance/__init__.py`.

**Value** `TITLE_INHERITING_TYPES: frozenset[str] = frozenset({"Edit", "Clip", "Manifestation"})` -- The child types that inherit the parent's ResourceName verbatim. Documentation only: it equals `CHILD_TYPES - TITLE_EXEMPT_TYPES`, and the code branches on `TITLE_EXEMPT_TYPES`, never on this set.
<!-- /dict -->

### `BUILT_RECORD_ATTRS` (constant)

<!-- dict:eidr_core.inheritance.BUILT_RECORD_ATTRS -->
Defined in `src/eidr_core/inheritance/__init__.py`.

**Value** `BUILT_RECORD_ATTRS: tuple[str, ...] = tuple(sorted( {attr for field, attr in RECORD_ATTRS.items() if field in INHERITABLE_FIE...` -- At this release: `('actors', 'assoc_orgs', 'countries', 'directors', 'length_minutes', 'mode', 'original_languages', 'referent_type', 'release_date', 'status', 'structural_type', 'titles', 'version_languages')`.
<!-- /dict -->

**Purpose.** Lets a caller that builds records in place copy back exactly what `build_full_record` may assign, without keeping its own list beside `RECORD_ATTRS`.

**Does.** The record attributes `build_full_record` may assign on the record it returns. A sorted tuple derived at import from `RECORD_ATTRS` (the fields the policy may inherit) plus the two credit lists (`directors`, `actors`) and `titles`, so a field added to `RECORD_ATTRS` reaches it with no second edit. It excludes `eidr_provenance` (read it with `provenance()`) and `alt_ids`, whose elements are stamped self_defined on the returned copy although the attribute is never reassigned. It describes the default mapping only: the deprecated `attrs=` override may assign others.

**Notes.** Added in 0.93.0 for BMR-Review (Full Code Review bmr-AA-19), whose `inherit.py` hard-codes `{"directors", "actors", "titles"}` beside `RECORD_ATTRS`. At this release the tuple equals that copy-back (the `RECORD_ATTRS` attributes plus those three), so adopting it changes nothing. Neither includes `alt_ids`, so the self_defined stamps on the built copy's Alt IDs never reach an in-place caller's object (existing behaviour).

## `eidr_core.normalize`

<!-- dict-module:eidr_core.normalize -->
Source `src/eidr_core/normalize/__init__.py`. Public names: 15 functions (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Level-1 normalisation primitives for de-dup comparison: Unicode and diacritic folding, a punctuation-blind comparison key, title and name normalisers with numeral folding and word aliasing, country and language code normalisers, date and duration parsers, and the Registrant Extra flag parser. The module moved from BMR-Review on 2026-07-28 (`specs/unified-scoring.md` migration step 1), and BMR-Review keeps a re-export shim. The comparison normalisers are lossy on purpose (case, articles and punctuation go) so that harmless cross-source variation is neutralised before fuzzy comparison. `sanitize_field` is a different job, transport safety, extracted from EIDR MCP. The module also re-exports `canon_country`, which is `eidr_core.codes.normalize_country_code` (upper-case canonical, `SU` -> `SUHH`, keeps `XX`).

**Use it when.**
* You compare titles or names across sources: `norm_title`, `norm_name`, or `cmp_key` for a punctuation-blind equality key. `norm_title(trailing_articles=True)` also folds the catalogue form `Matrix, The`.
* A change in the numbers a title carries must count as a different title, not a typo (`Rocky XIII` vs `Rocky XIV`): compare `title_numbers` of the two keys.
* You compare two transliterations of one original title (`Tōkyō` / `Toukyou`): `romanization_key` on both `norm_title` keys.
* You compare country or language codes: `norm_country`, `norm_lang`.
* You parse sheet or registry dates and durations for comparison: `parse_date`, `days_between`, `parse_minutes`.
* You read the `AL:Pro` and `RD:Pro` estimate flags: `parse_registrant_extra`.
* You write text into a TSV file or a PostgreSQL COPY stream: `sanitize_field`.

**Do not use it when.**
* You need the value to store, display or emit. The comparison normalisers destroy information; keep the original for output. Never compare on `sanitize_field` output, and never write `norm_*` output as data.
* You need canonical or display ordering: use `eidr_core.ordering`.
* You need a country code to store: use `canon_country` / `eidr_core.codes.normalize_country_code`. `norm_country` returns lower-case and blanks `XX`.
* You need field scores: use `eidr_core.compare`, which calls these normalisers itself.
* Do not reimplement title or name folding, numeral folding or the alias table locally: call `norm_title` or `norm_name`. A trailing article (`Matrix, The`) is `norm_title(trailing_articles=True)`, numerals past twelve are `title_numbers`, and romanization-scheme differences are `romanization_key` (all from LanguageTool's proposal, 2026-11-26). If you need more, propose widening them here.
* You compare text that is not a transliteration: never apply `romanization_key` to it (`you` -> `yo`, `door` -> `dor`).

**Used by.**
<!-- dict-usedby:eidr_core.normalize -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `ascii_fold`, `cmp_key`, `days_between`, `nfkc`, `norm_code`, `norm_country`, `norm_lang`, `norm_name`, `norm_title`, `parse_date`, `parse_minutes`, `parse_registrant_extra`
* **De-Dupe UI**: `ascii_fold`, `cmp_key`, `norm_code`, `norm_country`, `norm_lang`, `norm_name`, `norm_title`, `parse_date`, `parse_minutes`, `parse_registrant_extra`
* **eidr-tvmaze**: `norm_title`
* **eidr-wikidata**: `norm_title`, `sanitize_field`
* **LanguageTool**: `norm_title`, `romanization_key`, `title_numbers`
* **MCP**: `sanitize_field`
* **python-tools**: (vendors the module, pin `5daffa7`)
<!-- /dict-usedby -->

**Specs.** `specs/unified-scoring.md` names this module, with the normalized-record spec, as layer L1 (normalisation) of the one scoring engine. `specs/normalized-record.md` section 3.x defines "casefold" as Unicode `str.casefold()`, which `cmp_key` and the title and name normalisers use.

### `ascii_fold`

<!-- dict:eidr_core.normalize.ascii_fold -->
```python
def ascii_fold(s: str | None) -> str | None
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `str \| None` | required | Text to fold. `None`, `''` and any other falsy value are returned unchanged. A non-string such as an `int` raises `TypeError`. |

**Returns** `str | None` -- The folded text, case preserved; not lower-cased and not whitespace-normalised. A falsy input comes back as itself; `None` returns `None` (typed by overloads since 0.68.0).
<!-- /dict -->

**Does.** Folds Latin diacritics and ligatures to ASCII so they do not count as differences. It maps a fixed ligature table (æ -> ae, ß -> ss, ø -> o), applies NFKD, then drops every combining mark (é -> e). Because combining marks are dropped in every script, some non-Latin letters change too (Cyrillic й -> и, Japanese が -> か) (the docstring said non-Latin scripts were left intact until 0.68.0). NFKD also folds compatibility forms (full-width `Ａ` -> `A`, `²` -> `2`). Since 0.89.0 it is faster (one translate-table pass and exact ASCII fast paths); the output is identical.

### `cmp_key`

<!-- dict:eidr_core.normalize.cmp_key -->
```python
def cmp_key(s: str) -> str
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `str` | required | Text to key. A falsy value returns `''`. A non-string such as an `int` raises `TypeError`. |

**Returns** `str` -- The key: ASCII-folded, Unicode-casefolded, with every non-word character and every underscore removed, spaces included (`'The Matrix: Reloaded!'` -> `'thematrixreloaded'`).
<!-- /dict -->

**Does.** Builds the canonical comparison key; equal keys are treated as a match. It does not strip articles, fold numerals or apply aliases, so use `norm_title` or `norm_name` when those matter. The case folding is Unicode `casefold()`, matching the XML-to-JSON converter.

### `days_between`

<!-- dict:eidr_core.normalize.days_between -->
```python
def days_between(a_ymd: tuple[int, int, int], b_ymd: tuple[int, int, int]) -> int
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a_ymd` | `tuple[int, int, int]` | required | A `(year, month, day)` tuple of ints, as in the second item `parse_date` returns. |
| `b_ymd` | `tuple[int, int, int]` | required | The other `(year, month, day)` tuple. Order does not matter. |

**Returns** `int` -- The absolute difference in days.
<!-- /dict -->

**Does.** Returns the absolute number of days between two `(year, month, day)` tuples. Raises `TypeError` if either is `None`, and `ValueError` for an impossible date. `parse_date` never hands one back since 0.68.0 (it validated only the slash forms before), so its tuples are safe.

### `nfkc`

<!-- dict:eidr_core.normalize.nfkc -->
```python
def nfkc(s: str | None) -> str | None
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `str \| None` | required | Text. `None` and `''` are returned unchanged; any other non-`str` value is converted with `str()` first (numeric titles and episode numbers arrive as `int`). |

**Returns** `str | None` -- The NFKC-normalised string, or the input itself when it is `None` or `''` (typed by overloads since 0.68.0: `str` in, `str` out).
<!-- /dict -->

**Does.** Applies Unicode NFKC normalisation, folding compatibility forms such as full-width letters and ligature code points. It does not fold case or strip diacritics. `norm_title`, `norm_name` and `norm_code` call it first.

### `norm_code`

<!-- dict:eidr_core.normalize.norm_code -->
```python
def norm_code(s: str) -> str
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `str` | required | A country or language code. A falsy value returns `''`. |

**Returns** `str` -- The code NFKC-normalised, stripped and casefolded (so lower-case); `''` for the wildcards `xx`, `und`, `zz`, `none` and `null` in any case.
<!-- /dict -->

**Does.** Normalises a country or language code for comparison, treating wildcard and unknown codes as absent. It applies no crosswalk and no subtag split: use `norm_country` for countries and `norm_lang` for languages.

### `norm_country`

<!-- dict:eidr_core.normalize.norm_country -->
```python
def norm_country(s: str) -> str
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `str` | required | A country code: alpha-2, alpha-4, an M49 region number, or anything else `codes.normalize_country_code` passes through. A falsy value returns `''`. |

**Returns** `str` -- The lower-case canonical code, with an obsolete alpha-2 rewritten to alpha-4 (`'SU'` -> `'suhh'`); `''` for empty input and for the wildcards, `XX` included.
<!-- /dict -->

**Does.** Normalises a country code for field comparison, adding the obsolete alpha-2 to alpha-4 crosswalk to `norm_code`. Code-set variants of one country therefore compare equal (`SU` and `SUHH`). The crosswalk is kept out of `norm_code` because that is shared with language codes, and `su` is the language Sundanese, not the USSR. For a code to store or emit, use `canon_country` / `eidr_core.codes.normalize_country_code`, which is upper-case and keeps `XX`.

### `norm_lang`

<!-- dict:eidr_core.normalize.norm_lang -->
```python
def norm_lang(s: str) -> str
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `str` | required | A language tag such as `en-US` or `zh-Hans`. A falsy value returns `''`. |

**Returns** `str` -- The primary subtag, lower-case (`'en-US'` -> `'en'`); `''` for empty input and when the primary subtag is one of the wildcards `und`, `xx`, `zz`, `none` or `null`.
<!-- /dict -->

**Does.** Reduces a language tag to its lower-case primary subtag for comparison. It splits only on `-`, so `en_US` stays `en_us`. It does not map between ISO 639 code lengths, so `eng` and `en` stay different. The wildcard test runs on the primary subtag (since 0.69.0, operator ruling 2026-10-19), so `und-Latn` and `xx-YY` return `''`. `zxx` and `mul` are real codes, not wildcards.

### `norm_name`

<!-- dict:eidr_core.normalize.norm_name -->
```python
def norm_name(s: str) -> str
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `str` | required | A personal or organisation name. A falsy value returns `''`; another non-`str` value is stringified. |

**Returns** `str` -- Lower-case, ASCII-folded tokens joined by single spaces, with `Last, First` inverted (`'Smith, John'` -> `'john smith'`).
<!-- /dict -->

**Does.** Normalises a personal or organisation name for comparison. Text with exactly one comma is read as `Last, First` and inverted when the part after the comma is non-empty. Then `&` and `+` become `and`, other punctuation becomes a space, Roman numerals i to xii and number words one to twelve become digits, and each token passes through `alias_name` (ordinals, the CT list and the T nickname list, so `bill` -> `william`). A single letter beside an ampersand, or a one-letter name, is kept verbatim (`A&E` -> `a and e`), and no article is stripped.

**Notes.** Generational suffixes fold too (`John Smith III` -> `john smith 3`). Since 0.45.0 the alias map is idempotent across its two domains, so `Jacque Brel` and `Jacques Brel` normalise alike. A missing `word_alias.csv` raises `RuntimeError` at the first call, through `alias_name` (since 0.89.0; aliasing silently switched off).

### `norm_title`

<!-- dict:eidr_core.normalize.norm_title -->
```python
def norm_title(s: str, *, strip_articles: bool = True, trailing_articles: bool = False) -> str
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `str` | required | A title. A falsy value (`0` included) returns `''`; another non-`str` value is stringified. |
| `strip_articles` | `bool` | `True` (keyword-only) | `True` drops one leading article (from a fixed English, French, Spanish, German and Italian list), but only when the title has more than one token, so a title that is only an article (`'The'`) is kept, and never when the first token is an initial beside an ampersand. `False` keeps it. |
| `trailing_articles` | `bool` | `False` (keyword-only) | `True` first moves an article written after a final comma back to the front (`Matrix, The` -> `The Matrix`), from the list the, a, an, le, la, les, l', el, los, las, lo, il, gli, i, der, die, das, den, de, het, een, ein, eine, o, os, as, um, uma; `strip_articles` then decides as usual. `False` leaves the comma form as it is (`'matrix the'`), so existing keys and golden pairs do not move. |

**Returns** `str` -- Lower-case, ASCII-folded tokens joined by single spaces (`'The Matrix'` -> `'matrix'`).
<!-- /dict -->

**Does.** Normalises a title for comparison, folding Unicode, case, punctuation, numerals and common word variants. The steps are NFKC, ASCII fold, casefold, curly quotes to `'`, `&` and `+` to `and`, other punctuation to spaces, then per token Roman numerals i to xii and number words one to twelve to digits and `alias_title` (ordinals and the CT list), so `Part II`, `Part 2` and `Part Two` agree. A letter beside an ampersand stays verbatim and is never taken for an article (`A&E Networks` -> `a and e networks`).

**Notes.** The leading article is tested on the first word as written, before numeral and alias folding (since 0.69.0, operator ruling 2026-10-19; Italian `i` and `lo` were folded to `1` and `low` first). `lo` is always an article (`Lo Hobbit` -> `hobbit`). `i` is one only when an Italian plural, an Italian cardinal or `più` follows (`I Promessi Sposi` -> `promessi sposi`), so English `I Love Lucy`, `I, Robot` and `I Spy` normalise as before (`1 love lucy`). Known misses: about 1 in 40 Italian `I ...` titles (loanwords such as `I babysitter`); `Lo and Behold` loses `lo`. Apostrophes split words (`Don't` -> `don t`, `L'Amour` -> `amour`). By default a trailing article (`Matrix, The`) is not moved back to the front; `trailing_articles=True` moves it, and then the leading-article rule above applies to the result, so `Promessi sposi, I` -> `promessi sposi` but `Robot, I` -> `1 robot` (the key of `I, Robot`) and `Huis, Het` -> `het huis` (`het` is moved but is not in the strip list, as for `Het Huis`). Only a whole final word after the last comma is moved, but any title that really ends that way is un-inverted too (`Me, Myself, I` -> `1 me myself`). A missing `word_alias.csv` raises `RuntimeError` at the first call, through `alias_title` (since 0.89.0; aliasing silently switched off).

Memoised since 0.90.0: the work is done by a private `functools.lru_cache` of 65,536 entries (`normalize._norm_title_cached`), because the comparators re-normalise the same raw titles for every title pair and every candidate. Results are unchanged: a non-`str` value is stringified before the cache (as it was before), so `1`, `1.0` and `True`, equal as cache keys, keep their own answers and an unhashable cell never raises. The cache assumes `_ARTICLES` and the alias table do not change at runtime: code that patches either (a test, say) must call `normalize._norm_title_cached.cache_clear()` before and after.

### `parse_date`

<!-- dict:eidr_core.normalize.parse_date -->
```python
def parse_date(raw: object) -> tuple[int | None, tuple[int, int, int] | None]
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `raw` | `object` | required | A date: `YYYY`, `YYYY-MM`, `YYYY-MM-DD` (anything may follow, such as a time), `M/D/YYYY` or `D/M/YYYY`. Stringified and stripped. `None` returns `(None, None)`. |

**Returns** `tuple[int | None, tuple[int, int, int] | None]` -- `(year, ymd)`: `year` an `int` or `None`, and `ymd` a `(year, month, day)` tuple of ints, or `None` when there is no day or the day cannot be read. `(None, None)` for anything unrecognised.
<!-- /dict -->

**Does.** Parses a date into a year and an optional `(year, month, day)` tuple. Slash dates are read US-style as M/D/YYYY unless the first field exceeds 12, then as D/M/YYYY, so `05/06/2007` is May 6. Every full date is validated: an impossible one (`2006-13-45`, `2006-02-30`) gives `(year, None)`, like a year-only date (since 0.68.0 for `YYYY-MM-DD`, which used to come back as given and made `days_between` raise inside `compare.cmp_release_date`). `YYYY-MM` keeps only the year, and `YYYY/MM/DD` or month names are not recognised.

### `parse_minutes`

<!-- dict:eidr_core.normalize.parse_minutes -->
```python
def parse_minutes(raw: object) -> float | None
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `raw` | `object` | required | A duration: bare minutes (`'78'`, `78`, `'1.5'`), ISO 8601 in the designator form (`'PT1H18M30.5S'`, `'P1DT2H'`, `'P2W'`) or the alternative form (`'P0000-00-00T01:18:30'`), or a timecode `M:SS`, `H:MM:SS` or `H:MM:SS:FF`. `None` or empty returns `None`. |

**Returns** `float | None` -- Minutes as a `float`, or `None` when the value cannot be parsed.
<!-- /dict -->

**Does.** Parses a duration into minutes; the whole string must match one form, else `None` (never a partial parse). ISO durations count a week as 10,080 minutes and a day as 1,440; a decimal (comma or dot) is allowed on the last component only (`PT1H18M30.5S` gives 78.508); a non-zero year or month has no fixed length and gives `None` (`P78M` is 78 months). A two-part timecode is minutes and seconds (`78:30` gives 78.5), as XML_to_JSON reads ApproximateLength; three parts are hours, minutes and seconds, minutes and seconds 0-59, fractional seconds allowed and a frame count ignored. Bare numbers must be finite and not negative. All since 0.69.0 (operator ruling 2026-10-19: handle unusual but valid forms); before, `P78M` gave 78.0, `PT1H18M30.5S` 78.0, `78:30` 4710.0, and `'nan'` a number.

### `parse_registrant_extra`

<!-- dict:eidr_core.normalize.parse_registrant_extra -->
```python
def parse_registrant_extra(raw: object) -> tuple[bool, bool]
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `raw` | `object` | required | The Registrant Extra text, for example `AL:Pro;RD:Pro;`. Stringified; a falsy value returns `(False, False)`. |

**Returns** `tuple[bool, bool]` -- `(length_estimated, date_estimated)`, two bools.
<!-- /dict -->

**Does.** Reads the length and release-date estimate flags from a Registrant Extra value. `AL:Pro` means the approximate length is estimated, `RD:Pro` means the release date is. It is a case-insensitive substring test, so the flags may appear anywhere and in any order; other tokens such as `RT:Podcast;` are ignored.

### `sanitize_field`

<!-- dict:eidr_core.normalize.sanitize_field -->
```python
def sanitize_field(s: object) -> str
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `object` | required | Any value. `None` returns `''`; anything else is converted with `str()`. |

**Returns** `str` -- The value on one line: NUL bytes removed, tab, CR, LF and every other C0 control character replaced by a space, then stripped; `''` for `None`, empty or whitespace-only input. Never `None`.
<!-- /dict -->

**Does.** Makes a text value safe to carry through a TSV file or PostgreSQL COPY stream without changing what it says. It removes NUL bytes (PostgreSQL rejects them), replaces tab, CR, LF and every other C0 control character with a space, and then strips surrounding whitespace. Apply it last, on the way out, and never compare on its output. Since 0.89.0 it is one `str.translate` pass, faster with identical output.

**Notes.** It escapes nothing: backslashes, quotes and commas pass through, so CSV quoting and COPY's own backslash escaping stay the writer's job. It does not collapse runs of spaces. Stripping runs last since 0.68.0, so a control character at either end no longer leaves a space behind (`'a\t'` gives `'a'`; it gave `'a '`). DEL (0x7F) and C1 controls (0x80 to 0x9F) pass through unchanged. EIDR MCP keeps two local copies by decision (register R6, extract-only), pinned to this one by its agreement test and changed with it in 0.68.0; new code calls this one.

### `romanization_key`

<!-- dict:eidr_core.normalize.romanization_key -->
```python
def romanization_key(folded: str) -> str
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `folded` | `str` | required | An already-folded, lower-case key, normally `norm_title`'s. It does no case or Unicode folding itself. A falsy value returns `''`. |

**Returns** `str` -- The key with romanization-scheme differences folded out and whitespace collapsed (`'toukyou monogatari'` -> `'tokyo monogatari'`).
<!-- /dict -->

**Does.** Folds romanization-scheme differences out of a key, so two transliterations of one original compare equal. It folds long vowels (`ou`, `oo`, `uu`, `aa`, `ii`, `ee` to one vowel), Hepburn vs Kunrei-shiki (`shi`/`si`, `chi`/`ti`, `tsu`/`tu`, `fu`/`hu`, `ji`/`zi`, `sha`/`sya` and the other y-glide pairs), the particle `wo` -> `o`, `mb`/`mp` -> `nb`/`np`, apostrophes dropped and hyphens read as spaces. So `Tōkyō`, `Tokyo` and `Toukyou`, and `Shichinin` and `Sitinin`, share a key. Apply it to both sides.

**Notes.** Only for comparing transliterations: on ordinary text it merges real distinctions (`you` -> `yo`, `door` -> `dor`, `chill` -> `till`), which is why it is not part of `norm_title`. The folds are Japanese-centred; they do not reconcile pinyin with Wade-Giles or other schemes.

### `title_numbers`

<!-- dict:eidr_core.normalize.title_numbers -->
```python
def title_numbers(text: str) -> list[int]
```

Defined in `src/eidr_core/normalize/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `text` | `str` | required | A `norm_title` key (recommended: single-letter numerals and the number words one to twelve are digits there) or any text. A falsy value returns `[]`. |

**Returns** `list[int]` -- Every number found, sorted ascending, duplicates kept (`'2 fast 2 furious'` -> `[2, 2]`); `[]` when there is none.
<!-- /dict -->

**Does.** Reads the numbers a title carries, Roman numerals past twelve included. It finds every run of digits, and every well-formed Roman numeral of two letters or more, in any case and of any size (`'treehouse of horror xxi'` -> `[21]`, `'mcmxc'` -> `[1990]`). Compare two titles' lists to treat a numeral change as a different title, which a fuzzy ratio scores as a one-letter typo. It is separate from `norm_title`, whose i-to-xii fold is unchanged (as is `compare.titles.parse_part`'s).

**Notes.** A single letter is never read (`Dial M for Murder` -> `[]`), so on raw text `Rocky V` gives `[]`; pass the key (`rocky 5`). A word that is not a well-formed numeral is not a number (`civil`, `mild`, `did`); LanguageTool's original summed any run of the letters i, v, x, l, c, d, m and read those as 153, 1449 and 999. A word that IS well formed still counts (`mix` -> 1009, Italian `di` -> 501, `li` -> 51); no language is consulted.

## `eidr_core.normalize.aliases`

<!-- dict-module:eidr_core.normalize.aliases -->
Source `src/eidr_core/normalize/aliases.py`. Public names: 2 functions, 1 constant (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Token-level word aliasing for `norm_title` and `norm_name`: it maps one word to a canonical form before string-distance comparison. The source is the third-party WordAlias list, packaged once portfolio-wide as `src/eidr_core/normalize/data/word_alias.csv`, plus the spelled ordinals `first` to `twelfth`. The list has two domains, CT (titles, company terms, international name variants) and T (personal-name nicknames), and each domain's map is resolved so that chains and cycles collapse to one representative and applying an alias twice is stable. The name map merges the two resolved maps without resolving again, so a chain that crosses domains is not followed (see `alias_name`). It moved from BMR-Review together with `normalize` on 2026-07-28. The CSV is required: a missing file raises `RuntimeError` at first use (since 0.89.0), never at import.

**Use it when.**
* You tokenise text yourself and need the same per-token canonical form `norm_title` or `norm_name` would give.
* You need the spelled-ordinal to digit map (`ORDINALS`).

**Do not use it when.**
* You have a whole title or name: call `norm_title` or `norm_name`, which tokenise, fold numerals and handle `&` and `+` around these lookups.
* Your tokens are not already lower-case: lookups are exact and case-sensitive and the list is lower-case, so `First` comes back unchanged.
* You want symbol aliases: entries whose word or target is not alphanumeric (`&`, `+`, `b.v.`) are dropped from the maps; `normalize` turns `&` and `+` into `and` itself.
* Do not copy `word_alias.csv` into your project or keep a local nickname table; propose additions to the CSV here. The one held copy is De-Dupe UI's, for its JavaScript engine spec, and it is pinned and drift-checked against this file.

**Used by.**
<!-- dict-usedby:eidr_core.normalize.aliases -->
No consumer imports it directly (scan of 2026-12-31).
<!-- /dict-usedby -->

### `alias_name`

<!-- dict:eidr_core.normalize.aliases.alias_name -->
```python
def alias_name(tok: str) -> str
```

Defined in `src/eidr_core/normalize/aliases.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `tok` | `str` | required | One token, already casefolded and free of punctuation. Matched exactly and case-sensitively. |

**Returns** `str` -- The canonical form (a digit string for a spelled ordinal), or `tok` unchanged when no map holds it.
<!-- /dict -->

**Does.** Returns the canonical form of a personal or organisation name token. It checks the ordinals, then the CT and T lists combined (T wins on a clash), so `bill` -> `william` and `y` -> `and`. The CSV is read once and cached for the process. If the file is missing, the first call raises `RuntimeError` naming it (since 0.89.0; the CSV maps were silently empty, and every token except a spelled ordinal came back unchanged). Importing the module never fails on it.

**Notes.** Since 0.45.0 the name map is CT + T resolved as one map, so it is idempotent across domains (`jacque` and `jacques` both give `jacob`). Before, a T entry whose target was itself a CT word stopped one step short. `tests/test_normalize_aliases.py` pins both maps.

### `alias_title`

<!-- dict:eidr_core.normalize.aliases.alias_title -->
```python
def alias_title(tok: str) -> str
```

Defined in `src/eidr_core/normalize/aliases.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `tok` | `str` | required | One token, already casefolded and free of punctuation. Matched exactly and case-sensitively. |

**Returns** `str` -- The canonical form (a digit string for an ordinal), or `tok` unchanged when no map holds it.
<!-- /dict -->

**Does.** Returns the canonical form of a title or company token. It checks the ordinals and the CT list only, with no nicknames, so `first` -> `1`, `10th` -> `10` and `lo` -> `low`. Caching and missing-file behaviour are the same as `alias_name`.

### `ORDINALS` (constant)

<!-- dict:eidr_core.normalize.aliases.ORDINALS -->
Defined in `src/eidr_core/normalize/aliases.py`.

**Value** `ORDINALS = { "first": "1", "second": "2", "third": "3", "fourth": "4", "fifth": "5", "sixth": "6",...` -- Spelled ordinals `first` to `twelfth` (lower-case keys) mapped to the digit strings `'1'` to `'12'`. Both alias functions check it before the CSV lists. Numeric ordinals such as `10th` come from the CT list; Roman numerals and number words are folded in `normalize`.
<!-- /dict -->

## `eidr_core.ordering`

<!-- dict-module:eidr_core.ordering -->
Source `src/eidr_core/ordering/__init__.py`. Public names: 11 functions (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Sort-key functions for the canonical order and the display order of an EIDR record's titles and Alternate IDs, and (since 0.72.0) the star export order of its Alternate IDs. They implement the ratified normalized-record spec (§3.x casefold, §4.1 titles, §4.2 Alt IDs) and the two API Shim handoff documents. Extracted on 2026-08-02 (register R2) so that XML_to_JSON's star-mode export and BMR-Review's `render_record` stop maintaining the same rules in parallel. The functions take plain values (text, class, type, domain, value), never model objects, and only the keys are casefolded: the values you emit keep their case.

**Use it when.** You sort titles or Alt IDs:
* Titles, for display or canonical serialization: `sorted(titles, key=lambda t: title_sort_key(t.text, t.title_class, t.is_resource))`.
* Alt IDs in canonical order (export, hashing, comparison): `altid_canonical_key`. For a source that already merges Type and Domain into one Kind column: `altid_collapsed_canonical_key`.
* Alt IDs for a human: drop the entries where `is_shortdoi(...)` is true, then stable-sort by `altid_display_key`.
* Alt IDs in the star schema / JSONL export: drop ShortDOI with `is_shortdoi` (operator 2026-11-17), then stable-sort by `altid_star_key` (IMDb first; operator 2026-11-12).
* Any place that needs the casefold key rule: `ck`.

**Do not use it when.** The job is one of these:
* A canonical surface (hashing, comparison) or the standard JSON and XML exports. Never use `altid_display_key`, `altid_star_key` or ShortDOI filtering there. Canonical order keeps ShortDOI and has no IMDb preference; the standard outputs keep their stored order. ShortDOI suppression is display-only. IMDb-first is a display rule and, since 0.72.0, a star-export rule; nothing else.
* Scoring or matching. Order never changes evaluation; title-class weighting belongs to `eidr_core.compare`.
* Code lists, organisations and credits (spec §3.2-3.4): not covered here.
* Do not reimplement the three-bucket title rule, the kind composite or the ShortDOI test inline. Call these functions.
* Padded input. Keys are not whitespace-stripped, so `" IMDB"` is not IMDb. Strip values first if your source may pad them.

**Used by.**
<!-- dict-usedby:eidr_core.ordering -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `is_shortdoi`
* **BMR-Review**: `altid_canonical_key`, `altid_collapsed_canonical_key`, `altid_display_key`, `altid_kind`, `is_shortdoi`, `title_bucket`, `title_sort_key`
* **python-tools**: (vendors the module, pin `5daffa7`)
* **ShortDOI**: `is_shortdoi`
* **XML_to_JSON**: `altid_star_key`, `is_shortdoi`, `title_sort_key`
<!-- /dict-usedby -->

**Specs.** `specs/normalized-record.md` (§2 canonical versus display order, §3.x casefold, §4.1 titles, §4.2 Alt IDs). `specs/title-display-order.md` and `specs/altid-display-order.md` (the API Shim handoffs, each with a worked example the implementation is tested against).

### `altid_canonical_key`

<!-- dict:eidr_core.ordering.altid_canonical_key -->
```python
def altid_canonical_key(id_type: object, domain: object, value: object) -> tuple[str, str, str]
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `id_type` | `object` | required | Alt ID Type (`IMDB`, `ISAN`, `Proprietary`, ...). None or `""` allowed; other values go through `str()`. |
| `domain` | `object` | required | Alt ID Domain. None or `""` for named types. |
| `value` | `object` | required | The identifier value. |

**Returns** `tuple[str, str, str]` -- `(casefold(type), casefold(domain), casefold(value))`: a 3-tuple of str, with the kind spread over the first two items.
<!-- /dict -->

**Does.** Returns the canonical sort key for one Alt ID: kind (Type, Domain), then value, all casefolded. IDs of the same kind sort next to each other, and ShortDOI is kept. Use it for export, hashing and comparison. Pure.

### `altid_collapsed_canonical_key`

<!-- dict:eidr_core.ordering.altid_collapsed_canonical_key -->
```python
def altid_collapsed_canonical_key(kind: object, value: object) -> tuple[str, str]
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `kind` | `object` | required | The source's single Kind column, with Type and Domain already merged (as in XML_to_JSON star mode). None allowed. |
| `value` | `object` | required | The identifier value. |

**Returns** `tuple[str, str]` -- `(casefold(kind), casefold(value))`.
<!-- /dict -->

**Does.** Returns the canonical sort key for an Alt ID whose Type and Domain arrive as one Kind string. Pure. Its keys are 2-tuples and `altid_canonical_key`'s are 3-tuples, so never mix the two in one sort.

**Notes.** On the same data its order can differ from `altid_canonical_key`'s, because that key sorts by Type first and this one by the merged Kind string.

### `altid_display_key`

<!-- dict:eidr_core.ordering.altid_display_key -->
```python
def altid_display_key(id_type: object, domain: object, value: object) -> tuple[int, str, str, str]
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `id_type` | `object` | required | Alt ID Type. Only the Type decides IMDb-first (casefold equals `imdb`), so a `Proprietary` row with domain `imdb.com` is not moved up. |
| `domain` | `object` | required | Alt ID Domain. None or `""` for named types. |
| `value` | `object` | required | The identifier value. |

**Returns** `tuple[int, str, str, str]` -- `(0 if the Type is IMDB else 1, casefold(type), casefold(domain), casefold(value))`.
<!-- /dict -->

**Does.** Returns the display sort key for one Alt ID: IMDb-typed entries first, then canonical kind and value. It does not drop ShortDOI. Filter with `is_shortdoi` first, then stable-sort with this key; display only, never for export or comparison.

### `altid_kind`

<!-- dict:eidr_core.ordering.altid_kind -->
```python
def altid_kind(id_type: object, domain: object) -> tuple[str, str]
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `id_type` | `object` | required | Alt ID Type. None counts as `""`. |
| `domain` | `object` | required | Alt ID Domain. None counts as `""`. |

**Returns** `tuple[str, str]` -- `(casefold(type), casefold(domain))`.
<!-- /dict -->

**Does.** Returns the Alt ID kind composite (casefolded Type, casefolded Domain) used for grouping and sorting. A missing half becomes `""`, so domain-only entries group under `("", domain)` and sort before named Types, as the spec intends. It is an ordering key, not a rule-6 identity Kind.

### `ck`

<!-- dict:eidr_core.ordering.ck -->
```python
def ck(s: object) -> str
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `object` | required | Any value. None becomes `""`; anything else goes through `str()`. |

**Returns** `str` -- `str(s).casefold()`, or `""` for None.
<!-- /dict -->

**Does.** Returns the casefolded sort key for a value, treating None as an empty string. This is the spec's §3.x rule: keys fold, emitted values keep their case. It does not strip whitespace or remove accents.

### `is_internal_class`

<!-- dict:eidr_core.ordering.is_internal_class -->
```python
def is_internal_class(title_class: object) -> bool
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `title_class` | `object` | required | The title's Title Class. None allowed (gives False). |

**Returns** `bool` -- True only when the class casefolds to exactly `internal`.
<!-- /dict -->

**Does.** Tests whether a Title Class is `Internal` (casefolded, exact match). No whitespace trimming, so `" Internal"` gives False. An Internal title goes to bucket 2 unless it is the ResourceName.

### `is_shortdoi`

<!-- dict:eidr_core.ordering.is_shortdoi -->
```python
def is_shortdoi(id_type: object, domain: object) -> bool
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `id_type` | `object` | required | Alt ID Type. None allowed. |
| `domain` | `object` | required | Alt ID Domain. None allowed. Read only when `id_type` is empty or None (since 0.94.0). |

**Returns** `bool` -- True when the Type, stripped and casefolded, is exactly `shortdoi`; with no Type, when the Domain is.
<!-- /dict -->

**Does.** Tests whether an Alt ID is a ShortDOI, by its Type, or by its Domain when it has no Type (stripped and casefolded since 0.47.0, exact match). Use it in the three places ShortDOI is left out: display, evaluation, and the star export (operator ruling 2026-11-17; `normalized-record.md` §4.2 v1.3). Do not use it to filter anything else: the canonical form and the standard JSON and XML outputs keep ShortDOI.

**Notes.** Since 0.94.0 (`normalized-record.md` §4.2 v1.4) the Domain is not consulted when there is a Type: a Proprietary ID with Domain `ShortDOI` is an ordinary Proprietary ID, so `compare.cmp_alt_ids` counts it, the item states show it, and `bmr_map.row_from_blocks` puts it in an Alt ID column. Until 0.93.0 such an entry was treated as a ShortDOI. Operator ruling 2026-12-02 (ruling 4): the Proprietary+domain form is converted to the ShortDOI type; ShortDOI measured production on 2026-12-03 and found no record with a ShortDOI domain in any spelling, so the old test could only misclassify a real Proprietary ID. A Type-less entry is still read by its Domain: that is the BMR sheet shape (`bmr_map.record_from_row`), whose Domain column carries the type for every schema type, and where `bmr_map.record_to_xml` turns Domain `ShortDOI` into the ShortDOI type. Pass the Type when you have one.

### `title_bucket`

<!-- dict:eidr_core.ordering.title_bucket -->
```python
def title_bucket(title_class: object, *, is_resource: bool = False) -> int
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `title_class` | `object` | required | The title's Title Class. None allowed. |
| `is_resource` | `bool` | `False` (keyword-only) | True when the title is structurally the ResourceName (`md:ResourceName`). It outranks every class, `Internal` included. |

**Returns** `int` -- 0 for the ResourceName, 1 for a non-Internal alternate, 2 for an Internal alternate.
<!-- /dict -->

**Does.** Returns the three-bucket rank of a title: ResourceName, then non-Internal alternates, then Internal alternates. Only the structural `is_resource` flag puts a title in bucket 0 (since 0.69.0, operator ruling 2026-10-19: a Title Class never places a title, except Internal); a Release-class alternate is an ordinary alternate. `Internal` sends an alternate to bucket 2 and never demotes the ResourceName. Class `transliterated` has no ordering effect, by the operator's confirmation of 2026-10-19 (only Internal is special; the language tool creates transliterated titles when none exists). Pure.

### `title_sort_key`

<!-- dict:eidr_core.ordering.title_sort_key -->
```python
def title_sort_key(text: object, title_class: object = None, *, is_resource: bool = False) -> tuple[int, str]
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `text` | `object` | required | The title text. None counts as `""`. |
| `title_class` | `object` | `None` | The title's Title Class, or None for no class. |
| `is_resource` | `bool` | `False` (keyword-only) | True when the title is structurally the ResourceName. Puts it first whatever its class. |

**Returns** `tuple[int, str]` -- `(bucket, casefold(text))`, where bucket is `title_bucket(title_class, is_resource=is_resource)`.
<!-- /dict -->

**Does.** Returns the full title sort key: the three-bucket rank, then the casefolded text. Use it with a stable sort (`sorted`, `list.sort`) so that equal keys keep their input order. The same key serves display and canonical serialization of titles.

### `altid_star_key`

<!-- dict:eidr_core.ordering.altid_star_key -->
```python
def altid_star_key(id_type: object, kind: object, value: object) -> tuple[int, str, str]
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `id_type` | `object` | required | The entry's Type as it was before Type and Domain were collapsed into Kind. Decides IMDb only. |
| `kind` | `object` | required | The collapsed Kind string (the star shape's Domain, else Type). |
| `value` | `object` | required | The Alt ID value. |

**Returns** `tuple[int, str, str]` -- `(0 or 1, casefold(kind), casefold(value))`; 0 for IMDb.
<!-- /dict -->

**Does.** Returns the star export order for Alt IDs (operator ruling 2026-11-12; `normalized-record.md` §4.2 v1.2): IMDb entries first, then by Kind, then by value. It filters nothing. The star export leaves ShortDOI out (operator ruling 2026-11-17; §4.2 v1.3), so drop those entries first with `is_shortdoi` on the Type (since 0.94.0 the Domain counts only when there is no Type), before Type and Domain collapse into Kind, then sort the rest by this key. The IMDb test is `is_imdb` on the Type, which the collapse loses, so pass the Type separately: a Proprietary entry with Domain `imdb.com` does not lead. Use it with a stable sort. Pure. New in 0.72.0.

### `is_imdb`

<!-- dict:eidr_core.ordering.is_imdb -->
```python
def is_imdb(id_type: object) -> bool
```

Defined in `src/eidr_core/ordering/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `id_type` | `object` | required | The Alt ID's Type. The Domain is not consulted. |

**Returns** `bool` -- True when the casefolded Type equals `imdb`.
<!-- /dict -->

**Does.** The one IMDb test behind both IMDb-first orders, `altid_display_key` and `altid_star_key`. Not whitespace-stripped, so `" IMDB"` is not IMDb (unlike `is_shortdoi`, which strips). A Proprietary entry with Domain `imdb.com` is not IMDb. Pure. New in 0.72.0.

## `eidr_core.registry`

<!-- dict-module:eidr_core.registry -->
Source `src/eidr_core/registry/__init__.py`. Public names: 8 functions, 5 classes, 3 constants (declared by `__all__`). Some are defined in, and also importable from: `src/eidr_core/registry/operation_status.py`, `src/eidr_core/registry/waiting.py`, `src/eidr_core/registry_children.py`, `src/eidr_core/registry_fault.py`.
<!-- /dict-module -->

**Purpose.** The one place the portfolio builds an EIDR Python SDK `Client` (package `eidr`, from PyPI) for live registry calls. Credential precedence, target selection (sandbox2 by default; production only by explicit choice) and the superparty gate live here (TLS trust is the SDK's `trust="auto"` default since 0.96.0, which the `registry` extra makes system trust by installing `eidr[trust]`), so there is one import path to audit for registry writes. It also re-exports `operation_status`, the parse that tells a rejected write from a pending one when the SDK's own token status cannot. Extracted from eidr-wikidata `eidr/registry_client.py` (2026-08-05, register R5); the SDK is imported lazily (extra `eidr-core[registry]`), and the operation-status half is stdlib only. Since 0.94.0 it also holds the verdict poller `await_operation_statuses` and the Ctrl-C handler `Stopper` (FCR sdoiA-03, sdoiA-02(b); ruled into this module, not `eidr_core.scripts`, which is the writing-systems detector), both stdlib only.

**Use it when.**
* A program reads from or writes to the live EIDR registry: `with get_registry_client(...) as client:`.
* You hold a `.secrets.json`-shaped dict and need SDK `Credentials`: `build_registry_credentials`.
* After a write you need the registry's actual verdict: `token_operation_status(token)` for a live SDK token, or `parse_operation_status` / `parse_operation_statuses` over a raw status-lookup body.
* You submitted many writes and wait for their verdicts until a deadline: `await_operation_statuses(tokens, timeout=..., stopped=stopper.stopped)`.
* A long run should stop cleanly on Ctrl-C (first press) and abort on the second: `with Stopper() as stopper:`. Stopper and the poller need no SDK.

**Do not use it when.**
* You read EIDR records in bulk: the local PostgreSQL mirror is the read path, not the live registry.
* Do not construct `eidr.Client(...)` or `eidr.Credentials(...)` yourself; call `get_registry_client` and `build_registry_credentials`, or you lose the sandbox2 default, the argument checks, case-insensitive keys and whitespace stripping.
* Do not judge a write by `token.operation_result()` or `last_response.status_code` alone: as of SDK v1.1.1 a rejected write still reports as pending there. Use `token_operation_status`.
* Do not read `None` from the verdict functions as failure or as success: it means no verdict yet.
* Do not write your own loop that polls tokens until a deadline: `await_operation_statuses` is that loop, with the portfolio's schedule, a breaker and a stop. ShortDOI and LanguageTool may adopt it (optional, 0.94.0).
* Do not install your own SIGINT handler for "stop after this record": use `Stopper`, which also restores the previous handler.
* EIDR MCP is exempt until the SDK grows mirror-ingest surfaces.

**Used by.**
<!-- dict-usedby:eidr_core.registry -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `get_registry_client`
* **BMR-Review**: `build_registry_credentials`, `get_registry_client`, (the module)
* **eidr-dq**: `build_registry_credentials`, `get_registry_client`
* **eidr-imdb**: `get_registry_client`
* **eidr-wikidata**: `build_registry_credentials`, `CODE_SUCCESS`, `DEFAULT_REGISTRY`, `get_registry_client`, `is_registry_fault`, `OperationStatus`, `parse_operation_status`, `parse_operation_statuses`, `token_operation_status`
* **LanguageTool**: `get_registry_client`, `is_registry_fault`, `OperationStatus`, `parse_operation_status`, `token_operation_status`
* **ShortDOI**: `get_registry_client`, `is_registry_fault`, `OperationStatus`, `token_operation_status`
<!-- /dict-usedby -->

### `build_registry_credentials`

<!-- dict:eidr_core.registry.build_registry_credentials -->
```python
def build_registry_credentials(secrets: Mapping[str, Any] | None = None) -> _SDKCredentials
```

Defined in `src/eidr_core/registry/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `secrets` | `Mapping[str, Any] \| None` | `None` | A loaded secrets dict (what `load_secrets` or `load_local` returns). Credentials come from its `registry` section, else its `eidr_registry` section, else `USER_ID` / `PARTY_ID` / `PASSWORD` at the top level. The section names `registry` and `eidr_registry` must be lower-case exactly; the keys inside a section, and the top-level keys, match case-insensitively. None, or none of those present: the SDK's `Credentials.load()` is used instead. |

**Returns** `_SDKCredentials` -- An SDK `eidr.Credentials` (`_SDKCredentials` is a type-checking alias for it). Built from the dict: `user_id`, `party_id` and `password` stripped of surrounding whitespace, and `base_url` from the section when present, else None. From the fallback: whatever `Credentials.load()` returns.
<!-- /dict -->

**Does.** Builds SDK `Credentials` from a project secrets dict, falling back to the SDK's own credential discovery. A section that is present but lacks `user_id`, `party_id` or `password` raises `KeyError`; an empty section counts as absent. Without the SDK installed it raises `ImportError`, even when `secrets` is None. The fallback `Credentials.load()` (environment variables, EIDR XML config, `~/.eidr/secrets.json` or `./.secrets.json`, AWS) raises `EIDRCredentialsNotFoundError` when nothing resolves and, in SDK 1.3.0, `EIDRCredentialAmbiguityError` when more than one source does.

**Notes.** The `registry` key must hold a mapping: anything else (a target name, for example) raises `TypeError` (since 0.68.0; it was `AttributeError`). A required field that is absent, `null` or blank raises `KeyError` naming it (since 0.68.0; a `null` used to reach the registry as the string `"None"`). `EIDRCredentialAmbiguityError` comes from the SDK fallback when more than one source resolves. A section spelled in any other case (`Registry`) is not recognised: the top-level keys are tried, then the SDK fallback. Since 0.90.0 `secrets` is typed `Mapping[str, Any] | None` (bare `dict` before), so a read-only mapping type-checks; annotation only, no runtime change.

### `get_registry_client`

<!-- dict:eidr_core.registry.get_registry_client -->
```python
def get_registry_client(*, registry: str | Any = DEFAULT_REGISTRY, credentials: _SDKCredentials | None = None, secrets: Mapping[str, Any] | None = None, transport_config: Any | None = None, tracing: Any | None = None, enforce_superparty_gate: bool = True, writable: bool | None = None, trust: Literal["auto", "certifi", "system"] | None = "auto") -> _SDKClient
```

Defined in `src/eidr_core/registry/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `registry` | `str \| Any` | `DEFAULT_REGISTRY` (keyword-only) | Target: a name (`sandbox2`, `sandbox1`, `production`, or another name the SDK accepts such as `sb2`, `prod`, `resolve`; any case), an `http://` or `https://` URL, or a ready SDK `Registry` (passed through). An unknown name raises `KeyError` from the SDK. |
| `credentials` | `_SDKCredentials \| None` | `None` (keyword-only) | Pre-built SDK `Credentials`. None: built from `secrets` by `build_registry_credentials`. |
| `secrets` | `Mapping[str, Any] \| None` | `None` (keyword-only) | Loaded secrets dict, used only when `credentials` is None. None: the SDK's `Credentials.load()` discovery. |
| `transport_config` | `Any \| None` | `None` (keyword-only) | SDK `TransportConfig` (timeouts, retries, TLS). Passed through untouched, so `trust` is then yours to set on it. None: one is built from `trust`. |
| `tracing` | `Any \| None` | `None` (keyword-only) | SDK `TraceSink`, or True for the SDK's default file sink, to capture request/response diagnostics. None: off. |
| `enforce_superparty_gate` | `bool` | `True` (keyword-only) | Keep the SDK's gate that refuses Party-administration calls (create, modify, delete party and similar) unless the credential's party is the superparty. Disable only after verifying the party-write policy with the registry operator. |
| `writable` | `bool \| None` | `None` (keyword-only) | Assert whether a URL target may be written: the factory builds a `CUSTOM` SDK `Registry` with this flag, which the SDK enforces. Only valid when `registry` is a URL string; with a name or a `Registry` it raises `ValueError`. None: no assertion. |
| `trust` | `Literal["auto", "certifi", "system"] \| None` | `"auto"` (keyword-only) | TLS trust when the factory builds the transport. `auto` (default since 0.96.0; `system` before): the SDK's own default, which is the OS trust store when truststore is installed (the `registry` extra installs it through `eidr[trust]`) and certifi otherwise; without truststore the factory logs one WARNING per process. `system` (the OS store, needed behind TLS inspection such as antivirus) and `certifi` are passed to `TransportConfig(trust=...)`. None: the SDK default, with no warning. Another value raises `ValueError`. With your own `transport_config` only `auto` or None is accepted: `system` or `certifi` beside it raises `ValueError` (since 0.96.0; it was ignored), so set trust on the config instead. |

**Returns** `_SDKClient` -- A configured SDK `eidr.Client` (`_SDKClient` is a type-checking alias for it). Use it as a context manager (`with get_registry_client() as client:`) so its HTTP transport is closed.
<!-- /dict -->

**Does.** Builds the configured SDK `Client` that every portfolio program must use for live registry calls. Defaults are sandbox2 and the SDK's `trust="auto"`, which is OS-store TLS trust wherever the `registry` extra was installed; production must be named explicitly. `writable=` with a non-URL target, an unknown `trust`, and `trust="system"` or `"certifi"` beside a `transport_config` raise `ValueError` before the SDK is imported; a missing SDK raises `ImportError`, and credential errors come from `build_registry_credentials`. Credentials are always resolved, so this factory never builds an anonymous client. Under the default it logs one WARNING per process (logger `eidr_core.registry`) when truststore is missing, because `auto` then verifies against certifi, which fails behind TLS inspection.

**Notes.** Since 0.96.0 trust policy belongs to the SDK (operator ruling 2026-12-02: "Consolidate the truststore in the SDK"). The default moved from `"system"` to `"auto"`, the factory no longer feature-detects `TransportConfig(trust=)` (the extra's floor is eidr 1.4.0), and the WARNING about a caller's config on certifi is gone: since SDK 1.4.0 a config defaults to `auto`, so certifi on one is always the caller's explicit choice. Through the `registry` extra the effective trust is unchanged (system, by the platform verifier). Only an install without truststore moves: from the OS store through the standard library to certifi, with the warning naming the fix (install `eidr-core[registry]` or `eidr[trust]`, or pass `trust="system"`). For your program's OTHER HTTPS (requests, urllib, Google clients) use the SDK's `eidr.trust.inject()` at start-up or `eidr.trust.ssl_context()` where a client takes a context; do not call truststore directly. Since 0.90.0 `secrets` is typed `Mapping[str, Any] | None` (bare `dict` before), so a read-only mapping type-checks; annotation only, no runtime change.

### `parse_operation_status`

<!-- dict:eidr_core.registry.parse_operation_status -->
```python
def parse_operation_status(raw_body: str | bytes | None, token: str = "") -> OperationStatus | None
```

Defined in `src/eidr_core/registry/operation_status.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `raw_body` | `str \| bytes \| None` | required | Raw XML of a registry status-lookup response (for example `token.last_response.raw_body`). Bytes are decoded as UTF-8 with bad bytes replaced. None or empty: the result is None. |
| `token` | `str` | `""` | Token value to attach when the matched block has no `<Token>`; a token found in the body always wins. It does NOT select which block is returned. |

**Returns** `OperationStatus | None` -- The first non-pending verdict in the body, or None when there is none. None means "still pending": never read it as success or failure.
<!-- /dict -->

**Does.** Extracts the registry's verdict on one write from a status-lookup body; None means no verdict yet. Only text from an `<OperationStatus>` tag onward is read, so the envelope's own success status, which comes first, can never be mistaken for the write's, and a block with code 2 or type `pending` (any case) is skipped. Parsing is a regex over the raw text: the tags must appear literally (no namespace prefix, no attributes), and `Type` and `Details` text come back decoded (`&amp;` becomes `&`, numeric references too; since 0.89.0, when `&amp;` stayed `&amp;`), while `Token` is kept raw. For a paged batch body use `parse_operation_statuses`; this returns only the first verdict.

**Notes.** The match stops at a block boundary (since 0.68.0): a block with no `<Code>`/`<Type>` pair of its own yields no verdict. Before, it took the NEXT block's verdict under its own token, and that block was dropped. A `<Token>` is captured only when it directly follows `<OperationStatus>`. The same applies to `parse_operation_statuses`.

### `parse_operation_statuses`

<!-- dict:eidr_core.registry.parse_operation_statuses -->
```python
def parse_operation_statuses(raw_body: str | bytes | None) -> list[OperationStatus]
```

Defined in `src/eidr_core/registry/operation_status.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `raw_body` | `str \| bytes \| None` | required | Raw XML of a registry status-lookup response. Bytes are decoded as UTF-8 with bad bytes replaced. None or empty: the result is an empty list. |

**Returns** `list[OperationStatus]` -- Every non-pending verdict in document order; empty when none has been reached. A token missing from the list is still in flight.
<!-- /dict -->

**Does.** Extracts every operation verdict from a paged status-lookup body, skipping blocks that still say pending. One lookup page can carry a verdict per operation (the envelope's `PageSize`, default 25), so batch writers must read them all, not just the first. Parsing rules are those of `parse_operation_status`; a block without `<Token>` gives an empty `token`.

### `token_operation_status`

<!-- dict:eidr_core.registry.token_operation_status -->
```python
def token_operation_status(token: Any) -> OperationStatus | None
```

Defined in `src/eidr_core/registry/operation_status.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `token` | `Any` | required | A live SDK `Token` returned by a write (for example `client.modify(record, immediate=False)`). The function calls `token.poll()`, then reads `token.last_response.raw_body` and `token.value`. |

**Returns** `OperationStatus | None` -- The registry's verdict, or None when there is no verdict yet or the poll failed. Treat None as "ask again later".
<!-- /dict -->

**Does.** Polls a live SDK write token and returns the registry's real verdict, or None when there is none yet. `token.poll()` makes a registry request, and any exception from it is swallowed, because this runs on the error path of write loops and must never end a run. If the poll fails, whatever `token.last_response` already holds is still parsed, so the verdict may come from an earlier response. Use it instead of `token.operation_result()`, which as of SDK v1.1.1 reports a rejected write as pending.

### `OperationStatus` (class)

<!-- dict:eidr_core.registry.OperationStatus -->
```python
@dataclass(frozen=True)
class OperationStatus
```

Defined in `src/eidr_core/registry/operation_status.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `code` | `int` | required | Registry status code. `CODE_SUCCESS` (0) is the only success; anything else is a rejection (for example 4, validation error). Never 2 when produced by the parse functions. |
| `type` | `str` | required | Registry status type text, stripped (for example `success`, `validation error`). |
| `details` | `str` | required | Registry `Details` text, stripped; empty when the registry omitted it. |
| `token` | `str` | `""` | Operation token from the block, or the one the caller supplied; empty if neither. |

| Method | Signature | Purpose |
|---|---|---|
| `is_success` | `def is_success() -> bool` (property) | True when `code` is 0. |
| `is_failure` | `def is_failure() -> bool` (property) | True when `code` is not 0: the write was not applied. It covers a fault in the record AND a fault in the registry; use the two properties below to tell them apart. Safe only because an instance never means pending; with `OperationStatus \| None`, branch on None first. |
| `is_registry_fault` | `def is_registry_fault() -> bool` (property) | True when the failure is the registry's own fault (`5 / other error / ...SystemException: system error`, or the read-only error): nothing is wrong with the record, try the same write again later. New in 0.105.0. |
| `is_record_fault` | `def is_record_fault() -> bool` (property) | `is_failure and not is_registry_fault`: the registry rejected the record and a person has to look. This, not `is_failure`, is the test for a Help Desk report. New in 0.105.0. |
<!-- /dict -->

**Does.** Holds the registry's reached verdict on one submitted write: code, type, details and token. It is a frozen dataclass (immutable and hashable), and `str()` gives `code=4 type=validation error details=...`, leaving out details when empty. `type` and `details` are decoded text: XML character references are resolved (`&amp;` becomes `&`, numeric references such as `&#38;` too; since 0.89.0), while `token` is kept as sent. There is deliberately no `is_pending`: "no verdict yet" is None from the parse functions, never an instance, so do not build one with code 2 yourself.

### `CODE_PENDING` (constant)

<!-- dict:eidr_core.registry.CODE_PENDING -->
Defined in `src/eidr_core/registry/operation_status.py`.

**Value** `CODE_PENDING = 2` -- The registry's in-block "still processing" code (observed 2026-10-01 on sandbox1 as Code 2 / Type pending). Not a verdict: the parse functions skip any block with this code or with type "pending", so it never appears in an `OperationStatus` they return.
<!-- /dict -->

### `CODE_SUCCESS` (constant)

<!-- dict:eidr_core.registry.CODE_SUCCESS -->
Defined in `src/eidr_core/registry/operation_status.py`.

**Value** `CODE_SUCCESS = 0` -- The registry's only success code. Any other code in an `OperationStatus` is a rejection with a reason; there is no partially-applied verdict.
<!-- /dict -->

### `DEFAULT_REGISTRY` (constant)

<!-- dict:eidr_core.registry.DEFAULT_REGISTRY -->
Defined in `src/eidr_core/registry/__init__.py`.

**Value** `DEFAULT_REGISTRY = "sandbox2"` -- Default `registry` for `get_registry_client`: Sandbox 2, which mirrors the production schema and is safe to write to. Production is never a default; pass `registry="production"` explicitly.
<!-- /dict -->

### `await_operation_statuses`

<!-- dict:eidr_core.registry.await_operation_statuses -->
```python
def await_operation_statuses(tokens: Sequence[Any], *, timeout: float, interval: float = 2.0, backoff: float = 1.5, max_interval: float = 30.0, max_failures_in_a_row: int = 10, stopped: Callable[[], bool] | None = None, on_poll: Callable[[int, OperationStatus | None], None] | None = None, fatal: Callable[[Exception], bool] | None = None, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep) -> AwaitedStatuses
```

Defined in `src/eidr_core/registry/waiting.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `tokens` | `Sequence[Any]` | required | The submitted writes' tokens: live SDK `Token`s, or anything with `poll()`, `last_response.raw_body` and `value`. Read by position; a token need not be hashable (the SDK's is not). |
| `timeout` | `float` | required (keyword-only) | Seconds from the call to the deadline. Nothing is polled at or after it; `0` polls nothing. |
| `interval` | `float` | `2.0` (keyword-only) | Seconds to wait after the first pass. |
| `backoff` | `float` | `1.5` (keyword-only) | Each later wait is this many times the one before. |
| `max_interval` | `float` | `30.0` (keyword-only) | The longest wait between passes. A wait never runs past the deadline. |
| `max_failures_in_a_row` | `int` | `10` (keyword-only) | Polls that raise, in a row across all tokens, that end the wait (`ended="failures"`). A poll that returns resets the count. ShortDOI's breaker value. |
| `stopped` | `Callable[[], bool] \| None` | `None` (keyword-only) | Asked before every poll and during every wait; true ends the wait (`ended="stopped"`). `Stopper().stopped` is the usual one. None: never stops early. |
| `on_poll` | `Callable[[int, OperationStatus \| None], None] \| None` | `None` (keyword-only) | Called after every poll that returned, with the token's index and its status (None while it has no verdict). Not called for a poll that raised. |
| `fatal` | `Callable[[Exception], bool] \| None` | `None` (keyword-only) | Which poll exceptions end the wait at once (`ended="fatal"`). None: the SDK's `EIDRAuthenticationError` (recognised by class name, so no SDK import); every other exception counts toward `max_failures_in_a_row`. |
| `clock` | `Callable[[], float]` | `time.monotonic` (keyword-only) | The clock the deadline is kept on; for tests. |
| `sleep` | `Callable[[float], None]` | `time.sleep` (keyword-only) | How the wait sleeps (in half-second slices, so `stopped` is heard); for tests. |

**Returns** `AwaitedStatuses` -- the statuses, index-aligned with `tokens`, and why the wait ended.
<!-- /dict -->

**Does.** Polls every token still without a verdict, in order, pass after pass, until each has one, the deadline passes, `stopped()` is true, the breaker trips, or a fatal error is raised. A token is read exactly as `token_operation_status` reads it (one shared body): `None` is no verdict yet, including the registry's in-band pending block (code 2). The deadline and `stopped()` are checked before every poll, not once per pass, since a pass over hundreds of tokens is hundreds of registry calls. Unlike `token_operation_status`, a poll that raises is not hidden: it is counted, and classified by `fatal`. `KeyboardInterrupt` is never caught, so a Stopper's second Ctrl-C aborts. New in 0.94.0 (FCR sdoiA-03, ruled 2026-12-04).

**Notes.** Extracted from the loop ShortDOI (`shortdoi.verify_tokens`) and LanguageTool (`Runner._verify`) each wrote, with their schedule (2 s, x1.5, at most 30 s) and ShortDOI's breaker (10). Both may adopt it, optionally and in their own cycle: map `ended` to their texts (`"stopped"`: "the wait for verdicts was stopped (Ctrl-C)"; `"timeout"`: "no registry verdict before the verify timeout") and each status to their outcomes. A transport error is not fatal by default: it counts toward the breaker, as ShortDOI's record loop does (operator, 2026-12-03, so one dropped connection does not end a long wait); pass `fatal` to stop on it. ShortDOI's rule that a Ctrl-C pressed before the wait does not skip the verdicts is the caller's: pass a `stopped` that ignores a press made earlier. Tokens that were never polled because the wait ended early stay `None`.

### `AwaitedStatuses` (class)

<!-- dict:eidr_core.registry.AwaitedStatuses -->
```python
class AwaitedStatuses(NamedTuple)
```

Defined in `src/eidr_core/registry/waiting.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `statuses` | `list[OperationStatus \| None]` | required | One entry per token, in the order given: its verdict, or None when it had none when the wait ended. |
| `ended` | `str` | required | `"verdicts"` (every token has one), `"timeout"`, `"stopped"`, `"failures"` (the breaker) or `"fatal"`. |
| `error` | `Exception \| None` | required | The exception that ended the wait for `"failures"` (the last one) and `"fatal"`; None otherwise. |
<!-- /dict -->

**Does.** The result of `await_operation_statuses`: a NamedTuple, so it unpacks as `statuses, ended, error`. New in 0.94.0.

### `Stopper` (class)

<!-- dict:eidr_core.registry.Stopper -->
```python
class Stopper
```

Defined in `src/eidr_core/registry/waiting.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(message: str \| None = None) -> None` | `message` is the warning the first Ctrl-C logs; None gives the text both earlier copies logged, `Stopping after the current record (Ctrl-C again to abort now)`. Installs nothing yet. |
| `install` | `def install() -> Stopper` | Installs the handler now and returns the Stopper, for a program that calls `restore()` in a `finally` instead of using `with`. A second call does nothing more. |
| `restore` | `def restore() -> None` | Puts back the SIGINT handler that was there before `with`. A second call, or a call before `with`, does nothing. |
| `stopped` | `def stopped() -> bool` | True once Ctrl-C has been pressed: pass `stopped=stopper.stopped` to `await_operation_statuses`. |
<!-- /dict -->

**Does.** Ctrl-C for a long run: `with Stopper() as stopper:` installs a SIGINT handler and puts the previous one back on exit. The first press logs `message` as a warning (logger `eidr_core.registry`) and sets the attribute `stop`; the second raises `KeyboardInterrupt` from the handler. `message` may be changed during the run (ShortDOI logs one text while records are processed and another while it waits for verdicts). Must be entered in the main thread, as `signal.signal` requires (`ValueError` otherwise). New in 0.94.0 (FCR sdoiA-02(b), ruled 2026-12-04).

**Notes.** It replaces the class ShortDOI (`shortdoi.Stopper`) and LanguageTool (`runner.Stopper`) each carried. Neither copy restored the previous handler when installed by the constructor (ShortDOI added `restore()` since), so after one run inside pytest a Ctrl-C logged a message instead of stopping the session. A program that installs it in one place and calls `restore()` in a `finally` (ShortDOI's shape) uses `stopper = Stopper().install()`.

### `is_registry_fault`

<!-- dict:eidr_core.registry.is_registry_fault -->
```python
def is_registry_fault(answer: Any) -> bool
```

Defined in `src/eidr_core/registry_fault.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `answer` | `Any` | required | An `OperationStatus`, or an exception the SDK raised from a write call: anything with `code`, `type` and `details` attributes. `code` may be an int or a numeric string. |

**Returns** `bool` -- True for the registry's own fault. False for success, a record fault, an answer not recognised, and an object without a usable `code`.
<!-- /dict -->

**Does.** Separates "the registry could not take a sound write" from "the registry rejected the record". Two forms count, both captured from production and both seen to clear on a later try of the same write: code 2 with a type naming read-only (`registry in read-only error`, so far only raised by the modify call, with no token), and code 5, type `other error`, with details naming `SystemException` or `system error` (always a verdict on a token; the production outage of 2026-12-14). New in 0.105.0.

**Use it** before deciding what a failed write means: a registry fault goes on a retry list, a record fault goes to a person. On a verdict use the `OperationStatus.is_registry_fault` property; in an `except` around a write call use this function on the exception. Both read the same three fields, so they cannot disagree.

**It does not** say how soon to try again or how often; a consumer keeps its own limit. A run should stop on a streak of these: each further write is a wasted request to a registry already in trouble (eidr-wikidata, 2026-12-14: 48 in 80 seconds, with 13,401 records still to go). It does not look at HTTP status or transport errors; those never reach a verdict.

**Vendoring.** The function is defined in the top-level module `eidr_core.registry_fault` (0.106.0), which has no import but the standard library. A consumer that vendors lists `registry_fault` and imports it from its own vendored package; everyone else imports it from `eidr_core.registry`.

**Notes.** The test is narrow on purpose. Code 5 `other error` is the registry's catch-all, so only the system-error details count, and an unrecognised answer stays a record fault so that it is shown to a person, not retried for ever. Tell eidr-core when a new registry-side answer turns up; it is added here, not matched locally.

### `read_children`

<!-- dict:eidr_core.registry.read_children -->
```python
def read_children(client: _SDKClient, eidr_id: str) -> list[Child]
```

Defined in `src/eidr_core/registry_children.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `client` | `_SDKClient` | required | From `get_registry_client`. |
| `eidr_id` | `str` | required | The parent's EIDR ID. |

**Returns** `list[Child]` -- every child the registry lists, whatever its kind and status; empty only when it says there are none.
<!-- /dict -->

**Does.** Reads a record's children live (GetChildren). Raises `RegistryUnreadable` when there is no usable answer, a success that lists no child included, and lets a wrong credential or a wrong call raise as itself. Extracted from python-tools' BMRTool (R-CREATE-11). A consumer that vendors lists `registry_children` (0.136.0).

**Notes.** Made for deciding whether rows may be registered with the registry's duplicate check off, so a failure is never an empty list.

### `Child` (class)

<!-- dict:eidr_core.registry.Child -->
```python
class Child(NamedTuple)
```

Defined in `src/eidr_core/registry_children.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | Its EIDR ID. |
| `referent_type` | `str` | `""` | Its Referent Type. |
| `title` | `str` | `""` | Its title. |
| `release_date` | `str` | `""` | Its release date, as the registry writes it. |
| `status` | `str` | `""` | Its status. |
<!-- /dict -->

**Does.** One child of a record, as GetChildren lists it.

### `RegistryUnreadable` (class)

<!-- dict:eidr_core.registry.RegistryUnreadable -->
```python
class RegistryUnreadable(Exception)
```

Defined in `src/eidr_core/registry_children.py`.
<!-- /dict -->

**Does.** Raised when the registry gave no answer that can be used. It never means "there are none".

## `eidr_core.secrets_loader`

<!-- dict-module:eidr_core.secrets_loader -->
Source `src/eidr_core/secrets_loader/__init__.py`. Public names: 4 functions, 1 class (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The portfolio's single secrets loader: a local `.secrets.json` file or an AWS Secrets Manager secret, in one fixed resolution order with an AWS-to-local fallback. It replaced the variants eidr-dq, XML_to_JSON and eidr-wikidata each carried (register Phase 3 item 7, OVERLAPS row 12), keeping the best behaviour of each: a visible stderr warning on fallback, trailing-comma tolerance for the hand-edited file, and broad truthiness for the local-mode flag. boto3 is imported lazily (extra `eidr-core[aws]`), so local-only consumers do not need it.

**Use it when.**
* A program needs its secrets dict: write a thin wrapper that calls `load_secrets` with your historical environment-variable names, your default AWS secret name and a `validate` callable.
* You have an explicit file path (a `--secrets` option, for example): `load_local(path)`, or `load_secrets(path, ...)` to also run `validate`.
* You need registry credentials from the result: pass the dict to `eidr_core.registry.build_registry_credentials`.
* You read one section and need its keys present (a database, SMTP or API section): `get_section(secrets, "mirror_db", required=(...), defaults={...})` instead of checking keys by hand. eidr-imdb and XML_to_JSON are the intended adopters (0.94.0).

**Do not use it when.**
* You want schema checks or section normalisation: those stay per program; pass them in as `validate`. (One section's required keys and defaults are `get_section`.)
* You want a connection dict for a driver: which keys to keep and which driver stay per program (core-CA-04). Filter the dict `get_section` returns yourself.
* A key or section might be spelled differently in some files: `get_section` will not look for it. Fix the file.
* Do not parse `.secrets.json` with `json.load` yourself, and do not call boto3 `get_secret_value` yourself; call `load_local` or `load_secrets`.
* You must not fall back from AWS to a local file: pass `aws_fallback_to_local=False`, or call `load_aws` directly.
* You expect a search for the file: there is none. A relative path resolves against the current working directory only.

**Used by.**
<!-- dict-usedby:eidr_core.secrets_loader -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `load_local`
* **BMRtoAltID**: `load_secrets`, `SecretsError`
* **eidr-dq**: `load_secrets`, `SecretsError`
* **eidr-imdb**: `get_section`, `load_local`, `load_secrets`, `SecretsError`
* **eidr-tvmaze**: `get_section`, `load_local`, `SecretsError`
* **eidr-wikidata**: `load_local`, `load_secrets`, `SecretsError`
* **LanguageTool**: `load_local`
* **ShortDOI**: `load_local`
* **XML_to_JSON**: `get_section`, `load_secrets`, `SecretsError`
<!-- /dict-usedby -->

### `load_aws`

<!-- dict:eidr_core.secrets_loader.load_aws -->
```python
def load_aws(secret_name: str, region: str, profile: str | None = None) -> dict[str, Any]
```

Defined in `src/eidr_core/secrets_loader/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `secret_name` | `str` | required | The secret to fetch, passed as `SecretId` to Secrets Manager `get_secret_value`. |
| `region` | `str` | required | AWS region for the Secrets Manager client, for example `us-west-2`. |
| `profile` | `str \| None` | `None` | AWS named profile for the boto3 session. None or empty: boto3's default session. |

**Returns** `dict[str, Any]` -- The secret parsed as JSON, from `SecretString`, else `SecretBinary` decoded as UTF-8; always a JSON object (since 0.89.0).
<!-- /dict -->

**Does.** Fetches one secret from AWS Secrets Manager and parses it as JSON. Raises `SecretsError` when boto3 is not installed, on any botocore error (credentials, profile, access, missing secret), when the payload is empty, (since 0.45.0) when it is not valid JSON, or (since 0.89.0) when it is not a JSON object, naming the secret. The install hint is given only for an `ImportError`; a boto3 that is installed but broken raises its own error (since 0.89.0).

**Notes.** Since 0.90.0 the return is typed `dict[str, Any]` (bare `dict` before); annotation only, no runtime change.

### `load_local`

<!-- dict:eidr_core.secrets_loader.load_local -->
```python
def load_local(path: str | os.PathLike[str]) -> dict[str, Any]
```

Defined in `src/eidr_core/secrets_loader/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str]` | required | Path to the JSON file; a relative path resolves against the current working directory. |

**Returns** `dict[str, Any]` -- The parsed JSON, always a JSON object (since 0.89.0).
<!-- /dict -->

**Does.** Reads a local secrets JSON file, tolerating trailing commas before `}` or `]`. Raises `SecretsError` if the file does not exist, or is still not valid JSON after the trailing commas are removed; an unreadable file raises the underlying `OSError`. The file is read as UTF-8 with an optional byte-order mark (since 0.45.0), and bytes that are not UTF-8 raise `UnicodeDecodeError`. The comma repair runs only when the first parse fails, and it never touches string values (since 0.45.0; before, a password containing `,}` was altered). A file whose top level is not a JSON object (`[]`, `""`) raises `SecretsError` naming the file (since 0.89.0).

**Notes.** Since 0.90.0 `path` is typed `str | os.PathLike[str]` and the return `dict[str, Any]` (bare `os.PathLike` and `dict` before); annotation only, no runtime change.

### `load_secrets`

<!-- dict:eidr_core.secrets_loader.load_secrets -->
```python
def load_secrets(path: str | os.PathLike[str] | None = None, *, default_secret_name: str, secret_name_envs: Sequence[str] = ("AWS_SECRET_ID",), region_envs: Sequence[str] = ("AWS_REGION",), default_region: str = "us-west-2", profile_envs: Sequence[str] = ("AWS_PROFILE",), default_profile: str | None = None, local_flag_envs: Sequence[str] = ("USE_LOCAL_SECRETS",), local_path_envs: Sequence[str] = ("SECRETS_PATH",), default_local_path: str = ".secrets.json", aws_fallback_to_local: bool = True, validate: Callable[[dict[str, Any]], Any] | None = None) -> dict[str, Any]
```

Defined in `src/eidr_core/secrets_loader/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str] \| None` | `None` | Explicit local file. When given it is loaded with `load_local` and nothing else is consulted (no flags, no AWS, no fallback). |
| `default_secret_name` | `str` | required (keyword-only) | AWS secret name used when none of `secret_name_envs` is set. |
| `secret_name_envs` | `Sequence[str]` | `("AWS_SECRET_ID",)` (keyword-only) | Environment variables checked in order for the AWS secret name; the first non-empty one wins. |
| `region_envs` | `Sequence[str]` | `("AWS_REGION",)` (keyword-only) | Environment variables checked in order for the AWS region. |
| `default_region` | `str` | `"us-west-2"` (keyword-only) | Region used when none of `region_envs` is set. |
| `profile_envs` | `Sequence[str]` | `("AWS_PROFILE",)` (keyword-only) | Environment variables checked in order for the AWS profile. |
| `default_profile` | `str \| None` | `None` (keyword-only) | Profile used when none of `profile_envs` is set; None means boto3's default session. |
| `local_flag_envs` | `Sequence[str]` | `("USE_LOCAL_SECRETS",)` (keyword-only) | Environment variables that select local mode when any is truthy (`1`, `true`, `yes`, `on`, any case). May be empty (since 0.68.0; an empty sequence raised IndexError in the AWS-failure message). |
| `local_path_envs` | `Sequence[str]` | `("SECRETS_PATH",)` (keyword-only) | Environment variables checked in order for the local file path, used by local mode and by the AWS fallback. May be empty, likewise. |
| `default_local_path` | `str` | `".secrets.json"` (keyword-only) | Local file path when none of `local_path_envs` is set; relative to the current working directory. |
| `aws_fallback_to_local` | `bool` | `True` (keyword-only) | On ANY failure of the AWS path, load the local file instead if it exists, with a stderr warning. False: raise `SecretsError`. |
| `validate` | `Callable[[dict[str, Any]], Any] \| None` | `None` (keyword-only) | Called as `validate(cfg)` before return; it may mutate the dict (to inject defaults, for example). Its return value is ignored; raise to reject, and the exception propagates unchanged. |

**Returns** `dict[str, Any]` -- The loaded secrets (the parsed JSON, after `validate` has run).
<!-- /dict -->

**Does.** Loads a program's secrets in the portfolio order: explicit path, local-mode flag, then AWS with local fallback. Local mode with a missing file raises `SecretsError` without trying AWS. On an AWS failure, with fallback on and the local file present, it logs a `[secrets WARNING]` line at WARNING on the `eidr_core.secrets_loader` logger and loads that file (since 0.89.0; it was a `print` to stderr. The text is the same, and with no logging configured it still reaches stderr) (a bad file then raises `load_local`'s error); otherwise it raises `SecretsError` chained to the AWS error. Either loader raises `SecretsError` for a payload that is not a JSON object, naming the file or the secret (since 0.89.0). Empty environment variables count as unset.

**Notes.** Each consumer passes its own historical environment-variable names (eidr-dq reads `DQ_SECRETS_PATH`, for example), so operator environments keep working; keep your names when you adopt it rather than switching to the defaults. Since 0.90.0 `path` is typed `os.PathLike[str]`, `validate` takes `dict[str, Any]`, and the return is `dict[str, Any]` (bare types before); annotation only, no runtime change.

### `SecretsError` (class)

<!-- dict:eidr_core.secrets_loader.SecretsError -->
```python
class SecretsError(RuntimeError)
```

Defined in `src/eidr_core/secrets_loader/__init__.py`.
<!-- /dict -->

**Does.** Signals that secrets could not be loaded: missing or invalid local file, missing boto3, or an AWS failure. It is a plain `RuntimeError` subclass with no extra fields; the message says what failed, and the original exception is chained as `__cause__` where there is one. Through `load_secrets` every AWS problem arrives as `SecretsError` (or as a fallback to the file), but a direct `load_aws` call raises `json.JSONDecodeError` for a non-JSON payload, and `validate` rejections propagate unchanged.

### `get_section`

<!-- dict:eidr_core.secrets_loader.get_section -->
```python
def get_section(secrets: Mapping[str, Any], name: str, *, required: Sequence[str] = (), defaults: Mapping[str, Any] | None = None) -> dict[str, Any]
```

Defined in `src/eidr_core/secrets_loader/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `secrets` | `Mapping[str, Any]` | required | The loaded secrets dict (what `load_secrets` or `load_local` returned). |
| `name` | `str` | required | The section's key, exactly as written in the file (`"mirror_db"`). |
| `required` | `Sequence[str]` | `()` (keyword-only) | Keys that must hold a value after `defaults` are applied. A key that is absent, None or `""` is missing; `0` and `False` are values. |
| `defaults` | `Mapping[str, Any] \| None` | `None` (keyword-only) | Values for keys that are absent, None or `""` in the section (`{"port": 5432}`). A value written in the file is never replaced. |

**Returns** `dict[str, Any]` -- a new dict: the section's keys with the defaults filled in. Changing it does not change `secrets`.
<!-- /dict -->

**Does.** Reads one section of a loaded secrets dict, applies defaults and checks the required keys, raising one `SecretsError` that names the section. The messages: `secrets['imdb'] is required but not present. Sections found: mirror_db, smtp` (the section is absent or None); `secrets['mirror_db'] must be an object, got list`; `secrets['mirror_db'] is missing: port, dbname` (every missing key at once, in `required` order). Keys and section names are read exactly as written: no case folding, no stripping, no search in another section (operator 2026-12-03, "fix the cause, not the code", as `helpdesk` reads `HELPDESK_TO` since 0.91.1), so a misspelled key is reported missing. It keeps every key of the section; choosing which keys reach a driver stays the caller's (core-CA-04). New in 0.94.0 (FCR imdbA-14, ruled 2026-12-04).

**Notes.** Written for two programs that validated a database section by hand and disagreed on `port`: eidr-imdb's `secrets.get_db_config` (port optional) and XML_to_JSON's `secrets_loader._validate` (port required). Both are intended adopters; each keeps its own key list. eidr-imdb's equivalent is `get_section(s, "mirror_db", required=("host", "dbname", "user", "password"))` followed by its own key filter. XML_to_JSON's is `get_section(s, "mirror_db", required=("host", "port", "dbname", "user", "password"))`. Raising `SecretsError` instead of RuntimeError is the one difference XML_to_JSON's callers could see.

## `eidr_core.vendor`

<!-- dict-module:eidr_core.vendor -->
Source `src/eidr_core/vendor/__init__.py`. Public names: 3 functions, 3 classes, 2 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The one mechanism for copying eidr-core modules into a package that cannot depend on eidr-core. Two packages need it: the Python SDK (`eidr`, which eidr-core's `registry` module imports, through the optional `registry` extra) and the python-tools command-line scripts, which must run with only the SDK installed. It copies the listed modules from a pinned commit, rewrites their `eidr_core` imports to the consumer's package, refuses a module list that is not closed under imports, and records SHA-256 hashes so that `check` can gate the consumer's CI against drift. Proposed by python-tools; landed in 0.31.0 (2026-09-11). Run it as `python -m eidr_core.vendor sync|check --config vendor.toml`.

**Use it when.** Your package cannot import eidr-core:
* The dependency direction forbids it (the SDK), or the deliverable must run without it (the CLI tools), yet it needs shared logic.
* For the CI gate, run `python -m eidr_core.vendor check --config vendor.toml`. Add `--resync` where eidr-core is installed at the pin.
* To refresh the copy after moving the pin, run `python -m eidr_core.vendor sync --config vendor.toml`. Add `--from <eidr-core checkout at the pin>` to skip the clone.
* The pin and the contract version move together. When a release bumps `SPEC_VERSION`, move the pin to that release (or a later one) and sync; never re-sync the old pin with the newer tool. A consumer whose CI installs the tool from its pin (python-sdk) would refuse the manifest that writes, and since 2026-11-29 `sync` refuses it first (exit 2, "Move the pin to a release that carries contract X").
* CLI exit codes: 0 means OK, 1 means `check` found drift, 2 means a `VendorError` (or an argument error). Since 0.68.0 a missing or unreadable `vendor.toml`, a TOML syntax error, `git` missing from PATH and a corrupt `MANIFEST.json` are all `VendorError`s (exit 2); before, they printed a traceback and exited 1, which read as drift.

**Do not use it when.** Another route applies:
* Your project can depend on eidr-core. Then install it (`@main`) and import it; vendoring is the exception the dependency direction forces.
* Never edit a vendored copy, never hand-copy a module, and never write your own copier. Fix the code in eidr-core and move the pin.
* The module mentions `eidr_core` in its text or reads package data by that name. `sync` refuses it (the residual-reference rule). `specs/vendoring.md` section 7 lists what a trial sync of every module accepts and refuses (regenerated 2026-11-28): `db_schemas`, `registry`, `external`, `compare`, `altid_audit` and the tooling modules are refused today, and `normalize` and `merge` vendor. Run `sync` at your own pin to be sure. A refused module needs a seam in eidr-core first, which is a proposal.
* Your pin's own tool implements a different contract from the tool you run. `sync` refuses (0.85.0): move the pin to a release that carries this tool's contract, or run the tool installed from the pin.
* At runtime in the shipped package. Deployed code imports its vendored copy and never `eidr_core.vendor`.

**Used by.**
<!-- dict-usedby:eidr_core.vendor -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **python-tools**: `check`, `load_manifest`, (the module)
<!-- /dict-usedby -->

**Specs.** `specs/vendoring.md` 1.1.0 fixes the `vendor.toml` format, the `sync` and `check` steps, the guarantees (the copy imports with no other eidr-core file present; same pin gives the same bytes) and the policy (vendored code is read-only). `SPEC_VERSION` mirrors its version.

### `check`

<!-- dict:eidr_core.vendor.check -->
```python
def check(manifest: Manifest, *, source_path: str | os.PathLike[str] | None = None, resync: bool = False) -> list[str]
```

Defined in `src/eidr_core/vendor/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `manifest` | `Manifest` | required | The consumer's parsed `vendor.toml`, from `load_manifest`. |
| `source_path` | `str \| os.PathLike[str] \| None` | `None` (keyword-only) | Local eidr-core checkout to re-copy from (CLI `--from`). Its HEAD must equal the pin and its `src/eidr_core` must be clean. Passing it also turns on the re-copy comparison. |
| `resync` | `bool` | `False` (keyword-only) | Also re-copy the pin into a temporary directory and compare byte for byte. Without `source_path` this clones `manifest.source` with git (network access when the source is a URL). |

**Returns** `list[str]` -- Human-readable drift problems. An empty list means the copy is clean.
<!-- /dict -->

**Does.** Returns the drift problems between a vendored copy and its manifest; an empty list means clean. It always checks that `MANIFEST.json` exists and was written under this `SPEC_VERSION`, that its commit, module list and package match `vendor.toml` (the package since contract 1.1.0), that every file's SHA-256 matches with none extra or missing, and that no `.py` file still contains `eidr_core`. A missing `MANIFEST.json` returns that single problem at once. The byte-for-byte re-copy runs only when those checks pass and `resync` or `source_path` is given, and it can raise VendorError (git failure, checkout not at the pin, a pin whose own tool implements another contract, module not vendorable).

**Notes.** Read-only on the vendored tree; the re-copy goes to a temporary directory. The generated `README.md` is left out of the re-copy comparison.

### `load_manifest`

<!-- dict:eidr_core.vendor.load_manifest -->
```python
def load_manifest(path: str | os.PathLike[str]) -> Manifest
```

Defined in `src/eidr_core/vendor/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str]` | required | Path to the consumer's `vendor.toml`. Relative paths resolve against the current directory. |

**Returns** `Manifest` -- The validated `[vendor]` table, with `commit` lowercased and `path` made absolute.
<!-- /dict -->

**Does.** Reads and validates a consumer's `vendor.toml` into a Manifest. Raises VendorError when the `[vendor]` table or a required key is missing, `commit` is not a 40-hex SHA (branches and tags are refused), `package` is not a dotted import path, or `modules` is empty, holds a non-identifier, or repeats a name. A TOML syntax error and a missing or unreadable file also raise VendorError (since 0.68.0; they raised `tomllib.TOMLDecodeError` and FileNotFoundError). On Python 3.10, which has no `tomllib`, the fallback reader keeps a `#` inside a quoted string (since 0.89.0; it cut `"...git#main"` and refused a manifest tomllib reads).

**Notes.** `eidr_core.db_schemas.load_manifest` has the same name and is unrelated.

### `sync`

<!-- dict:eidr_core.vendor.sync -->
```python
def sync(manifest: Manifest, *, source_path: str | os.PathLike[str] | None = None) -> SyncReport
```

Defined in `src/eidr_core/vendor/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `manifest` | `Manifest` | required | The consumer's parsed `vendor.toml`, from `load_manifest`. |
| `source_path` | `str \| os.PathLike[str] \| None` | `None` (keyword-only) | Local eidr-core checkout to copy from instead of cloning (CLI `--from`). Its HEAD must equal the pin and `src/eidr_core` must have no uncommitted changes. None clones `manifest.source` at the pin into a temporary directory (needs git and network). |

**Returns** `SyncReport` -- The absolute target directory, the pinned commit, the eidr-core version at that commit, and the SHA-256 of every file written except `MANIFEST.json`.
<!-- /dict -->

**Does.** Replaces the consumer's target directory with the listed modules copied from the pinned commit, imports rewritten. It deletes the whole target directory first, then writes the copied modules (package data included), a generated `__init__.py` that imports nothing, `_version.py`, `README.md` and `MANIFEST.json`. Before touching the target it raises VendorError if git fails, the local checkout is not at the pin or is dirty, the pinned commit's own tool implements a different contract (`SPEC_VERSION`, read as text from the checkout; also when it has no tool) from the running one (since 2026-11-29: the pin and the contract move together), a module does not exist, an import reaches a module not listed, a copied `.py` still contains `eidr_core`, a `.py` does not parse (reported as `file:line`, since 0.89.0), or `pyproject.toml` is unreadable or has no version. The closure check reads each file's imports from its `ast` (since 0.89.0), so a parenthesised `from eidr_core import (...)` is checked name by name; the line reader refused it naming no module. Needs `git` on PATH, even with `source_path`; without it the call raises FileNotFoundError, not VendorError.

### `Manifest` (class)

<!-- dict:eidr_core.vendor.Manifest -->
```python
@dataclass(frozen=True)
class Manifest
```

Defined in `src/eidr_core/vendor/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `source` | `str` | required | Git URL or local path of eidr-core that `sync` clones from. Not validated. |
| `commit` | `str` | required | The exact 40-hex commit to vendor, lowercase. Never a branch or tag. |
| `target` | `str` | required | Directory of the copy, relative to the `vendor.toml` file. The tool owns it and replaces it on every sync. |
| `package` | `str` | required | Dotted import path the rewritten imports use, such as `eidr._core`. |
| `modules` | `tuple[str, ...]` | required | Top-level eidr_core module names to copy, such as `("ids",)`. Must be closed under imports, relative imports that climb out of a module included (checked since 0.68.1). |
| `path` | `Path` | `field(compare=False, default=Path("vendor.toml"))` | Path of the `vendor.toml` this was read from (absolute when built by `load_manifest`). `target` resolves against its directory. Ignored by equality. |

| Method | Signature | Purpose |
|---|---|---|
| `target_dir` | `def target_dir() -> Path` (property) | The copy's absolute directory: `path.parent / target`, resolved. |
<!-- /dict -->

**Does.** Holds the validated `[vendor]` table of a consumer's `vendor.toml`. Frozen. Build it with `load_manifest` so that validation runs; the constructor checks nothing.

### `SyncReport` (class)

<!-- dict:eidr_core.vendor.SyncReport -->
```python
@dataclass
class SyncReport
```

Defined in `src/eidr_core/vendor/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `target` | `str` | required | Absolute path of the directory written. |
| `commit` | `str` | required | The 40-hex commit copied. |
| `version` | `str` | required | eidr-core's version from `pyproject.toml` at that commit. |
| `files` | `dict[str, str]` | required | Path relative to the target (forward slashes) mapped to its SHA-256 hex after rewriting. Includes the generated `__init__.py`, `_version.py` and `README.md`; excludes `MANIFEST.json`. |
<!-- /dict -->

**Does.** Reports what `sync` wrote: target directory, commit, eidr-core version and per-file hashes. The same `files` map goes into `MANIFEST.json`, where `check` reads it.

### `VendorError` (class)

<!-- dict:eidr_core.vendor.VendorError -->
```python
class VendorError(RuntimeError)
```

Defined in `src/eidr_core/vendor/__init__.py`.
<!-- /dict -->

**Does.** Signals that the manifest, the eidr-core source, or the vendored tree breaks the vendoring contract. Raised by `load_manifest` and `sync`, and by `check` during a re-copy; the message says what is wrong and what to do. The CLI prints it and exits with code 2.

### `MANIFEST_FILE` (constant)

<!-- dict:eidr_core.vendor.MANIFEST_FILE -->
Defined in `src/eidr_core/vendor/__init__.py`.

**Value** `MANIFEST_FILE = "MANIFEST.json"` -- File name of the hash manifest that `sync` writes in the target directory and `check` reads. It records the contract version, source, commit, eidr-core version, package, modules, sync time and every file's SHA-256, and it is left out of its own hash table.
<!-- /dict -->

### `SPEC_VERSION` (constant)

<!-- dict:eidr_core.vendor.SPEC_VERSION -->
Defined in `src/eidr_core/vendor/__init__.py`.

**Value** `SPEC_VERSION = "1.1.0"` -- Version of `specs/vendoring.md` this tool implements. Written into `MANIFEST.json` and the generated `_version.py`. `check` reports a copy synced under a different version as drift ("run sync").
<!-- /dict -->

## `eidr_core.verify`

<!-- dict-module:eidr_core.verify -->
Source `src/eidr_core/verify/__init__.py`. Public names: 5 functions (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Pure primitives that compare a REGISTERED value (runtime, release date) with an EXTERNAL fact from TMDb, IMDb, Wikidata or a similar source, and return a categorical result. The result is `match`, `mismatch`, `insufficient` (the comparison cannot be made at the precision required) or `none` (no usable fact). It honours the external fact's stated precision, so a year-precision fact never produces a false day-level mismatch. Extracted verbatim from eidr-dq `src/dq/matching/compare.py` (2026-08-06); thresholds are parameters, never module constants.

**Use it when.** You check a registry field against an outside source:
* A DQ rule or verifier needs a match, mismatch or cannot-tell answer for a runtime or a release date.
* You hold facts in the `eidr_core.external` fact-dict shape (`release_date`, `release_date_precision`, `runtime_minutes`, `episode_runtime_minutes`).
* A record's release_date year and release_year disagree, and you want to know which one an outside source supports (`compare_year_arbitration`).

**Do not use it when.** The job is one of these:
* Comparing two EIDR records for de-duplication. Use `eidr_core.compare` (continuous scores, compare-spec, golden pairs). The two are separate on purpose; do not merge one into the other or wrap one with the other.
* You want a score or a confidence. Map the categorical result yourself.
* Do not copy the tolerance arithmetic or the precision logic into a consumer. Pass your own tolerances as arguments.
* Fetching facts. This module does no I/O; each source's client lives in its home project, and the fact-dict shape is documented in `eidr_core.external`.
* Vendoring: `sync` refuses the module, because its docstring names `eidr_core`.

**Used by.**
<!-- dict-usedby:eidr_core.verify -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **eidr-dq**: `compare_release_date`, `compare_runtime`, `compare_year_arbitration`, `parse_iso_date`, `runtime_candidates`
* **eidr-wikidata**: `compare_release_date`, `compare_runtime`, `compare_year_arbitration`, `parse_iso_date`, `runtime_candidates`
<!-- /dict-usedby -->

### `compare_release_date`

<!-- dict:eidr_core.verify.compare_release_date -->
```python
def compare_release_date(reg_date: date | None, reg_year: int | None, facts: Mapping[str, Any], *, mode: str = "window", tolerance_days: int = 30) -> tuple[str, str]
```

Defined in `src/eidr_core/verify/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `reg_date` | `date \| None` | required | The registered full release date. None when the registry holds only a year, or nothing. |
| `reg_year` | `int \| None` | required | The registered release year, or None. Used for year comparisons; when it is None (or 0) the year of `reg_date` is used. |
| `facts` | `Mapping[str, Any]` | required | The inner `facts` dict of the `eidr_core.external` contract, not the outer `{status, facts}` wrapper. Reads `release_date`, which must be a full `YYYY-MM-DD` string even for month or year precision (first 10 characters parsed), and `release_date_precision` (`day`, `month` or `year`; absent means `day`). |
| `mode` | `str` | `"window"` (keyword-only) | `exact_date`: the same day is required. `year`: years only. `window`: within `tolerance_days`, falling back to month or year as precision allows. Any other string raises ValueError (since 0.68.0; it silently behaved as `window`). |
| `tolerance_days` | `int` | `30` (keyword-only) | Window mode only: the largest day difference that still matches a day-precision fact. At 28 or more, an adjacent month also matches a month-precision fact. |

**Returns** `tuple[str, str]` -- `(comparison, note)`. comparison is `match`, `mismatch`, `insufficient` or `none`; note is a short human-readable reason, such as `"date 2001-05-04 vs 2001-05-20 (16d, match)"`.
<!-- /dict -->

**Does.** Compares a registered release date or year with an external release-date fact, honouring the fact's precision. Returns `none` when the fact has no `release_date` or it does not parse, and `insufficient` when the registry lacks what the mode needs or (in `exact_date` mode) the fact is not day-precision. In window mode a day-precision fact is compared in days and a month-precision fact by month; anything else (year precision, an unrecognised precision, or no registered full date) is compared by year. Pure; `year` mode ignores precision.

**Notes.** The mode is checked before anything else, so a mistyped mode fails even when the fact is empty. Since 0.90.0 `facts` is typed `Mapping[str, Any]` (bare `dict` before): it is only read; annotation only, no runtime change.

### `compare_runtime`

<!-- dict:eidr_core.verify.compare_runtime -->
```python
def compare_runtime(reg_minutes: float, facts: Mapping[str, Any], *, tolerance_minutes: float = 5.0, tolerance_pct: float = 0.10) -> tuple[str, str]
```

Defined in `src/eidr_core/verify/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `reg_minutes` | `float` | required | The registered runtime in minutes. None raises TypeError once the facts hold a runtime; with no runtime the result is `none` before `reg_minutes` is read. |
| `facts` | `Mapping[str, Any]` | required | The inner `facts` dict. Reads `runtime_minutes` and `episode_runtime_minutes` through `runtime_candidates`. |
| `tolerance_minutes` | `float` | `5.0` (keyword-only) | Absolute tolerance, in minutes. |
| `tolerance_pct` | `float` | `0.10` (keyword-only) | Relative tolerance as a fraction (0.10 is 10%) of the closest EXTERNAL runtime, not of `reg_minutes`. The larger of the two tolerances applies. |

**Returns** `tuple[str, str]` -- `(comparison, note)`. comparison is `match` or `mismatch`, or `none` (note `"no runtime"`) when the facts hold no runtime. Never `insufficient`.
<!-- /dict -->

**Does.** Compares a registered runtime with the closest external runtime, within the larger of two tolerances. The closest candidate wins, so a work with several catalogued cuts is supported by the cut the registry describes. Series episode runtimes count as candidates, because a series' ApproximateLength is its typical episode duration. Pure.

**Notes.** Since 0.90.0 `facts` is typed `Mapping[str, Any]` (bare `dict` before): it is only read; annotation only, no runtime change.

### `compare_year_arbitration`

<!-- dict:eidr_core.verify.compare_year_arbitration -->
```python
def compare_year_arbitration(reg_date: date | None, reg_year: int | None, facts: Mapping[str, Any]) -> tuple[str, str]
```

Defined in `src/eidr_core/verify/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `reg_date` | `date \| None` | required | The registered full release date. None gives `insufficient` when the fact has a parseable `release_date` (otherwise `none`). |
| `reg_year` | `int \| None` | required | The registered release_year. None gives `insufficient` when the fact has a parseable `release_date` (otherwise `none`). |
| `facts` | `Mapping[str, Any]` | required | The inner `facts` dict. Reads only `release_date`; precision is ignored and the year of the parsed date is used. |

**Returns** `tuple[str, str]` -- `(comparison, note)`. `mismatch` whenever the external date parses and the two registry fields are present and disagree, with the note naming the field the external year agrees with, or saying it agrees with neither. `insufficient` when they agree (since 0.68.0). Otherwise `none` or `insufficient`. Never `match`.
<!-- /dict -->

**Does.** Reports which of a record's two disagreeing date fields an external release date supports. It returns `mismatch` whenever it can compare, because the record is inconsistent whatever the outside source says, and the note tells a curator which field to fix. `none` when the fact has no parseable `release_date` (checked first), then `insufficient` when either registry field is None.

**Notes.** Meant for records whose release_date year and release_year differ. Since 0.68.0 it checks: when they agree it returns `("insufficient", "release_date and release_year agree; nothing to arbitrate")`; before, it returned `mismatch` with the false note "matches neither ...". Since 0.90.0 `facts` is typed `Mapping[str, Any]` (bare `dict` before): it is only read; annotation only, no runtime change.

### `parse_iso_date`

<!-- dict:eidr_core.verify.parse_iso_date -->
```python
def parse_iso_date(s: str) -> date | None
```

Defined in `src/eidr_core/verify/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `s` | `str` | required | A value that starts with an ISO date. Anything is accepted and passed through `str()`. Only the first 10 characters are parsed, so a timestamp such as `"2001-05-04T10:00"` works. |

**Returns** `date | None` -- The date, or None when the first 10 characters are not a date `date.fromisoformat` accepts (for example `"1999"`, `"1999-05"`, `""`, None).
<!-- /dict -->

**Does.** Parses the leading YYYY-MM-DD date from a value, returning None instead of raising. Never raises.

**Notes.** What parses depends on the running Python's `date.fromisoformat`. On 3.11+ the compact form `20010504` and week dates such as `2001-W01-1` also parse; on 3.10 they return None. Feed it `YYYY-MM-DD` when results must agree across the supported range.

### `runtime_candidates`

<!-- dict:eidr_core.verify.runtime_candidates -->
```python
def runtime_candidates(facts: Mapping[str, Any]) -> list[float]
```

Defined in `src/eidr_core/verify/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `facts` | `Mapping[str, Any]` | required | The inner `facts` dict. `runtime_minutes` and `episode_runtime_minutes` must each be a LIST of numbers or numeric strings; missing, None or empty means no candidates from that key. |

**Returns** `list[float]` -- Every runtime in minutes, `runtime_minutes` first and then `episode_runtime_minutes`. `[]` when there are none.
<!-- /dict -->

**Does.** Collects every comparable runtime in a fact set as floats in minutes, including series episode runtimes. Raises ValueError or TypeError when an item cannot be converted to float.

**Notes.** A single value in place of a list is read as one runtime (since 0.68.0): `"90"` and `90` both give `[90.0]`. Before, a number raised TypeError and `"90"` gave `[9.0, 0.0]`. Since 0.90.0 `facts` is typed `Mapping[str, Any]` (bare `dict` before): it is only read; annotation only, no runtime change.

## `eidr_core.bmr_map`

<!-- dict-module:eidr_core.bmr_map -->
Source `src/eidr_core/bmr_map/__init__.py`. Public names: 9 functions, 1 class, 3 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The one implementation of mapping a standard record (the registry-shaped JSON XML_to_JSON emits) to a Template-22 BMR row, and a row back to the self-defined record it describes. Extracted 2026-10-13 (register B5) from XML_to_JSON's `_bmr_rows_from_standard_records` and `build_standard_record_from_bmr_row`, on the six conditions XML_to_JSON set and eidr-core accepted on 2026-09-24. Second consumer: python-tools (`FlattenTool -f bmr`, `-bmrin`). It is cell <-> field mechanism for one record and one row; routing, family expansion, row IDs, parent resolution and Full-record construction stay where they already live. It also reads registry XML into a standard record (`record_from_xml`) and writes one back (`record_to_xml`, extracted 2026-11-26 from XML_to_JSON's `standard_render` for python-tools' `-bmrin`).

**Use it when.** 
* You turn a standard record into a BMR row: `row_from_record` (selects the self-defined block, takes Administrators from where the record carries them), or `row_from_blocks` if you hold the self-defined blocks. Never pass Full blocks: no BMR sheet carries inherited data (operator, 2026-11-13). Route first with `bmr_io.template_for_creation_type`, write with `bmr_io.write_sheet`.
* You read a BMR row back into a record (for a Modify, or a `--sheet` pass): `record_from_row`, then resolve the parent with `bmr_io.resolve_parent` and build Full with `inheritance.build_full_base` if you need them.
* You hold registry XML (a resolve result, an API Shim message): `record_from_xml` first, then `row_from_record`.
* You submit a sheet row to the registry: `record_from_row`, then `record_to_xml`, and rename the root to the creation type. A `RecordXmlError` names a value the XML cannot carry; report it rather than submit without it.
* Your guardrail checks that every column of a template is accounted for: compare the template's header bases (`header_base`) with `PRODUCED_BASES[template] | NEVER_PRODUCED`.

**Do not use it when.** 
* You need the Compilation template: it is refused (`SUPPORTED_TEMPLATES`), because this mapper cannot populate its Header/Entry structure.
* You want `Unique Row ID`, the verbatim echo of an unconvertible row, `Assigned EIDR ID` or `Registration Errors & Notes`: those are the caller's and the writer's.
* You want a per-family cap or a report of values with no column: `bmr_io.write_sheet` does both (`SCHEMA_MAX`, `WriteReport.dropped`); there is deliberately no second cap here.
* You want `DisplayName` on a built record: it is a display convention of your output, not a registry field, and `record_from_row` leaves it out.
* You want ShortDOI rows dropped from a registration: that is your policy; `record_from_row` keeps every Alt ID the row carries.
* You need Compilation or Service XML from `record_to_xml`: there is no Template-22 record shape for either (a Compilation raises on its keys).
* Vendoring: list `["bmr_map", "bmr_io", "inheritance", "ids", "ordering", "mddf_json"]` (`mddf_json` since `record_to_xml`); that closure is tested by a real sync.

**Used by.**
<!-- dict-usedby:eidr_core.bmr_map -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `record_from_xml`, `row_from_record`, `select_blocks`
* **python-tools**: (vendors the module, pin `5daffa7`)
* **XML_to_JSON**: `header_base`, `NEVER_PRODUCED`, `PRODUCED_BASES`, `record_from_row`, `row_from_record`
<!-- /dict-usedby -->

### `administrators_of`

<!-- dict:eidr_core.bmr_map.administrators_of -->
```python
def administrators_of(record: Mapping[str, Any], base: Mapping[str, Any]) -> dict[str, Any]
```

Defined in `src/eidr_core/bmr_map/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `record` | `Mapping[str, Any]` | required | A standard record. |
| `base` | `Mapping[str, Any]` | required | The block selected for the row (from `select_blocks`); its `Administrators` is the fallback. |

**Returns** `dict[str, Any]` -- a copy of `ProvenanceMetadata.Administrators` when the record has it, else of `base["Administrators"]`, else `{}`.
<!-- /dict -->

**Does.** Finds Registrant and Metadata Authority where this record carries them. A mirror-exported record has ProvenanceMetadata (the full Metadata Authority list whatever block is selected); a record built from a BMR row has them only in its block. Until 2026-10-02 the reference read Provenance only, so every sheet-built row lost both (24 of 24 real rows).

### `creation_type_from_row`

<!-- dict:eidr_core.bmr_map.creation_type_from_row -->
```python
def creation_type_from_row(template: str, row: Mapping[str, Any]) -> str
```

Defined in `src/eidr_core/bmr_map/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `template` | `str` | required | A Template-22 key (`bmr_io.TEMPLATES`), including `compilation`. |
| `row` | `Mapping[str, Any]` | required | The row; only `Referent Type` is read, for episodic rows. |

**Returns** `str` -- `Basic`, `Series`, `Season`, `Episode`, `Edit`, `Clip`, `Manifestation` or `Compilation`.
<!-- /dict -->

**Does.** Decides the creation type a row describes. Episodic rows split on `Referent Type` (Series, Season, else Episode). An unknown key raises `ValueError`; the old fallback to `Basic` turned every Episode into a Basic record on 2026-09-11.

### `header_base`

<!-- dict:eidr_core.bmr_map.header_base -->
```python
def header_base(header: str) -> str
```

Defined in `src/eidr_core/bmr_map/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `header` | `str` | required | A column header, for example `Alt ID 3`. |

**Returns** `str` -- the header without a trailing group number (`Alt ID`); a header with no number is returned unchanged.
<!-- /dict -->

**Does.** Strips the group number from a family column header, so template columns compare with `PRODUCED_BASES`.

### `record_from_row`

<!-- dict:eidr_core.bmr_map.record_from_row -->
```python
def record_from_row(row: Mapping[str, Any], template: str, *, order: Literal["canonical", "sheet"] = "canonical") -> dict[str, Any]
```

Defined in `src/eidr_core/bmr_map/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `row` | `Mapping[str, Any]` | required | One row as `{column header: cell value}`; blank cells may be `None` or absent. |
| `template` | `str` | required | The row's Template-22 key; any key `creation_type_from_row` accepts. |
| `order` | `Literal["canonical", "sheet"]` | `"canonical"` (keyword-only) | `"canonical"` (default, unchanged): countries and languages de-duplicated and sorted case-insensitively. `"sheet"` (0.97.0): every family in the sheet's order, exact repeats dropped (R-SHEET-25). |

**Returns** `dict[str, Any]` -- `{"CreationType": ..., "SelfDefinedMetadata": {...}}` with absent values pruned (`inheritance.is_absent`).
<!-- /dict -->

**Does.** Builds the self-defined record a row describes. Every family is read on `bmr_io.family_layout` (a bare header is group 1; companion columns pair by the sheet's own group index). Metadata Authority comes from the Party ID column only. `IMDb`, `ISAN` and `V-ISAN` come back as Alt IDs with Domain `IMDB` / `ISAN`. Languages and countries are de-duplicated and sorted case-insensitively (the BMR-input canonical order); since 0.51.0 the template's own language family comes back with its `Language Mode` as `{"value": lang, "_mode": mode}` (plain string when there is no mode). Every Details group with text is read, where the reference read group 1 only. Parent references are left as written. Since 0.75.0 the Title cell is the only main title: Alternate Titles come back under `AlternateResourceName`, so a row with a blank Title has no `ResourceName` and its alternate is never promoted; a Description with no text, a Details group with no text and a repeated class or region value are not read; a date cell reads as an xs:date. Since 0.97.0 a `Registrant Extra` whose final `key:value` pair lacks its `;` gets one (operator OC-21: the separator is required when a value is written, and may be missing from the final pair of an existing value); nothing else in the cell is changed, so `AL:Pro;RD:Pro` becomes `AL:Pro;RD:Pro;` and `AL:Pro; RD:Pro;` stays as it is. A row -> record -> row round trip therefore adds that `;`.

### `row_from_blocks`

<!-- dict:eidr_core.bmr_map.row_from_blocks -->
```python
def row_from_blocks(base: Mapping[str, Any], extra: Mapping[str, Any], template: str, *, administrators: Mapping[str, Any] | None = None, system_titles: str = "keep") -> dict[str, str | None]
```

Defined in `src/eidr_core/bmr_map/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `base` | `Mapping[str, Any]` | required | The selected `BaseObjectData`. |
| `extra` | `Mapping[str, Any]` | required | The selected `ExtraObjectMetadata`. |
| `template` | `str` | required | One of `SUPPORTED_TEMPLATES`; anything else raises `ValueError`. |
| `administrators` | `Mapping[str, Any] \| None` | `None` (keyword-only) | Registrant and Metadata Authority. Omitted: `base["Administrators"]`, so a sheet-built record never silently loses them. |
| `system_titles` | `str` | `"keep"` (keyword-only) | `"drop"` leaves `Title`, `Title Class` and `Title Language` empty when the main title is system-generated, without promoting the next title; for a sheet that may be registered (a sheet cannot mark a title system-generated, so registering it would block regeneration). `"keep"` writes it. Anything else raises ValueError. |

**Returns** `dict[str, str | None]` -- one row, `{column header: text or None}`, numbered families as `"<base> N"`; never `Unique Row ID`.
<!-- /dict -->

**Does.** Maps one record's blocks to one row under the documented defaults: the sheet Domain is an Alt ID's Domain, else its Type; `IMDB` to `IMDb` on the Abstraction templates, the only ones with that column, and to an `Alt ID N` group with Domain `IMDB` on Edit, Manifestation and Clip (until the 2026-12-13 fix it went to the missing `IMDb` column there and `write_sheet` dropped it); `ISAN` to `ISAN` (to `V-ISAN` on Clip), the rest to `Alt ID N` uncapped; `ResourceName` entry 0 is the main title and an alternate is never promoted into `Title` (0.75.0; alternates from `AlternateResourceName`, or ResourceName entries 1..n in the older one-list shape); Metadata Authority to the Party ID column only; credits from DisplayName, then Name, then value; episodic parent from EpisodeInfo over SeasonInfo over SeriesInfo; Manifestation `Digital` XML to `Operator's Notes` as one line; `Language Mode N` only from the template's own language family (Original Language on Abstraction templates, Version Language on Edit and Manifestation, none on Clip; 0.51.0). Otherwise the reference's behaviour, row for row (checked against it on real sheets and 20,000 synthetic records, 2026-10-13). For `system_titles="drop"`, the main title is system-generated when its `SystemGenerated` reads `true` or `1`, the two xs:boolean spellings (since 0.89.0; only `true` did).

### `row_from_record`

<!-- dict:eidr_core.bmr_map.row_from_record -->
```python
def row_from_record(record: Mapping[str, Any], template: str, *, source: str = "self", administrators: Mapping[str, Any] | None = None, system_titles: str = "keep") -> dict[str, str | None]
```

Defined in `src/eidr_core/bmr_map/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `record` | `Mapping[str, Any]` | required | A standard record. |
| `template` | `str` | required | One of `SUPPORTED_TEMPLATES`. |
| `source` | `str` | `"self"` (keyword-only) | Only `"self"`. `"full"` was withdrawn at 0.73.0 and raises `ValueError` (no inherited data on any BMR sheet). |
| `administrators` | `Mapping[str, Any] \| None` | `None` (keyword-only) | Overrides where Registrant and Metadata Authority come from; omitted, `administrators_of` decides. |
| `system_titles` | `str` | `"keep"` (keyword-only) | `"drop"` leaves `Title`, `Title Class` and `Title Language` empty when the main title is system-generated, without promoting the next title; for a sheet that may be registered (a sheet cannot mark a title system-generated, so registering it would block regeneration). `"keep"` writes it. Anything else raises ValueError. |

**Returns** `dict[str, str | None]` -- the row, as `row_from_blocks` returns it.
<!-- /dict -->

**Does.** Maps a whole record with the documented defaults: exactly what XML_to_JSON's `--sheet-out` did per record, minus the `Unique Row ID` column and the echo of an unconvertible row, which stay with the caller. `SystemGenerated` `"1"` reads as true, as in `row_from_blocks` (since 0.89.0).

### `select_blocks`

<!-- dict:eidr_core.bmr_map.select_blocks -->
```python
def select_blocks(record: Mapping[str, Any], source: str = "self") -> tuple[dict[str, Any], dict[str, Any]]
```

Defined in `src/eidr_core/bmr_map/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `record` | `Mapping[str, Any]` | required | A standard record. |
| `source` | `str` | `"self"` | Only `"self"`. `"full"` (withdrawn at 0.73.0) and anything else raise `ValueError`. |

**Returns** `tuple[dict[str, Any], dict[str, Any]]` -- `(BaseObjectData, ExtraObjectMetadata)`, each `{}` when absent.
<!-- /dict -->

**Does.** Picks the blocks a sheet is built from: `SelfDefinedMetadata`, so values the record does not define itself stay empty on the sheet. The operator ruled that inherited data never appears in BMR spreadsheet output, for every BMR writer (2026-11-12, 2026-11-13). A record with no Self block uses its Full block when that names no Parent (a parentless record inherits nothing), and raises `ValueError` when it names one (inherited values cannot be told apart). A record with neither block gives `({}, {})`. Until 0.73.0, `"full"` selected FullMetadata.

### `NEVER_PRODUCED` (constant)

<!-- dict:eidr_core.bmr_map.NEVER_PRODUCED -->
Defined in `src/eidr_core/bmr_map/__init__.py`.

**Value** `NEVER_PRODUCED: frozenset[str] = frozenset({ "Unique Row ID", "Assigned EIDR ID", "Registration Errors & Notes", "Metada...` -- the template columns this module never writes, each for a stated reason: `Unique Row ID` (the caller's), `Assigned EIDR ID` and `Registration Errors & Notes` (the registry's and the reviewer's), `Metadata Authority` (the display name; only the Party ID column is written), `Operator's Notes` (written on Manifestation only).
<!-- /dict -->

### `PRODUCED_BASES` (constant)

<!-- dict:eidr_core.bmr_map.PRODUCED_BASES -->
Defined in `src/eidr_core/bmr_map/__init__.py`.

**Value** `PRODUCED_BASES: dict[str, frozenset[str]] = { "non_episodic": _COMMON \| _ISAN \| _IMDB \| _MODE \| _ORIGINAL, "episodic": _COMMON \| _I...` -- per supported template, every header base the mapper can write (derived from a record that takes every branch and pinned by a test, together with the rule that every stock template column is here or in `NEVER_PRODUCED`). A produced base need not be a column of that template: Clip carries no Alternate Title, and `write_sheet` reports such a value as dropped. `IMDb` / `IMDb Relation` are produced on `non_episodic` and `episodic` only (since the 2026-12-13 fix); `row_from_blocks` reads this declaration to decide where an IMDb ID goes.
<!-- /dict -->

### `SUPPORTED_TEMPLATES` (constant)

<!-- dict:eidr_core.bmr_map.SUPPORTED_TEMPLATES -->
Defined in `src/eidr_core/bmr_map/__init__.py`.

**Value** `SUPPORTED_TEMPLATES: tuple[str, ...] = ( "non_episodic", "episodic", "edit", "manifestation", "clip")` -- the template keys `row_from_blocks` writes; Compilation has a sheet but is refused.
<!-- /dict -->

### `record_from_xml`

<!-- dict:eidr_core.bmr_map.record_from_xml -->
```python
def record_from_xml(xml: str | bytes | ET.Element, *, language_type: bool = False) -> dict[str, Any]
```

Defined in `src/eidr_core/bmr_map/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `xml` | `str \| bytes \| ET.Element` | required | Registry XML: a `SelfDefinedMetadata` or `FullMetadata` element (a resolve result), or any element holding them (an API Shim `Message`), as text, bytes or a parsed element. |
| `language_type` | `bool` | `False` (keyword-only) | Also read the deprecated language `type` attribute, as `_type` on the language entry (a typed language without a mode becomes `{"value": code, "_type": t}`). For a caller that writes the record back whole, as `merge` does (operator, 2026-12-13: keep a Type the record has). Default off: the default shape is unchanged. |

**Returns** `dict[str, Any]` -- `{"SelfDefinedMetadata": {...}, "FullMetadata": {...}}` with whichever blocks the XML carries, in the standard-record shape, absent values pruned.
<!-- /dict -->

**Does.** Builds the standard record (the shape XML_to_JSON builds from the mirror, which `row_from_record` takes) from registry XML, on the standard library's ElementTree, so `bmr_map` stays vendorable. Values are as the XML states them, not normalised (`PT2H0M` stays `PT2H0M`); ShortDOI Alt IDs are kept (the caller decides); there is no `CreationType`, `DisplayName` or `ProvenanceMetadata`, which the blocks do not carry. Checked before release against XML_to_JSON's mirror export of the same 363 records: 722 of 722 rows equal, apart from the export's own rendering (duration normalisation, dropped ShortDOI, a Self `Status` the SelfDefined XML does not state). Not a substitute: the SDK codec (`eidr.codecs.xml.to_codec_dict`), whose MovieLabs JSON encoding differs in about 40 paths. Since 0.75.0: `AlternateResourceName` elements come back under their own key (a SelfDefined block with only an alternate has no `ResourceName`); an element without text (`<Description lang="en"/>`, a Details element with only a domain) is not read, since EIDR XML allows no empty element; a repeated class value is read once; languages are one entry per (code, mode), the `type` attribute unread unless `language_type=True` (then the surviving entry of a (code, mode) keeps the first Type any copy states). An AssociatedOrg carries its `SortName` when the XML has one (since the 2026-12-13 fix; it was dropped, so a merge deleted it). An Edit/Manifestation `Details` entry is `{"Details": text, "_domain": domain}`, the key `record_from_row` and XML_to_JSON's mirror path use (operator, 2026-11-11); it was `Domain` until the release after 0.82.0.

### `record_to_xml`

<!-- dict:eidr_core.bmr_map.record_to_xml -->
```python
def record_to_xml(record: Mapping[str, Any], *, view: str = "SelfDefinedMetadata") -> str
```

Defined in `src/eidr_core/bmr_map/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `record` | `Mapping[str, Any]` | required | A standard record (`record_from_row`, `record_from_xml`, or XML_to_JSON's export). Only `record[view]` is read; `CreationType` and other keys are ignored. Never modified. |
| `view` | `str` | `"SelfDefinedMetadata"` (keyword-only) | Which block to write: `"SelfDefinedMetadata"`, `"FullMetadata"`, `"ProvenanceMetadata"` or `"AliasContinuation"`. Anything else raises `ValueError`. |

**Returns** `str` -- the view element as an XML document (with an XML declaration): the EIDR default namespace on the root, `md` and `xsi` declared only when used, children in the EIDR 2.7.0 schema's content-model order, attributes in the registry's alphabetical order.
<!-- /dict -->

**Does.** Writes a standard record back to registry XML, through `mddf_json.json_to_xml`, so element order is the schema's by construction. A Series record with no Series field is written with `<SeriesInfo><NumberRequired>false</NumberRequired></SeriesInfo>` (since 0.133.0; operator, 2026-12-31): the registry refuses a Series whose `SeriesInfo` is missing or empty, and false is what it assumes when the element is absent. It is the one value written that the record does not hold; any Series field on the record makes it unneeded. `record_from_xml(record_to_xml(r)) == r` for a record `record_from_xml` built, for Basic, Series, Season, Episode, Edit, Clip and Manifestation; a `record_from_row` record round-trips at the row level (its Alt IDs carry the sheet's Domain and no Type until they pass through XML). Measured on XML_to_JSON's 36 golden registry documents: all round-trip, and the text equals the registry's own except the deprecated language `type` attribute (which `record_from_xml` reads only with `language_type=True`) and a `Digital` block whose `Container` preceded its `Track` (an unbounded choice; tracks are written first). For a registration, rename the root to the creation type (`Episode`, `Basic`, ...): `create<Type>DataType` has the same children in the same order (tested). A creation carries no `ID`: a `record_from_row` record has none; drop it from a `record_from_xml` one. Nothing is filtered, so a ShortDOI Alt ID is written if the record holds one. Absent values are not written; an element with attributes but no text is not written, as both readers already treat it as no value. Raises `RecordXmlError` naming the key for anything it cannot place: an unknown key (including `ManifestationInfo` `Film`/`Tape` and an XML-built Compilation's entries), a non-object where an object belongs, a Domain on a non-Proprietary Alt ID, `SystemGenerated` true on an alternate title, a credit with a SortName and no DisplayName, two spellings of one field that disagree; and for a missing or empty view. Extracted from XML_to_JSON `standard_render.render_view_xml` (2026-11-26), which can delegate to it: it takes the whole record instead of the block, returns `str` and raises where that returned `None`, reads `Domain` (what `record_from_xml` wrote for a Details domain before it was corrected to `_domain`) beside `_domain` on Details and the element-named class key beside `Class` on the lightweight relationships, and raises where that dropped a value silently.

### `RecordXmlError` (class)

<!-- dict:eidr_core.bmr_map.RecordXmlError -->
```python
class RecordXmlError(ValueError)
```

Defined in `src/eidr_core/bmr_map/__init__.py`.
<!-- /dict -->

**Does.** The error `record_to_xml` raises when the record holds a field it has no element for, or no block to write. A `ValueError`, so an existing `except ValueError` catches it; the message names the key and where it was found. It exists so a registration can never lose a value without a trace, as `WriteReport.dropped` does for a sheet.

## `eidr_core.verdicts`

<!-- dict-module:eidr_core.verdicts -->
Source `src/eidr_core/verdicts/__init__.py`. Public names: 9 functions, 3 classes, 14 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The one shared reading of BMR-Review's verdicts off an assessed and reviewed BMR sheet: per row, whether BMR-Review and its reviewer resolved it to an EIDR ID, to NO MATCH, or to nothing usable, and on whose authority. Reconciliation plan component C4, extracted 2026-10-15 from BMRtoAltID `bmr_altid/verdicts.py` (its T5a) on the interfaces ruled in eidr-core-ops `PHASE2-3-INTERFACES-2026-10-15.md`; BMRtoAltID's 60 verdict tests and every assessed sheet on this machine give identical results through both. Shared because eidr-imdb and eidr-wikidata read the same sheets back (R6), and a private reading is where the documented traps live.

**Use it when.** 
* You read a reviewed BMR sheet back: `resolve_sheet` (or `resolve_row` per row), then `fill_map` for `{sheet_row: eidr_id}` of the confirmed rows.
* Your sheet pre-filled `Assigned EIDR ID` with the claimant ("is this pairing right?"): pass `assigned_id_role="proposal"`.
* You need the reviewer's `RELATION:` line: `Resolution.relation` (or `reviewer_relation`).

**Do not use it when.** 
* You want AltIDTool lines: that is the audit ladder (C5), run on the confirmed rows.
* You want BMR-Review's no-review rule as a list of verdicts: it is a rule (`clears_without_a_human`), and enumerating it is the documented defect.
* Never read `EIDR Proposed Match` yourself before knowing the human did not decide: under `MATCH_NOT_LISTED` a blank `Human Reviewed Match` means "not among those shown", not "use the proposal".

**Used by.**
<!-- dict-usedby:eidr_core.verdicts -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMRtoAltID**: `AssertedId`, `ASSESSMENT_COLUMN`, `clears_without_a_human`, `fill_map`, `HUMAN_REVIEW_COLUMN`, `NO_ID_SENTINELS`, `NO_MATCH`, `read_asserted_id`, `Resolution`, `resolve_row`, `resolve_sheet`, `ResolveStats`, `reviewer_relation`, `STATUSES`, `summarize`, `TERMINAL_ASSESSMENTS`, `trim`
* **python-tools**: (vendors the module, pin `5daffa7`)
<!-- /dict-usedby -->

### `clears_without_a_human`

<!-- dict:eidr_core.verdicts.clears_without_a_human -->
```python
def clears_without_a_human(assessment: str) -> bool
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `assessment` | `str` | required | The row's `EIDR Assessment`. |

**Returns** `bool` -- True when BMR-Review clears the row without a reviewer.
<!-- /dict -->

**Does.** Applies BMR-Review's own no-review rule as three clauses: one of `TERMINAL_ASSESSMENTS`, or starting with `Skip`, or starting with `Accept:` (prefix tests, so a new verdict in those families needs no change).

### `fill_map`

<!-- dict:eidr_core.verdicts.fill_map -->
```python
def fill_map(resolutions: list[Resolution]) -> dict[int, str]
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `resolutions` | `list[Resolution]` | required | Resolutions from `resolve_sheet`. |

**Returns** `dict[int, str]` -- `{sheet_row: resolved_id}` for the CONFIRMED rows only.
<!-- /dict -->

**Does.** Turns resolutions into what a sheet-fill step writes.

### `read_asserted_id`

<!-- dict:eidr_core.verdicts.read_asserted_id -->
```python
def read_asserted_id(cell: object, sentinels: Collection[str] = NO_ID_SENTINELS) -> AssertedId
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `cell` | `object` | required | An ID cell's value (any type). |
| `sentinels` | `Collection[str]` | `NO_ID_SENTINELS` | The values that mean "no ID"; widen with a union, never narrow. |

**Returns** `AssertedId` -- absent, valid (value upper-cased) or invalid (with `reason` from `ids.fault`).
<!-- /dict -->

**Does.** Reads an `Assigned EIDR ID` or decided-ID cell: empty or a sentinel is absent; anything else must be a valid EIDR Content ID, or it is invalid (a typo never degrades to "unassigned").

**Notes.** Sentinels are compared trimmed and case-insensitively on both sides since 0.90.0, so a set widened with a capitalised value (`NO_ID_SENTINELS | {"Pending"}`) matches `pending` in the cell. Before, only the cell was lower-cased, and such a cell went to `ids.fault` as an invalid ID. `resolve_row`'s `no_id_sentinels` check on `Assigned EIDR ID` uses the same comparison.

### `resolve_row`

<!-- dict:eidr_core.verdicts.resolve_row -->
```python
def resolve_row(row: dict[str, Any], sheet_row: int, *, require_human: bool = False, assigned_id_role: str = "member", no_id_sentinels: Collection[str] = NO_ID_SENTINELS) -> Resolution
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `row` | `dict[str, Any]` | required | One assessed and reviewed row, keyed by column header. |
| `sheet_row` | `int` | required | The row's sheet row number, carried into the result. |
| `require_human` | `bool` | `False` (keyword-only) | True holds a row BMR-Review cleared without a reviewer as `NOT_CLEARED` (the opt-out; the operator ruled 2026-09-12 that BMR-Review's clearance is accepted). |
| `assigned_id_role` | `str` | `"member"` (keyword-only) | `"member"`: a valid ID already in `Assigned EIDR ID` is a member's assertion, and a different confirmed record becomes UNRESOLVED. `"proposal"`: the column holds the claimant, and the reviewer's choice is the answer. |
| `no_id_sentinels` | `Collection[str]` | `NO_ID_SENTINELS` (keyword-only) | The cell values that mean "no ID". |

**Returns** `Resolution` -- what the row resolved to, on whose authority.
<!-- /dict -->

**Does.** Resolves one row: the human first (`Human Review` decides, `MATCH_NOT_LISTED` with no named record is UNRESOLVED, an unknown code is reported), then BMR-Review's three-clause rule, then the member check (role `member`), then the reviewer's `RELATION:` line (a line naming a different record holds the row). Pure.

### `resolve_sheet`

<!-- dict:eidr_core.verdicts.resolve_sheet -->
```python
def resolve_sheet(path: str, sheet: str, *, require_human: bool = False, assigned_id_role: str = "member", no_id_sentinels: Collection[str] = NO_ID_SENTINELS) -> list[Resolution]
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str` | required | The workbook. |
| `sheet` | `str` | required | The data tab. |
| `require_human` | `bool` | `False` (keyword-only) | As for `resolve_row`. |
| `assigned_id_role` | `str` | `"member"` (keyword-only) | As for `resolve_row`. |
| `no_id_sentinels` | `Collection[str]` | `NO_ID_SENTINELS` (keyword-only) | As for `resolve_row`. |

**Returns** `list[Resolution]` -- one `Resolution` per data row.
<!-- /dict -->

**Does.** Resolves every data row (stops at the first blank first column). Raises ValueError when the tab has no `EIDR Assessment` column: not an assessed sheet.

### `reviewer_relation`

<!-- dict:eidr_core.verdicts.reviewer_relation -->
```python
def reviewer_relation(notes: object) -> tuple[str, str] | None
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `notes` | `object` | required | The `Human Review Notes` cell. |

**Returns** `tuple[str, str] | None` -- `(eidr_id, relation)` from a first line `RELATION: <ID> <Relation>`, else None.
<!-- /dict -->

**Does.** Reads BMR-Review's Relation control (its CONTRACT section 4). Only the first line is examined.

### `summarize`

<!-- dict:eidr_core.verdicts.summarize -->
```python
def summarize(resolutions: list[Resolution]) -> ResolveStats
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `resolutions` | `list[Resolution]` | required | Resolutions. |

**Returns** `ResolveStats` -- rows read and counts by status.
<!-- /dict -->

**Does.** Counts resolutions by status.

### `trim`

<!-- dict:eidr_core.verdicts.trim -->
```python
def trim(v: object) -> str
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `v` | `object` | required | Any cell value. |

**Returns** `str` -- the value as a stripped string; `None` is `""`.
<!-- /dict -->

**Does.** Normalises a cell for comparison.

### `AssertedId` (class)

<!-- dict:eidr_core.verdicts.AssertedId -->
```python
@dataclass(frozen=True, slots=True)
class AssertedId
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `raw` | `str` | required | The cell as read, trimmed (`trim`); kept for reports. |
| `value` | `str` | `""` | The canonical (upper-cased) EIDR Content ID when the cell is valid; `""` otherwise. |
| `invalid` | `bool` | `False` | True when the cell held something that is not a valid EIDR Content ID. |
| `reason` | `str` | `""` | Why it is invalid, from `ids.fault` (malformed, failed check character); `""` when not invalid. |

| Method | Signature | Purpose |
|---|---|---|
| `absent` | `def absent() -> bool` (property) | True when the cell held no ID (neither valid nor invalid). |
<!-- /dict -->

**Does.** The three outcomes of reading an ID cell, kept distinct because they lead to different places.

**Notes.** A frozen, slotted dataclass since 0.90.0 (same field order, so positional construction is unchanged): it is immutable (assignment raises `dataclasses.FrozenInstanceError`) and compares and hashes by value, so two reads of the same cell are equal and usable as set members or dict keys. Before 0.90.0 it was a hand-written slotted class that was mutable and compared by identity.

### `Resolution` (class)

<!-- dict:eidr_core.verdicts.Resolution -->
```python
class Resolution(NamedTuple)
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `sheet_row` | `int` | required | Sheet row number. |
| `row_id` | `str` | required | The row's `Unique Row ID`. |
| `status` | `str` | required | One of `STATUSES`. |
| `resolved_id` | `str` | required | The EIDR ID, only when CONFIRMED. |
| `source` | `str` | required | The column or code that decided it. |
| `assessment` | `str` | required | `EIDR Assessment`, verbatim. |
| `human_review` | `str` | required | `Human Review`, verbatim. |
| `merged_ids` | `tuple[str, ...]` | required | The merged IDs, for `DUPLICATES_MERGE` only. |
| `detail` | `str` | required | Why, in words, for a report. |
| `relation` | `str` | `""` | The reviewer's clarifying relation, or `""` when the row is the IsSameAs claimant. |
<!-- /dict -->

**Does.** One row's resolution.

### `ResolveStats` (class)

<!-- dict:eidr_core.verdicts.ResolveStats -->
```python
class ResolveStats(NamedTuple)
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `rows_read` | `int` | required | Rows read. |
| `by_status` | `dict[str, int]` | required | Counts by status. |

| Method | Signature | Purpose |
|---|---|---|
| `confirmed` | `def confirmed() -> int` (property) | CONFIRMED rows. |
| `findings` | `def findings() -> int` (property) | UNRESOLVED plus INVALID rows: what a human must look at. |
<!-- /dict -->

**Does.** Counts of one sheet's resolutions.

### `ASSESSMENT_COLUMN` (constant)

<!-- dict:eidr_core.verdicts.ASSESSMENT_COLUMN -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `ASSESSMENT_COLUMN = "EIDR Assessment"` -- the assessment column BMR-Review appends.
<!-- /dict -->

### `HUMAN_REVIEW_COLUMN` (constant)

<!-- dict:eidr_core.verdicts.HUMAN_REVIEW_COLUMN -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `HUMAN_REVIEW_COLUMN = "Human Review"` -- the reviewer's code column.
<!-- /dict -->

### `NO_ID_SENTINELS` (constant)

<!-- dict:eidr_core.verdicts.NO_ID_SENTINELS -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `NO_ID_SENTINELS = frozenset({"candidates found", "no match"})` -- the BMR tool's cell values meaning "no EIDR ID" (operator 2026-08-26).
<!-- /dict -->

### `NO_MATCH` (constant)

<!-- dict:eidr_core.verdicts.NO_MATCH -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `NO_MATCH = "NO MATCH"` -- the value BMR-Review writes for "no registry record is right".
<!-- /dict -->

### `NOTES_COLUMN` (constant)

<!-- dict:eidr_core.verdicts.NOTES_COLUMN -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `NOTES_COLUMN = "Human Review Notes"` -- the reviewer's notes column, read only for its first `RELATION:` line.
<!-- /dict -->

### `STATUSES` (constant)

<!-- dict:eidr_core.verdicts.STATUSES -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `STATUSES = ( "CONFIRMED", # a resolved EIDR ID exists and validates -> fill it "NO_MATCH", # resol...` -- every status a resolution can carry: CONFIRMED, NO_MATCH, UNRESOLVED, NEEDS_REVIEW, NOT_CLEARED, INVALID.
<!-- /dict -->

### `TERMINAL_ASSESSMENTS` (constant)

<!-- dict:eidr_core.verdicts.TERMINAL_ASSESSMENTS -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `TERMINAL_ASSESSMENTS = frozenset({ "Agree", "Agree: no match", "Disagree: all candidates rejected", })` -- clause one of the no-review rule; not the list of clearing verdicts.
<!-- /dict -->

### `DUPLICATE_IDS_COLUMN` (constant)

<!-- dict:eidr_core.verdicts.DUPLICATE_IDS_COLUMN -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `DUPLICATE_IDS_COLUMN = "Duplicate EIDR IDs"` -- EIDR IDs the reviewer marked as duplicates of the match; read only for `DUPLICATES_MERGE` and carried as `merged_ids` on the `Resolution`.
<!-- /dict -->

### `HUMAN_MATCH_COLUMN` (constant)

<!-- dict:eidr_core.verdicts.HUMAN_MATCH_COLUMN -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `HUMAN_MATCH_COLUMN = "Human Reviewed Match"` -- the reviewer's chosen EIDR ID; when `Human Review` names a pick it wins over the proposal, which is then never used.
<!-- /dict -->

### `PROPOSED_MATCH_COLUMN` (constant)

<!-- dict:eidr_core.verdicts.PROPOSED_MATCH_COLUMN -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `PROPOSED_MATCH_COLUMN = "EIDR Proposed Match"` -- BMR-Review's proposed-match column, the EIDR ID the assessment proposes; read for the verdict only when the assessment clears without a human.
<!-- /dict -->

### `CANDIDATES_FOUND` (constant)

<!-- dict:eidr_core.verdicts.CANDIDATES_FOUND -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `CANDIDATES_FOUND = "Candidates Found"` -- The Assigned EIDR ID text for a row with candidates, as the C# Bulk Match Register writes it (R-SHEET-30, 0.97.0). Its case-folded form is in `NO_ID_SENTINELS`, the reader's set.
<!-- /dict -->

### `DUPLICATE_NOTE` (constant)

<!-- dict:eidr_core.verdicts.DUPLICATE_NOTE -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `DUPLICATE_NOTE = "Matched to an existing Eidr content record"` -- The Registration Errors & Notes text for a row matched to an existing record, as the C# writes it (R-SHEET-30, 0.97.0).
<!-- /dict -->

### `ERROR` (constant)

<!-- dict:eidr_core.verdicts.ERROR -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `ERROR = "ERROR"` -- The Assigned EIDR ID text for a row that failed, as the C# writes it (R-SHEET-30, 0.97.0).
<!-- /dict -->

### `NEW_REGISTRATION_NOTE` (constant)

<!-- dict:eidr_core.verdicts.NEW_REGISTRATION_NOTE -->
Defined in `src/eidr_core/verdicts/__init__.py`.

**Value** `NEW_REGISTRATION_NOTE = "This record has been identified as a potential new registration"` -- The Registration Errors & Notes text for a row with no match, as the C# writes it (R-SHEET-30, 0.97.0).
<!-- /dict -->

### `format_candidates`

<!-- dict:eidr_core.verdicts.format_candidates -->
```python
def format_candidates(candidates: Iterable[tuple[str, str, str, str]]) -> str
```

Defined in `src/eidr_core/verdicts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `candidates` | `Iterable[tuple[str, str, str, str]]` | required | `(eidr_id, score, low, high)` strings, one per candidate, in the order the registry gave them. Written as given: no trimming, no number formatting. |

**Returns** `str` -- `ID: <id> Score:<score> LowThreshold:<low> HighThreshold:<high>, ` per candidate, concatenated, the last one ending `, ` as well; `""` for none.
<!-- /dict -->

**Does.** Writes the Registration Errors & Notes text of a `Candidates Found` row character for character as the C# Bulk Match Register writes it (`BMRLib/Data.cs`, the `Candidates Found` branch; python-bmr requirements R-MATCH-6), trailing comma and space included. Added in 0.98.0 for python-tools' Python BMR tool, beside `CANDIDATES_FOUND`, because BMR-Review and De-Dupe UI parse this line (`Score` required, thresholds optional, any case) and the Python tool's cells must equal the C#'s in the parallel tests.

**Notes.** It formats only; choosing between a match and `Candidates Found` (the high-threshold rule) is the caller's. On a `Candidates Found` row the Notes hold this line and nothing else (R-MATCH-6), since BMR-Review takes every EIDR ID in that cell as a candidate.

## `eidr_core.altid_audit`

<!-- dict-module:eidr_core.altid_audit -->
Source `src/eidr_core/altid_audit/__init__.py`. Public names: 6 functions, 8 classes, 6 constants (declared by `__all__`). Some are defined in, and also importable from: `src/eidr_core/altidtool_io/__init__.py`.
<!-- /dict-module -->

**Purpose.** The one shared Alt-ID audit: given the Alt IDs a source asserts for a record, check them against the mirror and say which are safe to send to AltIDTool, which are already there, and which conflict, and why. Reconciliation plan component C5, extracted 2026-10-15 from BMRtoAltID `bmr_altid/audit.py` and `mirror.py` on the interfaces ruled in eidr-core-ops `PHASE2-3-INTERFACES-2026-10-15.md`. BMRtoAltID audits through it since its adoption, and the release was checked back to back against BMRtoAltID's own audit on the live mirror: AltIDTool files and reports identical. The ladder: alias following, the identity lookups (IsSameAs or blank only), agreement with the asserted record, rule 6 (one identity value per single-form Kind), rule 7 (already on the record under another relation), and the AltIDTool emission checks. Since the operator's rulings of 2026-11-24 the checks are relation-aware throughout, and that vetting policy is written in this module's docstring, not in `specs/altidtool-format.md`: one Kind+value never goes on a record twice whatever the relation (a value the source offers under two relations is withheld, every copy; an exact repeat is written once), a value held or proposed under a non-identity relation is never a duplicate or a conflict, and the rival values rule 6 withholds come back in `RowAudit.research` for the Help Desk. Input is Alt ID tuples, not sheet rows; reading a source and formatting a report stay with the caller.

**Use it when.** 
* You are about to write AltIDTool lines for Alt IDs a source asserts about a known record: `audit_rows` over your rows with a `MirrorClient` on your own mirror connection, then write `RowAudit.lines`.
* One record at a time, a few times: `audit(eidr_id, alt_ids, conn=...)`.
* You keep a contribution ledger (values offered before must not be offered again): pass `contributed`.
* You want BMRtoAltID's per-row withholding (`quarantine="row"`, the default) or only the conflicting Alt ID withheld (`quarantine="alt_id"`).

**Do not use it when.** 
* The row has no confirmed record: an Alt ID match alone never confirms one. The audit reports `UNASSERTED_RESOLVED` and writes nothing; the confirmation is BMR-Review's (C4, `eidr_core.verdicts`, on the reviewed sheet).
* You only need to format or parse an AltIDTool line: `altidtool_io`.
* You need a record's status or alias chain for its own sake: that is C1 (`eidr_core.lookup`, not yet built); the client here follows aliases only to find where a line would be written.
* Never call `audit` in a loop over many records: it costs three queries a call. Batch through `audit_rows`.

**Used by.**
<!-- dict-usedby:eidr_core.altid_audit -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMRtoAltID**: `AliasResolution`, `audit_rows`, `AuditRow`, `DEFAULT_BATCH_ALT_IDS`, `Finding`, `FINDING_CLASSES`, `INFO_CLASSES`, `is_audited`, `IS_SAME_AS`, `is_single_form`, `MIRROR_NEEDS`, `MirrorClient`, `MirrorError`, `RowAudit`, `same_relation`
<!-- /dict-usedby -->

### `audit`

<!-- dict:eidr_core.altid_audit.audit -->
```python
def audit(eidr_id: str, alt_ids: Sequence[AltId], *, client: _MirrorClientLike | None = None, conn: Any = None, quarantine: str = "row", multi_form_domains: frozenset[str] | None = None, contributed: Contributed | None = None) -> RowAudit
```

Defined in `src/eidr_core/altid_audit/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | The record to write to; `""` for none. Validated with `ids.fault` and upper-cased; an invalid ID is an `INVALID_ASSERTED_ID` finding. |
| `alt_ids` | `Sequence[AltId]` | required | The Alt IDs the source asserts, any relation applied already. |
| `client` | `_MirrorClientLike \| None` | `None` (keyword-only) | A `MirrorClient`, or anything with its three batch methods. |
| `conn` | `Any` | `None` (keyword-only) | A psycopg (2 or 3) connection to the PostgreSQL mirror (see `MirrorClient`), used when no `client` is given to build a default `MirrorClient`. |
| `quarantine` | `str` | `"row"` (keyword-only) | `"row"` or `"alt_id"`, as for `audit_rows`. |
| `multi_form_domains` | `frozenset[str] \| None` | `None` (keyword-only) | As for `audit_rows`. |
| `contributed` | `Contributed \| None` | `None` (keyword-only) | As for `audit_rows`. |

**Returns** `RowAudit` -- the audit of the one record.
<!-- /dict -->

**Does.** Audits one record's Alt IDs: `audit_rows` over a single `AuditRow`. Raises ValueError with neither `client` nor `conn`.

**Notes.** `client` is typed against `_MirrorClientLike` (since 0.90.0, annotation only; no runtime change), a private structural Protocol of the three batch methods `resolve_aliases`, `lookup_alt_ids` and `existing_alt_ids` with `MirrorClient`'s return types. Its parameters are positional-only, so a test fake satisfies it without inheriting from anything and whatever its parameter names. `conn` stays `Any`: see `MirrorClient`.

### `audit_rows`

<!-- dict:eidr_core.altid_audit.audit_rows -->
```python
def audit_rows(rows: Iterable[AuditRow], client: _MirrorClientLike, *, batch_alt_ids: int = DEFAULT_BATCH_ALT_IDS, quarantine: str = "row", multi_form_domains: frozenset[str] | None = None, contributed: Contributed | None = None) -> Iterator[RowAudit]
```

Defined in `src/eidr_core/altid_audit/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rows` | `Iterable[AuditRow]` | required | The rows to audit, consumed lazily; a caller can contain its own reading errors inside the iterable. |
| `client` | `_MirrorClientLike` | required | A `MirrorClient` (or a stand-in with `resolve_aliases`, `lookup_alt_ids`, `existing_alt_ids`). |
| `batch_alt_ids` | `int` | `DEFAULT_BATCH_ALT_IDS` (keyword-only) | Alt IDs accumulated before a batch goes to the mirror: three queries per batch whatever its size. |
| `quarantine` | `str` | `"row"` (keyword-only) | `"row"` (BMRtoAltID's ruling): any identity finding withholds every Alt ID of the row, and the rest come back as `collateral`. `"alt_id"` (eidr-wikidata's writer): only the Alt ID in conflict is withheld. A finding with no Alt ID of its own (invalid asserted ID, unending alias chain, deleted record, reviewer relation naming another record) withholds the row in both. Anything else raises ValueError. |
| `multi_form_domains` | `frozenset[str] \| None` | `None` (keyword-only) | The Proprietary domains (lower-case) exempt from rule 6: pass `altidtool_io.multi_form_domains()`. None means unknown, and then only named types are checked; note `merge` reads None as the declared list instead (left so on 2026-11-28 because BMRtoAltID's suite pins this default). |
| `contributed` | `Contributed \| None` | `None` (keyword-only) | The contribution-ledger gate, `contributed(eidr_id, alt) -> bool`: True means the value was contributed before and is not on the record now, so it is not offered again. Counted in `already_contributed`, not reported. |

**Returns** `Iterator[RowAudit]` -- one `RowAudit` per row, in input order.
<!-- /dict -->

**Does.** Audits rows in batches: aliases, identity lookups and the targets' existing Alt IDs are fetched once per batch, then each row is adjudicated. An unexpected error in one row comes back as that row's `error`; `MirrorError` propagates and ends the run. Each row is judged against the mirror only, never against other rows, so a batch boundary cannot change an answer; the price is that one identity value offered for two records in one run, both new to the registry, is not caught here (eidr-wikidata runs its `SAME_BATCH` guard over the finished file).

**Notes.** `client` is typed against `_MirrorClientLike` (since 0.90.0, annotation only; no runtime change), a private structural Protocol of the three batch methods `resolve_aliases`, `lookup_alt_ids` and `existing_alt_ids` with `MirrorClient`'s return types. Its parameters are positional-only, so a test fake satisfies it without inheriting from anything and whatever its parameter names.

### `is_audited`

<!-- dict:eidr_core.altid_audit.is_audited -->
```python
def is_audited(alt: AltId) -> bool
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `alt` | `AltId` | required | An Alt ID. |

**Returns** `bool` -- True when its relation is blank or `IsSameAs`.
<!-- /dict -->

**Does.** Says whether the Alt ID asserts identity, so the audit tests it. Any other relation asserts none and passes untested. Delegates to `altidtool_io.is_identity_relation`.

### `is_single_form`

<!-- dict:eidr_core.altid_audit.is_single_form -->
```python
def is_single_form(alt: AltId, multi_form_domains: frozenset[str] | None) -> bool
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `alt` | `AltId` | required | An Alt ID. |
| `multi_form_domains` | `frozenset[str] \| None` | required | The rule-6 exemptions, or None for unknown. |

**Returns** `bool` -- True when rule 6 applies to its Kind.
<!-- /dict -->

**Does.** Every named type is single-form; a Proprietary Kind is unless its domain is exempt. With no set, a Proprietary Kind counts as exempt: a false conflict withholds a row, a missed one costs nothing the registry's own rules do not catch.

### `kind_key`

<!-- dict:eidr_core.altid_audit.kind_key -->
```python
def kind_key(alt: AltId) -> tuple[str, str, str]
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `alt` | `AltId` | required | An Alt ID. |

**Returns** `tuple[str, str, str]` -- `(type, domain, value)`.
<!-- /dict -->

**Does.** The R8 identity of an Alt ID: Kind plus value, a blank domain matching only blank.

### `same_relation`

<!-- dict:eidr_core.altid_audit.same_relation -->
```python
def same_relation(existing: set[str], relation: str) -> bool
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `existing` | `set[str]` | required | The relations a record already carries the Alt ID under. |
| `relation` | `str` | required | The relation the source asserts. |

**Returns** `bool` -- True when they match.
<!-- /dict -->

**Does.** Compares relations with blank and `IsSameAs` as one, otherwise case-insensitively. The test behind rule 7.

### `AliasResolution` (class)

<!-- dict:eidr_core.altid_audit.AliasResolution -->
```python
class AliasResolution(NamedTuple)
```

Defined in `src/eidr_core/altid_audit/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `target` | `str` | required | Where the chain ends (the ID itself when it is not an alias). |
| `depth` | `int` | required | Hops followed. |
| `exceeded` | `bool` | required | True when the chain hit the depth cap or cycled. |
<!-- /dict -->

**Does.** Where an asserted EIDR ID actually points.

### `AltId` (class)

<!-- dict:eidr_core.altid_audit.AltId -->
```python
class AltId(NamedTuple)
```

Defined in `src/eidr_core/altidtool_io/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `alt_type` | `str` | required | The AltIDTool Type, in the registry's casing (`IMDB`, `Proprietary`). |
| `domain` | `str` | required | The domain for a Proprietary Kind; `""` for a named type. |
| `value` | `str` | required | The identifier. |
| `relation` | `str` | `""` | The asserted relation; blank means IsSameAs. |
| `source` | `str` | `""` | Where the Alt ID came from (a sheet's column header), quoted in findings; no part in the audit. |

| Method | Signature | Purpose |
|---|---|---|
| `kind` | `def kind() -> tuple[str, str]` (property) | `(alt_type, domain)`: the Kind. |
<!-- /dict -->

**Does.** One Alt ID as its source asserts it. Field order is BMRtoAltID's, so its tuples pass unchanged.

### `AuditRow` (class)

<!-- dict:eidr_core.altid_audit.AuditRow -->
```python
class AuditRow(NamedTuple)
```

Defined in `src/eidr_core/altid_audit/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `sheet_row` | `int` | required | Identifies the row to the caller; carried, not used. |
| `row_id` | `str` | required | Identifies the row to the caller; carried, not used. |
| `asserted_raw` | `str` | required | The asserted ID as the source gave it, quoted in findings. |
| `asserted_id` | `str` | required | The valid asserted ID, upper-cased; `""` when absent or invalid. |
| `asserted_invalid` | `bool` | required | True when the source asserted an ID that is not valid. |
| `asserted_reason` | `str` | `""` | Why it is invalid (`ids.fault`'s text). |
| `alt_ids` | `tuple[AltId, ...]` | `()` | The row's Alt IDs, any reviewer relation already applied. |
| `reviewer_relation` | `str` | `""` | The reviewer's relation applied to the Alt IDs, for the `REVIEWER_RELATION_APPLIED` finding. |
| `relation_overrides` | `tuple[str, ...]` | `()` | The `source`s whose own relation the reviewer's replaced. |
| `reviewer_relation_mismatch` | `str` | `""` | When the reviewer's `RELATION:` line named a record other than the asserted one: the finding's detail. Withholds the row. |
<!-- /dict -->

**Does.** One row to audit: the record it claims and the Alt IDs it carries.

### `Finding` (class)

<!-- dict:eidr_core.altid_audit.Finding -->
```python
class Finding(NamedTuple)
```

Defined in `src/eidr_core/altid_audit/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `error_class` | `str` | required | One of `FINDING_CLASSES`; BMRtoAltID's report vocabulary, spelling kept. |
| `alt_id` | `AltId \| None` | required | The Alt ID it is about; None for a row-level finding. |
| `detail` | `str` | required | Why, in words, for a report. |
| `effective_id` | `str` | `""` | The record the row would be written to (after aliases); `""` when none. |
| `relation` | `str` | `""` | The Alt ID's relation, or the reviewer's for `REVIEWER_RELATION_APPLIED`. |
| `conflicting` | `tuple[str, ...]` | `()` | The records involved, sorted. |
<!-- /dict -->

**Does.** One thing the audit found. Severity is the caller's: `INFO_CLASSES` are informational.

### `MirrorClient` (class)

<!-- dict:eidr_core.altid_audit.MirrorClient -->
```python
class MirrorClient
```

Defined in `src/eidr_core/altid_audit/__init__.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(conn: Any, *, alt_id_table: str = ALT_ID_TABLES[0], alias_status: str = "alias", max_alias_depth: int = 10) -> None` | Wraps a psycopg (2 or 3) connection to the PostgreSQL mirror, not any DB-API one: the SQL uses `ANY(%s)` and `unnest(%s::text[])`, and the cursor is used as a context manager; `alt_id_table` one of `ALT_ID_TABLES` (ValueError otherwise); `alias_status` the `content_core.status` of an alias; `max_alias_depth` the hop cap. |
| `assert_schema` | `def assert_schema() -> None` | Raises when the mirror's schema contract lacks a table or column this needs (`MIRROR_NEEDS`); call at startup. |
| `known_id_types` | `def known_id_types() -> dict[str, str]` | `{UPPERCASED type: the registry's casing}`, for a caller to canonicalise Types before the audit. |
| `resolve_aliases` | `def resolve_aliases(eidr_ids: list[str]) -> dict[str, AliasResolution]` | Follows each ID's alias chain, capped and cycle-guarded. |
| `lookup_alt_ids` | `def lookup_alt_ids(kinds: list[tuple[str, str, str]]) -> dict[tuple[str, str, str], set[str]]` | `{(type, domain, value): {content_id}}` over identity rows only; a blank domain matches the mirror's `''`. Driven by the plain `alt_id` index. |
| `existing_alt_ids` | `def existing_alt_ids(content_ids: list[str]) -> dict[str, dict[tuple[str, str, str], set[str]]]` | `{content_id: {(type, domain, value): {relation}}}`, every relation, NULL as `""`. |
<!-- /dict -->

**Does.** Batched, read-only mirror queries, three per batch. eidr-core declares no driver: open the connection yourself. Every query failure is a `MirrorError`.

**Notes.** `conn` is annotated `Any` (since 0.90.0, annotation only; no runtime change), on purpose: it is a PEP 249 connection (psycopg in production, sqlite3 in tests), and typing it would make every consumer install a driver's type stubs for an annotation.

### `MirrorError` (class)

<!-- dict:eidr_core.altid_audit.MirrorError -->
```python
class MirrorError(RuntimeError)
```

Defined in `src/eidr_core/altid_audit/__init__.py`.
<!-- /dict -->

**Does.** Any failure talking to the mirror. Never contained: it ends the run, because a run that went on would write rows that are clean only because their lookups never happened.

### `RowAudit` (class)

<!-- dict:eidr_core.altid_audit.RowAudit -->
```python
class RowAudit(NamedTuple)
```

Defined in `src/eidr_core/altid_audit/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `row` | `AuditRow` | required | The row audited. |
| `effective_id` | `str` | `""` | The record written to, after aliases; `""` when none. |
| `additions` | `tuple[AltIdRow, ...]` | `()` | The lines safe to write, as `AltIdRow`s. |
| `findings` | `tuple[Finding, ...]` | `()` | Everything found, in the order found. |
| `collateral` | `tuple[AltId, ...]` | `()` | Under quarantine `"row"`: the Alt IDs withheld only because another on the row is in conflict. |
| `clean` | `bool` | `False` | True when no finding questions which record the row is (rule 7 and emission findings do not). |
| `error` | `BaseException \| None` | `None` | An unexpected exception contained to this row; when set, everything else is empty and the tallies zero. |
| `audited` | `int` | `0` | Alt IDs tested for identity. |
| `skipped` | `int` | `0` | Alt IDs passed untested (a relation other than IsSameAs). |
| `already_present` | `int` | `0` | Alt IDs already on the record under the same relation: skipped silently. |
| `relation_conflicts` | `int` | `0` | `ALT_ID_RELATION_CONFLICT`s: Alt IDs on the record under another relation (rule 7), and every copy of a value the source offers under two relations (2026-11-24). |
| `already_contributed` | `int` | `0` | Alt IDs the `contributed` gate held back. |
| `alias_followed` | `bool` | `False` | True when the asserted ID was an alias and its target was used. |
| `research` | `tuple[Research, ...]` | `()` | The values withheld because the record would hold two different identity values of one single-form Kind, one entry each, for the Help Desk (operator, 2026-11-24). Empty with no record or a row-level finding. |

| Method | Signature | Purpose |
|---|---|---|
| `lines` | `def lines() -> list[str]` (property) | `additions` as AltIDTool lines, without line ends. |
<!-- /dict -->

**Does.** The audit of one row.

### `ALT_ID_TABLES` (constant)

<!-- dict:eidr_core.altid_audit.ALT_ID_TABLES -->
Defined in `src/eidr_core/altid_audit/__init__.py`.

**Value** `ALT_ID_TABLES = ("content_alternate_ids_self", "content_alternate_ids")` -- the two mirror tables of Alt IDs; `_self` is the default (Alt IDs are never inherited, so they hold the same values).
<!-- /dict -->

### `DEFAULT_BATCH_ALT_IDS` (constant)

<!-- dict:eidr_core.altid_audit.DEFAULT_BATCH_ALT_IDS -->
Defined in `src/eidr_core/altid_audit/__init__.py`.

**Value** `DEFAULT_BATCH_ALT_IDS = 20_000` -- Alt IDs per mirror batch.
<!-- /dict -->

### `FINDING_CLASSES` (constant)

<!-- dict:eidr_core.altid_audit.FINDING_CLASSES -->
Defined in `src/eidr_core/altid_audit/__init__.py`.

**Value** `FINDING_CLASSES = frozenset({ "INVALID_ASSERTED_ID", "ALIAS_DEPTH_EXCEEDED", "REVIEWER_RELATION_MISMATCH"...` -- every class a `Finding` can carry.
<!-- /dict -->

### `INFO_CLASSES` (constant)

<!-- dict:eidr_core.altid_audit.INFO_CLASSES -->
Defined in `src/eidr_core/altid_audit/__init__.py`.

**Value** `INFO_CLASSES = frozenset({"UNASSERTED_RESOLVED", "REVIEWER_RELATION_APPLIED"})` -- the two informational classes: something learned, not something wrong.
<!-- /dict -->

### `IS_SAME_AS` (constant)

<!-- dict:eidr_core.altid_audit.IS_SAME_AS -->
Defined in `src/eidr_core/altidtool_io/__init__.py`.

**Value** `IS_SAME_AS = "IsSameAs"` -- the identity relation's name; blank means the same.
<!-- /dict -->

### `MIRROR_NEEDS` (constant)

<!-- dict:eidr_core.altid_audit.MIRROR_NEEDS -->
Defined in `src/eidr_core/altid_audit/__init__.py`.

**Value** `MIRROR_NEEDS = { "content_core": ["content_id", "status", "target_id"], "content_alternate_ids_self": ...` -- the mirror tables and columns the client reads, for `db_schemas.assert_tables`.
<!-- /dict -->

### `Research` (class)

<!-- dict:eidr_core.altid_audit.Research -->
```python
class Research(NamedTuple)
```

Defined in `src/eidr_core/altid_audit/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | The record the value was offered for (after aliases). |
| `alt_id` | `AltId` | required | The withheld Alt ID, its `source` naming where it came from. |
| `offered` | `tuple[str, ...]` | required | Every distinct identity value of the Kind the source offered for the record, sorted, this one included. More than one: the source contradicts itself. |
| `on_record` | `tuple[str, ...]` | required | The identity values of the Kind the record already claims, sorted. A value here not in `offered`: the source contradicts the record. |
| `reason` | `str` | required | The `SAME_KIND_CONFLICT` finding text; both, joined, when the value conflicts on the row and with the record. |
<!-- /dict -->

**Does.** One rival value withheld under rule 6, as an entry for the Help Desk's research list (`RowAudit.research`; operator, 2026-11-24: "Keep the duplicate IDs out of the registry. Create a research report for the Help Desk to resolve each and decide how to handle."). Data only: the report's shape is the caller's. Built from the `SAME_KIND_CONFLICT` findings, so the list and the findings agree; the multi-form Kinds never appear. Nothing needs to remember it: the ladder withholds the rivals on every run while the source offers them, and once the Help Desk puts a value on the record rule 7 stops it being proposed again.

## `eidr_core.lookup`

<!-- dict-module:eidr_core.lookup -->
Source `src/eidr_core/lookup/__init__.py`. Public names: 6 functions, 2 classes, 1 constant (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Registry lookups against the mirror that more than one tool needs: where an EIDR ID's alias chain ends and why it stops there, the current status of records, every record that claims a source ID as identity, and the seasons registered under a series. Reconciliation plan component C1, ruled in eidr-core-ops `PHASE2-3-INTERFACES-2026-10-15.md`. Extracted from eidr-imdb's `live_statuses` and the portfolio's three alias followers (eidr-wikidata's `resolve_alias_chain` and `pair_validator`, BMRtoAltID's), and checked against them before release on the live mirror: all 50,902 aliases, 2,000 valid records, the tombstone and a missing ID gave the same targets, with the reason for each stop added. The tombstone, cycles, dangling aliases and the depth cap all show up in `AliasResult.outcome`, and only `"live"` is usable.

**Use it when.** 
* You are about to point at, write to or propose an EIDR ID you read from a source or a stored pull: `resolve_aliases`, then use only `usable` results.
* A batch must name only valid records (the 2026-09-13 ruling): `live_status` at build time, not your stored copy.
* You need every record that claims an IMDb, Wikidata or other source ID as identity: `claimants` / `claimants_of`. It never chooses one for you.
* R9: before manufacturing a Season row, `seasons_under(series, number)`.

**Do not use it when.** 
* You are auditing Alt IDs for an AltIDTool file: that is `altid_audit`, which runs its own batched lookups.
* You need a record's metadata: the mirror's record builders (eidr-wikidata, BMR-Review) or the registry, not this module.
* Never take the first claimant as the answer: the list is sorted, not ranked.

**Used by.**
<!-- dict-usedby:eidr_core.lookup -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: `resolve_alias`
* **eidr-imdb**: `claimants_of`, `live_status`, `resolve_aliases`, `seasons_under`
* **eidr-wikidata**: `resolve_aliases`
* **XML_to_JSON**: `resolve_alias`
<!-- /dict-usedby -->

### `claimants`

<!-- dict:eidr_core.lookup.claimants -->
```python
def claimants(alt_type: str, value: str, *, conn, domain: str | None = None, alt_id_table: str = "content_alternate_ids_self") -> list[Claimant]
```

Defined in `src/eidr_core/lookup/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `alt_type` | `str` | required | The Alt ID Type (`IMDB`, `Proprietary`, ...). |
| `value` | `str` | required | The source ID. |
| `conn` | - | required (keyword-only) | A DB-API connection to the mirror. |
| `domain` | `str \| None` | `None` (keyword-only) | The domain for a Proprietary Kind; None or `""` for a named type (blank matches only blank). |
| `alt_id_table` | `str` | `"content_alternate_ids_self"` (keyword-only) | `content_alternate_ids_self` (default) or `content_alternate_ids`; anything else raises ValueError. |

**Returns** `list[Claimant]` -- every identity claimant, sorted by EIDR ID; `[]` when none.
<!-- /dict -->

**Does.** Returns every record that carries the value as an identity Alt ID (relation blank or IsSameAs), with its live status and alias resolution. It never chooses one: a caller that cannot point at a single parent points at the in-sheet row instead.

### `claimants_of`

<!-- dict:eidr_core.lookup.claimants_of -->
```python
def claimants_of(kinds: Sequence[tuple[str, str, str]], *, conn, alt_id_table: str = "content_alternate_ids_self", max_depth: int = 10) -> dict[tuple[str, str, str], list[Claimant]]
```

Defined in `src/eidr_core/lookup/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `kinds` | `Sequence[tuple[str, str, str]]` | required | `(alt_type, domain, value)` keys; a blank domain matches only blank. |
| `conn` | - | required (keyword-only) | A DB-API connection to the mirror. |
| `alt_id_table` | `str` | `"content_alternate_ids_self"` (keyword-only) | As for `claimants`. |
| `max_depth` | `int` | `10` (keyword-only) | Alias hops to follow for each claimant. |

**Returns** `dict[tuple[str, str, str], list[Claimant]]` -- `{key: [Claimant, ...]}` for every key asked, `[]` for an unclaimed one.
<!-- /dict -->

**Does.** The batched form of `claimants`: one identity query, one status query and one alias walk for the whole batch. The identity query is driven by the mirror's plain `alt_id` index.

### `live_status`

<!-- dict:eidr_core.lookup.live_status -->
```python
def live_status(ids: Iterable[str], *, conn) -> dict[str, str | None]
```

Defined in `src/eidr_core/lookup/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `ids` | `Iterable[str]` | required | EIDR IDs. |
| `conn` | - | required (keyword-only) | A DB-API connection to the mirror. |

**Returns** `dict[str, str | None]` -- `{eidr_id: status}` for the IDs the mirror holds (`None` for a NULL status); an unknown ID is absent.
<!-- /dict -->

**Does.** Reads the mirror's current status in one query. Use it at batch-build time, because a stored pull goes stale at about one merge every two days (eidr-imdb, 2026-09-21).

### `resolve_alias`

<!-- dict:eidr_core.lookup.resolve_alias -->
```python
def resolve_alias(eidr_id: str, *, conn, max_depth: int = 10) -> AliasResult
```

Defined in `src/eidr_core/lookup/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | An EIDR ID. |
| `conn` | - | required (keyword-only) | A DB-API connection to the mirror. |
| `max_depth` | `int` | `10` (keyword-only) | Hops to follow before reporting `exceeded`. |

**Returns** `AliasResult` -- where the chain stops and why.
<!-- /dict -->

**Does.** `resolve_aliases` for one ID.

### `resolve_aliases`

<!-- dict:eidr_core.lookup.resolve_aliases -->
```python
def resolve_aliases(ids: Iterable[str], *, conn, max_depth: int = 10) -> dict[str, AliasResult]
```

Defined in `src/eidr_core/lookup/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `ids` | `Iterable[str]` | required | EIDR IDs; blanks are skipped, duplicates asked once. |
| `conn` | - | required (keyword-only) | A DB-API connection to the mirror. |
| `max_depth` | `int` | `10` (keyword-only) | Hops to follow before reporting `exceeded`. |

**Returns** `dict[str, AliasResult]` -- `{eidr_id: AliasResult}` for every ID asked.
<!-- /dict -->

**Does.** Follows each chain breadth-first, with one query per level rather than one per ID, and says why each one stopped: `live`, `tombstoned` (it reached `ids.TOMBSTONE_ID`, so the record was deleted), `cycle`, `missing` (an ID on the chain has no record; the mirror holds 8 dangling aliases) or `exceeded`.

### `seasons_under`

<!-- dict:eidr_core.lookup.seasons_under -->
```python
def seasons_under(series_id: str, season_number: int, *, conn) -> list[str]
```

Defined in `src/eidr_core/lookup/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `series_id` | `str` | required | The Series record's EIDR ID. |
| `season_number` | `int` | required | The season number (`seasons.sequence_number`). |
| `conn` | - | required (keyword-only) | A DB-API connection to the mirror. |

**Returns** `list[str]` -- the valid Season records with that number under the series, sorted; `[]` for none.
<!-- /dict -->

**Does.** R9's lookup-first step. It returns a list because the registry can hold two valid seasons with the same number under one series (measured: it does). Aliased seasons are left out.

### `AliasResult` (class)

<!-- dict:eidr_core.lookup.AliasResult -->
```python
class AliasResult(NamedTuple)
```

Defined in `src/eidr_core/lookup/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `target` | `str` | required | Where the chain stopped, whatever the outcome. |
| `chain` | `tuple[str, ...]` | required | The IDs followed, from the one asked about to `target`. |
| `outcome` | `str` | required | One of `OUTCOMES`. |

| Method | Signature | Purpose |
|---|---|---|
| `usable` | `def usable() -> bool` (property) | True only for `live`. |
<!-- /dict -->

**Does.** Where an EIDR ID points, the IDs on the way, and why the chain stopped there.

### `Claimant` (class)

<!-- dict:eidr_core.lookup.Claimant -->
```python
class Claimant(NamedTuple)
```

Defined in `src/eidr_core/lookup/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | The claiming record. |
| `status` | `str \| None` | required | Its mirror status now (`valid`, `alias`, or None). |
| `alias` | `AliasResult` | required | Its alias resolution. |
<!-- /dict -->

**Does.** A record carrying a source ID as an identity Alt ID.

### `OUTCOMES` (constant)

<!-- dict:eidr_core.lookup.OUTCOMES -->
Defined in `src/eidr_core/lookup/__init__.py`.

**Value** `OUTCOMES = ("live", "tombstoned", "cycle", "missing", "exceeded")` -- why an alias chain stopped: only `live` names a usable record.
<!-- /dict -->

## `eidr_core.swap`

<!-- dict-module:eidr_core.swap -->
Source `src/eidr_core/swap/__init__.py`. Public names: 4 functions, 1 constant (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The non-Abstraction swap: when the record claiming a source ID (an IMDb title, a Wikidata item) is a Performance, Edit or Manifestation, the row proposes its Abstraction ancestor instead and `Operator's Notes` opens with the fixed `SWAPPED:` note; with no valid ancestor, the claim goes to the Help-Desk path (operator rulings 2026-09-13 and 2026-09-21). Reconciliation plan component C9, extracted from the two copies eidr-imdb and eidr-wikidata carried, and checked against both on the live mirror before release: 21,548 Edits, Manifestations and Clips, the same ancestors, decisions and notes.

**Use it when.** 
* You build a BMR batch row from a source ID's claimant: `abstraction_ancestors` for the non-Abstraction claimants, `plan_swaps` for the decision, `swap_note` for the note.
* A pairing a human approved must not be re-pointed: pass it in `verified`.

**Do not use it when.** 
* You want to drop or de-duplicate rows that end up proposing the same Abstraction: the operator overruled that, and BMR-Review decides between them.
* Never reword the note: BMR-Review's "Swapped original" control parses `SWAP_NOTE` exactly.

**Used by.**
<!-- dict-usedby:eidr_core.swap -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **eidr-imdb**: `abstraction_ancestors`, `is_work_level`, `plan_swaps`, `SWAP_NOTE`
* **eidr-wikidata**: `abstraction_ancestors`
<!-- /dict-usedby -->

### `abstraction_ancestors`

<!-- dict:eidr_core.swap.abstraction_ancestors -->
```python
def abstraction_ancestors(eidr_ids: Iterable[str], *, conn, max_depth: int = 12) -> dict[str, str | None]
```

Defined in `src/eidr_core/swap/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_ids` | `Iterable[str]` | required | Non-Abstraction EIDR IDs; blanks are skipped. |
| `conn` | - | required (keyword-only) | A DB-API connection to the mirror. |
| `max_depth` | `int` | `12` (keyword-only) | Parent hops before giving up; a cycle ends as no ancestor. |

**Returns** `dict[str, str | None]` -- `{eidr_id: ancestor or None}`.
<!-- /dict -->

**Does.** Walks up `edits`, `manifestations` and `clips` `parent_id` from each record's parent to the first Abstraction, and returns it only if its status is `valid`. One query per child table and one status query per level.

### `plan_swaps`

<!-- dict:eidr_core.swap.plan_swaps -->
```python
def plan_swaps(claims: Iterable[tuple[str, str]], structural_types: Mapping[str, str | None], ancestors: Mapping[str, str | None], *, verified: Collection[tuple[str, str]] = frozenset(), referent_types: Mapping[str, str | None] | None = None) -> dict[tuple[str, str], tuple[str, str | None]]
```

Defined in `src/eidr_core/swap/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `claims` | `Iterable[tuple[str, str]]` | required | `(source_id, eidr_id)` pairs. |
| `structural_types` | `Mapping[str, str \| None]` | required | `{eidr_id: structural_type}`; missing or None means the mirror does not say. |
| `ancestors` | `Mapping[str, str \| None]` | required | `{eidr_id: ancestor}` from `abstraction_ancestors`. |
| `verified` | `Collection[tuple[str, str]]` | `frozenset()` (keyword-only) | Claims a human approved; they are kept as they are. |
| `referent_types` | `Mapping[str, str \| None] \| None` | `None` (keyword-only) | `{eidr_id: referent_type}`. Pass it: it is what keeps a Performance Compilation. Left out, the answer is the Abstraction-only one. |

**Returns** `dict[tuple[str, str], tuple[str, str | None]]` -- `{claim: (decision, ancestor)}`, the decision one of `KEEP`, `SWAP`, `HELPDESK`.
<!-- /dict -->

**Does.** Decides each claim: KEEP for an Abstraction, an unknown type or a verified claim; SWAP with the ancestor otherwise, when there is one; HELPDESK when there is none. It never looks at the other claimants of the same source ID. Pure.

### `swap_note`

<!-- dict:eidr_core.swap.swap_note -->
```python
def swap_note(asserted: str, structural_type: str, ancestor: str) -> str
```

Defined in `src/eidr_core/swap/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `asserted` | `str` | required | The claimant the source asserted. |
| `structural_type` | `str` | required | Its structural type. |
| `ancestor` | `str` | required | The Abstraction ancestor proposed instead. |

**Returns** `str` -- the `SWAPPED:` note.
<!-- /dict -->

**Does.** Formats `SWAP_NOTE`.

### `SWAP_NOTE` (constant)

<!-- dict:eidr_core.swap.SWAP_NOTE -->
Defined in `src/eidr_core/swap/__init__.py`.

**Value** `SWAP_NOTE = "SWAPPED: asserted {asserted} ({structural_type}) -> " "Abstraction ancestor {ancestor}"` -- the fixed note form BMR-Review's "Swapped original" control parses.
<!-- /dict -->

### `is_work_level`

<!-- dict:eidr_core.swap.is_work_level -->
```python
def is_work_level(structural_type: str | None, referent_type: str | None) -> bool
```

Defined in `src/eidr_core/swap/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `structural_type` | `str \| None` | required | The record's structural type (`Abstraction`, `Performance`, ...); case and surrounding space ignored. |
| `referent_type` | `str \| None` | required | The record's referent type (`Movie`, `Compilation`, ...); case and surrounding space ignored. |

**Returns** `bool` -- True for an Abstraction and for any Compilation.
<!-- /dict -->

**Does.** Answers "does this record stand for the work itself?", the question behind every swap decision. Use it instead of comparing the structural type with `Abstraction`: a Compilation is a title record whether it is an Abstraction or a Performance (operator, 2026-12-16), and a Performance Compilation has no parent to swap to.

## `eidr_core.bmr_rows`

<!-- dict-module:eidr_core.bmr_rows -->
Source `src/eidr_core/bmr_rows/__init__.py`. Public names: 8 functions, 9 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Helpers that the tools which build inbound BMR sheets (eidr-imdb, eidr-wikidata) each re-implemented: the two unconfirmed-ID columns of ruling R1, repeating families as numbered columns, files of about 5,000 rows (a guideline against the BMR tool's memory errors) with each Series tree kept whole, and one separator for Operator's Notes. Reconciliation plan component C2, ruled in eidr-core-ops `PHASE2-3-INTERFACES-2026-10-15.md`. Routing stays `bmr_io.template_for_creation_type`, writing stays `bmr_io.write_sheet`, and Country of Origin is `codes.country_list`.

**Use it when.** 
* You split a sheet's rows into files for the BMR tool: `chunk_rows` with `starts_tree` for episodic rows.
* You write the R1 columns: `UNCONFIRMED_ID_COLUMNS` as `write_sheet`'s `extra_columns`, `registry_ids_cell` for the value.
* You build Operator's Notes from several parts: `join_notes`.
* Your rows hold families as lists: `number_families` before `write_sheet`.

**Do not use it when.** 
* You need the row defaults that wait on the operator (a silent work's language; Registrant and Metadata Authority on inbound sheets) or the episodic ordering: not here yet.
* You want to pre-fill `Assigned EIDR ID`: ruling R2 says inbound sheets leave it empty.

**Used by.**
<!-- dict-usedby:eidr_core.bmr_rows -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **eidr-imdb**: `chunk_rows`, `IMDB_PARTY`, `join_notes`, `original_languages`, `registrant_party`, `registry_ids_cell`, `REGISTRY_IDS_COLUMN`, `title_language`, `UNCONFIRMED_ID_COLUMNS`, (the module)
* **eidr-wikidata**: `EIDR_CATALOG_PARTY`, `original_languages`, `registrant_party`
<!-- /dict-usedby -->

### `chunk_rows`

<!-- dict:eidr_core.bmr_rows.chunk_rows -->
```python
def chunk_rows(rows: Sequence[R], *, limit: int = BMR_ROW_LIMIT, starts_tree: Callable[[R], bool] | None = None) -> list[list[R]]
```

Defined in `src/eidr_core/bmr_rows/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rows` | `Sequence[R]` | required | Rows in tree order (a parent before its children). |
| `limit` | `int` | `BMR_ROW_LIMIT` (keyword-only) | Most rows in one file. |
| `starts_tree` | `Callable[[R], bool] \| None` | `None` (keyword-only) | True for a row that opens a tree (a Series); None cuts every `limit` rows. |

**Returns** `list[list[R]]` -- the chunks, in order.
<!-- /dict -->

**Does.** Splits rows into files of at most `limit` rows. With `starts_tree`, trees are never split: a chunk closes BEFORE a tree that would take it over the limit, so only a chunk holding a single oversized tree can exceed it (check `len(chunk) > limit`). eidr-wikidata's own split closed only after reaching the limit, so its files overshot (5,143 rows on 2026-10-16); on that run's 17,340 episodic rows this gives 4,867, 4,897, 4,951 and 2,625.

### `join_notes`

<!-- dict:eidr_core.bmr_rows.join_notes -->
```python
def join_notes(*parts: str | None) -> str
```

Defined in `src/eidr_core/bmr_rows/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `*parts` | `str \| None` | - | Note parts; blanks and None are skipped. |

**Returns** `str` -- the Operator's Notes value.
<!-- /dict -->

**Does.** Joins the parts with `" | "`, a `SWAPPED:` note moved first, because BMR-Review's control parses the opening of the cell.

### `number_families`

<!-- dict:eidr_core.bmr_rows.number_families -->
```python
def number_families(row: Mapping[str, Any], family_members: Mapping[str, Sequence[str]]) -> dict[str, Any]
```

Defined in `src/eidr_core/bmr_rows/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `row` | `Mapping[str, Any]` | required | A row whose family values are lists of tuples. |
| `family_members` | `Mapping[str, Sequence[str]]` | required | `{row key: (member header, ...)}` for the family keys. |

**Returns** `dict[str, Any]` -- the row as `{column: value}`.
<!-- /dict -->

**Does.** Expands each family list to `"<Member> <n>"` columns and omits empty members, so the writer neither writes empty strings nor counts them toward the width. Extracted from eidr-imdb `sheet.numbered`; identical on its rows.

### `registry_ids_cell`

<!-- dict:eidr_core.bmr_rows.registry_ids_cell -->
```python
def registry_ids_cell(eidr_ids: Iterable[str]) -> str
```

Defined in `src/eidr_core/bmr_rows/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_ids` | `Iterable[str]` | required | The EIDR IDs of every record carrying the source ID (`lookup.claimants`). |

**Returns** `str` -- the `Registry EIDR ID(s)` value.
<!-- /dict -->

**Does.** De-duplicates, sorts and joins the IDs with `" | "` (R1), so the cell does not change with query order.

### `BMR_ROW_LIMIT` (constant)

<!-- dict:eidr_core.bmr_rows.BMR_ROW_LIMIT -->
Defined in `src/eidr_core/bmr_rows/__init__.py`.

**Value** `BMR_ROW_LIMIT = 5_000` -- rows per file: the safe guideline for wide rows against the BMR tool's memory errors (operator, 2026-10-17); a default-template sheet can go to about 25,000. Not a hard cutoff.
<!-- /dict -->

### `NOTE_SEPARATOR` (constant)

<!-- dict:eidr_core.bmr_rows.NOTE_SEPARATOR -->
Defined in `src/eidr_core/bmr_rows/__init__.py`.

**Value** `NOTE_SEPARATOR = " \| "` -- the one separator for Operator's Notes and the Registry EIDR ID(s) cell.
<!-- /dict -->

### `REGISTRY_IDS_COLUMN` (constant)

<!-- dict:eidr_core.bmr_rows.REGISTRY_IDS_COLUMN -->
Defined in `src/eidr_core/bmr_rows/__init__.py`.

**Value** `REGISTRY_IDS_COLUMN = "Registry EIDR ID(s)"` -- R1's column of the EIDR records that carry the source ID.
<!-- /dict -->

### `SOURCE_ASSERTED_COLUMN` (constant)

<!-- dict:eidr_core.bmr_rows.SOURCE_ASSERTED_COLUMN -->
Defined in `src/eidr_core/bmr_rows/__init__.py`.

**Value** `SOURCE_ASSERTED_COLUMN = "Source-Asserted EIDR ID"` -- R1's column of the EIDR ID the source itself asserts (Wikidata P2704; empty for IMDb).
<!-- /dict -->

### `UNCONFIRMED_ID_COLUMNS` (constant)

<!-- dict:eidr_core.bmr_rows.UNCONFIRMED_ID_COLUMNS -->
Defined in `src/eidr_core/bmr_rows/__init__.py`.

**Value** `UNCONFIRMED_ID_COLUMNS = (SOURCE_ASSERTED_COLUMN, REGISTRY_IDS_COLUMN)` -- both R1 columns, in order, for `write_sheet`'s `extra_columns`.
<!-- /dict -->

### `original_languages`

<!-- dict:eidr_core.bmr_rows.original_languages -->
```python
def original_languages(languages: Iterable[str] | None, *, silent: bool = False, no_language_material: bool = False) -> list[tuple[str, str]]
```

Defined in `src/eidr_core/bmr_rows/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `languages` | `Iterable[str] \| None` | required | The work's languages as the source states them. |
| `silent` | `bool` | `False` (keyword-only) | True for a silent work: every language gets mode Visual (intertitles are language material). |
| `no_language_material` | `bool` | `False` (keyword-only) | True only for material with no narrative language at all (actualities, stock footage): gives `zxx`. |

**Returns** `list[tuple[str, str]]` -- `(Original Language, Language Mode)` pairs.
<!-- /dict -->

**Does.** Builds the Original Language family under the operator's 2026-10-17 ruling: the stated languages, de-duplicated, or `und` when none is known; mode Visual for a silent work, Audio otherwise; `zxx` only with `no_language_material`. eidr-wikidata wrote `zxx` for every silent work, which the ruling corrects.

### `registrant_party`

<!-- dict:eidr_core.bmr_rows.registrant_party -->
```python
def registrant_party(member_party: str | None = None) -> str
```

Defined in `src/eidr_core/bmr_rows/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `member_party` | `str \| None` | `None` | The source's own Party ID when the source is an EIDR member (`IMDB_PARTY` for IMDb). |

**Returns** `str` -- the Registrant Party ID.
<!-- /dict -->

**Does.** Returns the member party, or `EIDR_CATALOG_PARTY` for a non-member source such as Wikidata (operator, 2026-10-17). Inbound rows carry no Metadata Authority.

### `title_language`

<!-- dict:eidr_core.bmr_rows.title_language -->
```python
def title_language(title: str | None, language: str | None = None) -> str
```

Defined in `src/eidr_core/bmr_rows/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `title` | `str \| None` | required | The row's title. |
| `language` | `str \| None` | `None` | Its stated language, if any. |

**Returns** `str` -- the Title Language value.
<!-- /dict -->

**Does.** Returns the stated language, `und` for a title without one, and nothing when there is no title.

### `EIDR_CATALOG_PARTY` (constant)

<!-- dict:eidr_core.bmr_rows.EIDR_CATALOG_PARTY -->
Defined in `src/eidr_core/bmr_rows/__init__.py`.

**Value** `EIDR_CATALOG_PARTY = "10.5237/FFDA-9947"` -- the EIDR Catalog party, the Registrant for records from a source that is not an EIDR member.
<!-- /dict -->

### `IMDB_PARTY` (constant)

<!-- dict:eidr_core.bmr_rows.IMDB_PARTY -->
Defined in `src/eidr_core/bmr_rows/__init__.py`.

**Value** `IMDB_PARTY = "10.5237/27B2-6941"` -- IMDb's Party ID (IMDb is an EIDR member), the Registrant for IMDb-sourced records.
<!-- /dict -->

### `cap_credits`

<!-- dict:eidr_core.bmr_rows.cap_credits -->
```python
def cap_credits(directors: Iterable[str] | None, actors: Iterable[str] | None) -> tuple[list[str], list[str]]
```

Defined in `src/eidr_core/bmr_rows/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `directors` | `Iterable[str] \| None` | required | All directors. |
| `actors` | `Iterable[str] \| None` | required | All actors. |

**Returns** `tuple[list[str], list[str]]` -- the first 2 directors and the first 4 actors.
<!-- /dict -->

**Does.** Cuts credits for a BMR row (operator, 2026-10-18; the EIDR API takes at most 4 actors). Only for writing a row: matching and voting use the full lists.

### `BMR_MAX_ACTORS` (constant)

<!-- dict:eidr_core.bmr_rows.BMR_MAX_ACTORS -->
Defined in `src/eidr_core/bmr_rows/__init__.py`.

**Value** `BMR_MAX_ACTORS = 4` -- actors on a BMR row (the EIDR API's limit).
<!-- /dict -->

### `BMR_MAX_DIRECTORS` (constant)

<!-- dict:eidr_core.bmr_rows.BMR_MAX_DIRECTORS -->
Defined in `src/eidr_core/bmr_rows/__init__.py`.

**Value** `BMR_MAX_DIRECTORS = 2` -- directors on a BMR row.
<!-- /dict -->

## `eidr_core.external.wikimedia`

<!-- dict-module:eidr_core.external.wikimedia -->
Source `src/eidr_core/external/wikimedia.py`. Public names: 8 functions, 1 class, 12 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Wikimedia's access rules for an unauthenticated Action API client, written once: a User-Agent with a contact (AC1), one request in flight across ALL of EIDR's programs at most 200 a minute with a 5 s pause after a slow one (AC2, AC9, through `RequestPacer`'s machine-wide scope), `Retry-After` honoured and passed on to the next request (AC3), gzip and `maxlag` (AC4). The first part of the shared Wikidata client (reconciliation C8), extracted from eidr-wikidata's Action API client and checked against it on every retry path; eidr-metadata-sources' integration package found the same rules in three programs. SPARQL: WDQS first, QLever's Wikidata endpoint only as a fallback (cleared 2026-10-18, OD-49, conditions QAC1-QAC6), every SPARQL request paced 1 s apart machine-wide (`sparql_pacer`, `SPARQL_CHAIN`).

**Use it when.** 
* Your program calls the Wikidata Action API (`wbgetentities`, `query`): build one `user_agent` and one `action_api_pacer`, and send every request through `action_api_json`.
* You need the endpoint names or the rule constants for a client of your own.

**Do not use it when.** 
* You query WDQS (SPARQL): `call_with_failover` over `SPARQL_CHAIN` with `classify_sparql_error`, each request inside `sparql_pacer().request()`.
* Never build a pacer of your own for the Action API, or a second User-Agent in the same program: AC9 counts EIDR as one client.

**Used by.**
<!-- dict-usedby:eidr_core.external.wikimedia -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `action_api_json`, `action_api_pacer`, `sparql_pacer`, `sparql_select`, `user_agent`
* **BMR-Review**: `action_api_json`, `action_api_pacer`, `ACTION_API_SCOPE`, `user_agent`, (the module)
* **eidr-dq**: `SPARQL_CHAIN`, `sparql_pacer`, `SPARQL_PREFIXES`, `sparql_request`, `sparql_select`
* **eidr-wikidata**: `ACTION_API`, `action_api_json`, `action_api_pacer`, `ACTION_API_SCOPE`, `GZIP_HEADERS`, `MaxLag`, `MAXLAG_SECONDS`, `MIN_429_WAIT_SECONDS`, `sparql_pacer`, (the module)
<!-- /dict-usedby -->

### `action_api_json`

<!-- dict:eidr_core.external.wikimedia.action_api_json -->
```python
def action_api_json(params: Mapping[str, Any], *, user_agent: str, pacer: RequestPacer, timeout: float = 30.0, attempts: int = 5, backoff: float = 1.0, endpoint: str = ACTION_API, opener: Callable[..., Any] | None = None, op_label: str = "action-api") -> dict[str, Any]
```

Defined in `src/eidr_core/external/wikimedia.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `params` | `Mapping[str, Any]` | required | The API parameters (`action`, `ids`, `props`, ...); `format=json` and `maxlag` are added. |
| `user_agent` | `str` | required (keyword-only) | From `user_agent`, one per program. |
| `pacer` | `RequestPacer` | required (keyword-only) | From `action_api_pacer` (or any `RequestPacer`). |
| `timeout` | `float` | `30.0` (keyword-only) | Seconds per request. |
| `attempts` | `int` | `5` (keyword-only) | Tries before giving up. |
| `backoff` | `float` | `1.0` (keyword-only) | Base of the chassis' exponential backoff. |
| `endpoint` | `str` | `ACTION_API` (keyword-only) | The API URL; `ACTION_API` by default. |
| `opener` | `Callable[..., Any] \| None` | `None` (keyword-only) | Injectable for tests; when None, `urllib.request.urlopen` looked up at call time (0.65.0), so patching it in a test works. |
| `op_label` | `str` | `"action-api"` (keyword-only) | Label in the retry log lines. |

**Returns** `dict[str, Any]` -- the decoded JSON answer.
<!-- /dict -->

**Does.** Sends one request under the rules and retries what is transient (maxlag, 429, 5xx, network errors) through `call_with_failover`, which honours `Retry-After` and a maxlag interval; `pacer.back_off` makes the next request wait too, whichever program sends it. Raises the last error when every try fails. Identical to eidr-wikidata's `_get_retry` on gzip, maxlag, 429 with and without `Retry-After`, 503, 400 and repeated 500s. A JSON body that is not an object raises `ValueError` at the boundary (since 0.89.0; it surfaced as an `AttributeError` in the caller), which `classify_action_api` reads as FATAL: no retry.

**Notes.** Since 0.90.0 the return is typed `dict[str, Any]` (bare `dict` before); annotation only, no runtime change.

### `action_api_pacer`

<!-- dict:eidr_core.external.wikimedia.action_api_pacer -->
```python
def action_api_pacer(min_interval: float = 0.3, *, scope_dir: str | None = None) -> RequestPacer
```

Defined in `src/eidr_core/external/wikimedia.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `min_interval` | `float` | `0.3` | Seconds between request starts; never below 0.3 (200 a minute). |
| `scope_dir` | `str \| None` | `None` (keyword-only) | Where the shared state lives; the system temp directory by default. |

**Returns** `RequestPacer` -- a pacer on `ACTION_API_SCOPE`.
<!-- /dict -->

**Does.** Builds a `RequestPacer` on the machine-wide Action API scope: one request in flight across every EIDR program, 0.3 s apart, 5 s after a request slower than 1 s. Every pacer built here shares one state, so building several is harmless.

### `classify_action_api`

<!-- dict:eidr_core.external.wikimedia.classify_action_api -->
```python
def classify_action_api(exc: Exception) -> str
```

Defined in `src/eidr_core/external/wikimedia.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `exc` | `Exception` | required | The exception from one attempt. |

**Returns** `str` -- `RETRY` or `FATAL`.
<!-- /dict -->

**Does.** Retries maxlag, 429, 5xx, network errors and timeouts; stops on anything else (a 400 for a bad request).

### `user_agent`

<!-- dict:eidr_core.external.wikimedia.user_agent -->
```python
def user_agent(program: str, version: str, contact: str) -> str
```

Defined in `src/eidr_core/external/wikimedia.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `program` | `str` | required | The program's name. |
| `version` | `str` | required | Its version. |
| `contact` | `str` | required | An email address or a full URL to reach EIDR. |

**Returns** `str` -- `"<program>/<version> (<contact>)"`.
<!-- /dict -->

**Does.** Builds the User-Agent AC1 requires; raises ValueError without a program, a version, or a contact that is an email address or a full URL.

### `MaxLag` (class)

<!-- dict:eidr_core.external.wikimedia.MaxLag -->
```python
class MaxLag(Exception)
```

Defined in `src/eidr_core/external/wikimedia.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(retry_after: float) -> None` | Holds the seconds to wait. |
<!-- /dict -->

**Does.** A maxlag refusal raised as an error with `retry_after`, so the chassis waits it out instead of taking the refusal for data.

### `ACTION_API` (constant)

<!-- dict:eidr_core.external.wikimedia.ACTION_API -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `ACTION_API = "https://www.wikidata.org/w/api.php"` -- the Wikidata Action API.
<!-- /dict -->

### `ACTION_API_SCOPE` (constant)

<!-- dict:eidr_core.external.wikimedia.ACTION_API_SCOPE -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `ACTION_API_SCOPE = "wikimedia-action-api"` -- the pacer scope every EIDR Action API client shares (AC9).
<!-- /dict -->

### `GZIP_HEADERS` (constant)

<!-- dict:eidr_core.external.wikimedia.GZIP_HEADERS -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `GZIP_HEADERS = {"Accept-Encoding": "gzip"}` -- the header that asks for gzip (AC4).
<!-- /dict -->

### `MAXLAG_SECONDS` (constant)

<!-- dict:eidr_core.external.wikimedia.MAXLAG_SECONDS -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `MAXLAG_SECONDS = 5` -- the `maxlag` value for non-interactive requests (AC4).
<!-- /dict -->

### `MIN_429_WAIT_SECONDS` (constant)

<!-- dict:eidr_core.external.wikimedia.MIN_429_WAIT_SECONDS -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `MIN_429_WAIT_SECONDS = 5.0` -- the wait after a 429 or 503 with no `Retry-After` (AC3).
<!-- /dict -->

### `WDQS_ENDPOINT` (constant)

<!-- dict:eidr_core.external.wikimedia.WDQS_ENDPOINT -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `WDQS_ENDPOINT = "https://query.wikidata.org/sparql"` -- the Wikidata Query Service, the one default SPARQL endpoint (AC8; QLever is not cleared).
<!-- /dict -->

### `sparql_pacer`

<!-- dict:eidr_core.external.wikimedia.sparql_pacer -->
```python
def sparql_pacer(*, scope_dir: str | None = None) -> RequestPacer
```

Defined in `src/eidr_core/external/wikimedia.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `scope_dir` | `str \| None` | `None` (keyword-only) | Where the shared state lives; the system temp directory by default. |

**Returns** `RequestPacer` -- a pacer on `SPARQL_SCOPE`.
<!-- /dict -->

**Does.** Builds a `RequestPacer` on the machine-wide SPARQL scope: one request in flight, at least 1 s between starts (QLever's QAC4), no slow pause. Extracted from eidr-wikidata `etiquette.sparql_pacer`, same scope name and numbers.

### `QLEVER_WIKIDATA_ENDPOINTS` (constant)

<!-- dict:eidr_core.external.wikimedia.QLEVER_WIKIDATA_ENDPOINTS -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `QLEVER_WIKIDATA_ENDPOINTS = ("https://qlever.cs.uni-freiburg.de/api/wikidata", "https://qlever.dev/api/wikidata")` -- QLever's Wikidata endpoint on both hosts (cleared as a fallback, OD-49; never another QLever dataset, QAC2).
<!-- /dict -->

### `SPARQL_CHAIN` (constant)

<!-- dict:eidr_core.external.wikimedia.SPARQL_CHAIN -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `SPARQL_CHAIN = (WDQS_ENDPOINT, QLEVER_WIKIDATA_ENDPOINTS[0])` -- the SPARQL chain for `call_with_failover`: WDQS, then QLever only when WDQS fails for that request (QAC1). Never QLever first, never for bulk work.
<!-- /dict -->

### `SPARQL_MIN_INTERVAL` (constant)

<!-- dict:eidr_core.external.wikimedia.SPARQL_MIN_INTERVAL -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `SPARQL_MIN_INTERVAL = 1.0` -- seconds between SPARQL request starts, for every caller (QAC4).
<!-- /dict -->

### `SPARQL_SCOPE` (constant)

<!-- dict:eidr_core.external.wikimedia.SPARQL_SCOPE -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `SPARQL_SCOPE = "wikidata-sparql"` -- the machine-wide SPARQL pacer scope every EIDR program shares.
<!-- /dict -->

### `classify_sparql_http`

<!-- dict:eidr_core.external.wikimedia.classify_sparql_http -->
```python
def classify_sparql_http(exc: Exception) -> str
```

Defined in `src/eidr_core/external/wikimedia.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `exc` | `Exception` | required | The exception from one SPARQL attempt. |

**Returns** `str` -- `RETRY`, `NEXT_ENDPOINT`, `OUTAGE` or `FATAL`.
<!-- /dict -->

**Does.** Classifies a urllib SPARQL failure: the shared outage signatures first, then 429/5xx retry, 400/414 the next endpoint, 401/403 stop, transport failures retry, anything else the shared default. Extracted from eidr-dq's `_classify_wdqs_error`.

### `sparql_request`

<!-- dict:eidr_core.external.wikimedia.sparql_request -->
```python
def sparql_request(endpoint: str, query: str, *, user_agent: str, timeout: float = 60.0, opener: Callable[..., Any] | None = None) -> dict[str, Any]
```

Defined in `src/eidr_core/external/wikimedia.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `endpoint` | `str` | required | The SPARQL endpoint URL. |
| `query` | `str` | required | The query, with `SPARQL_PREFIXES` prepended. |
| `user_agent` | `str` | required (keyword-only) | From `user_agent`. |
| `timeout` | `float` | `60.0` (keyword-only) | Seconds. |
| `opener` | `Callable[..., Any] \| None` | `None` (keyword-only) | Injectable for tests; `urllib.request.urlopen` at call time when None. |

**Returns** `dict[str, Any]` -- the decoded JSON results document.
<!-- /dict -->

**Does.** Sends one SPARQL request: GET or POST by host (`SPARQL_ENDPOINT_METHODS`), gzip asked for and decoded. Raises `ValueError` on a JSON body that is not an object: `null` because `call_with_failover` reserves None, anything else (since 0.89.0) because a SELECT result is always an object and the caller reads it as one.

**Notes.** Since 0.90.0 the return is typed `dict[str, Any]` (bare `dict` before); annotation only, no runtime change.

### `sparql_select`

<!-- dict:eidr_core.external.wikimedia.sparql_select -->
```python
def sparql_select(query: str, *, user_agent: str, pacer: RequestPacer | None = None, chain: tuple[str, ...] | list[str] = SPARQL_CHAIN, timeout: float = 60.0, max_retries: int = 3, outage_endpoints: set[str] | None = None, cooldowns: dict[str, float] | None = None, op_label: str = "sparql", opener: Callable[..., Any] | None = None) -> tuple[list[dict[str, Any]], str | None]
```

Defined in `src/eidr_core/external/wikimedia.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `query` | `str` | required | The query, with `SPARQL_PREFIXES` prepended. |
| `user_agent` | `str` | required (keyword-only) | From `user_agent`. |
| `pacer` | `RequestPacer \| None` | `None` (keyword-only) | A pacer; a new `sparql_pacer()` (the machine-wide one) when None. |
| `chain` | `tuple[str, ...] \| list[str]` | `SPARQL_CHAIN` (keyword-only) | Endpoints in order; `SPARQL_CHAIN` (WDQS, then QLever as fallback) by default. |
| `timeout` | `float` | `60.0` (keyword-only) | Seconds per request. |
| `max_retries` | `int` | `3` (keyword-only) | Attempts per endpoint. |
| `outage_endpoints` | `set[str] \| None` | `None` (keyword-only) | The cross-call outage memo of `call_with_failover`. |
| `cooldowns` | `dict[str, float] \| None` | `None` (keyword-only) | The cross-call Retry-After memo. |
| `op_label` | `str` | `"sparql"` (keyword-only) | Label in the retry log lines. |
| `opener` | `Callable[..., Any] \| None` | `None` (keyword-only) | Injectable for tests. |

**Returns** `tuple[list[dict[str, Any]], str | None]` -- `(bindings, endpoint_used)`; `([], None)` when the whole chain failed.
<!-- /dict -->

**Does.** Runs one SELECT across the chain, every attempt under the pacer (QLever's one-at-a-time, 1-s rule for every caller), and says which endpoint answered, so a caller can record what QLever served (OD-49 design ask).

**Notes.** Since 0.90.0 the bindings are typed `list[dict[str, Any]]` (bare `dict` before); annotation only, no runtime change.

### `SPARQL_ENDPOINT_METHODS` (constant)

<!-- dict:eidr_core.external.wikimedia.SPARQL_ENDPOINT_METHODS -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `SPARQL_ENDPOINT_METHODS: dict[str, str] = { "query.wikidata.org": "POST", "qlever.dev": "GET", "qlever.cs.uni-freiburg.de": "GET", }` -- the transport per endpoint host: QLever takes GET (it 308-redirects a POST), WDQS POST.
<!-- /dict -->

### `SPARQL_PREFIXES` (constant)

<!-- dict:eidr_core.external.wikimedia.SPARQL_PREFIXES -->
Defined in `src/eidr_core/external/wikimedia.py`.

**Value** `SPARQL_PREFIXES = """PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wdt: <http://www.wikidata.org/pr...` -- the PREFIX lines to prepend: WDQS predeclares them, QLever does not.
<!-- /dict -->

## `eidr_core.external.wikidata`

<!-- dict-module:eidr_core.external.wikidata -->
Source `src/eidr_core/external/wikidata.py`. Public names: 12 functions, 1 class, 16 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** A Wikidata entity read into BMR template fields (Template-22 headers, operator 2026-10-18), with the rules eidr-metadata-sources' integration package sets: deprecated rank never used, preferred before normal, the Release Date tiers with `RD:Pro;` for estimates and the P580 exception for Series and Season, P2441 never an Alternate Title, and each statement's references readable for OD-31. The second part of the shared Wikidata client (C8), extracted from eidr-wikidata's readers; on 200 live entities it gave the same dates, lengths, titles, alternate titles and item lists, except two cast lists where it drops a deprecated cast member, as the rule says. Pure: no network.

**Use it when.** 
* You fetched entities (`external.wikimedia.action_api_json`, `wbgetentities`) and want their BMR fields: `bmr_facts`, with the related people, company, language and country items as `related`.
* You match or vote against the mirror: use the FULL `Director` and `Actor` lists (operator, 2026-10-18).
* You need one rule on its own: `release_date`, `duration_minutes`, `title`, `alternate_titles`, `item_ids`, `references`.

**Do not use it when.** 
* You are writing a BMR row: cut the credits first with `bmr_rows.cap_credits` (2 directors, 4 actors; the EIDR API takes at most 4 actors).
* You need Wikidata's own classification of the work (P31 to Referent Type, the franchise and episodic rules): that is still eidr-wikidata's, the next part of C8.
* Never read a statement's value without `claims`: it is where deprecated rank is dropped.

**Used by.**
<!-- dict-usedby:eidr_core.external.wikidata -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Review**: (the module)
* **eidr-dq**: `imdb_qids`
* **eidr-wikidata**: `duration_minutes`, `duration_seconds`, `RETIRED_ID_REASONS`
<!-- /dict-usedby -->

### `alternate_titles`

<!-- dict:eidr_core.external.wikidata.alternate_titles -->
```python
def alternate_titles(entity: Mapping[str, Any], primary: str = "") -> list[tuple[str, str]]
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entity` | `Mapping[str, Any]` | required | A Wikidata entity as `wbgetentities` returns it. |
| `primary` | `str` | `""` | The primary title, to drop from the list. |

**Returns** `list[tuple[str, str]]` -- `(Alternate Title, Alt Title Language)` pairs.
<!-- /dict -->

**Does.** Aliases then labels, de-duplicated with case and punctuation folded, the primary title excluded; never P2441 (a literal translation is not a title the work is known by). An Alternate Title need not be a release title: any title third parties know the work by counts (operator, OD-36c2, 2026-10-19). Whether labels and aliases qualify is still with the operator (OD-47, examples with the operator); the behaviour is unchanged until then.

### `bmr_facts`

<!-- dict:eidr_core.external.wikidata.bmr_facts -->
```python
def bmr_facts(entity: Mapping[str, Any], related: Mapping[str, Any] | None = None, *, referent_type: str = "") -> dict[str, Any]
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entity` | `Mapping[str, Any]` | required | A Wikidata entity as `wbgetentities` returns it. |
| `related` | `Mapping[str, Any] \| None` | `None` | The fetched entities its statements point at (people, companies, language and country items), by QID. |
| `referent_type` | `str` | `""` (keyword-only) | The row's Referent Type, which decides the P580 exception. |

**Returns** `dict[str, Any]` -- `{Template-22 header: value}`: Title, Title Language, Alternate Title, Release Date, Registrant Extra (`RD:Pro;` for an estimate), Approx Length, Original Language, Country of Origin, Director, Actor, Associated Org.
<!-- /dict -->

**Does.** Reads the entity into BMR fields. Every director and actor is returned, for matching; cut them for a row with `bmr_rows.cap_credits`. Language codes are the items' ISO 639-1 (else Wikimedia) codes, unvalidated; countries are normalised (SU to SUHH). P407 is the language fallback unless P364 says "no value".

### `claims`

<!-- dict:eidr_core.external.wikidata.claims -->
```python
def claims(entity: Mapping[str, Any], prop: str, *, include_deprecated: bool = False) -> list[dict[str, Any]]
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entity` | `Mapping[str, Any]` | required | A Wikidata entity as `wbgetentities` returns it. |
| `prop` | `str` | required | A property ID. |
| `include_deprecated` | `bool` | `False` (keyword-only) | True keeps deprecated statements (never for a value). |

**Returns** `list[dict[str, Any]]` -- the statements, deprecated dropped, preferred first.
<!-- /dict -->

**Does.** Reads a property's statements under the package's rank rule; every other reader goes through it. Statements come back preferred first, then normal, then deprecated, in statement order within a rank; an unknown rank counts as normal.

**Notes.** Deprecated statements sort last since 0.89.0. Before, only preferred moved forward, so a deprecated statement listed before a normal one stayed ahead of it (and `external_ids` could keep its relation). Since 0.90.0 the return is typed `list[dict[str, Any]]` (bare `dict` before); annotation only, no runtime change.

### `duration_minutes`

<!-- dict:eidr_core.external.wikidata.duration_minutes -->
```python
def duration_minutes(entity: Mapping[str, Any]) -> int | None
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entity` | `Mapping[str, Any]` | required | A Wikidata entity as `wbgetentities` returns it. |

**Returns** `int | None` -- whole minutes, 1 or more, or None.
<!-- /dict -->

**Does.** Approx Length from P2047, stated in minutes, seconds or hours, rounded to whole minutes. Returns None when there is no usable statement, and since 0.130.0 also when the stated length is zero, negative or rounds to 0 (under 30 seconds): it never returns 0 (operator, 2026-12-29). For those, read `duration_seconds` and apply `eidr_core.length.under_30_seconds`.

### `item_ids`

<!-- dict:eidr_core.external.wikidata.item_ids -->
```python
def item_ids(entity: Mapping[str, Any], prop: str) -> list[str]
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entity` | `Mapping[str, Any]` | required | A Wikidata entity as `wbgetentities` returns it. |
| `prop` | `str` | required | A property ID. |

**Returns** `list[str]` -- the QIDs, by rank, de-duplicated.
<!-- /dict -->

**Does.** Reads the items a property names.

### `label`

<!-- dict:eidr_core.external.wikidata.label -->
```python
def label(entity: Mapping[str, Any] | None, lang: str = "en") -> str
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entity` | `Mapping[str, Any] \| None` | required | An entity, or None. |
| `lang` | `str` | `"en"` | A language code. |

**Returns** `str` -- the label, or "".
<!-- /dict -->

**Does.** Reads one label.

### `references`

<!-- dict:eidr_core.external.wikidata.references -->
```python
def references(claim: Mapping[str, Any]) -> list[tuple[str, str]]
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `claim` | `Mapping[str, Any]` | required | One statement. |

**Returns** `list[tuple[str, str]]` -- `(P248 or P143, item)` pairs.
<!-- /dict -->

**Does.** Says where Wikidata got the value (stated in, imported from), so a caller can tell an IMDb-derived value from an independent one (OD-31).

### `release_date`

<!-- dict:eidr_core.external.wikidata.release_date -->
```python
def release_date(entity: Mapping[str, Any], referent_type: str = "") -> ReleaseDate
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entity` | `Mapping[str, Any]` | required | A Wikidata entity as `wbgetentities` returns it. |
| `referent_type` | `str` | `""` | The row's Referent Type. |

**Returns** `ReleaseDate` -- date, estimate flag and source.
<!-- /dict -->

**Does.** Picks the Release Date: P577, then P580, then P571; within a property general statements before territory-specific ones, preferred before normal, deprecated never. Territory-specific dates, P571 and P580 (except on a Series or Season) are estimates (`RD:Pro;`).

### `title`

<!-- dict:eidr_core.external.wikidata.title -->
```python
def title(entity: Mapping[str, Any]) -> tuple[str, str]
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entity` | `Mapping[str, Any]` | required | A Wikidata entity as `wbgetentities` returns it. |

**Returns** `tuple[str, str]` -- `(Title, Title Language)`.
<!-- /dict -->

**Does.** P1476, else the English label; the language as two letters, `und` when none.

### `ReleaseDate` (class)

<!-- dict:eidr_core.external.wikidata.ReleaseDate -->
```python
class ReleaseDate(NamedTuple)
```

Defined in `src/eidr_core/external/wikidata.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `date` | `str` | required | YYYY or YYYY-MM-DD; "" for none. |
| `estimate` | `bool` | required | True when the date must carry `RD:Pro;`. |
| `source` | `str` | required | The property, with `+P291` for a territory-specific date. |
<!-- /dict -->

**Does.** A picked Release Date and how it was picked.

### `P_CAST_MEMBER` (constant)

<!-- dict:eidr_core.external.wikidata.P_CAST_MEMBER -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_CAST_MEMBER = "P161"` -- cast member.
<!-- /dict -->

### `P_COUNTRY_OF_ORIGIN` (constant)

<!-- dict:eidr_core.external.wikidata.P_COUNTRY_OF_ORIGIN -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_COUNTRY_OF_ORIGIN = "P495"` -- country of origin.
<!-- /dict -->

### `P_DIRECTOR` (constant)

<!-- dict:eidr_core.external.wikidata.P_DIRECTOR -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_DIRECTOR = "P57"` -- director.
<!-- /dict -->

### `P_DURATION` (constant)

<!-- dict:eidr_core.external.wikidata.P_DURATION -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_DURATION = "P2047"` -- duration.
<!-- /dict -->

### `P_IMPORTED_FROM` (constant)

<!-- dict:eidr_core.external.wikidata.P_IMPORTED_FROM -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_IMPORTED_FROM = "P143"` -- imported from (a reference).
<!-- /dict -->

### `P_INCEPTION` (constant)

<!-- dict:eidr_core.external.wikidata.P_INCEPTION -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_INCEPTION = "P571"` -- inception.
<!-- /dict -->

### `P_LANGUAGE_OF_WORK` (constant)

<!-- dict:eidr_core.external.wikidata.P_LANGUAGE_OF_WORK -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_LANGUAGE_OF_WORK = "P407"` -- language of work or name (the fallback for P364).
<!-- /dict -->

### `P_ORIGINAL_LANGUAGE` (constant)

<!-- dict:eidr_core.external.wikidata.P_ORIGINAL_LANGUAGE -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_ORIGINAL_LANGUAGE = "P364"` -- original language.
<!-- /dict -->

### `P_ORIGINAL_TITLE` (constant)

<!-- dict:eidr_core.external.wikidata.P_ORIGINAL_TITLE -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_ORIGINAL_TITLE = "P1476"` -- title (monolingual).
<!-- /dict -->

### `P_PLACE_OF_PUB` (constant)

<!-- dict:eidr_core.external.wikidata.P_PLACE_OF_PUB -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_PLACE_OF_PUB = "P291"` -- place of publication (makes a date territory-specific).
<!-- /dict -->

### `P_PRODUCTION_COMPANY` (constant)

<!-- dict:eidr_core.external.wikidata.P_PRODUCTION_COMPANY -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_PRODUCTION_COMPANY = "P272"` -- production company.
<!-- /dict -->

### `P_PUBLICATION_DATE` (constant)

<!-- dict:eidr_core.external.wikidata.P_PUBLICATION_DATE -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_PUBLICATION_DATE = "P577"` -- publication date.
<!-- /dict -->

### `P_START_TIME` (constant)

<!-- dict:eidr_core.external.wikidata.P_START_TIME -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_START_TIME = "P580"` -- start time.
<!-- /dict -->

### `P_STATED_IN` (constant)

<!-- dict:eidr_core.external.wikidata.P_STATED_IN -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_STATED_IN = "P248"` -- stated in (a reference).
<!-- /dict -->

### `external_ids`

<!-- dict:eidr_core.external.wikidata.external_ids -->
```python
def external_ids(entity: Mapping[str, Any], prop: str) -> list[tuple[str, str]]
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entity` | `Mapping[str, Any]` | required | A Wikidata entity as `wbgetentities` returns it. |
| `prop` | `str` | required | An external-identifier property ID (`P345`, ...). |

**Returns** `list[tuple[str, str]]` -- `(value, relation)` pairs; relation `""` or `"Deprecated"`.
<!-- /dict -->

**Does.** Reads an external identifier under the OD-43 rule (operator, 2026-10-18): normal and preferred statements are identity; a deprecated statement becomes `Deprecated` only when its P2241 reason says the identifier was retired (no longer resolves, redirects), and is dropped otherwise. Same decision as eidr-wikidata on 100 live deprecated IMDb IDs (84 kept). The first (best-ranked) relation per value is kept whatever the statement order: since 0.89.0 a deprecated twin listed before a normal statement of the same value no longer wins and publishes the value as `Deprecated`.

### `P_DEPRECATION_REASON` (constant)

<!-- dict:eidr_core.external.wikidata.P_DEPRECATION_REASON -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `P_DEPRECATION_REASON = "P2241"` -- reason for deprecated rank (the qualifier OD-43 reads).
<!-- /dict -->

### `RETIRED_ID_REASONS` (constant)

<!-- dict:eidr_core.external.wikidata.RETIRED_ID_REASONS -->
Defined in `src/eidr_core/external/wikidata.py`.

**Value** `RETIRED_ID_REASONS: dict[str, str] = { "Q21441764": "withdrawn identifier value", "Q45403344": "redirect", "Q1236807": "URL ...` -- the P2241 reasons that mean the identifier was retired, chosen by eidr-wikidata from a survey of 26,561 statements (92% kept).
<!-- /dict -->

### `imdb_qids`

<!-- dict:eidr_core.external.wikidata.imdb_qids -->
```python
def imdb_qids(imdb_ids: Iterable[str], *, user_agent: str, pacer: RequestPacer | None = None, batch_size: int = 200, timeout: float = 60.0, outage_endpoints: set[str] | None = None, cooldowns: dict[str, float] | None = None, opener: Any = None) -> dict[str, str]
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `imdb_ids` | `Iterable[str]` | required | IMDb title IDs (`tt...`); others are skipped. |
| `user_agent` | `str` | required (keyword-only) | From `wikimedia.user_agent`. |
| `pacer` | `RequestPacer \| None` | `None` (keyword-only) | A pacer; the machine-wide SPARQL one when None. |
| `batch_size` | `int` | `200` (keyword-only) | IDs per query. |
| `timeout` | `float` | `60.0` (keyword-only) | Seconds per request. |
| `outage_endpoints` | `set[str] \| None` | `None` (keyword-only) | The cross-call outage memo. |
| `cooldowns` | `dict[str, float] \| None` | `None` (keyword-only) | The cross-call Retry-After memo. |
| `opener` | `Any` | `None` (keyword-only) | Injectable for tests. |

**Returns** `dict[str, str]` -- `{tt id: QID}` for the IDs Wikidata carries as P345.
<!-- /dict -->

**Does.** Resolves IMDb IDs to Wikidata items by P345, batched over `SPARQL_CHAIN`; the lowest QID wins a tie; a failed batch is skipped. Since 0.89.0 a batch that fails on every endpoint logs one WARNING on the `eidr_core.external.wikidata` logger, naming the batch (n/N) and its ID count, so lost coverage is not mistaken for no match; the return shape (`{tt: qid}`) is unchanged. Extracted from eidr-dq's `resolve_imdb_batch`; identical to it on 403 live IDs (300 resolved). BMR-Review does the same lookup one ID at a time through the Action API search.

### `duration_seconds`

<!-- dict:eidr_core.external.wikidata.duration_seconds -->
```python
def duration_seconds(entity: Mapping[str, Any]) -> float | None
```

Defined in `src/eidr_core/external/wikidata.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entity` | `Mapping[str, Any]` | required | A Wikidata entity as `wbgetentities` returns it. |

**Returns** `float | None` -- seconds, above 0, rounded to the millisecond, or None.
<!-- /dict -->

**Does.** Reads the same P2047 statement as `duration_minutes`, in exact seconds. None when there is no usable statement or it is not positive. Use it where `duration_minutes` gave None, to tell "no length stated" from "a length under 30 seconds".

## `eidr_core.mddf_json`

<!-- dict-module:eidr_core.mddf_json -->
Source `src/eidr_core/mddf_json/__init__.py`. Public names: 6 functions, 4 classes, 1 constant (declared by `__all__`). Some are defined in, and also importable from: `src/eidr_core/mddf_json/_schema.py`.
<!-- /dict-module -->

**Purpose.** The portfolio's one XML <-> JSON converter under the MovieLabs MDDF JSON Encoding Best Practice (v1.0 DRAFT 3, "v9", since 0.97.0; Draft 3 with EIDR's redline before), specified in `specs/mddf-json.md` 1.1.0 (`SPEC_VERSION`) with a conformance corpus in `specs/mddf_json/` (`cases.json` for the original three cases, `cases-v9.json` for every v9 rule). Two forms: the standalone document (the default, unchanged) and v9's API profile (`profile="api"`, with named embedding); `api=True` is the deprecated pre-v9 API mode. Element keys are local names, attributes `_name`, values strings (trimmed of space/tab/CR/LF; empty is null), text with attributes under `"value"`, and arrays come from the schema per parent type, not from a name list or the instance.

**Use it when.** Translating registry or MDDF XML to JSON for delivery (XML_to_JSON's standard output, python-sdk's codec, python-tools `-f json`), translating such JSON back, or embedding signed XML in a JSON delivery.

**Do not use it when.** Producing XML_to_JSON's star JSONL: it is internal, locked by the operator (2026-11-11) and keeps its own keys. Building a record object (use the SDK models or `bmr_map`).

**Used by.**
<!-- dict-usedby:eidr_core.mddf_json -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **python-sdk**: (vendors the module, pin `1a32e02`)
* **python-tools**: (vendors the module, pin `5daffa7`)
* **XML_to_JSON**: `eidr_schema`, `json_to_xml`, `MddfJsonError`, `MddfJsonWarning`, `xml_to_json`, (the module)
<!-- /dict-usedby -->

### `dumps`

<!-- dict:eidr_core.mddf_json.dumps -->
```python
def dumps(obj: Any, *, pretty: bool = True) -> str
```

Defined in `src/eidr_core/mddf_json/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `obj` | `Any` | required | The JSON value to serialize (from `xml_to_json` or `embed_xml`). |
| `pretty` | `bool` | `True` (keyword-only) | True: two-space indent. False: compact, no spaces after separators. |

**Returns** `str` -- the JSON text, UTF-8 characters kept (`ensure_ascii=False`), key order as built.
<!-- /dict -->

**Does.** `json.dumps` with the corpus's fixed settings, so two consumers produce identical bytes.

### `eidr_schema`

<!-- dict:eidr_core.mddf_json.eidr_schema -->
```python
def eidr_schema() -> SchemaSet
```

Defined in `src/eidr_core/mddf_json/__init__.py`.

No parameters.

**Returns** `SchemaSet` -- the cached `SchemaSet` over the bundled files listed in `schemas/eidr-2.7.0/MANIFEST.json`.
<!-- /dict -->

**Does.** Loads common, api-common, api, service, md-v28-eidr, doi, doiavs and iso3166a2. EIDR's namespace is unversioned, so this file set is the version; the registry reports 2.7.1, which is not published. python-sdk's bundle (`src/eidr/schemas/bundled`) is the source of these XSDs: a schema update lands there first and is copied here, and a local test compares the two where the sibling checkout exists (CI skips it).

### `embed_xml`

<!-- dict:eidr_core.mddf_json.embed_xml -->
```python
def embed_xml(xml: str | bytes, name: str | None = None) -> dict[str, str]
```

Defined in `src/eidr_core/mddf_json/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `xml` | `str \| bytes` | required | The XML, as text or bytes; bytes are decoded by the XML's own rules (byte-order mark, else declaration, else UTF-8). It is not parsed for anything but its root name. |
| `name` | `str \| None` | `None` | The key to use; default the root element's local name (e.g. `CoreMetadata`). |

**Returns** `dict[str, str]` -- `{name: xml_text}`.
<!-- /dict -->

**Does.** Keeps the XML's text, white space included, so a signature over it still verifies. JSON escaping of quotes, backslashes and control characters is left to the serializer. When it reads the root name itself, a `str` document's declared encoding is ignored, as in `xml_to_json` (since 0.89.0). Since 0.97.0 (v9: embedded XML is UTF-8, reading R-3) an XML declaration naming another encoding is rewritten to `encoding="UTF-8"` and a byte-order mark is dropped; nothing else changes (signature canonicalization does not cover the declaration). Bytes in another encoding now decode (they raised `UnicodeDecodeError`); an unknown encoding raises `MddfJsonError`.

### `is_signed`

<!-- dict:eidr_core.mddf_json.is_signed -->
```python
def is_signed(xml: str | bytes) -> bool
```

Defined in `src/eidr_core/mddf_json/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `xml` | `str \| bytes` | required | The XML, as text or bytes. |

**Returns** `bool` -- True when a `ds:Signature` element (XML Signature namespace) occurs.
<!-- /dict -->

**Does.** Parses the document and looks for `{http://www.w3.org/2000/09/xmldsig#}Signature` at any depth.

### `json_to_xml`

<!-- dict:eidr_core.mddf_json.json_to_xml -->
```python
def json_to_xml(obj: dict[str, Any], *, schema: SchemaSet | None = None, profile: Literal["standalone", "api"] = "standalone", root: str | None = None, namespaces: dict[str, str] | None = None, embedded: Collection[str] = (), xml_declaration: bool = True) -> str
```

Defined in `src/eidr_core/mddf_json/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `obj` | `dict[str, Any]` | required | Standalone JSON (one key, the root's local name) or API JSON (pass `root`). |
| `schema` | `SchemaSet \| None` | `None` (keyword-only) | The schema for order and namespaces; default `eidr_schema()`. |
| `profile` | `Literal["standalone", "api"]` | `"standalone"` (keyword-only) | `"standalone"`: the JSON has one top-level key (or pre-v9 API JSON with `root=`). `"api"`: v9 API-profile JSON from `xml_to_json(profile="api")`; `root=` is then required (0.97.0). |
| `root` | `str \| None` | `None` (keyword-only) | The root as `{namespace}Local`; required for API JSON, whose root key was removed. |
| `namespaces` | `dict[str, str] \| None` | `None` (keyword-only) | Prefix -> URI declarations to write on the root when the JSON omitted them (API JSON). With `profile="api"` it defaults to EIDR's default namespace plus `md` for an EIDR root; a wildcard key's prefix must be in it. |
| `embedded` | `Collection[str]` | `()` (keyword-only) | `"{namespace}Local"` names whose JSON value is an embedded XML string, written back in place after a parse that checks it is that element (0.97.0). |
| `xml_declaration` | `bool` | `True` (keyword-only) | Prepend `<?xml version="1.0" encoding="UTF-8"?>`. |

**Returns** `str` -- the XML text.
<!-- /dict -->

**Does.** Writes children in schema order, a null element as `<X/>`, a null attribute as `x=""`, `"value"` as text, `_xmlns` keys as declarations; numbers and booleans as their text. Reproduces content, not form. With `profile="api"` (0.97.0, spec rule 15) it is the API's documentation v9 says the profile needs: an unprefixed `_type`, `_nil`, `_schemaLocation` or `_noNamespaceSchemaLocation` on an element the schema knows, whose type has no local attribute of that name, is written as the `xsi:` attribute; a null element is written `<X xsi:nil="true"/>` (the profile left empty elements out, so a null was `xsi:nil`); wildcard keys keep their prefixes. A `{}` (reading R-1) comes back as `<X/>`, which the next translation leaves out, so such JSON settles after more than one round trip. Default output (no new argument) is byte-identical to 0.96.1.

### `xml_to_json`

<!-- dict:eidr_core.mddf_json.xml_to_json -->
```python
def xml_to_json(xml: str | bytes, *, schema: SchemaSet | None = None, profile: Literal["standalone", "api"] = "standalone", embed: Collection[str] = (), api: bool = False, omit_namespaces: bool = False, allow_signed: bool = False, strict: bool = False) -> dict[str, Any]
```

Defined in `src/eidr_core/mddf_json/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `xml` | `str \| bytes` | required | The XML document, text or bytes. |
| `schema` | `SchemaSet \| None` | `None` (keyword-only) | The schema deciding arrays; default `eidr_schema()`. |
| `profile` | `Literal["standalone", "api"]` | `"standalone"` (keyword-only) | `"standalone"` (default, unchanged output): the root kept as the one key, declarations where the XML has them. `"api"`: MovieLabs v9's API profile (0.97.0): root removed with its attributes kept, no declarations, a foreign attribute keyed by its local name (`"_type"`, `"_schemaLocation"`) unless two would collide, an element with no content and no attributes left out. |
| `embed` | `Collection[str]` | `()` (keyword-only) | API profile only (raises with `"standalone"`): `"{namespace}Local"` names written as XML strings instead of translated (v9 named embedding), with the declarations they use and no XML declaration (0.97.0). |
| `api` | `bool` | `False` (keyword-only) | **Deprecated (0.97.0), removed in the release after next (planned 0.99.0); use `profile="api"`.** True: the pre-v9 API mode, the root removed, its declarations and attributes kept in the top-level object, prefixes kept, empty elements null. Still writes exactly what it wrote in 0.96.1 (wildcard and mixed content included) and warns `DeprecationWarning`. Raises with `profile="api"`. |
| `omit_namespaces` | `bool` | `False` (keyword-only) | Deprecated with `api` (0.97.0): pre-v9 API mode only, drops the root's declarations. |
| `allow_signed` | `bool` | `False` (keyword-only) | True translates signed XML; the caller then delivers the signed XML with the JSON. False raises `SignedXmlError`. |
| `strict` | `bool` | `False` (keyword-only) | True raises on an element the schema does not allow where it occurs; False (default) keys it by local name, observes its cardinality and warns `MddfJsonWarning`. |

**Returns** `dict[str, Any]` -- the JSON object (`dict`), ready for `dumps`.
<!-- /dict -->

**Does.** Applies the XML->JSON rules of `specs/mddf-json.md` (1.1.0, MovieLabs v9, `SPEC_VERSION`): local-name keys, `_attr`, declarations on the declaring element, wildcard content translated without the schema (prefixed keys at every depth, an array only where an element repeats in its parent; since 0.97.0, before which a wildcard element took the wildcard's maxOccurs), strings, trimming of space/tab/CR/LF, null for empty, `value` with attributes, xsi:nil, arrays by effective maxOccurs in the parent type (xsi:type honoured), schemaLocation/namespace version agreement. An element the schema allows once but that occurs twice raises. A `str` input is parsed as the text it already is: its XML declaration's encoding is no longer honoured (since 0.89.0), so a str declaring ISO-8859-1 keeps its characters (`é` became `Ã©`) and one declaring UTF-16 now parses (it was refused). `bytes` keep the declaration's meaning. A document with a DOCTYPE or an entity declaration raises `MddfJsonError` before ElementTree sees it (since 0.97.0, python-sdk's finding): ElementTree would expand its internal entities (an expansion bomb) and no MDDF or EIDR document has one. The same refusal covers `is_signed` and `embed_xml`, which parse through the same reader. Mixed content (text between child elements) raises `MddfJsonError` naming the element and saying to embed it (since 0.97.0; it was kept under `"value"` without its position), except an element named in `embed=`. Every EIDR document translates exactly as in 0.96.1 in the default form (proved on the corpus and XML_to_JSON's 60 golden documents at release). Readings: R-1, a parent whose children were all left out is `{}`; R-2, `xsi:nil` alone is `null` in the API profile too.

### `MddfJsonError` (class)

<!-- dict:eidr_core.mddf_json.MddfJsonError -->
```python
class MddfJsonError(ValueError)
```

Defined in `src/eidr_core/mddf_json/__init__.py`.
<!-- /dict -->

**Does.** A `ValueError` subclass: the message names the element or key and the rule.

### `MddfJsonWarning` (class)

<!-- dict:eidr_core.mddf_json.MddfJsonWarning -->
```python
class MddfJsonWarning(UserWarning)
```

Defined in `src/eidr_core/mddf_json/__init__.py`.
<!-- /dict -->

**Does.** A `UserWarning` subclass, so callers can filter or escalate it.

### `SchemaSet` (class)

<!-- dict:eidr_core.mddf_json.SchemaSet -->
```python
class SchemaSet
```

Defined in `src/eidr_core/mddf_json/_schema.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(files: Iterable[str \| Path], *, label: str = "")` | Load every XSD given (include/import locations are not followed); `label` names the set in messages. |
| `element_type` | `def element_type(qname: str) -> TypeRef` | The type of a global element: a type QName, an anonymous type node, or None. |
| `has_element` | `def has_element(qname: str) -> bool` | Whether a global element of that QName is declared. |
| `has_type` | `def has_type(qname: str) -> bool` | Whether a named type of that QName is declared. |
| `enumeration` | `def enumeration(type_qname: str) -> tuple[str, ...]` | The `xs:enumeration` values of a named type (Clark name), in schema order; a restriction without facets takes its base's. `()` for a type with none; `KeyError` for a name not in the set. |
| `attribute_names` | `def attribute_names(ref: TypeRef) -> frozenset[str]` | The unqualified attribute names a type declares, base types and attribute groups included; `frozenset()` for a simple, unknown or None type (0.97.0, for the API profile's reverse). |
| `content` | `def content(ref: TypeRef) -> ContentModel` | The content model (children with effective maxOccurs, type and order; wildcards) of a type, cached. |
<!-- /dict -->

**Does.** Reads complexType, sequence/choice/all, group refs, element refs, xs:any, complexContent extension (base first) and restriction, simpleContent. Reads attribute names only (`attribute_names`, 0.97.0); ignores xs:redefine and every facet except `xs:enumeration`, which `enumeration` reads (since 0.94.0). Use it for a non-EIDR schema (e.g. an MDDF manifest version) passed to `xml_to_json(schema=)`. A file whose root is not `xs:schema` raises `ValueError` naming it (since 0.89.0; it was an `AssertionError`, and under `python -O` nothing, so a non-schema file loaded as an empty or wrong schema set).

**Notes.** The attribute `types` is public: a dict of every top-level named `xs:complexType` and `xs:simpleType`, keyed by Clark name (`"{http://www.eidr.org/schema}alternateIDTypeType"`, the declaring file's `targetNamespace` and the `name`), each value a tuple whose first item is the type's ElementTree node (the second is internal). When one name is declared in two files, the first file given wins. `elements` and `groups` have the same shape for global elements and groups. `enumeration` (0.94.0, FCR x2jA-02) answers the common question without walking nodes: `eidr_schema().enumeration("{http://www.eidr.org/schema}alternateIDTypeType")` gives the 27 Alt ID types, `Ad-ID` first and `Proprietary` last. It follows `restriction base` through named types of the set (a restriction that lists no values takes its base's), reads an inline anonymous base and a simpleContent restriction or extension, and gives `()` for a list, a union, a built-in base, or element content; an attribute's own enumeration is not the type's. Use it instead of parsing an XSD from this package's directory, whose layout and file names are not part of the public surface: XML_to_JSON's `standard_render._alt_id_types` is the intended adopter. eidr-core's `bmr_map` and `merge` read their Alt ID type and relation lists through it.

### `SignedXmlError` (class)

<!-- dict:eidr_core.mddf_json.SignedXmlError -->
```python
class SignedXmlError(MddfJsonError)
```

Defined in `src/eidr_core/mddf_json/__init__.py`.
<!-- /dict -->

**Does.** A `MddfJsonError` subclass, so a caller can treat it apart from other failures.

### `SPEC_VERSION` (constant)

<!-- dict:eidr_core.mddf_json.SPEC_VERSION -->
Defined in `src/eidr_core/mddf_json/__init__.py`.

**Value** `SPEC_VERSION = "1.1.0"` -- the `specs/mddf-json.md` version this engine implements (0.97.0): 1.1.0 is MovieLabs' MDDF JSON Encoding Best Practice v1.0 DRAFT, Draft 3 (v9, 2026-11-30). The practice is a draft; when this moves, the output may move with it, so a caller that stores the JSON records the value with it (python-sdk's ask). Equal to `cases-v9.json`'s `version`; a test checks both.
<!-- /dict -->

## `eidr_core.confirmed_pairs`

<!-- dict-module:eidr_core.confirmed_pairs -->
Source `src/eidr_core/confirmed_pairs/__init__.py`. Public names: 11 functions, 2 classes, 4 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The confirmed-pair history (reconciliation component C6, built on the operator's instruction of 2026-11-24): every adjudicated source-ID / EIDR-ID pair, confirmed or rejected, kept as append-only history so that "what did we believe about tt0111161 on 2026-12-01?" has an answer. One record type (`PairRecord`), one reference schema (`ddl`) and one set of read and write helpers on a DB-API connection, so eidr-imdb (PostgreSQL) and eidr-wikidata (DuckDB) keep the same rows under the same rules in their own databases and neither writes SQL for it. A changed verdict ends the old one with a new row and never edits it; aliases are followed on read through `lookup.resolve_aliases`; an optional `on_write` hook lets a consumer back up after each write. Built from eidr-wikidata's `confirmed_pairs` table.

**Use it when.** 
* You read BMR-Review verdicts back and need to keep them: `pairs_from_verdicts`, then `record`.
* You must not propose a pair a reviewer already decided: `is_rejected`, or `in_force` for a whole source.
* You need to know a pair is confirmed before writing its Alt ID or using the source's full cast: `is_confirmed`.
* You need the past: `in_force(at=...)` or `history`.
* A record in the list has since been merged: `follow_aliases`, which leaves the history as it was.

**Do not use it when.** 
* You want to know which records carry a source ID in the registry: that is the mirror, through `lookup.claimants`.
* You need the contribution ledger (values proposed and applied to records): not here yet; eidr-wikidata's `contributed_values` stays its own.
* Never edit or delete rows of the table by hand: end a verdict with `end_pairs` or supersede it with `record`.

**Used by.**
<!-- dict-usedby:eidr_core.confirmed_pairs -->
No consumer imports it directly (scan of 2026-12-31).
<!-- /dict-usedby -->

### `ddl`

<!-- dict:eidr_core.confirmed_pairs.ddl -->
```python
def ddl(table: str = DEFAULT_TABLE) -> str
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `table` | `str` | `DEFAULT_TABLE` | The table name, plain or schema-qualified; anything else raises ValueError. |

**Returns** `str` -- the CREATE TABLE and three CREATE INDEX statements, separated by `;\n`, all `IF NOT EXISTS`.
<!-- /dict -->

**Does.** Returns the one reference schema, portable across PostgreSQL, DuckDB and SQLite: TEXT and INTEGER columns, CHECK constraints on the vocabularies, times as fixed-width ISO-8601 UTC text, indexes on (source, source_id) and eidr_id, and a unique index on `ends_event` so the database refuses a second ending of one verdict.

### `end_pairs`

<!-- dict:eidr_core.confirmed_pairs.end_pairs -->
```python
def end_pairs(conn, keys: Iterable[tuple[str, str, str]], *, reason: str, decided_by: str, run: str = "", note: str = "", at: datetime | date | str | None = None, table: str = DEFAULT_TABLE, commit: bool = True, paramstyle: str | None = None, on_write: Callable[[WriteResult], object] | None = None) -> WriteResult
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `conn` | - | required | A DB-API connection to the database holding the history (psycopg, psycopg2, DuckDB, SQLite). |
| `keys` | `Iterable[tuple[str, str, str]]` | required | (source, source_id, eidr_id) triples whose verdicts in force are to end. |
| `reason` | `str` | required (keyword-only) | One of `END_REASONS`; anything else raises ValueError. |
| `decided_by` | `str` | required (keyword-only) | One of `DECIDERS`: who ended it. |
| `run` | `str` | `""` (keyword-only) | The consumer's run ID, stored on the ending rows. |
| `note` | `str` | `""` (keyword-only) | Free text stored on the ending rows. |
| `at` | `datetime \| date \| str \| None` | `None` (keyword-only) | The time the write takes effect (datetime, date or ISO-8601 text; naive means UTC); None means now. |
| `table` | `str` | `DEFAULT_TABLE` (keyword-only) | The table name, plain or schema-qualified; anything else raises ValueError. |
| `commit` | `bool` | `True` (keyword-only) | True commits (and on failure rolls back) the connection's transaction; False leaves the transaction to you. |
| `paramstyle` | `str \| None` | `None` (keyword-only) | `'qmark'`, `'format'` or `'pyformat'`; None reads it from the connection's driver module and raises ValueError when it cannot. |
| `on_write` | `Callable[[WriteResult], object] \| None` | `None` (keyword-only) | Called with the `WriteResult` after the commit, only when something changed: the hook for a consumer's backup. |

**Returns** `WriteResult` -- `WriteResult` with the ended verdicts in `ended` (their `ended_at`, `end_reason`, `end_run` filled); `written` and `unchanged` are empty.
<!-- /dict -->

**Does.** Appends an ending row for every verdict in force on each key, without a replacement verdict: for a pair contradicted, merged, aliased or withdrawn. A key with nothing in force is skipped, so ending twice writes nothing. An ending earlier than the verdict it ends raises ValueError.

### `ensure_table`

<!-- dict:eidr_core.confirmed_pairs.ensure_table -->
```python
def ensure_table(conn, *, table: str = DEFAULT_TABLE, commit: bool = True) -> None
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `conn` | - | required | A DB-API connection to the database holding the history (psycopg, psycopg2, DuckDB, SQLite). |
| `table` | `str` | `DEFAULT_TABLE` (keyword-only) | The table name, plain or schema-qualified; anything else raises ValueError. |
| `commit` | `bool` | `True` (keyword-only) | True commits after the DDL. |

**Returns** `None` -- nothing.
<!-- /dict -->

**Does.** Runs `ddl(table)` statement by statement (SQLite executes one at a time). Idempotent. A consumer with its own migrations may put `ddl()` there instead.

### `ever_rejected`

<!-- dict:eidr_core.confirmed_pairs.ever_rejected -->
```python
def ever_rejected(conn, source: str, source_id: str, eidr_id: str | None = None, *, table: str = DEFAULT_TABLE, paramstyle: str | None = None) -> bool
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `conn` | - | required | A DB-API connection to the database holding the history (psycopg, psycopg2, DuckDB, SQLite). |
| `source` | `str` | required | The source, `imdb`, `wikidata`, ... (case-folded). |
| `source_id` | `str` | required | The source's ID (`tt0111161`, `Q172241`). |
| `eidr_id` | `str \| None` | `None` | The EIDR ID; None asks about every pairing of the source ID. |
| `table` | `str` | `DEFAULT_TABLE` (keyword-only) | The table name, plain or schema-qualified; anything else raises ValueError. |
| `paramstyle` | `str \| None` | `None` (keyword-only) | `'qmark'`, `'format'` or `'pyformat'`; None reads it from the connection's driver module and raises ValueError when it cannot. |

**Returns** `bool` -- True when any rejection was ever recorded, ended or not.
<!-- /dict -->

**Does.** Answers "was it ever rejected" from the full history, including rejections a later confirmation superseded.

### `follow_aliases`

<!-- dict:eidr_core.confirmed_pairs.follow_aliases -->
```python
def follow_aliases(records: Iterable[PairRecord], *, mirror_conn, max_depth: int = 10) -> list[tuple[PairRecord, AliasResult]]
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `records` | `Iterable[PairRecord]` | required | Pair records, usually from `in_force` or `history`. |
| `mirror_conn` | - | required (keyword-only) | A DB-API connection to the MIRROR (eidr_mirror_db), not to the history's database. |
| `max_depth` | `int` | `10` (keyword-only) | Passed to `lookup.resolve_aliases`: the hop cap. |

**Returns** `list[tuple[PairRecord, AliasResult]]` -- each record beside its `lookup.AliasResult`, in input order.
<!-- /dict -->

**Does.** Resolves the stored EIDR IDs through `lookup.resolve_aliases` in one call and pairs each record with where its ID points now. Writes nothing and changes no record: the history keeps the ID that was adjudicated. Only `AliasResult.usable` names a record to act on.

### `history`

<!-- dict:eidr_core.confirmed_pairs.history -->
```python
def history(conn, *, source: str, source_id: str | None = None, eidr_id: str | None = None, table: str = DEFAULT_TABLE, paramstyle: str | None = None) -> list[PairRecord]
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `conn` | - | required | A DB-API connection to the database holding the history (psycopg, psycopg2, DuckDB, SQLite). |
| `source` | `str` | required (keyword-only) | The source, `imdb`, `wikidata`, ... (case-folded). |
| `source_id` | `str \| None` | `None` (keyword-only) | The source's ID; None for the whole source. |
| `eidr_id` | `str \| None` | `None` (keyword-only) | The EIDR ID; None for any. |
| `table` | `str` | `DEFAULT_TABLE` (keyword-only) | The table name, plain or schema-qualified; anything else raises ValueError. |
| `paramstyle` | `str \| None` | `None` (keyword-only) | `'qmark'`, `'format'` or `'pyformat'`; None reads it from the connection's driver module and raises ValueError when it cannot. |

**Returns** `list[PairRecord]` -- every verdict ever recorded that matches, oldest first, each with its ending when it has one.
<!-- /dict -->

**Does.** Reads the whole history: verdict rows joined to their ending rows (`ended_at`, `end_reason`, `end_run`). Ending rows are not returned on their own.

### `in_force`

<!-- dict:eidr_core.confirmed_pairs.in_force -->
```python
def in_force(conn, *, source: str, source_id: str | None = None, eidr_id: str | None = None, verdict: str | None = None, at: datetime | date | str | None = None, table: str = DEFAULT_TABLE, paramstyle: str | None = None) -> list[PairRecord]
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `conn` | - | required | A DB-API connection to the database holding the history (psycopg, psycopg2, DuckDB, SQLite). |
| `source` | `str` | required (keyword-only) | The source, `imdb`, `wikidata`, ... (case-folded). |
| `source_id` | `str \| None` | `None` (keyword-only) | The source's ID; None for the whole source (one query, for building a batch's sets). |
| `eidr_id` | `str \| None` | `None` (keyword-only) | The EIDR ID; None for any. |
| `verdict` | `str \| None` | `None` (keyword-only) | `confirmed`, `rejected`, or None for both. |
| `at` | `datetime \| date \| str \| None` | `None` (keyword-only) | None for now; else the instant to answer as of (a bare date means the end of that UTC day). |
| `table` | `str` | `DEFAULT_TABLE` (keyword-only) | The table name, plain or schema-qualified; anything else raises ValueError. |
| `paramstyle` | `str \| None` | `None` (keyword-only) | `'qmark'`, `'format'` or `'pyformat'`; None reads it from the connection's driver module and raises ValueError when it cannot. |

**Returns** `list[PairRecord]` -- the verdicts in force, oldest first, shown with no ending (in that view they had none).
<!-- /dict -->

**Does.** The as-of query. Now: every verdict with no ending. With `at`: every verdict that took effect by then and was not ended by then, so `in_force(conn, source="imdb", source_id="tt0111161", at="2026-12-01")` is what was believed about that title that day.

### `is_confirmed`

<!-- dict:eidr_core.confirmed_pairs.is_confirmed -->
```python
def is_confirmed(conn, source: str, source_id: str, eidr_id: str, *, identity_only: bool = True, at: datetime | date | str | None = None, table: str = DEFAULT_TABLE, paramstyle: str | None = None) -> bool
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `conn` | - | required | A DB-API connection to the database holding the history (psycopg, psycopg2, DuckDB, SQLite). |
| `source` | `str` | required | The source, `imdb`, `wikidata`, ... (case-folded). |
| `source_id` | `str` | required | The source's ID (`tt0111161`, `Q172241`). |
| `eidr_id` | `str` | required | The EIDR ID. |
| `identity_only` | `bool` | `True` (keyword-only) | True (default) counts only an IsSameAs confirmation; False counts a confirmation under any relation. |
| `at` | `datetime \| date \| str \| None` | `None` (keyword-only) | None for now; else the instant to answer as of (a bare date means the end of that UTC day). |
| `table` | `str` | `DEFAULT_TABLE` (keyword-only) | The table name, plain or schema-qualified; anything else raises ValueError. |
| `paramstyle` | `str \| None` | `None` (keyword-only) | `'qmark'`, `'format'` or `'pyformat'`; None reads it from the connection's driver module and raises ValueError when it cannot. |

**Returns** `bool` -- True when a matching confirmation is in force.
<!-- /dict -->

**Does.** Answers "is this pair confirmed now" (or as of `at`). The default asks for an identity confirmation, the one that licenses writing the source ID as an identity Alt ID or using the source's full cast; a confirmed `Deprecated` pair is adjudicated but not a sameness claim.

### `is_rejected`

<!-- dict:eidr_core.confirmed_pairs.is_rejected -->
```python
def is_rejected(conn, source: str, source_id: str, eidr_id: str, *, at: datetime | date | str | None = None, table: str = DEFAULT_TABLE, paramstyle: str | None = None) -> bool
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `conn` | - | required | A DB-API connection to the database holding the history (psycopg, psycopg2, DuckDB, SQLite). |
| `source` | `str` | required | The source, `imdb`, `wikidata`, ... (case-folded). |
| `source_id` | `str` | required | The source's ID (`tt0111161`, `Q172241`). |
| `eidr_id` | `str` | required | The EIDR ID. |
| `at` | `datetime \| date \| str \| None` | `None` (keyword-only) | None for now; else the instant to answer as of (a bare date means the end of that UTC day). |
| `table` | `str` | `DEFAULT_TABLE` (keyword-only) | The table name, plain or schema-qualified; anything else raises ValueError. |
| `paramstyle` | `str \| None` | `None` (keyword-only) | `'qmark'`, `'format'` or `'pyformat'`; None reads it from the connection's driver module and raises ValueError when it cannot. |

**Returns** `bool` -- True when a rejection of the pair is in force.
<!-- /dict -->

**Does.** The re-match gate for a reviewer's "not this record": True while the rejection holds; a later confirmation supersedes it and the answer becomes False.

### `pairs_from_verdicts`

<!-- dict:eidr_core.confirmed_pairs.pairs_from_verdicts -->
```python
def pairs_from_verdicts(rows: Mapping[int, Mapping[str, object]], verdicts: Iterable[Resolution], *, source: str, source_id_column: str, sheet: str = "", candidate_columns: Sequence[str] = (SOURCE_ASSERTED_COLUMN, REGISTRY_IDS_COLUMN)) -> list[PairRecord]
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rows` | `Mapping[int, Mapping[str, object]]` | required | Sheet row number -> the row (column header -> value), so each verdict is joined to its own row by `sheet_row`. |
| `verdicts` | `Iterable[Resolution]` | required | `verdicts.Resolution` objects from `resolve_sheet` / `resolve_row`. |
| `source` | `str` | required (keyword-only) | The source, `imdb`, `wikidata`, ... (case-folded). |
| `source_id_column` | `str` | required (keyword-only) | The column holding the source ID (for example `IMDb ID`). |
| `sheet` | `str` | `""` (keyword-only) | The sheet's name, stored as provenance. |
| `candidate_columns` | `Sequence[str]` | `(SOURCE_ASSERTED_COLUMN, REGISTRY_IDS_COLUMN)` (keyword-only) | `-separated); default the R1 columns `Source-Asserted EIDR ID` and `Registry EIDR ID(s)`. |

**Returns** `list[PairRecord]` -- pair records ready for `record`; nothing for a status that decided nothing.
<!-- /dict -->

**Does.** Turns C4 verdicts into pair records. CONFIRMED: a `confirmed` pair for the resolved ID under the reviewer's relation, plus a `rejected` pair for every other candidate. NO_MATCH: a `rejected` pair for every candidate. Every other status: nothing. `decided_by` is `human` when the row has a Human Review code, else `rule`; `basis` is the code or the assessment. A verdict whose row is missing raises KeyError; an invalid candidate ID raises ValueError naming the row.

### `record`

<!-- dict:eidr_core.confirmed_pairs.record -->
```python
def record(conn, pairs: Iterable[PairRecord], *, run: str = "", at: datetime | date | str | None = None, table: str = DEFAULT_TABLE, commit: bool = True, paramstyle: str | None = None, on_write: Callable[[WriteResult], object] | None = None) -> WriteResult
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `conn` | - | required | A DB-API connection to the database holding the history (psycopg, psycopg2, DuckDB, SQLite). |
| `pairs` | `Iterable[PairRecord]` | required | New verdicts as `PairRecord`s with the stored fields left empty. |
| `run` | `str` | `""` (keyword-only) | The consumer's run ID, used where an input's `run` is empty. |
| `at` | `datetime \| date \| str \| None` | `None` (keyword-only) | When the verdicts take effect where an input's `effective_at` is empty; None means now. |
| `table` | `str` | `DEFAULT_TABLE` (keyword-only) | The table name, plain or schema-qualified; anything else raises ValueError. |
| `commit` | `bool` | `True` (keyword-only) | True commits (and on failure rolls back) the connection's transaction; False leaves the transaction to you. |
| `paramstyle` | `str \| None` | `None` (keyword-only) | `'qmark'`, `'format'` or `'pyformat'`; None reads it from the connection's driver module and raises ValueError when it cannot. |
| `on_write` | `Callable[[WriteResult], object] \| None` | `None` (keyword-only) | Called with the `WriteResult` after the commit, only when something changed: the hook for a consumer's backup. |

**Returns** `WriteResult` -- `WriteResult`: the verdicts written, the verdicts they ended, and the inputs that matched what was already in force.
<!-- /dict -->

**Does.** Appends verdicts, in one transaction. Per (source, source_id, eidr_id), in input order: an input that repeats the verdict in force (verdict, relation and provenance) writes nothing; any other ends what is in force (`superseded`) and is appended. A verdict on another EIDR ID for the same source ID ends nothing. Inputs are validated before anything is written; a verdict older than the one it would supersede raises ValueError.

### `PairRecord` (class)

<!-- dict:eidr_core.confirmed_pairs.PairRecord -->
```python
class PairRecord(NamedTuple)
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `source` | `str` | required | The source, `imdb`, `wikidata`, ... (case-folded). |
| `source_id` | `str` | required | The source's ID (`tt0111161`, `Q172241`). |
| `eidr_id` | `str` | required | The EIDR ID as adjudicated, stored upper case and validated; never rewritten after an alias. |
| `verdict` | `str` | required | `confirmed` or `rejected`. |
| `decided_by` | `str` | required | `human`, `rule` or `import` (seeded from a list that kept no per-pair authority). |
| `relation` | `str` | `""` | `""` for IsSameAs (`IsSameAs` and None are stored as `""`), else the reviewer's clarifying relation. |
| `basis` | `str` | `""` | What decided it: the BMR-Review assessment for a rule, the reviewer's code for a human. |
| `sheet` | `str` | `""` | The sheet the verdict was read from. |
| `sheet_row` | `int \| None` | `None` | Its row in that sheet. |
| `c4_status` | `str` | `""` | The `verdicts.Resolution.status` it came from. |
| `note` | `str` | `""` | Free text. |
| `effective_at` | `str` | `""` | When it took effect (ISO-8601 UTC); empty on write means the call's `at`. |
| `run` | `str` | `""` | The consumer's run ID. |
| `event_id` | `str` | `""` | Stored: the row's ID, minted by the writer; sorts in write order. |
| `recorded_at` | `str` | `""` | Stored: wall-clock time of the write. |
| `ended_at` | `str \| None` | `None` | On read: when it stopped holding; None while it holds. |
| `end_reason` | `str \| None` | `None` | On read: one of `END_REASONS`, or None. |
| `end_run` | `str \| None` | `None` | On read: the run that ended it, or None. |

| Method | Signature | Purpose |
|---|---|---|
| `is_identity` | `def is_identity() -> bool` (property) | True for an IsSameAs pair (`altidtool_io.is_identity_relation`). |
| `live` | `def live() -> bool` (property) | True when no ending is known in the view that returned it. |
<!-- /dict -->

**Does.** The one record type both consumers write and read. Fill the first five fields (and any provenance) to write; reads return it with the stored and ending fields filled.

### `WriteResult` (class)

<!-- dict:eidr_core.confirmed_pairs.WriteResult -->
```python
class WriteResult(NamedTuple)
```

Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `written` | `tuple[PairRecord, ...]` | required | The new verdicts as stored (with `event_id`). |
| `ended` | `tuple[PairRecord, ...]` | required | The verdicts this write ended, with their ending filled in. |
| `unchanged` | `tuple[PairRecord, ...]` | required | The verdicts already in force that an input repeated. |

| Method | Signature | Purpose |
|---|---|---|
| `changed` | `def changed() -> bool` (property) | True when anything was written. |
<!-- /dict -->

**Does.** What one `record` or `end_pairs` call changed; also what `on_write` receives.

### `DECIDERS` (constant)

<!-- dict:eidr_core.confirmed_pairs.DECIDERS -->
Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

**Value** `DECIDERS = ("human", "rule", "import")` -- who decided a verdict or an ending; `import` is for rows seeded from a list that kept no per-pair authority.
<!-- /dict -->

### `DEFAULT_TABLE` (constant)

<!-- dict:eidr_core.confirmed_pairs.DEFAULT_TABLE -->
Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

**Value** `DEFAULT_TABLE = "pair_verdicts"` -- the table name every helper uses unless given `table=`.
<!-- /dict -->

### `END_REASONS` (constant)

<!-- dict:eidr_core.confirmed_pairs.END_REASONS -->
Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

**Value** `END_REASONS = ("superseded", "contradicted", "merged", "aliased", "withdrawn")` -- why a verdict stopped holding. `record` writes `superseded`; the rest come from `end_pairs`.
<!-- /dict -->

### `VERDICTS` (constant)

<!-- dict:eidr_core.confirmed_pairs.VERDICTS -->
Defined in `src/eidr_core/confirmed_pairs/__init__.py`.

**Value** `VERDICTS = ("confirmed", "rejected")` -- the two verdicts a pair can carry.
<!-- /dict -->

**Does.** Reads TMDb credentials in eidr-dq's order: either environment variable wins; otherwise `bearer_token` and `api_key` from the `tmdb` section (the portfolio skeleton's block, `"tmdb": {"bearer_token": "..."}`). Values are stripped; blanks count as absent. Opens no file.

### `tmdb_pacer`

<!-- dict:eidr_core.external.tmdb.tmdb_pacer -->
```python
def tmdb_pacer(min_interval: float = TMDB_MIN_INTERVAL, *, scope_dir: str | None = None) -> RequestPacer
```

Defined in `src/eidr_core/external/tmdb.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `min_interval` | `float` | `TMDB_MIN_INTERVAL` | Seconds between request starts, 0.3 by default (eidr-dq's 300 ms). |
| `scope_dir` | `str \| None` | `None` (keyword-only) | Where the shared state lives; the system temp directory by default. |

**Returns** `RequestPacer` -- a pacer on `TMDB_SCOPE`.
<!-- /dict -->

**Does.** Builds a `RequestPacer` on the machine-wide TMDb scope: one request in flight across every EIDR program, `min_interval` apart, no slow-request pause (a Wikimedia rule, not TMDb's). `TmdbClient` builds one when you pass none; building several is harmless, they share one state.

### `TmdbAuthError` (class)

<!-- dict:eidr_core.external.tmdb.TmdbAuthError -->
```python
class TmdbAuthError(RuntimeError)
```

Defined in `src/eidr_core/external/tmdb.py`.
<!-- /dict -->

**Does.** Raised by every `TmdbClient` method on HTTP 401 (credentials missing, wrong or revoked), so a caller can switch TMDb off for the run with a clear message instead of reading every id as not found. A `RuntimeError`.

### `TmdbClient` (class)

<!-- dict:eidr_core.external.tmdb.TmdbClient -->
```python
class TmdbClient
```

Defined in `src/eidr_core/external/tmdb.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(credentials: TmdbCredentials, *, user_agent: str, pacer: RequestPacer \| None = None, base_url: str = TMDB_API, timeout: float = 20.0, attempts: int = 2, backoff: float = 1.0, opener: Callable[..., Any] \| None = None) -> None` | `credentials` from `credentials_from_secrets` (ValueError when empty); `user_agent` required, the CALLING program and its contact (ValueError when blank); `pacer` defaults to `tmdb_pacer()`; `timeout` per request; `attempts` (2) and `backoff` (1.0) are eidr-dq's budget, two tries about 2 s apart; `opener` defaults to `urllib.request.urlopen` looked up at call time. |
| `find_imdb` | `def find_imdb(imdb_id: str) -> dict[str, Any]` | `/find/{tt}?external_source=imdb_id`: `{"status", "resolved": [(kind, id)], "alt_ids": [(domain, value)]}` (+ `"error"`). `resolved` is eidr-dq's shape (`tmdb_movie`, `tmdb_tv`, `tmdb_episode` with id `"show:season:episode"`); `alt_ids` puts a movie or series id in its registry Kind (`ALT_ID_DOMAINS`). A malformed tt id is an error with no request. |
| `facts` | `def facts(kind: str, tmdb_id: str) -> dict[str, Any]` | The fact dict (`{"status", "facts"}`) `eidr_core.verify` reads: `label`, `runtime_minutes` (movie, episode) or `episode_runtime_minutes` (series), `release_date` at day precision, a series' `last_air_date`, `external_ids` (`imdb`, `wikidata`). eidr-dq `fetch_one`. |
| `credits` | `def credits(kind: str, tmdb_id: str) -> dict[str, Any]` | `{"status", "directors", "actors"}`, complete, billing order, repeats dropped. A series reads `aggregate_credits` (every season; directors by episodes directed, most first); an episode adds its guest stars after its cast. No other crew. |
| `bmr_facts` | `def bmr_facts(kind: str, tmdb_id: str) -> dict[str, Any]` | `{"status", "facts"}`, the facts keyed by Template-22 header with `external.wikidata.bmr_facts`'s keys and shapes plus `End Date`; one request (credits appended, `language=en-US`). See Does. |
<!-- /dict -->

**Does.** A read-only TMDb client; `kind` is one of `KINDS`. Every method returns a status envelope (`found`, `not_found` on 404 or no result, `error` with `"error"`), never raises for one bad id, and raises `TmdbAuthError` on 401. A 200 whose body is torn (bad gzip, truncated read) or is not a JSON object is retried like a transport failure, then returned as `error` (since 0.89.0; it came back as `found` with empty facts, which a `FactCache` then stored as found). 429 and 5xx, and transport failures, are retried through `call_with_failover`; a 429's Retry-After also makes the next request wait (`pacer.back_off`); a transient status that outlasts the retries is the answer (`error`, `HTTP 429`). The api key, when no bearer token is set, is added to the URL inside each attempt so it never reaches the chassis' log lines; a bearer token goes in the Authorization header. `bmr_facts`: Title is the original-language title with `original_language` (TMDb's `xx` becomes `zxx`), the English title an Alternate Title only when it is a different string ignoring case and whitespace (eidr-imdb ruling D13: every distinct string once; punctuation counts); an episode's name is its Title with no language. Release Date from `release_date` / `first_air_date` / `air_date`; End Date (a series' `last_air_date`) only when TMDb's status is Ended or Canceled (operator ruling, confirmed 2026-11-28), never for any other status, a movie or an episode; Approx Length a movie's or episode's runtime, none for a series; Country of Origin `origin_country`, else the production countries, through `normalize_country_code` (SU becomes SUHH); Associated Org the production companies.

**Notes.** The lists are complete for matching and voting (OD-62); cut them with `bmr_rows.cap_credits` before writing a sheet. A request cap per run stays the caller's (eidr-dq keeps `max_requests_per_run`). Since 0.90.0 `find_imdb`, `facts`, `credits` and `bmr_facts` return `dict[str, Any]` (bare `dict` before); annotation only, no runtime change.

### `TmdbCredentials` (class)

<!-- dict:eidr_core.external.tmdb.TmdbCredentials -->
```python
@dataclass(frozen=True, repr=False)
class TmdbCredentials
```

Defined in `src/eidr_core/external/tmdb.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `bearer_token` | `str \| None` | `None` | A v4 read-access token, sent as `Authorization: Bearer`. Preferred when both are set. |
| `api_key` | `str \| None` | `None` | A v3 API key, sent as the `api_key` query parameter when there is no token. |
<!-- /dict -->

**Does.** Holds TMDb credentials. Falsy when both are empty. Its repr names which values are present and never shows them, so it is safe in a log line or a traceback. Frozen.

### `ALT_ID_DOMAINS` (constant)

<!-- dict:eidr_core.external.tmdb.ALT_ID_DOMAINS -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `ALT_ID_DOMAINS = {"movie": "themoviedb.org/movie", "tv": "themoviedb.org/tv"}` -- the registry Alt ID Kind (Proprietary domain) for a TMDb movie or series id; `find_imdb` uses it. No episode entry: the composite episode id is not what the `themoviedb.org/tv/episode` template takes.
<!-- /dict -->

### `ENV_API_KEY` (constant)

<!-- dict:eidr_core.external.tmdb.ENV_API_KEY -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `ENV_API_KEY = "TMDB_API_KEY"` -- the environment variable that overrides the secrets for a v3 key (eidr-dq's name).
<!-- /dict -->

### `ENV_BEARER_TOKEN` (constant)

<!-- dict:eidr_core.external.tmdb.ENV_BEARER_TOKEN -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `ENV_BEARER_TOKEN = "TMDB_BEARER_TOKEN"` -- the environment variable that overrides the secrets for a v4 token (eidr-dq's name).
<!-- /dict -->

### `KINDS` (constant)

<!-- dict:eidr_core.external.tmdb.KINDS -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `KINDS = ("movie", "tv", "episode")` -- the `kind` values the client takes. A movie or series id is numeric text; an episode id is `"show:season:episode"`, as `find_imdb` returns it.
<!-- /dict -->

### `SECRETS_SECTION` (constant)

<!-- dict:eidr_core.external.tmdb.SECRETS_SECTION -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `SECRETS_SECTION = "tmdb"` -- the secrets section `credentials_from_secrets` reads, with keys `bearer_token` and `api_key`.
<!-- /dict -->

### `TMDB_API` (constant)

<!-- dict:eidr_core.external.tmdb.TMDB_API -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `TMDB_API = "https://api.themoviedb.org/3"` -- the v3 API base; `TmdbClient(base_url=)` overrides it.
<!-- /dict -->

### `TMDB_MIN_INTERVAL` (constant)

<!-- dict:eidr_core.external.tmdb.TMDB_MIN_INTERVAL -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `TMDB_MIN_INTERVAL = 0.3` -- seconds between TMDb request starts across the machine: eidr-dq's 300 ms, about two orders of magnitude under TMDb's posted limit.
<!-- /dict -->

### `TMDB_SCOPE` (constant)

<!-- dict:eidr_core.external.tmdb.TMDB_SCOPE -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `TMDB_SCOPE = "tmdb-api"` -- the machine-wide `RequestPacer` scope every EIDR TMDb client shares, because TMDb counts requests per IP address.
<!-- /dict -->

## `eidr_core.uri_mapping`

<!-- dict-module:eidr_core.uri_mapping -->
Source `src/eidr_core/uri_mapping/__init__.py`. Public names: 3 functions, 2 classes, 10 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Whether a URL can be built for an Alt ID, and the URL, read from `uri_mapping.json`: `UriMapping.resolvable(alt_type, domain, value) -> Resolvability(url, reason, kind, detail, page)`. `RESOLVES` means the entry has a template and the value fits its pattern; it never means the URL opens the right page, because nothing is fetched. For a person, such as a help-desk ticket listing a record's other Alt IDs (eidr-imdb's companion sweep). Extracted from eidr-wikidata `bmr/altid_types.py` (`AltIDTypeResolver._load_uri_mapping`, `resolution_url`, `value_strip_prefix`, `value_pattern`) and its emit order in `bmr/altidtool.py`. eidr-core carries NO copy of the data (register R8: one maintainer, eidr-wikidata's `data/uri_mapping.json`); the caller passes the file, or fetches the copy the Web UI publishes at `https://ui.eidr.org/assets/uri-mapping.json`, explicitly. Stdlib only.

**Use it when.**
* You want a clickable link for an Alt ID, or to say why there is none: `load(path_to_uri_mapping_json)` once, then `resolvable` per Alt ID.
* The authority file may be missing on the machine: `load(path, fetch_fallback=fetch_published)` (or a `functools.partial` of it with your User-Agent) reads the file and fetches the published copy only when the file cannot be read.

**Do not use it when.**
* Never compare resolution URLs to decide whether two Alt IDs are duplicates (R8, operator 2026-08-10): identity is Kind `(Type, Domain)` + value. Two Kinds may deliberately resolve to one page (the `IMDB` type and the `imdb.com` domain).
* Do not keep your own copy of `uri_mapping.json` or a domain-to-type table (R8). Read the authority, or the published copy.
* You need eidr-wikidata's emit decisions (which Kind a Wikidata property becomes, rule 5 approval for emission): those stay in eidr-wikidata's `AltIDTypeResolver`.

**Used by.**
<!-- dict-usedby:eidr_core.uri_mapping -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **eidr-wikidata**: `UriMapping`
<!-- /dict-usedby -->

### `fetch_published`

<!-- dict:eidr_core.uri_mapping.fetch_published -->
```python
def fetch_published(*, url: str = PUBLISHED_URL, user_agent: str | None = None, timeout: float = 30.0, opener: Callable[..., Any] | None = None) -> UriMapping
```

Defined in `src/eidr_core/uri_mapping/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `url` | `str` | `PUBLISHED_URL` (keyword-only) | Where the published copy is served. |
| `user_agent` | `str \| None` | `None` (keyword-only) | Your program's User-Agent; None sends urllib's default. |
| `timeout` | `float` | `30.0` (keyword-only) | Seconds for the one request. |
| `opener` | `Callable[..., Any] \| None` | `None` (keyword-only) | Injectable for tests; None means `urllib.request.urlopen`, looked up at call time. |

**Returns** `UriMapping` -- built with `complete=False`.
<!-- /dict -->

**Does.** Fetches the published copy in one request (gzip asked for and decoded), no retries: it is a fallback, so wrap it in `call_with_failover` if you want them. Raises what the transport raises, or ValueError when the body is not a JSON list or object.

**Notes.** The published copy leaves out every entry with no `uriTemplate` (eidr-wikidata, 2026-11-25: the registry's LinkedAlternateID view crashed on them), so it cannot tell an Allow-without-URL Kind from an unknown one; `resolvable` says so in `detail`. The URL has been unreadable from some machines (R8, 2026-08-27). A built URL can still be a soft 404: eidr-metadata-sources found `https://www.c-span.org/program/{id}` answers HTTP 200 with a generic page (OD-79c, 2026-11-25), so not even a status check would show it. Do not probe built URLs to close that gap: some sites must never be fetched by program (c-span.org, OD-78b), and the mapping cannot say which.

### `load`

<!-- dict:eidr_core.uri_mapping.load -->
```python
def load(path: str | os.PathLike[str] | None, *, fetch_fallback: Callable[[], UriMapping] | None = None) -> UriMapping
```

Defined in `src/eidr_core/uri_mapping/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str] \| None` | required | The authority file (eidr-wikidata's `data/uri_mapping.json`) or a copy of it; None when you have none. |
| `fetch_fallback` | `Callable[[], UriMapping] \| None` | `None` (keyword-only) | Called with no arguments when `path` is None, missing or unreadable; pass `fetch_published` or a `functools.partial` of it. None: nothing is fetched. |

**Returns** `UriMapping` -- from the file (`complete=True`), else whatever `fetch_fallback` returned.
<!-- /dict -->

**Does.** eidr-imdb's stated order, "uri_mapping.json, falling back to ui.eidr.org": reads `path`; on OSError or ValueError logs a warning and calls `fetch_fallback`. Without a fallback the file's error is raised, or FileNotFoundError when `path` is None, so nothing is fetched behind the caller's back.

### `load_entries`

<!-- dict:eidr_core.uri_mapping.load_entries -->
```python
def load_entries(path: str | os.PathLike[str]) -> list[dict[str, Any]] | dict[str, Any]
```

Defined in `src/eidr_core/uri_mapping/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str]` | required | A mapping file. |

**Returns** `list[dict[str, Any]] | dict[str, Any]` -- the parsed JSON: the entry list, or the older `{domain: entry}` object form.
<!-- /dict -->

**Does.** Reads and parses a mapping file (a UTF-8 byte-order mark is tolerated). Raises OSError on an unreadable file and ValueError on bad JSON or a body that is neither a list nor an object.

**Notes.** Since 0.90.0 the return is typed `list[dict[str, Any]] | dict[str, Any]` (bare `dict` before); annotation only, no runtime change.

### `Resolvability` (class)

<!-- dict:eidr_core.uri_mapping.Resolvability -->
```python
class Resolvability(NamedTuple)
```

Defined in `src/eidr_core/uri_mapping/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `url` | `str \| None` | required | The value's own page; set only when `reason` is `RESOLVES`. |
| `reason` | `str` | required | One of `REASONS`: the decision to branch on. |
| `kind` | `str` | required | The mapping key that answered, as the entry spells it (`IMDB`, `themoviedb.org/movie`); `""` when no entry did. |
| `detail` | `str` | required | A sentence for a person or a help-desk ticket; it names no local path. |
| `page` | `str \| None` | `None` | The link to give a person: `url` for `RESOLVES`, the Kind's one landing page for `LANDING_PAGE`, None for every other reason. Added after the first four fields, with a default. |
<!-- /dict -->

**Does.** The answer `UriMapping.resolvable` returns for one Alt ID. A NamedTuple of five fields, so it unpacks as `url, reason, kind, detail, page`. Every URL in it was built from the mapping, never fetched.

**Notes.** `page` was added as a fifth field: a caller that unpacks exactly four names (`url, reason, kind, detail = m.resolvable(...)`) raises `ValueError` and must switch to attribute access. Read `page` instead of parsing the landing page out of `detail`.

### `UriMapping` (class)

<!-- dict:eidr_core.uri_mapping.UriMapping -->
```python
class UriMapping
```

Defined in `src/eidr_core/uri_mapping/__init__.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(entries: Iterable[Mapping[str, Any]] \| Mapping[str, Any], *, complete: bool = True, source: str = "") -> None` | `entries`: the parsed file, a list of entries or the `{domain: entry}` object form; `complete`: False for the published copy; `source`: where the entries came from, for logs. |
| `from_file` | `def from_file(path: str \| os.PathLike[str]) -> UriMapping` | Classmethod: `load_entries(path)` indexed, `complete=True`. |
| `resolvable` | `def resolvable(alt_type: str \| None, domain: str \| None, value: str \| None) -> Resolvability` | Whether a URL can be built for this Alt ID, and the URL (nothing is fetched). `alt_type` is the registry's type (`IMDB`, `Proprietary`); `domain` is read for a Proprietary one or when `alt_type` is empty. Never raises. See Does. |
<!-- /dict -->

**Does.** Indexes the entries by Alt ID type name (named-type entries: `IMDB`, `ISAN`, `DOI` ...) and by domain (Proprietary entries), case-insensitively as eidr-wikidata does. `resolvable` answers, in order: no type and no domain, or no entry, `UNKNOWN_KIND` (for an incomplete mapping, `detail` says the Kind may be Allow-without-URL); no value, `NO_VALUE`; no template and `ui: false` (the 38 Allow-without-URL entries on 2026-11-26), `NO_URL`; no template otherwise, `NO_TEMPLATE`; the entry's `valueStripPrefix` is removed, then a value failing its `valuePattern` is `VALUE_PATTERN`; a template with no `{0}` (Luminate, kukla.tv) is `LANDING_PAGE` with the page in `page` (and named in `detail`); otherwise `RESOLVES` with `{0}` replaced by the value, in `url` and `page` (only spaces, controls and non-ASCII are percent-encoded; slashes stay). Of several entries for one key (alternate formats of one Kind), the `ui: true` `text/html` one answers. An invalid `valuePattern` is logged and ignored.

**Notes.** Two differences from eidr-wikidata's `resolution_url`, both fixes: it found no template for a named type (`IMDB` entries carry no `altIdDomain`), and of several entries it took the first (for `dfi.dk/movie`, a JSON API).

### `AUTHORITY_FILENAME` (constant)

<!-- dict:eidr_core.uri_mapping.AUTHORITY_FILENAME -->
Defined in `src/eidr_core/uri_mapping/__init__.py`.

**Value** `AUTHORITY_FILENAME = "uri_mapping.json"` -- the authority's file name (underscore), in eidr-wikidata's `data/`. The published asset is spelled with a hyphen.
<!-- /dict -->

### `LANDING_PAGE` (constant)

<!-- dict:eidr_core.uri_mapping.LANDING_PAGE -->
Defined in `src/eidr_core/uri_mapping/__init__.py`.

**Value** `LANDING_PAGE = "landing-page-only"` -- reason: the Kind's template has no `{0}`, so every value links to one landing page; `url` is None.
<!-- /dict -->

### `NO_TEMPLATE` (constant)

<!-- dict:eidr_core.uri_mapping.NO_TEMPLATE -->
Defined in `src/eidr_core/uri_mapping/__init__.py`.

**Value** `NO_TEMPLATE = "no-template"` -- reason: the entry has no `uriTemplate` and is not marked `ui: false`, a shape eidr-wikidata does not approve (malformed or legacy).
<!-- /dict -->

### `NO_URL` (constant)

<!-- dict:eidr_core.uri_mapping.NO_URL -->
Defined in `src/eidr_core/uri_mapping/__init__.py`.

**Value** `NO_URL = "allowed-without-url"` -- reason: an "Allow without URL" Kind (`ui: false`, no template): approved by the operator, with no public page.
<!-- /dict -->

### `NO_VALUE` (constant)

<!-- dict:eidr_core.uri_mapping.NO_VALUE -->
Defined in `src/eidr_core/uri_mapping/__init__.py`.

**Value** `NO_VALUE = "no-value"` -- reason: the Kind is known but the value is empty.
<!-- /dict -->

### `PUBLISHED_URL` (constant)

<!-- dict:eidr_core.uri_mapping.PUBLISHED_URL -->
Defined in `src/eidr_core/uri_mapping/__init__.py`.

**Value** `PUBLISHED_URL = "https://ui.eidr.org/assets/uri-mapping.json"` -- the copy the Web UI publishes; `fetch_published` reads it. It omits the Allow-without-URL entries.
<!-- /dict -->

### `REASONS` (constant)

<!-- dict:eidr_core.uri_mapping.REASONS -->
Defined in `src/eidr_core/uri_mapping/__init__.py`.

**Value** `REASONS = frozenset({RESOLVES, NO_URL, LANDING_PAGE, VALUE_PATTERN, NO_TEMPLATE, UNKNOWN_KIND, NO...` -- every reason code `resolvable` can return.
<!-- /dict -->

### `RESOLVES` (constant)

<!-- dict:eidr_core.uri_mapping.RESOLVES -->
Defined in `src/eidr_core/uri_mapping/__init__.py`.

**Value** `RESOLVES = "resolves"` -- reason: the value has its own page, and `url` is it.
<!-- /dict -->

### `UNKNOWN_KIND` (constant)

<!-- dict:eidr_core.uri_mapping.UNKNOWN_KIND -->
Defined in `src/eidr_core/uri_mapping/__init__.py`.

**Value** `UNKNOWN_KIND = "unknown-kind"` -- reason: no entry for the Kind (or no type and no domain).
<!-- /dict -->

### `VALUE_PATTERN` (constant)

<!-- dict:eidr_core.uri_mapping.VALUE_PATTERN -->
Defined in `src/eidr_core/uri_mapping/__init__.py`.

**Value** `VALUE_PATTERN = "value-pattern-mismatch"` -- reason: the value fails the Kind's `valuePattern`, so it is not a valid value of that Kind (iTunes values without `id`).
<!-- /dict -->

## `eidr_core.external.tmdb`

<!-- dict-module:eidr_core.external.tmdb -->
Source `src/eidr_core/external/tmdb.py`. Public names: 2 functions, 3 classes, 8 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The shared TMDb v3 client (reconciliation C8, TMDb): find TMDb's ids for an IMDb id, a record's facts for `eidr_core.verify`, its complete directors and cast for matching, and its allow-listed fields keyed by Template-22 header. Extracted from eidr-dq `src/dq/external/tmdb.py` (transport, statuses, fact dicts, `/find`), with BMR-Review `verify.py` `TmdbVerifier._meta_from`'s credit reading, when eidr-imdb became the third consumer. TMDb is PERMISSION-GRANTED through membership (eidr-metadata-sources OD-59; integration complete, OD-72); the Alt ID on each record is the link back, and no other attribution is owed. Runs on `call_with_failover` and a machine-wide `RequestPacer`; stdlib only.

**Use it when.**
* You call TMDb at all: build one `TmdbClient` per program with `credentials_from_secrets(load_secrets(...))` and your own `user_agent` (build it with `external.wikimedia.user_agent(program, version, contact)`).
* You have an IMDb id and want the TMDb movie or series id, and the Alt ID Kind it goes in: `find_imdb`.
* You verify a record against TMDb: `facts` gives the fact dict `eidr_core.verify` reads; `credits` gives every director and actor for a matcher.
* You fill a BMR row from TMDb: `bmr_facts`, then `bmr_rows.cap_credits` for the sheet.

**Do not use it when.**
* Never put a contact address of yours into another program's User-Agent, and never build a second pacer for TMDb: TMDb limits by IP address, so `tmdb_pacer`'s scope is shared by every EIDR program on the machine.
* Do not read secrets files inside a client: load them once with `eidr_core.secrets_loader` and pass the mapping to `credentials_from_secrets`.
* You want writers, producers or other crew, synopses, ratings or images: the client returns only allow-listed fields (OD-14b). Fetch anything else yourself, transiently, and never retain it.
* You want search by title: this client resolves ids only (an id resolves or it does not, as in eidr-dq).

**Used by.**
<!-- dict-usedby:eidr_core.external.tmdb -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `credentials_from_secrets`, `tmdb_pacer`, `TmdbClient`
* **eidr-dq**: `credentials_from_secrets`, `TMDB_API`, `TmdbAuthError`, `TmdbClient`, `TmdbCredentials`
* **eidr-wikidata**: `credentials_from_secrets`, `TmdbAuthError`, `TmdbClient`
<!-- /dict-usedby -->

### `credentials_from_secrets`

<!-- dict:eidr_core.external.tmdb.credentials_from_secrets -->
```python
def credentials_from_secrets(secrets: Mapping[str, Any] | None, *, environ: Mapping[str, str] | None = None) -> TmdbCredentials
```

Defined in `src/eidr_core/external/tmdb.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `secrets` | `Mapping[str, Any] \| None` | required | A loaded secrets mapping (`eidr_core.secrets_loader.load_secrets` or your wrapper); its `tmdb` section is read. None or a mapping without the section gives empty credentials. |
| `environ` | `Mapping[str, str] \| None` | `None` (keyword-only) | The environment to read `TMDB_BEARER_TOKEN` / `TMDB_API_KEY` from; None means `os.environ`. Tests pass a dict. |

**Returns** `TmdbCredentials` -- False when neither a token nor a key was found.
<!-- /dict -->

**Does.** Reads TMDb credentials in eidr-dq's order: either environment variable wins; otherwise `bearer_token` and `api_key` from the `tmdb` section (the portfolio skeleton's block, `"tmdb": {"bearer_token": "..."}`). Values are stripped; blanks count as absent. Opens no file.

### `tmdb_pacer`

<!-- dict:eidr_core.external.tmdb.tmdb_pacer -->
```python
def tmdb_pacer(min_interval: float = TMDB_MIN_INTERVAL, *, scope_dir: str | None = None) -> RequestPacer
```

Defined in `src/eidr_core/external/tmdb.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `min_interval` | `float` | `TMDB_MIN_INTERVAL` | Seconds between request starts, 0.3 by default (eidr-dq's 300 ms). |
| `scope_dir` | `str \| None` | `None` (keyword-only) | Where the shared state lives; the system temp directory by default. |

**Returns** `RequestPacer` -- a pacer on `TMDB_SCOPE`.
<!-- /dict -->

**Does.** Builds a `RequestPacer` on the machine-wide TMDb scope: one request in flight across every EIDR program, `min_interval` apart, no slow-request pause (a Wikimedia rule, not TMDb's). `TmdbClient` builds one when you pass none; building several is harmless, they share one state.

### `TmdbAuthError` (class)

<!-- dict:eidr_core.external.tmdb.TmdbAuthError -->
```python
class TmdbAuthError(RuntimeError)
```

Defined in `src/eidr_core/external/tmdb.py`.
<!-- /dict -->

**Does.** Raised by every `TmdbClient` method on HTTP 401 (credentials missing, wrong or revoked), so a caller can switch TMDb off for the run with a clear message instead of reading every id as not found. A `RuntimeError`.

### `TmdbClient` (class)

<!-- dict:eidr_core.external.tmdb.TmdbClient -->
```python
class TmdbClient
```

Defined in `src/eidr_core/external/tmdb.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(credentials: TmdbCredentials, *, user_agent: str, pacer: RequestPacer \| None = None, base_url: str = TMDB_API, timeout: float = 20.0, attempts: int = 2, backoff: float = 1.0, opener: Callable[..., Any] \| None = None) -> None` | `credentials` from `credentials_from_secrets` (ValueError when empty); `user_agent` required, the CALLING program and its contact (ValueError when blank); `pacer` defaults to `tmdb_pacer()`; `timeout` per request; `attempts` (2) and `backoff` (1.0) are eidr-dq's budget, two tries about 2 s apart; `opener` defaults to `urllib.request.urlopen` looked up at call time. |
| `find_imdb` | `def find_imdb(imdb_id: str) -> dict[str, Any]` | `/find/{tt}?external_source=imdb_id`: `{"status", "resolved": [(kind, id)], "alt_ids": [(domain, value)]}` (+ `"error"`). `resolved` is eidr-dq's shape (`tmdb_movie`, `tmdb_tv`, `tmdb_episode` with id `"show:season:episode"`); `alt_ids` puts a movie or series id in its registry Kind (`ALT_ID_DOMAINS`). A malformed tt id is an error with no request. |
| `facts` | `def facts(kind: str, tmdb_id: str) -> dict[str, Any]` | The fact dict (`{"status", "facts"}`) `eidr_core.verify` reads: `label`, `runtime_minutes` (movie, episode) or `episode_runtime_minutes` (series), `release_date` at day precision, a series' `last_air_date`, `external_ids` (`imdb`, `wikidata`). eidr-dq `fetch_one`. |
| `credits` | `def credits(kind: str, tmdb_id: str) -> dict[str, Any]` | `{"status", "directors", "actors"}`, complete, billing order, repeats dropped. A series reads `aggregate_credits` (every season; directors by episodes directed, most first); an episode adds its guest stars after its cast. No other crew. |
| `bmr_facts` | `def bmr_facts(kind: str, tmdb_id: str) -> dict[str, Any]` | `{"status", "facts"}`, the facts keyed by Template-22 header with `external.wikidata.bmr_facts`'s keys and shapes plus `End Date`; one request (credits appended, `language=en-US`). See Does. |
<!-- /dict -->

**Does.** A read-only TMDb client; `kind` is one of `KINDS`. Every method returns a status envelope (`found`, `not_found` on 404 or no result, `error` with `"error"`), never raises for one bad id, and raises `TmdbAuthError` on 401. A 200 whose body is torn (bad gzip, truncated read) or is not a JSON object is retried like a transport failure, then returned as `error` (since 0.89.0; it came back as `found` with empty facts, which a `FactCache` then stored as found). 429 and 5xx, and transport failures, are retried through `call_with_failover`; a 429's Retry-After also makes the next request wait (`pacer.back_off`); a transient status that outlasts the retries is the answer (`error`, `HTTP 429`). The api key, when no bearer token is set, is added to the URL inside each attempt so it never reaches the chassis' log lines; a bearer token goes in the Authorization header. `bmr_facts`: Title is the original-language title with `original_language` (TMDb's `xx` becomes `zxx`), the English title an Alternate Title only when it is a different string ignoring case and whitespace (eidr-imdb ruling D13: every distinct string once; punctuation counts); an episode's name is its Title with no language. Release Date from `release_date` / `first_air_date` / `air_date`; End Date (a series' `last_air_date`) only when TMDb's status is Ended or Canceled (operator ruling, confirmed 2026-11-28), never for any other status, a movie or an episode; Approx Length a movie's or episode's runtime, none for a series; Country of Origin `origin_country`, else the production countries, through `normalize_country_code` (SU becomes SUHH); Associated Org the production companies.

**Notes.** The lists are complete for matching and voting (OD-62); cut them with `bmr_rows.cap_credits` before writing a sheet. A request cap per run stays the caller's (eidr-dq keeps `max_requests_per_run`). Since 0.90.0 `find_imdb`, `facts`, `credits` and `bmr_facts` return `dict[str, Any]` (bare `dict` before); annotation only, no runtime change.

### `TmdbCredentials` (class)

<!-- dict:eidr_core.external.tmdb.TmdbCredentials -->
```python
@dataclass(frozen=True, repr=False)
class TmdbCredentials
```

Defined in `src/eidr_core/external/tmdb.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `bearer_token` | `str \| None` | `None` | A v4 read-access token, sent as `Authorization: Bearer`. Preferred when both are set. |
| `api_key` | `str \| None` | `None` | A v3 API key, sent as the `api_key` query parameter when there is no token. |
<!-- /dict -->

**Does.** Holds TMDb credentials. Falsy when both are empty. Its repr names which values are present and never shows them, so it is safe in a log line or a traceback. Frozen.

### `ALT_ID_DOMAINS` (constant)

<!-- dict:eidr_core.external.tmdb.ALT_ID_DOMAINS -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `ALT_ID_DOMAINS = {"movie": "themoviedb.org/movie", "tv": "themoviedb.org/tv"}` -- the registry Alt ID Kind (Proprietary domain) for a TMDb movie or series id; `find_imdb` uses it. No episode entry: the composite episode id is not what the `themoviedb.org/tv/episode` template takes.
<!-- /dict -->

### `ENV_API_KEY` (constant)

<!-- dict:eidr_core.external.tmdb.ENV_API_KEY -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `ENV_API_KEY = "TMDB_API_KEY"` -- the environment variable that overrides the secrets for a v3 key (eidr-dq's name).
<!-- /dict -->

### `ENV_BEARER_TOKEN` (constant)

<!-- dict:eidr_core.external.tmdb.ENV_BEARER_TOKEN -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `ENV_BEARER_TOKEN = "TMDB_BEARER_TOKEN"` -- the environment variable that overrides the secrets for a v4 token (eidr-dq's name).
<!-- /dict -->

### `KINDS` (constant)

<!-- dict:eidr_core.external.tmdb.KINDS -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `KINDS = ("movie", "tv", "episode")` -- the `kind` values the client takes. A movie or series id is numeric text; an episode id is `"show:season:episode"`, as `find_imdb` returns it.
<!-- /dict -->

### `SECRETS_SECTION` (constant)

<!-- dict:eidr_core.external.tmdb.SECRETS_SECTION -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `SECRETS_SECTION = "tmdb"` -- the secrets section `credentials_from_secrets` reads, with keys `bearer_token` and `api_key`.
<!-- /dict -->

### `TMDB_API` (constant)

<!-- dict:eidr_core.external.tmdb.TMDB_API -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `TMDB_API = "https://api.themoviedb.org/3"` -- the v3 API base; `TmdbClient(base_url=)` overrides it.
<!-- /dict -->

### `TMDB_MIN_INTERVAL` (constant)

<!-- dict:eidr_core.external.tmdb.TMDB_MIN_INTERVAL -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `TMDB_MIN_INTERVAL = 0.3` -- seconds between TMDb request starts across the machine: eidr-dq's 300 ms, about two orders of magnitude under TMDb's posted limit.
<!-- /dict -->

### `TMDB_SCOPE` (constant)

<!-- dict:eidr_core.external.tmdb.TMDB_SCOPE -->
Defined in `src/eidr_core/external/tmdb.py`.

**Value** `TMDB_SCOPE = "tmdb-api"` -- the machine-wide `RequestPacer` scope every EIDR TMDb client shares, because TMDb counts requests per IP address.
<!-- /dict -->

## `eidr_core.scripts`

<!-- dict-module:eidr_core.scripts -->
Source `src/eidr_core/scripts.py`. Public names: 3 functions, 1 class, 1 constant (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** Unicode script profiling for titles and names: the script of one letter (`char_script`), a whole string's script profile (`profile` -> `ScriptProfile`: counts, dominant script, share, letter and token counts, Kana over Han), and `is_non_latin`. Python's `unicodedata` has no Script property, so the module reads it through the third-party `regex` package: install the `scripts` extra. `regex` is imported on first use, so the module and `UNSPACED` import without it, and every function raises `ImportError` naming the extra when it is missing. Extracted from LanguageTool's `scripts.py` on 2026-11-26 (register OVERLAPS row 20). Only the mechanics moved: which language a script implies (`SINGLE_LANGUAGE_SCRIPTS`, `single_language()`, the Hebrew/Yiddish refinement) is language policy measured on EIDR data and stays in LanguageTool.

**Use it when.**
* You must know whether a title or name is written in Latin script or not, or in which script: `profile`, `is_non_latin`.
* You classify single letters, for example to find a token that mixes scripts: `char_script`.
* You need a length that means the same across scripts: `ScriptProfile.tokens` counts characters for unspaced scripts (`UNSPACED`) and words otherwise.
* You keep your own Unicode range table for scripts: call `char_script` instead; it follows the Unicode release `regex` ships and covers the halfwidth, extension and compatibility blocks a hand table misses.

**Do not use it when.**
* You need the language: a script is evidence, not a language. Han alone may be Chinese, Japanese or Korean, and Cyrillic and Arabic serve many languages. The mapping from script to language is the caller's policy (LanguageTool keeps its own).
* You cannot install `regex`: every function needs it.
* You compare or normalise titles: use `eidr_core.normalize`.

**Used by.**
<!-- dict-usedby:eidr_core.scripts -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **LanguageTool**: `is_non_latin`, `profile`, `ScriptProfile`, `UNSPACED`
<!-- /dict-usedby -->

### `char_script`

<!-- dict:eidr_core.scripts.char_script -->
```python
def char_script(ch: str) -> str | None
```

Defined in `src/eidr_core/scripts.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `ch` | `str` | required | One character. Results are cached per character. |

**Returns** `str | None` -- One of 31 script names (`'Latin'`, `'Cyrillic'`, `'Greek'`, `'Han'`, `'Hiragana'`, `'Katakana'`, `'Hangul'`, `'Arabic'`, `'Hebrew'`, `'Thai'`, the main Indic scripts, `'Georgian'`, `'Armenian'`, `'Ethiopic'`, `'Khmer'`, `'Lao'`, `'Myanmar'`, `'Tibetan'`, `'Mongolian'`, `'Thaana'`, `'Syriac'`, `'Bopomofo'`); `'Other'` for a letter of any other script; `None` for anything that is not a letter of a script.
<!-- /dict -->

**Does.** Returns the Unicode script of one letter (`str.isalpha()`); digits, punctuation, symbols, spaces and combining marks are `None`. A letter whose Script property is Common or Inherited is looked up by its Script_Extensions, so the prolonged sound mark `ー` (U+30FC) is `'Hiragana'` and `ʼ` (U+02BC) `'Latin'`; one with no listed extension (the okina `ʻ`, `ℂ`) is `None`. Raises `ImportError` without the `scripts` extra.

**Notes.** The Script_Extensions step is eidr-core's, added at extraction: LanguageTool's original returned `'Other'` for every Common-script letter, so `コーヒー` profiled with `'Other'` dominant and a share of 0.5. Hiragana and Katakana are separate here; `profile` merges them. Compatibility forms are not folded (`profile` applies NFKC first; normalise yourself if you classify raw letters).

### `is_non_latin`

<!-- dict:eidr_core.scripts.is_non_latin -->
```python
def is_non_latin(text: str, min_share: float = 0.5) -> bool
```

Defined in `src/eidr_core/scripts.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `text` | `str` | required | The text to test. `None` or `''` returns `False`. |
| `min_share` | `float` | `0.5` | The Latin share below which the text counts as non-Latin. |

**Returns** `bool` -- `True` when fewer than `min_share` of the letters are Latin; `False` when there are no letters at all (`'2046'`).
<!-- /dict -->

**Does.** Tests whether most of a string's letters are in a script other than Latin, through `profile` (so NFKC first: full-width `ＡＫＩＲＡ` is Latin). Raises `ImportError` without the `scripts` extra.

### `profile`

<!-- dict:eidr_core.scripts.profile -->
```python
def profile(text: str) -> ScriptProfile
```

Defined in `src/eidr_core/scripts.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `text` | `str` | required | The text to profile. `None` or `''` gives an empty profile. |

**Returns** `ScriptProfile` -- The letter counts per script and the derived fields; with no letters, `counts` is `{}`, `dominant` `None`, `share` 0.0 and `letters` 0.
<!-- /dict -->

**Does.** Profiles the scripts of a string after NFKC normalisation, counting each letter by `char_script` and merging Hiragana and Katakana as `'Kana'`. With kana present, `share` is the kana-plus-Han fraction, because Japanese writes both (`七人の侍` has share 1.0 and `script_key` `'Kana'`). `tokens` counts letters when the dominant script is unspaced (`UNSPACED` or Kana) and words otherwise. Raises `ImportError` without the `scripts` extra.

### `ScriptProfile` (class)

<!-- dict:eidr_core.scripts.ScriptProfile -->
```python
@dataclass(frozen=True)
class ScriptProfile
```

Defined in `src/eidr_core/scripts.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `counts` | `dict[str, int]` | required | Letters per script name, Hiragana and Katakana merged as `'Kana'`; characters that are not letters of a script are not counted. |
| `dominant` | `str \| None` | required | The script with the most letters, or `None` when there are none. A tie goes to the script met first in the text. |
| `share` | `float` | required | The dominant script's fraction of all letters; with kana present, the kana-plus-Han fraction. 0.0 with no letters. |
| `letters` | `int` | required | The number of letters counted (the sum of `counts`). |
| `tokens` | `int` | required | The number of words (runs between whitespace, punctuation and symbols that contain a letter), or the number of letters when the dominant script is unspaced. |
| `has_kana` | `bool` | required | `True` when any Hiragana or Katakana is present. |

| Method | Signature | Purpose |
|---|---|---|
| `is_latin` | `def is_latin() -> bool` (property) | `True` when the dominant script is Latin. |
| `is_mixed` | `def is_mixed() -> bool` (property) | `True` when letters of more than one script (Kana counted as one) are present. |
| `script_key` | `def script_key() -> str \| None` (property) | `'Kana'` whenever kana is present, else `dominant`: any kana means Japanese text, while Han alone may be Chinese, Japanese or Korean. |
<!-- /dict -->

**Does.** Holds what `profile` found in one string. Frozen; build it with `profile`, not by hand. Which language a profile implies is not part of it (LanguageTool's `single_language()` stayed in LanguageTool).

### `UNSPACED` (constant)

<!-- dict:eidr_core.scripts.UNSPACED -->
Defined in `src/eidr_core/scripts.py`.

**Value** `UNSPACED = frozenset({"Han", "Hiragana", "Katakana", "Thai", "Lao", "Khmer", "Myanmar", "Tibetan"})` -- Scripts written without spaces between words, so a length in words means nothing: `profile` counts their letters as tokens (and Kana's too). Needs no extra.
<!-- /dict -->

## `eidr_core.merge`

<!-- dict-module:eidr_core.merge -->
Source `src/eidr_core/merge/__init__.py`. Public names: 2 functions, 5 classes, 6 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The merge engine (S3; `specs/merge-rules.md` 1.4.0): compares a supplied record (a BMR sheet row, a confirmed Wikidata pair, any other source) with the record the registry holds and says what to submit. `merge(current, supplied)` returns a `ChangeReport`; `changed` False means submit nothing, True means `merged_xml` is the Modify. It replaces the .NET BMR tool's Merge mode (`CompareEidrRecord.cs`): the ruled rule table (28 rules, the pre-process steps, rule 18 = BMRtoAltID's Alt ID rules, relation-aware as C5), the operator's `RD:Pro;`/`AL:Pro;` rulings, and the decisions of 2026-12-06 for the Python BMR tool's Merge (1.2.0): OC-19 (a supplied length that is a multiple of 10 minutes never replaces; since 1.3.0, operator D67, it never overrides an inherited length either), OC-20 (a value identical to the inherited one is not added; a differing one is added as the record's own), OC-21 (Registrant Extra: a final pair without `;` is read, every pair written ends with `;`), OC-22 (the base is the modification base); since 1.4.0 (operator, 2026-12-13) the base keeps what no rule addresses, a deprecated language Type and an org SortName included. Pure (no I/O, SDK, registry or mirror) and stdlib-only, so it vendors.

**Use it when.** You are in one of these situations:
* You merge a supplied record into an existing registry record and need the Modify, or to know there is nothing to submit (python-tools' MergeTool, eidr-wikidata's unattended caller for confirmed pairs).
* You need only the Alt ID part (BMRtoAltID's standard mode): `MergeOptions(altids_only=True)`; `ChangeReport.altid_lines` holds the AltIDTool lines.
* You record what a merge contributed (the two-phase ledger): every `Change` carries a field key stable across sheet and record (`FIELD_KEYS`; Alt IDs as `alt_id:<type>|<domain>`) and the normalised value.

**Do not use it when.** The job is one of these:
* Fetching the record, submitting the Modify or running AltIDTool: the caller's (the engine is pure). The record to pass as `current` is the registry's MODIFICATION BASE (python-tools: GetModBaseTool; operator OC-22), not a resolve of the self-defined view; the FullMetadata goes with it for comparison only.
* Expecting a replacement add-only: the replace-class rules (2, 4, 5, 6, 7 and the title swap `post.1`) run only with `MergeOptions(replace=True)` (MergeTool `--replace`; shipped in 1.1.0, before which it raised). SetStructuralType is retired and never runs.
* Auditing Alt IDs against OTHER records (an Alt ID held elsewhere, alias chains): that needs the mirror, which is `altid_audit`'s. Rule 18 judges the record against itself and the supplied record.
* Reading a sheet row: `bmr_map.record_from_row` (B5) builds the supplied record; pass the record (a Mapping) or its XML.
* Deciding inheritance on a child record without the registry's FullMetadata: pass it (in the same document or as `full=`). Without it, rules 8 to 13 and 15 and the date rules 4 to 6 skip a child whose own value is absent instead of guessing (rules 8 to 13 since 1.2.0), and the title swap sees no inherited OriginalLanguage.
* Vendored copies: synced from a commit where `multi_form_kinds.json` lives in `altidtool_io` (2026-11-29 on), the default `multi_form_domains=None` works as in an install; a copy from an older pin must pass `MergeOptions(multi_form_domains=...)`. The list is read only when a Proprietary identity value needs it.

**Used by.**
<!-- dict-usedby:eidr_core.merge -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **python-tools**: (vendors the module, pin `5daffa7`)
<!-- /dict-usedby -->

**Specs.** `specs/merge-rules.md` 1.4.0 (the rule table, section 1.1's normal form and what the base keeps, section 4.2's inheritance table, the field-key table in section 5.1, section 5's rulings on the once-held items); fixtures under `src/eidr_core/specs/merge_pairs/` (authored by `tools/gen_merge_pairs.py`, checked by `tests/test_merge_pairs.py`); the values pin `tests/merge_rules_values_pin.json`.

### `merge`

<!-- dict:eidr_core.merge.merge -->
```python
def merge(current: str | bytes | ET.Element, supplied: str | bytes | ET.Element | Mapping[str, Any], options: MergeOptions | None = None, *, full: str | bytes | ET.Element | None = None) -> ChangeReport
```

Defined in `src/eidr_core/merge/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `current` | `str \| bytes \| ET.Element` | required | The registry's XML for the record: must hold its `SelfDefinedMetadata`, which must be the record's modification base as the registry serves it for editing (GetModBaseTool, OC-22), not a resolve of the self-defined view; may also hold its `FullMetadata` (a resolve message carrying both). A `FullMetadata` alone raises `ValueError`: merging into it would bake inherited values into the record. |
| `supplied` | `str \| bytes \| ET.Element \| Mapping[str, Any]` | required | The supplied record: XML (a `SelfDefinedMetadata` or `FullMetadata` block, or a creation element such as `Basic` or `Episode`) or a standard record (`bmr_map.record_from_row`, which reads families sparsely). |
| `options` | `MergeOptions \| None` | `None` | `MergeOptions`; None is the default (add-only, every rule). |
| `full` | `str \| bytes \| ET.Element \| None` | `None` (keyword-only) | The registry's `FullMetadata` as a separate document, when `current` does not carry it. Read for comparison only (nothing in it reaches `merged_xml` unless the supplied record carries it): rules 2, 4 to 6, 8 to 13 and 15 see what the record inherits (a supplied value identical to it is not added, a differing one is added as the record's own; for list fields only when the row also supplies every inherited value; for the length only when it is not a multiple of 10 minutes, 1.3.0; section 4.2); the title swap reads an inherited OriginalLanguage from it. |

**Returns** `ChangeReport` -- `changed`, `merged_xml` (None when nothing changed), `changes`, `conflicts`, `skipped`, `altid_lines`, `spec_version`.
<!-- /dict -->

**Does.** Reads both sides into the standard record shape (`bmr_map.record_from_xml`), runs the pre-process steps, rules 1 to 28 (with `1a`) and, under `options.replace`, the replace-class rules and the post-process title swap of merge-rules 1.4.0 in order on a copy of the current `SelfDefinedMetadata` (rule 18 alone under `altids_only`, which wins over `replace`), and writes the result with `bmr_map.record_to_xml`, so every element is in the schema's content-model order. `merged_xml` is in `record_from_xml`'s normal form: a duplicate language (same code and mode) on the record is dropped from the Modify without a `Change` of its own. A deprecated language `@type` the record holds is kept on its entry, identified by code and mode, wherever the sheet lists that language and through rule 2's change of mode to Visual; a supplied Type is never written, so a language the merge adds has none (operator, 2026-12-13; it was dropped before the 2026-12-13 fix). An AssociatedOrg's `SortName` is kept likewise (it was dropped). Caps are the schema's `maxOccurs`; Alt ID types and patterns come from the bundled schema, relations from `altidtool_io.ALT_ID_RELATIONS`. Raises `ValueError` for input without the blocks named above.

### `spec_values_digest`

<!-- dict:eidr_core.merge.spec_values_digest -->
```python
def spec_values_digest() -> str
```

Defined in `src/eidr_core/merge/__init__.py`.

No parameters.

**Returns** `str` -- the sha256 hex digest of the pinned values.
<!-- /dict -->

**Does.** Hashes the values merge-rules pins per version: the two knobs, `RULES`, `HELD_RULES` and the `FIELD_KEYS` families. `tests/merge_rules_values_pin.json` keeps one digest per `SPEC_VERSION`, so a knob or rule change without a version bump fails eidr-core's suite.

### `Change` (class)

<!-- dict:eidr_core.merge.Change -->
```python
class Change(NamedTuple)
```

Defined in `src/eidr_core/merge/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `rule` | `str` | required | The rule id from `RULES` (`"3"`, `"18a"`, `"pre.1"`). |
| `field` | `str` | required | themoviedb.org/movie`. |
| `action` | `str` | required | `add`, `replace` or `remove`. |
| `old` | `str \| None` | required | The value before (None for an add). |
| `new` | `str \| None` | required | The value after (None for a remove). |
| `value` | `str` | required | The normalised value the ledger keys on: the value `strip().lower()` (for a title-language change, the title's text). |
<!-- /dict -->

**Does.** One edit made to the modification base, in the order the rules made it.

### `ChangeReport` (class)

<!-- dict:eidr_core.merge.ChangeReport -->
```python
@dataclass(frozen=True)
class ChangeReport
```

Defined in `src/eidr_core/merge/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `changed` | `bool` | required | False means the caller submits nothing. |
| `merged_xml` | `str \| None` | required | The modification base with the edits applied, as EIDR XML in schema order; None when `changed` is False. |
| `changes` | `tuple[Change, ...]` | `()` | Every edit, as `Change`. |
| `conflicts` | `tuple[Conflict, ...]` | `()` | Every supplied value withheld because it contradicts the record or itself, as `Conflict`; never written. |
| `skipped` | `tuple[Skip, ...]` | `()` | Every supplied value a rule declined, with the reason, as `Skip`. |
| `altid_lines` | `tuple[str, ...]` | `()` | One AltIDTool line per Alt ID rule 18 added, composed by `altidtool_io.format_line`; empty when the current record has no ID. |
| `spec_version` | `str` | `SPEC_VERSION` | The merge-rules version the report was made under. |

| Method | Signature | Purpose |
|---|---|---|
| `as_dict` | `def as_dict() -> dict[str, Any]` | The report as JSON-ready data with named fields (MergeTool `-f json`, the ledger). |
<!-- /dict -->

**Does.** What `merge` did: a contract from v1 (ruled 2026-09-23) that MergeTool's JSON output and eidr-wikidata's ledger read.

### `Conflict` (class)

<!-- dict:eidr_core.merge.Conflict -->
```python
class Conflict(NamedTuple)
```

Defined in `src/eidr_core/merge/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `rule` | `str` | required | The rule id (`"18"` for every Alt ID conflict). |
| `field` | `str` | required | `. |
| `code` | `str` | required | `ALT_ID_RELATION_CONFLICT`, `SAME_KIND_CONFLICT`, and `altidtool_io.emission_problem`'s `MISSING_ALT_ID_TYPE`, `ALT_ID_SYSTEM_ASSIGNED`, `ALT_ID_INVALID_RELATION`, `NON_ASCII_VALUE` (C5's vocabulary), or `ALT_ID_UNKNOWN_TYPE`, `ALT_ID_INVALID_VALUE`, `ALT_ID_MISSING_DOMAIN`, `ALT_ID_INVALID_DOMAIN` (rule 18.7, from the schema and the URI-safety check). |
| `detail` | `str` | required | Prose for a human; not part of the contract. |
<!-- /dict -->

**Does.** A supplied value withheld and not written. Each conflict holds back only its own Alt ID; the row's others still go.

### `MergeOptions` (class)

<!-- dict:eidr_core.merge.MergeOptions -->
```python
@dataclass(frozen=True)
class MergeOptions
```

Defined in `src/eidr_core/merge/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `replace` | `bool` | `False` | Also run the replace-class rules 2, 4, 5, 6, 7 and the post-process title swap `post.1` (MergeTool `--replace`; since 1.1.0, before which True raised). |
| `altids_only` | `bool` | `False` | Run rule 18 alone, with no pre-process: nothing but Alt IDs can change. |
| `multi_form_domains` | `frozenset[str] \| None` | `None` | Rule 18.5's exempt Proprietary domains (lowercase). None reads `altidtool_io.multi_form_domains()`; a vendored copy must pass the set. |
<!-- /dict -->

**Does.** How to merge. Frozen; the default is add-only with every rule.

### `Skip` (class)

<!-- dict:eidr_core.merge.Skip -->
```python
class Skip(NamedTuple)
```

Defined in `src/eidr_core/merge/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `rule` | `str` | required | The rule id. |
| `field` | `str` | required | The field key. |
| `reason` | `str` | required | Why the rule declined (a similar title present, a schema maximum, a Pro flag, an inherited value, a class already set, several titles fitting the swap, an Alt ID value corrected); prose, not part of the contract. |
<!-- /dict -->

**Does.** A supplied value a rule declined. An exact duplicate and an Alt ID already present under the same relation are silent, not skips. Since 1.1.0 an Alt ID value rule 18.7 corrects is a skip under the key it was supplied with (the supplied form declined), beside the `Change` that adds the corrected value.

### `FIELD_KEYS` (constant)

<!-- dict:eidr_core.merge.FIELD_KEYS -->
Defined in `src/eidr_core/merge/__init__.py`.

**Value** `FIELD_KEYS: dict[str, str] = { "title:primary": "the main title (ResourceName); value = its text", "title:alternate"...` -- the field key of every report entry, family -> description (merge-rules section 5.1, ruled 2026-11-26: eidr-wikidata's proposal). `<x>` parts are lowercased; Alt IDs use the ledger's `alt_id:<type>|<domain>`.
<!-- /dict -->

### `FUZZY_THRESHOLD` (constant)

<!-- dict:eidr_core.merge.FUZZY_THRESHOLD -->
Defined in `src/eidr_core/merge/__init__.py`.

**Value** `FUZZY_THRESHOLD = 4` -- a fuzzy-compared text (titles, credit names) is different when the Levenshtein distance of the normalised strings is above this. The .NET constant, carried verbatim: a reviewable knob, not a ruling.
<!-- /dict -->

### `FUZZY_THRESHOLD_ORG` (constant)

<!-- dict:eidr_core.merge.FUZZY_THRESHOLD_ORG -->
Defined in `src/eidr_core/merge/__init__.py`.

**Value** `FUZZY_THRESHOLD_ORG = 6` -- the same for org names (so Company and Co still match). The .NET constant, a reviewable knob.
<!-- /dict -->

### `HELD_RULES` (constant)

<!-- dict:eidr_core.merge.HELD_RULES -->
Defined in `src/eidr_core/merge/__init__.py`.

**Value** `HELD_RULES: tuple[tuple[str, str], ...] = ()` -- the section 5 held items, (id, name). Empty since 1.1.0: every item held in 1.0.0 shipped or was retired (operator, 2026-11-28). Kept and pinned, so a rule held in future is declared here.
<!-- /dict -->

### `RULES` (constant)

<!-- dict:eidr_core.merge.RULES -->
Defined in `src/eidr_core/merge/__init__.py`.

**Value** `RULES: tuple[tuple[str, str, str], ...] = ( ("pre.1", "RemoveRepeatingTitles", "pre"), ("pre.2", "RemoveRepeatingDirectors", "pre...` -- (id, .NET name, class) in the order the rules run: the pre-process steps (`pre.1`-`pre.7`), then rules 1 to 28 (`1a` after 1, 18a before 18), then `post.1`; class `skip` rules only report, class `replace` rules (2, 4 to 7, `post.1`) run only under `MergeOptions(replace=True)`.
<!-- /dict -->

### `SPEC_VERSION` (constant)

<!-- dict:eidr_core.merge.SPEC_VERSION -->
Defined in `src/eidr_core/merge/__init__.py`.

**Value** `SPEC_VERSION = "1.4.0"` -- the merge-rules.md version this engine implements; eidr-core assigns it.
<!-- /dict -->

## `eidr_core.helpdesk`

<!-- dict-module:eidr_core.helpdesk -->
Source `src/eidr_core/helpdesk/__init__.py`. Public names: 9 functions, 1 class, 4 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The shared record-validation-error ledger and its daily Help Desk digest (operator requirement 2026-12-02). Programs that post modifications (LanguageTool and ShortDOI first) append each record the registry refuses for a validation error to ONE shared JSONL ledger; a scheduled `python -m eidr_core.helpdesk send` reads it and sends ONE "Record Validation Errors" email listing each due EIDR ID with its full error message, reporting any ID at most once per 7 days. The two halves are separate so that no recording program knows when or how the ticket goes out. Mail goes through `eidr_core.mail`, to the secrets key `HELPDESK_TO` with Reply-To `MAIL_REPLY_TO` (operator ruling 2026-12-08). Stdlib only.

**Use it when.**
* Your program posts a modification and the registry rejects the record with a validation error: call `record_validation_error(eidr_id, message, source="<YourProgram>")` with the complete error text, and carry on. That one call is the whole of a recording program's part.
* You schedule or run the daily digest: `python -m eidr_core.helpdesk send` (add `--dry-run` to see the email without sending or suppressing anything), or `send_digest()` from code.
* You need to see what is pending: `read_ledger`, then `due_errors` (and `render_digest` for the email text) without sending.

**Do not use it when.**
* The failure is not a record validation error (a network error, a timeout, an authentication failure, a bug in your program): the Help Desk ticket is for records whose data the registry refused. Report those failures the way your program already does.
* You need someone told now: the digest is daily by design, and an ID is held back for 7 days after it was reported.
* You want to send arbitrary email: use `eidr_core.mail`.
* Do not call `send_digest` from a recording program after each error, and do not read the ledger to send mail yourself. Once a day is the scheduler's job; a second sender defeats the one-email-a-day rule's purpose even though the state file keeps it from repeating IDs.
* Do not write ledger lines yourself: `record_validation_error` normalizes the ID, takes the lock and repairs a torn last line.

**Used by.**
<!-- dict-usedby:eidr_core.helpdesk -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **ShortDOI**: `record_validation_error`, (the module)
<!-- /dict-usedby -->

### `default_ledger`

<!-- dict:eidr_core.helpdesk.default_ledger -->
```python
def default_ledger(secrets: Mapping[str, Any] | None = None) -> Path
```

Defined in `src/eidr_core/helpdesk/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `secrets` | `Mapping[str, Any] \| None` | `None` | A loaded secrets mapping whose top-level `HELPDESK_LEDGER` key, when non-empty, names the ledger. None: the key is not consulted. |

**Returns** `Path` -- The ledger path, with `~` expanded. Not checked to exist.
<!-- /dict -->

**Does.** Resolves the shared ledger's path: the secrets key `HELPDESK_LEDGER`, else the `HELPDESK_LEDGER` environment variable, else `D:\Software\shared\validation_errors.jsonl` on Windows and `~/.eidr/validation_errors.jsonl` elsewhere. Empty values count as unset.

**Notes.** `record_validation_error` calls this without secrets, so on one machine the environment variable is the setting that moves the ledger for every program; the secrets key is for callers that pass their secrets (the `send` command does) and for the AWS move, where secrets are shared. Set both or neither, or the recorders and the digest can read different files.

### `default_recipients`

<!-- dict:eidr_core.helpdesk.default_recipients -->
```python
def default_recipients(secrets: Mapping[str, Any] | None = None) -> list[str]
```

Defined in `src/eidr_core/helpdesk/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `secrets` | `Mapping[str, Any] \| None` | `None` | A loaded secrets mapping whose top-level `HELPDESK_TO` key names the recipients. None is read as an empty mapping, so the key is missing and `MailError` is raised. |

**Returns** `list[str]` -- `mail.recipients(secrets, mail.HELPDESK_TO_KEY)`: the addresses in file order, blanks and repeats dropped.
<!-- /dict -->

**Does.** Deprecated in 0.99.0 and removed in the next release: emits a `DeprecationWarning` and returns `mail.recipients(secrets, mail.HELPDESK_TO_KEY)`. Call that instead.

**Notes.** Behaviour changed with the deprecation (operator ruling 2026-12-08): it reads only the secrets key, by `mail.recipients`' rules. The `HELPDESK_TO` environment variable and the built-in interim address it used to fall back to are gone, so a missing, empty or malformed key raises `MailError` naming the key.

### `due_errors`

<!-- dict:eidr_core.helpdesk.due_errors -->
```python
def due_errors(entries: Sequence[Mapping[str, str]] | None = None, *, ledger: Path | None = None, state: Mapping[str, datetime] | None = None, suppress_days: int = DEFAULT_SUPPRESS_DAYS, now: datetime | None = None) -> list[DueError]
```

Defined in `src/eidr_core/helpdesk/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `entries` | `Sequence[Mapping[str, str]] \| None` | `None` | Ledger entries in `read_ledger`'s shape (`eidr_id`, `message`, `source`, ISO `when`). None: read them from `ledger`. A given entry missing `eidr_id` or `when` raises `KeyError`. |
| `ledger` | `Path \| None` | `None` (keyword-only) | The ledger to read when `entries` is None. None: `default_ledger()`. Ignored when `entries` is given. |
| `state` | `Mapping[str, datetime] \| None` | `None` (keyword-only) | When each ID was last reported (the state file's content: upper-cased ID -> aware datetime; keys are not normalized here). None or empty: nothing has been reported. |
| `suppress_days` | `int` | `DEFAULT_SUPPRESS_DAYS` (keyword-only) | How many UTC calendar days must separate an ID's last report from `now` before it is reported again. |
| `now` | `datetime \| None` | `None` (keyword-only) | The digest's moment. None: the current time. A naive datetime is read as local time; everything is compared in UTC. |

**Returns** `list[DueError]` -- One `DueError` per due ID, sorted by ID; empty when nothing is due.
<!-- /dict -->

**Does.** Picks the errors a digest at `now` would report and groups them by ID. An entry is due when it was recorded at or before `now`, after its ID's last report, and that report is at least `suppress_days` calendar days (UTC) before `now`. IDs are compared upper-cased, so a lower-case suffix is the same ID. Read-only: it never writes the state.

**Notes.** Calendar days, not 24-hour periods: a daily task that fires a few seconds earlier than last week still reports on day 7, not day 8. Errors held back by the window are not dropped; they are reported, with the count and first/last times, when the window ends. An entry dated after `now` waits for the next digest.

### `main`

<!-- dict:eidr_core.helpdesk.main -->
```python
def main(argv: Sequence[str] | None = None) -> int
```

Defined in `src/eidr_core/helpdesk/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `argv` | `Sequence[str] \| None` | `None` | The command-line arguments without the program name. None: `sys.argv[1:]`. |

**Returns** `int` -- The exit status: 0 on success (including nothing to send), 1 on failure.
<!-- /dict -->

**Does.** The command line, run as `python -m eidr_core.helpdesk`. Two subcommands:
* `send [--dry-run] [--ledger PATH] [--state PATH] [--to ADDR ...] [--reply-to ADDR] [--suppress-days N] [--secrets PATH]` loads secrets (`--secrets PATH`, else the portfolio's standard resolution with `EIDR_Mail_Secrets` as the AWS name) for the `smtp` section, `HELPDESK_LEDGER`, `HELPDESK_TO` and `MAIL_REPLY_TO`. It reads the two addresses (`mail.recipients`, `mail.reply_to`) before it touches the ledger; a missing, empty or malformed key exits 1 with the key named, and the ledger's errors wait for the next run. Then it runs `send_digest` and prints `reported N ID(s) from <ledger>` (`would report` for a dry run). Without usable mail settings it exits 1, except a dry run, which warns and carries on; a dry run still needs both addresses (from the file, or `--to` and `--reply-to`), since who the email goes to is part of what it shows. A `MailError`, `OSError` or `ValueError` (a corrupt state file) is logged and exits 1. `--to` (repeatable) and `--reply-to` replace the keys for one run. No environment variable is read for either address.
* `record EIDR_ID MESSAGE --source NAME [--ledger PATH] [--secrets PATH]` appends one entry with `record_validation_error`, loading secrets only when `--secrets` is given (for `HELPDESK_LEDGER`); exit 1 when the write failed.

**Notes.** It configures logging at INFO, so a dry run's email appears in the log. An argument error exits 2 through argparse. Schedule `python -m eidr_core.helpdesk send` once a day.

### `read_ledger`

<!-- dict:eidr_core.helpdesk.read_ledger -->
```python
def read_ledger(ledger: Path) -> list[dict[str, str]]
```

Defined in `src/eidr_core/helpdesk/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `ledger` | `Path` | required | The ledger file to read. An absent file is an empty ledger. |

**Returns** `list[dict[str, str]]` -- Every well-formed entry in file order, as `{"eidr_id", "message", "source", "when"}` with the ID upper-cased and `when` re-rendered as a UTC ISO timestamp.
<!-- /dict -->

**Does.** Reads the whole ledger under its `<ledger>.lock` and parses each JSON line. A malformed line (a crashed writer's fragment, a hand edit) is skipped with a WARNING rather than failing, so one bad line cannot hold back every other error.

### `record_validation_error`

<!-- dict:eidr_core.helpdesk.record_validation_error -->
```python
def record_validation_error(eidr_id: str, message: str, *, source: str, ledger: Path | None = None, when: datetime | None = None) -> bool
```

Defined in `src/eidr_core/helpdesk/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | The EIDR ID of the record the registry refused. Stripped and upper-cased; not checked for syntax. Empty raises `ValueError`. |
| `message` | `str` | required | The registry's complete error text, stored in full and never cut (the ticket must carry the whole error). Multi-line is fine. |
| `source` | `str` | required (keyword-only) | The program recording it, for example `"LanguageTool"` or `"ShortDOI"`; shown as "Reported by" in the email. Empty raises `ValueError`. |
| `ledger` | `Path \| None` | `None` (keyword-only) | The ledger to append to. None: `default_ledger()` (environment variable or platform default, never a secrets file). |
| `when` | `datetime \| None` | `None` (keyword-only) | When the error happened. None: now. Pass it only for backfill or tests: an entry dated at or before the ID's last report counts as already reported. |

**Returns** `bool` -- True when the line was written; False when an I/O failure prevented it (already logged at ERROR).
<!-- /dict -->

**Does.** Appends one JSON line to the shared ledger, creating the file and its directory as needed. The line is UTF-8, one object per line: `{"eidr_id": "10.5240/...", "message": "<full text>", "source": "LanguageTool", "when": "2026-12-02T14:03:11.123456+00:00"}` (`when` in UTC).

**Notes.** Never raises for an I/O failure (a full disk, a lock held past about ten seconds on Windows): a validation error is a side report and must not end the run that found it. The write is one `write` on an `O_APPEND` descriptor while holding the sidecar `<ledger>.lock`, so concurrent writers in several processes never interleave; a last line left without its newline by a crashed writer is terminated first. It deliberately loads no secrets: loading them here would tie the path to each program's working directory, and two programs could write two ledgers without a word.

### `render_digest`

<!-- dict:eidr_core.helpdesk.render_digest -->
```python
def render_digest(due: Sequence[DueError], *, suppress_days: int = DEFAULT_SUPPRESS_DAYS) -> str
```

Defined in `src/eidr_core/helpdesk/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `due` | `Sequence[DueError]` | required | The IDs to list, in order (normally `due_errors`' result). |
| `suppress_days` | `int` | `DEFAULT_SUPPRESS_DAYS` (keyword-only) | Only quoted in the header ("at most once every N days"); pass the value the selection used. |

**Returns** `str` -- The plain-text email body.
<!-- /dict -->

**Does.** Renders the digest body: a two-line header with the count, then per ID its number, the ID, "Reported by" (the sources), "Recorded" (one time, or the count with the first and last UTC times), and the latest full error message indented line by line, never cut. Earlier distinct messages for the same ID are listed under "Earlier errors for this ID", since an ID can fail differently in two programs.

### `send_digest`

<!-- dict:eidr_core.helpdesk.send_digest -->
```python
def send_digest(*, recipients: Sequence[str], reply_to: str, ledger: Path | None = None, state: Path | None = None, subject: str = DEFAULT_SUBJECT, suppress_days: int = DEFAULT_SUPPRESS_DAYS, now: datetime | None = None, config: mail.MailConfig | None = None, dry_run: bool = False) -> int
```

Defined in `src/eidr_core/helpdesk/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `recipients` | `Sequence[str]` | required (keyword-only) | Who gets the email: `mail.recipients(secrets, mail.HELPDESK_TO_KEY)`, read once at start-up. The digest asks the Help Desk to act, so it is `HELPDESK_TO` mail. Required since 0.99.0: the only default there was is an address in code. |
| `reply_to` | `str` | required (keyword-only) | The Reply-To header: `mail.reply_to(secrets)`, read once at start-up beside `recipients`. It tells the Help Desk the ticket is internal (operator ruling 2026-12-08). |
| `ledger` | `Path \| None` | `None` (keyword-only) | The ledger to read. None: `default_ledger()` (no secrets; pass `default_ledger(secrets)` to honour the secrets key). |
| `state` | `Path \| None` | `None` (keyword-only) | The state file recording when each ID was last reported. None: `state_path(ledger)`. |
| `subject` | `str` | `DEFAULT_SUBJECT` (keyword-only) | The email subject, `"Record Validation Errors"` by the operator's requirement. |
| `suppress_days` | `int` | `DEFAULT_SUPPRESS_DAYS` (keyword-only) | Minimum UTC calendar days between two reports of one ID; see `due_errors`. |
| `now` | `datetime \| None` | `None` (keyword-only) | The digest's moment, recorded in the state for each reported ID. None: the current time. For tests. |
| `config` | `mail.MailConfig \| None` | `None` (keyword-only) | Mail settings. None: `eidr_core.mail.send` loads them with `load_config()` (not in a dry run). |
| `dry_run` | `bool` | `False` (keyword-only) | Render and log the email without connecting, and leave the state unchanged. |

**Returns** `int` -- How many IDs the email reported (or would have, in a dry run); 0 when nothing was due and no email was sent.
<!-- /dict -->

**Does.** Sends ONE aggregate email of the due errors, then records the reported IDs in the state file. Nothing due: no email. The state is a JSON object `{"<EIDR ID>": "<UTC ISO timestamp of the digest>"}`, rewritten atomically (temp file, then replace), and written only after the send succeeds: a failed send raises `mail.MailError` and the next run retries it in full. A dry run never touches the state, so a test run cannot suppress the real one.

**Notes.** A second run the same day sends nothing, or only IDs not yet reported whose errors are new: the state value is a full timestamp, not a date, so an error recorded later the same day still counts as new, but an ID reported this morning is held for `suppress_days`. The whole run holds `<state>.lock`, so two digests started together cannot both report one ID; recorders use the ledger's own lock and never wait on the send. A corrupt state file raises `ValueError` (or `json.JSONDecodeError`) and sends nothing.

### `state_path`

<!-- dict:eidr_core.helpdesk.state_path -->
```python
def state_path(ledger: Path) -> Path
```

Defined in `src/eidr_core/helpdesk/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `ledger` | `Path` | required | The ledger whose digest state is wanted. |

**Returns** `Path` -- `<ledger>.sent.json` in the ledger's directory (for example `validation_errors.jsonl.sent.json`).
<!-- /dict -->

**Does.** Names the digest's default state file for a ledger. Pure path arithmetic; nothing is read or created. Its lock is the sidecar `<ledger>.sent.json.lock`.

### `DueError` (class)

<!-- dict:eidr_core.helpdesk.DueError -->
```python
@dataclass(frozen=True)
class DueError
```

Defined in `src/eidr_core/helpdesk/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | The EIDR ID, upper-cased. |
| `message` | `str` | required | The most recent error's full text. |
| `count` | `int` | required | How many errors were recorded for the ID since its last report. |
| `sources` | `tuple[str, ...]` | required | The programs that recorded them, sorted, empties dropped. |
| `first` | `datetime` | required | When the earliest of those errors was recorded (UTC). |
| `last` | `datetime` | required | When the latest was recorded (UTC). |
| `messages` | `tuple[str, ...]` | `()` | Every distinct message, oldest first; the latest is also `message`. |
<!-- /dict -->

**Does.** Holds one ID's due errors, grouped, as `due_errors` returns them and `render_digest` prints them. Frozen.

### `DEFAULT_SUBJECT` (constant)

<!-- dict:eidr_core.helpdesk.DEFAULT_SUBJECT -->
Defined in `src/eidr_core/helpdesk/__init__.py`.

**Value** `DEFAULT_SUBJECT = "Record Validation Errors"` -- the digest's subject, as the operator named the ticket.
<!-- /dict -->

### `DEFAULT_SUPPRESS_DAYS` (constant)

<!-- dict:eidr_core.helpdesk.DEFAULT_SUPPRESS_DAYS -->
Defined in `src/eidr_core/helpdesk/__init__.py`.

**Value** `DEFAULT_SUPPRESS_DAYS = 7` -- an ID is reported at most once per this many UTC calendar days (the operator's "not more than once per week").
<!-- /dict -->

### `LEDGER_KEY` (constant)

<!-- dict:eidr_core.helpdesk.LEDGER_KEY -->
Defined in `src/eidr_core/helpdesk/__init__.py`.

**Value** `LEDGER_KEY = "HELPDESK_LEDGER"` -- the secrets key and the environment variable that name the ledger path.
<!-- /dict -->

### `TO_KEY` (constant)

<!-- dict:eidr_core.helpdesk.TO_KEY -->
Defined in `src/eidr_core/helpdesk/__init__.py`.

**Value** `TO_KEY = mail.HELPDESK_TO_KEY` -- `"HELPDESK_TO"`, the secrets key that names the digest's recipients; kept for callers that already pass it, with `mail.HELPDESK_TO_KEY`'s value, so the two cannot disagree. Since 0.99.0 it is no longer an environment variable.
<!-- /dict -->

## `eidr_core.mail`

<!-- dict-module:eidr_core.mail -->
Source `src/eidr_core/mail.py`. Public names: 5 functions, 2 classes, 10 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The portfolio's one SMTP sender (operator ruling 2026-12-02), extracted from the two programs that each carried a copy: eidr-dq's `dq.emailing.Mailer` and eidr-imdb's `helpdesk.send`. It keeps their connection rules (port 465 implicit TLS, otherwise plain SMTP upgraded by STARTTLS when `starttls` is set, login only with both credentials) and eidr-dq's defaults (Amazon SES us-west-2, port 587, STARTTLS on, From `support@eidr.org`), reads the `smtp` secrets section both already use, verifies certificates against the system trust store, and turns every failure into one `MailError`. It also reads who receives mail (operator ruling 2026-12-08, "a single email method with consistent keys"): three top-level keys in each program's own secrets file, `HELPDESK_TO` for mail that requires an action (expected value support@eidr.org, a mailing list that opens a Jira ticket), `NOTIFY_TO` for informational or advisory mail (expected alerts@eidr.org, which opens no ticket) and `MAIL_REPLY_TO`, the Reply-To on every mail of both kinds (expected alerts@eidr.org, so the Help Desk sees a ticket from support@ is internal). No address for any of them is written in code. Stdlib only; no import-time side effects and no module state.

**Use it when.**
* A program sends email (a report, a notification, a ticket): `send(to=..., subject=..., body=...)`, or `send(build_message(..., attachments=...))` for attachments or Cc.
* Your secrets file has the shared `smtp` section: let `send` load it, or call `load_config()` / `MailConfig.from_secrets(secrets)` once and pass `config=`.
* You want to see a message without sending it: `send(..., dry_run=True)` renders and logs it without loading secrets or connecting.
* You decide who receives a mail: classify it first (does it require someone to act? `HELPDESK_TO_KEY`; is it informational? `NOTIFY_TO_KEY`), then at start-up, when the program loads its secrets, call `recipients(secrets, key)` for each kind it sends and `reply_to(secrets)` once, and stop there if any raises (MCP: exit 99). Pass the results on every send: `send(..., to=to, reply_to=reply)`. A lookup at send time fails after the work is done.

**Do not use it when.**
* You want a Help Desk ticket for records that failed validation: record them with `eidr_core.helpdesk.record_validation_error`; the daily digest sends the mail.
* Your settings live under other keys: build a `MailConfig` yourself and pass it as `config=`, rather than renaming your keys or copying the sender.
* You need certificate verification off or certificate diagnostics: neither is here by design. Pass your own `context=` for a diagnosis, and read the `ssl.SSLCertVerificationError` from the `MailError`'s `__cause__`.
* You want a fallback address (an admin fallback, a default support address, an environment variable): there is none by design. A missing key is a `MailError`, and the fix is the secrets file.
* The mail goes to a third party (eidr-dq's reports to registrants): their recipients live where the program keeps them, not in these keys. Whether such mail carries the same Reply-To is open with the operator.
* EIDR MCP: it keeps its own sender by ruling.

**Used by.**
<!-- dict-usedby:eidr_core.mail -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **eidr-dq**: `HELPDESK_TO_KEY`, `MailConfig`, `MailError`, `NOTIFY_TO_KEY`, `recipients`, `reply_to`, `send`, (the module)
* **eidr-imdb**: `HELPDESK_TO_KEY`, `MailConfig`, `MailError`, `recipients`, `reply_to`, `send`, (the module)
* **LanguageTool**: `MailConfig`, `MailError`, `NOTIFY_TO_KEY`, `recipients`, `reply_to`, `send`, (the module)
* **MCP**: `HELPDESK_TO_KEY`, `MailConfig`, `MailError`, `NOTIFY_TO_KEY`, `recipients`, `reply_to`, `send`, (the module)
<!-- /dict-usedby -->

### `build_message`

<!-- dict:eidr_core.mail.build_message -->
```python
def build_message(to: str | Sequence[str], subject: str, body: str, *, from_addr: str = DEFAULT_FROM_ADDR, cc: str | Sequence[str] | None = None, attachments: Iterable[tuple[str, bytes, str]] = (), reply_to: str | Sequence[str] | None = None) -> EmailMessage
```

Defined in `src/eidr_core/mail.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `to` | `str \| Sequence[str]` | required | Recipients: a list, or one string separated by commas or semicolons. Empties are dropped. |
| `subject` | `str` | required | The Subject header. |
| `body` | `str` | required | The plain-text body; empty or None gives an empty body. |
| `from_addr` | `str` | `DEFAULT_FROM_ADDR` (keyword-only) | The From header. Pass `config.from_addr` to match the account you send through. |
| `cc` | `str \| Sequence[str] \| None` | `None` (keyword-only) | Cc recipients, in the same forms as `to`. None or empty: no Cc header. |
| `attachments` | `Iterable[tuple[str, bytes, str]]` | `()` (keyword-only) | `(filename, content, mimetype)` tuples, for example `("report.csv", data, "text/csv")`. A missing major or minor type falls back to `application` or `octet-stream`. |
| `reply_to` | `str \| Sequence[str] \| None` | `None` (keyword-only) | The Reply-To header, in the same forms as `to`; normally `reply_to(secrets)`. None or empty: no Reply-To header. |

**Returns** `EmailMessage` -- The message, ready for `send(message)`.
<!-- /dict -->

**Does.** Builds a plain-text `EmailMessage` with Subject, From, To, optional Cc and optional attachments. Nothing is sent and no secrets are read.

**Notes.** Only eidr-dq's tuple form of attachments is supported; its dict form stays in eidr-dq. For Bcc, set the `Bcc` header on the result: `send` delivers to it and smtplib strips it from the transmitted message.

### `load_config`

<!-- dict:eidr_core.mail.load_config -->
```python
def load_config(path: str | os.PathLike[str] | None = None, *, section: str = SECRETS_SECTION, default_secret_name: str = DEFAULT_SECRET_NAME) -> MailConfig
```

Defined in `src/eidr_core/mail.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str] \| None` | `None` | A local secrets file, read with `secrets_loader.load_local`. None: the portfolio's standard resolution (`secrets_loader.load_secrets`). |
| `section` | `str` | `SECRETS_SECTION` (keyword-only) | The secrets section holding the mail keys. |
| `default_secret_name` | `str` | `DEFAULT_SECRET_NAME` (keyword-only) | The AWS Secrets Manager name used when `path` is None and `AWS_SECRET_ID` is unset. |

**Returns** `MailConfig` -- The config built by `MailConfig.from_secrets`.
<!-- /dict -->

**Does.** Loads secrets and returns their mail config. Without `path`: a local file when `USE_LOCAL_SECRETS` is set (from `SECRETS_PATH`, else `.secrets.json` in the working directory), otherwise AWS (`AWS_SECRET_ID` or `default_secret_name`) falling back to that local file. Any loading failure is raised as `MailError` with the original as `__cause__`; a missing section or a non-numeric port or timeout is a `MailError` from `from_secrets`.

**Notes.** It uses the loader's default environment-variable names, not a program's own (eidr-dq's `DQ_SECRETS_PATH`, for example). A program with its own names loads its secrets as it always has and calls `MailConfig.from_secrets(secrets)`.

### `send`

<!-- dict:eidr_core.mail.send -->
```python
def send(message: EmailMessage | None = None, *, to: str | Sequence[str] | None = None, subject: str | None = None, body: str | None = None, config: MailConfig | None = None, dry_run: bool = False, context: ssl.SSLContext | None = None, reply_to: str | Sequence[str] | None = None) -> str
```

Defined in `src/eidr_core/mail.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `message` | `EmailMessage \| None` | `None` | A prebuilt message (from `build_message` or your own). Without a From header it gets `config.from_addr`. Giving it together with `to`, `subject` or `body` raises `TypeError`. |
| `to` | `str \| Sequence[str] \| None` | `None` (keyword-only) | Recipients when no `message` is given: a list, or one string separated by commas or semicolons. |
| `subject` | `str \| None` | `None` (keyword-only) | The Subject when no `message` is given. None: empty. |
| `body` | `str \| None` | `None` (keyword-only) | The plain-text body when no `message` is given. None: empty. |
| `config` | `MailConfig \| None` | `None` (keyword-only) | Where and how to send. None: `load_config()`, except in a dry run, which loads nothing (From then defaults to `DEFAULT_FROM_ADDR`). |
| `dry_run` | `bool` | `False` (keyword-only) | Render the message, log it at INFO and return it, without loading secrets or connecting. |
| `context` | `ssl.SSLContext \| None` | `None` (keyword-only) | The TLS context to use instead of the default (system trust store, or `config.ca_bundle` when set). For a program's own diagnosis; there is no switch that turns verification off. |
| `reply_to` | `str \| Sequence[str] \| None` | `None` (keyword-only) | The Reply-To header, set on the built message or on a prebuilt `message`; normally `reply_to(secrets)`. Every portfolio mail should pass it (operator ruling 2026-12-08); optional only so programs adopt it in their own cycle. A prebuilt message that already has a Reply-To raises `TypeError`. |

**Returns** `str` -- The message rendered as text (`as_string()`), whether sent or a dry run.
<!-- /dict -->

**Does.** Sends one message over SMTP and returns it rendered as text. Port 465 (`IMPLICIT_TLS_PORT`) connects with TLS from the first byte; any other port connects in clear text and upgrades with STARTTLS when `config.starttls` is true (with `starttls` false the mail goes unencrypted). It logs in only when both `username` and `password` are set. Recipients are taken from the To, Cc and Bcc headers; none at all raises `MailError`.

**Notes.** Every SMTP, network or TLS failure (refused connection, timeout, authentication, certificate verification) is raised as `MailError` with the original as `__cause__`, so a caller that must not stop on a mail failure catches one type. A recipient the server refuses while accepting others is logged as a WARNING, not raised: the message was sent. A dry run proves the message, not the configuration.

### `MailConfig` (class)

<!-- dict:eidr_core.mail.MailConfig -->
```python
@dataclass(frozen=True)
class MailConfig
```

Defined in `src/eidr_core/mail.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `host` | `str` | `DEFAULT_HOST` | The SMTP server. |
| `port` | `int` | `DEFAULT_PORT` | The SMTP port; 465 means implicit TLS (see `implicit_tls`), anything else plain SMTP with optional STARTTLS. |
| `username` | `str` | `""` | The SMTP login. Empty: no login. |
| `password` | `str` | `field(default="", repr=False)` | The SMTP password, kept out of `repr` so a logged config never carries it. Empty: no login. |
| `starttls` | `bool` | `True` | Upgrade a non-465 connection with STARTTLS. Ignored on port 465. |
| `from_addr` | `str` | `DEFAULT_FROM_ADDR` | The From address `send` gives a message that has none. |
| `timeout` | `float` | `DEFAULT_TIMEOUT` | Socket timeout in seconds for the connection and each command. |
| `ca_bundle` | `str \| None` | `None` | A PEM file to trust instead of the system store (eidr-dq's `DQ_SMTP_CA_BUNDLE`, as a key). None: the system store. |

| Method | Signature | Purpose |
|---|---|---|
| `implicit_tls` | `def implicit_tls() -> bool` (property) | True when `port` is 465, so the connection is TLS from the start. |
| `from_secrets` | `def from_secrets(secrets: Mapping[str, Any], *, section: str = SECRETS_SECTION) -> MailConfig` | Builds a config from a loaded secrets mapping's `smtp` section (or `section`). |
<!-- /dict -->

**Does.** Holds where and how to send. Frozen. `from_secrets` reads the keys `host`, `port`, `username`, `password`, `starttls`, `from_addr` (the ones eidr-dq and eidr-imdb already use) and the new optional `timeout` and `ca_bundle`; an absent or empty key takes its default.

**Notes.** `from_secrets` raises `MailError` when the section is missing (naming the sections found) rather than using all defaults, since the default host refuses unauthenticated mail and the send would fail later with a worse message; a `port` or `timeout` that is not a number is also a `MailError`. `starttls` as a string is read as a flag (`"false"`, `"0"`, `"no"` are false; only `1`, `true`, `yes`, `y`, `on` are true), unlike a bare `bool()`, which turns `"false"` into True.

### `MailError` (class)

<!-- dict:eidr_core.mail.MailError -->
```python
class MailError(RuntimeError)
```

Defined in `src/eidr_core/mail.py`.
<!-- /dict -->

**Does.** Signals any failure to configure or send: secrets that cannot be loaded, a missing `smtp` section, a non-numeric port or timeout, a message without recipients, or any SMTP, network or TLS error. A plain `RuntimeError` subclass with no extra fields; the original exception is chained as `__cause__` where there is one (an `ssl.SSLCertVerificationError`, for example). One type, so a nightly run that also sends a report has exactly one thing to catch. Passing both `message` and fields to `send` is a `TypeError`, not this.

### `DEFAULT_FROM_ADDR` (constant)

<!-- dict:eidr_core.mail.DEFAULT_FROM_ADDR -->
Defined in `src/eidr_core/mail.py`.

**Value** `DEFAULT_FROM_ADDR = "support@eidr.org"` -- the From address when the `smtp` section has no `from_addr` (eidr-dq's default).
<!-- /dict -->

### `DEFAULT_HOST` (constant)

<!-- dict:eidr_core.mail.DEFAULT_HOST -->
Defined in `src/eidr_core/mail.py`.

**Value** `DEFAULT_HOST = "email-smtp.us-west-2.amazonaws.com"` -- the SMTP server when the section has no `host`: Amazon SES us-west-2 (eidr-dq's default).
<!-- /dict -->

### `DEFAULT_PORT` (constant)

<!-- dict:eidr_core.mail.DEFAULT_PORT -->
Defined in `src/eidr_core/mail.py`.

**Value** `DEFAULT_PORT = 587` -- the SMTP port when the section has no `port`: submission, upgraded by STARTTLS.
<!-- /dict -->

### `DEFAULT_SECRET_NAME` (constant)

<!-- dict:eidr_core.mail.DEFAULT_SECRET_NAME -->
Defined in `src/eidr_core/mail.py`.

**Value** `DEFAULT_SECRET_NAME = "EIDR_Mail_Secrets"` -- the AWS Secrets Manager name `load_config` asks for when no local file is named and `AWS_SECRET_ID` is unset; no program owns it yet, it is the name to create when the shared senders move to AWS.
<!-- /dict -->

### `DEFAULT_TIMEOUT` (constant)

<!-- dict:eidr_core.mail.DEFAULT_TIMEOUT -->
Defined in `src/eidr_core/mail.py`.

**Value** `DEFAULT_TIMEOUT = 30.0` -- the socket timeout in seconds when the section has no `timeout`.
<!-- /dict -->

### `IMPLICIT_TLS_PORT` (constant)

<!-- dict:eidr_core.mail.IMPLICIT_TLS_PORT -->
Defined in `src/eidr_core/mail.py`.

**Value** `IMPLICIT_TLS_PORT = 465` -- the SMTPS port: TLS from the first byte, no STARTTLS; every other port starts in clear text.
<!-- /dict -->

### `SECRETS_SECTION` (constant)

<!-- dict:eidr_core.mail.SECRETS_SECTION -->
Defined in `src/eidr_core/mail.py`.

**Value** `SECRETS_SECTION = "smtp"` -- the secrets section holding the mail keys, shared with eidr-dq and eidr-imdb.
<!-- /dict -->

### `recipients`

<!-- dict:eidr_core.mail.recipients -->
```python
def recipients(secrets: Mapping[str, Any], key: str) -> list[str]
```

Defined in `src/eidr_core/mail.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `secrets` | `Mapping[str, Any]` | required | The program's loaded secrets (its own `.secrets.json` or AWS secret). Only its top level is read. |
| `key` | `str` | required | The kind of mail: `HELPDESK_TO_KEY` for mail that requires an action, `NOTIFY_TO_KEY` for informational mail. No default, so every call site makes the choice. Any other top-level key is read by the same rules. |

**Returns** `list[str]` -- The addresses, in file order, stripped, blanks and repeats dropped; never empty.
<!-- /dict -->

**Does.** Reads the addresses under one top-level secrets key. The value is a string holding one address, or several separated by commas or semicolons, or a JSON list of such strings. Raises `MailError` naming the key when it is absent (the message lists the top-level key names found, never values), when the value is empty, when it is not a string or a list of strings, or when an entry is not an address (one `@`, text on both sides, no whitespace).

**Notes.** Read exactly as written: no case folding, no search inside `smtp` or `admin`, no environment variable and no address in code to fall back to; a misspelled key is reported missing. Call it once at start-up and stop there if it raises: eidr-dq's monthly run builds its report for over an hour before it mails, and MCP's fatal-error path can only print a `MailError`. The address check is deliberately shallow; the SMTP server is the authority.

### `reply_to`

<!-- dict:eidr_core.mail.reply_to -->
```python
def reply_to(secrets: Mapping[str, Any]) -> str
```

Defined in `src/eidr_core/mail.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `secrets` | `Mapping[str, Any]` | required | The program's loaded secrets. Only the top-level `MAIL_REPLY_TO` key is read. |

**Returns** `str` -- The one Reply-To address, stripped.
<!-- /dict -->

**Does.** Reads `MAIL_REPLY_TO` by the same rules and with the same errors as `recipients`, and raises `MailError` unless it holds exactly one address. Pass the result as `send(..., reply_to=...)` on every mail of both kinds.

**Notes.** Exactly one, because the Reply-To is how the Help Desk recognises a ticket as internal (Jira credits mail from the support@ list to the list, not to the real sender), and a second address there is more likely a pasted recipient list than a choice. Call it once at start-up beside `recipients`.

### `HELPDESK_TO_KEY` (constant)

<!-- dict:eidr_core.mail.HELPDESK_TO_KEY -->
Defined in `src/eidr_core/mail.py`.

**Value** `HELPDESK_TO_KEY = "HELPDESK_TO"` -- the top-level secrets key for mail that requires an action (it opens a Help Desk ticket); expected value support@eidr.org.
<!-- /dict -->

### `NOTIFY_TO_KEY` (constant)

<!-- dict:eidr_core.mail.NOTIFY_TO_KEY -->
Defined in `src/eidr_core/mail.py`.

**Value** `NOTIFY_TO_KEY = "NOTIFY_TO"` -- the top-level secrets key for informational or advisory mail that requires no action (no ticket); expected value alerts@eidr.org.
<!-- /dict -->

### `REPLY_TO_KEY` (constant)

<!-- dict:eidr_core.mail.REPLY_TO_KEY -->
Defined in `src/eidr_core/mail.py`.

**Value** `REPLY_TO_KEY = "MAIL_REPLY_TO"` -- the top-level secrets key for the Reply-To on every mail of both kinds; expected value alerts@eidr.org.
<!-- /dict -->

## `eidr_core.pair_facts`

<!-- dict-module:eidr_core.pair_facts -->
Source `src/eidr_core/pair_facts/__init__.py`. Public names: 5 functions, 2 classes, 4 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** One shape for the OD-58 pair file (operator D22 "(a)", 2026-12-04): a TSV with one row per confirmed (EIDR ID, source ID) pair and what that source says about five fields (release date, length, original languages, countries of origin, directors), each Wikidata value with the items its statement cites. eidr-wikidata and eidr-imdb write it with `write`; eidr-dq finds it with `latest`, reads it with `read` and compares it with `verify` and `normalize` itself (the comparison is eidr-dq's, never this module's). Holds the format only: version 1 is the 18-column header `COLUMNS` (17 until 0.101.0 added `pair_reference` in place, before any file was written); UTF-8, LF, tabs, no quoting; lists joined by `|`; refs slots aligned with the values; empty means the source gives nothing usable (no placeholder). Languages are EIDR codes only (operator D70: `cmn` is written `zh-cmn`), checked through the language authority the writer passes in: `language_codes.eidr_code`, LanguageCode's EIDR-code export packaged in eidr-core (0.101.0). Not the Language API's `/resolve/<code>?out=EIDR`, which this entry named until 0.101.0: it is wrong for most languages (it trims `aa-DJ` to `aa`, or answers 404 where D70 says the canonical code). The last column, `pair_reference`, names the review behind the pair (`jira:SUP-12345`), required on `external` rows. Pure: no database or network. Design: eidr-core-ops `designs/od58-pair-tsv-PROPOSAL.md`.

**Use it when.** 
* You write the OD-58 pair file for a source (eidr-wikidata, eidr-imdb): build `PairFacts` rows from your own confirmed pairs only, then `write(out_dir / file_name(source, date.today()), rows, eidr_language=language_codes.eidr_code)`.
* You read it for the contradiction report (eidr-dq): `latest(dir, source)`, then `read`; `verify_facts(row)` gives `verify.compare_release_date` and `compare_runtime` their facts.

**Do not use it when.** 
* You want to know whether a pair is confirmed: that is `confirmed_pairs` (the file only carries pairs a producer already took from its confirmed list).
* You want the comparison itself or an independence test: eidr-dq's (D22). The refs slots carry what it needs; under the operator's D65 "(a)" only an explicit citation of IMDb (`Q37312`) disqualifies a Wikidata value.
* Never write a Wikidata file from a store that dropped statement references: an empty slot means "unreferenced", which counts as independent of IMDb.
* Never take a row from an identifier reached through another (an IMDb ID on a Wikidata item): `write` cannot see that, and it confirms nothing (D65).

**Used by.**
<!-- dict-usedby:eidr_core.pair_facts -->
No consumer imports it directly (scan of 2026-12-31).
<!-- /dict-usedby -->

### `file_name`

<!-- dict:eidr_core.pair_facts.file_name -->
```python
def file_name(source: str, written: date) -> str
```

Defined in `src/eidr_core/pair_facts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `source` | `str` | required | `wikidata` or `imdb` (`SOURCES`); anything else raises ValueError. |
| `written` | `date` | required | The day the file is written. A `datetime` raises TypeError (its ISO form carries the time). |

**Returns** `str` -- `pair-facts.<source>.<YYYY-MM-DD>.tsv`.
<!-- /dict -->

**Does.** Builds the one file name `write`, `read` and `latest` accept.

### `latest`

<!-- dict:eidr_core.pair_facts.latest -->
```python
def latest(directory: str | os.PathLike[str], source: str) -> Path | None
```

Defined in `src/eidr_core/pair_facts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `directory` | `str \| os.PathLike[str]` | required | The folder a producer writes to (its `out/pair-facts/`). |
| `source` | `str` | required | `wikidata` or `imdb`; anything else raises ValueError. |

**Returns** `Path | None` -- the newest file for the source, or None.
<!-- /dict -->

**Does.** Picks the newest `pair-facts.<source>.<date>.tsv` by the date in its name, ignoring other files and names whose date is not a real date. A folder that does not exist gives None, so a reader reports "missing" as a warning.

### `read`

<!-- dict:eidr_core.pair_facts.read -->
```python
def read(path: str | os.PathLike[str], *, eidr_language: EidrLanguage | None = None) -> Iterator[PairFacts]
```

Defined in `src/eidr_core/pair_facts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str]` | required | The file, named as `file_name` names it. |
| `eidr_language` | `EidrLanguage \| None` | `None` (keyword-only) | Optional: the reader's own language authority, to check codes as `write` does. Without it only the form is checked. |

**Returns** `Iterator[PairFacts]` -- the rows in file order, after the whole file was checked.
<!-- /dict -->

**Does.** Reads and checks the whole file before returning anything, so a refusal never follows rows already used. Raises `PairFactsError` for a file name that is not a pair-facts name, a byte-order mark, CR line ends, non-UTF-8 bytes, a missing final line end, a header other than `COLUMNS` (both named), a wrong field count, a row with no facts, and every row `write` refuses.

### `verify_facts`

<!-- dict:eidr_core.pair_facts.verify_facts -->
```python
def verify_facts(row: PairFacts) -> dict[str, Any]
```

Defined in `src/eidr_core/pair_facts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `row` | `PairFacts` | required | One row, as `read` returns it. |

**Returns** `dict[str, Any]` -- the fact mapping `verify` reads; empty fields have no key.
<!-- /dict -->

**Does.** `release_date` as an ISO date with `release_date_precision` `year`, `month` or `day` (`1994` becomes `1994-01-01` at year precision, so `verify.compare_release_date` compares years, never a padded 1 January), and `runtime_minutes` as a one-item list.

### `write`

<!-- dict:eidr_core.pair_facts.write -->
```python
def write(path: str | os.PathLike[str], rows: Iterable[PairFacts], *, eidr_language: EidrLanguage) -> int
```

Defined in `src/eidr_core/pair_facts/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str]` | required | The target file, named `file_name(source, date)`: the name gives the file's source, also for an empty file. |
| `rows` | `Iterable[PairFacts]` | required | The pairs to write, each a `PairFacts` of the name's source. |
| `eidr_language` | `EidrLanguage` | required (keyword-only) | Required: the writer's language authority. Called once per distinct code, it returns the EIDR code for a code (the code itself when it already is one) or None when there is none: pass `language_codes.eidr_code` (never the Language API's `?out=EIDR`, which is wrong for most languages); it must raise when it cannot answer, never return the code unchanged. |

**Returns** `int` -- the number of rows written (rows with no facts are left out).
<!-- /dict -->

**Does.** Checks every row first and raises `PairFactsError` (file, row, column) on the first breach, so a refused write leaves nothing behind and the previous file stands; never repairs a value. Refuses: a file name that is not a pair-facts name; an EIDR ID that is invalid or not in canonical upper case; a row of another source than the name's; a source ID of the wrong form (`Q` + digits, `tt` + 7 or more digits); a `source_url` other than the source's page for that ID; a `source_as_of` or `pair_confirmed_at` that is not a real `YYYY-MM-DD` (the second may be empty); a `pair_basis` outside `PAIR_BASES`; a `pair_reference` missing on an `external` row, present on an `import` row, or not `<authority>:<reference>` (both parts non-empty, no surrounding spaces, no `|`); a release date not `YYYY`, `YYYY-MM` or `YYYY-MM-DD`; a length that is not a positive int; a language code that is not a BCP 47 shape, is a placeholder `normalize.norm_lang` drops (`und`, `xx`), or is not an EIDR code (`cmn`: "use 'zh-cmn'"; a code with none: "leave it out"); a country not in `codes.normalize_country_code` form or `XX`; a list given as anything but a tuple; an empty, space-padded or repeated list value, or one holding `|`; a tab, CR, LF or other control character in any value; refs on an IMDb row; a Wikidata refs field whose slot count differs from its value count; a slot item that is not a QID or slots not in ascending QID order; two rows for one (EIDR ID, source ID). Sorts by EIDR ID then source ID and writes through a temporary file renamed into place.

### `PairFacts` (class)

<!-- dict:eidr_core.pair_facts.PairFacts -->
```python
class PairFacts(NamedTuple)
```

Defined in `src/eidr_core/pair_facts/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `eidr_id` | `str` | required | The EIDR content ID that was adjudicated, canonical upper case. eidr-dq follows aliases on read. |
| `source` | `str` | required | `wikidata` or `imdb`; the same in every row of a file. |
| `source_id` | `str` | required | The identifier that was itself confirmed: `Q` + digits, or `tt` + 7 or more digits. |
| `source_url` | `str` | required | `https://www.wikidata.org/wiki/<QID>` or `https://www.imdb.com/title/<tt>/`, exactly. |
| `source_as_of` | `str` | required | `YYYY-MM-DD`: the Wikidata dump date, or the date of the newest IMDb input that supplied a value in the row. |
| `pair_basis` | `str` | required | How the pair was confirmed, one of `PAIR_BASES`. |
| `pair_confirmed_at` | `str` | `""` | `YYYY-MM-DD` when the verdict took effect, or empty when the source list never kept it. |
| `release_date` | `str` | `""` | `YYYY`, `YYYY-MM` or `YYYY-MM-DD`; the form is the precision; empty when the source gives none usable (an estimate is empty). |
| `release_date_refs` | `tuple[tuple[str, ...], ...]` | `()` | Wikidata: one slot, `((),)` when unreferenced; `()` when the date is empty or on an IMDb row. |
| `length_minutes` | `int \| None` | `None` | Stated running time in whole minutes, above 0, or None. Wikidata: `external.wikidata.duration_minutes` (operator D71). |
| `length_minutes_refs` | `tuple[tuple[str, ...], ...]` | `()` | As `release_date_refs`, for the length. |
| `original_languages` | `tuple[str, ...]` | `()` | EIDR language codes in the source's order (D70: the Language API's EIDR code, `zh-cmn` for `cmn`). |
| `original_languages_refs` | `tuple[tuple[str, ...], ...]` | `()` | One slot per language on a Wikidata row. |
| `countries_of_origin` | `tuple[str, ...]` | `()` | EIDR country codes (`SUHH`, not `SU`), never `XX`; a country EIDR has no code for is left out. |
| `countries_of_origin_refs` | `tuple[tuple[str, ...], ...]` | `()` | One slot per country on a Wikidata row. |
| `directors` | `tuple[str, ...]` | `()` | Display names as the source gives them, every director, uncapped. |
| `directors_refs` | `tuple[tuple[str, ...], ...]` | `()` | One slot per director on a Wikidata row. |
| `pair_reference` | `str` | `""` | The review behind the pair, `<authority>:<reference>` (both non-empty, no surrounding spaces, no `\|`, tab, CR or LF). Required on `external` rows (`jira:SUP-12345`, the history's `basis`); optional on `human` and `rule` (`bmr-review:<sheet file name>#<row>`: split on the LAST `#` for the row); empty on `import`. Last column (0.101.0). |
<!-- /dict -->

**Does.** One row of the file. Each `*_refs` slot holds the QIDs the value's statement cites under P248 or P143, ascending; an empty slot means unreferenced.

### `PairFactsError` (class)

<!-- dict:eidr_core.pair_facts.PairFactsError -->
```python
class PairFactsError(ValueError)
```

Defined in `src/eidr_core/pair_facts/__init__.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(message: str, *, file: str \| None = None, row: int \| None = None, column: str \| None = None) -> None` | `message` and, where they apply, `file`, `row` (input position for `write`, line number for `read`) and `column`; all three are also attributes. |
<!-- /dict -->

**Does.** A ValueError naming the file, row and column of the breach, so a reader can report it without parsing the message.

### `COLUMNS` (constant)

<!-- dict:eidr_core.pair_facts.COLUMNS -->
Defined in `src/eidr_core/pair_facts/__init__.py`.

**Value** `COLUMNS: tuple[str, ...] = ( "eidr_id", "source", "source_id", "source_url", "source_as_of", "pair_basis", "pair_c...` -- the 18 header names of version 1, in order, `pair_reference` last (0.101.0); equal to `PairFacts._fields`. A reader refuses any other header.
<!-- /dict -->

### `EidrLanguage` (constant)

<!-- dict:eidr_core.pair_facts.EidrLanguage -->
Defined in `src/eidr_core/pair_facts/__init__.py`.

**Value** `EidrLanguage = Callable[[str], "str \| None"]` -- the type of the language check `write` takes (`Callable[[str], str | None]`): the EIDR code for a code, or None when there is none. `language_codes.eidr_code` is one.
<!-- /dict -->

### `PAIR_BASES` (constant)

<!-- dict:eidr_core.pair_facts.PAIR_BASES -->
Defined in `src/eidr_core/pair_facts/__init__.py`.

**Value** `PAIR_BASES: tuple[str, ...] = ("rule", "human", "external", "import")` -- how a pair was confirmed: `rule` (an automatic match confirmed by the BMR-Review audit; `Accept: sole match` counts, D81), `human` (a reviewer in BMR-Review), `external` (a human review outside BMR-Review, loaded in bulk, D64), `import` (one of the two BMR-Review routes, not recorded which). `confirmed_pairs.DECIDERS` plus `external`.
<!-- /dict -->

### `SOURCES` (constant)

<!-- dict:eidr_core.pair_facts.SOURCES -->
Defined in `src/eidr_core/pair_facts/__init__.py`.

**Value** `SOURCES: tuple[str, ...] = ("wikidata", "imdb")` -- the two producers' source names, as `confirmed_pairs` spells them.
<!-- /dict -->

## `eidr_core.language_codes`

<!-- dict-module:eidr_core.language_codes -->
Source `src/eidr_core/language_codes/__init__.py`. Public names: 8 functions, 2 classes, 1 constant (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The EIDR language code for any language code, offline (operator D70, 2026-12-09: the Language API's EIDR code, or lacking one the canonical code, is the preferred code for EIDR records; `cmn`'s is `zh-cmn`). The Language API's `/resolve/<code>?out=EIDR` does not give it for most languages (right for 477 of 8,912; it trims `aa-DJ` to `aa` and answers 404 otherwise), so this module ships LanguageCode's EIDR-code export (`exports/eidr-codes/`) byte for byte and reads it: the EIDR code of every live language, the codes of every exported scheme that are equivalent to one (same registry language, never macrolanguage membership: `zh` and `zh-cmn` are different languages), deprecated codes with their successors, strings the schemes disagree on (marked ambiguous, never chosen among), and each language's generic code and ISO 639-3 code. Lookups are case-insensitive and answer in EIDR's spelling (`EN-us` -> `en-US`, status `case`); nothing else is folded (no trimming, no `_` to `-`: CLDR's `de_CH` is its own row). Without `scheme` a string is read across `BCP-47`, `CLDR`, `ISO_639-1`, `ISO_639-2`, `ISO_639-2b`, `ISO_639-3`, `ISO_639-5`, `LMT` and the canonical (`DOI`) codes; with `scheme`, that scheme's own row answers first. Loaded once on first use and checked against the packaged manifest (sha256 and row count of every file); a damaged install raises `LanguageCodesError`, never a wrong answer. Refreshed by `tools/sync_language_codes.py`, which refuses an export that does not match its own manifest. Stdlib only, no network.

**Use it when.**
* You need the EIDR code for a source's language code: `eidr_code(code)` (None means "no single EIDR code": leave the value out or report it, never guess). A pair-facts writer passes `eidr_language=language_codes.eidr_code` to `pair_facts.write`.
* You must say WHY a code is not EIDR's (eidr-dq's NON_EIDR_LANGUAGE_CODE): `resolve(code)` tells `case` (not reported) from `equivalent` (Replace value = `eidr_code`), `ambiguous` (skip with a warning) from `unknown`, and gives a deprecated code's successors.
* You sweep many records: `eidr_code_map().get(code.lower())` is `eidr_code(code)` for every string, without a call per value.
* You need a dialect's or regional form's generic code (eidr-dq's GENERIC_LANGUAGE_WITH_DIALECT, LanguageTool's generic-beside-member rule): `generic_code(eidr_code)`, with `iso639_3` to tell a language of its own (`ar-EG` `arz`) from a regional form of the head (`en-KE` `eng`).
* You know the source's scheme (an LMT feed, IMDb's ISO 639 codes) and want that scheme's answer for a string the schemes disagree on: `resolve(code, scheme=...)`.

**Do not use it when.**
* You want the Language API's own answers (names, scripts, `/resolve` in its native `DOI` scheme, anything beyond the EIDR code): ask the API. This table answers one question.
* You want to know whether a string is a valid BCP 47 tag or a real language at all: a code in no file is only unknown to the registry this export came from; well-formedness is a separate check, and this module never trims a tag to find a shorter one that is known.
* You want a code folded: `zh` and `zh-cmn` stay different here; whether `zh` beside `zh-cmn` is a correction is the caller's rule (operator D82).
* You want to pick one of an ambiguous string's candidates, or one member of a split (`sh` -> `bs|hr|sr`): the table never does, by ruling; wait for the operator's ruling or ask a person.
* Never edit or re-generate the packaged files here: they come from LanguageCode through the sync tool only.

**Used by.**
<!-- dict-usedby:eidr_core.language_codes -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **eidr-dq**: `eidr_code`, `fingerprint`, `generic_code`, `Resolution`, `resolve`, (the module)
* **eidr-tvmaze**: `eidr_code`, `is_eidr_code`, (the module)
* **eidr-wikidata**: `eidr_code`, `resolve`
* **LanguageTool**: `eidr_code_map`, `fingerprint`, (the module)
<!-- /dict-usedby -->

### `eidr_code`

<!-- dict:eidr_core.language_codes.eidr_code -->
```python
def eidr_code(code: str) -> str | None
```

Defined in `src/eidr_core/language_codes/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `code` | `str` | required | Any language code string, any case. |

**Returns** `str | None` -- the EIDR code in EIDR's spelling, or None.
<!-- /dict -->

**Does.** `resolve(code).eidr_code`. The code itself when it is an EIDR code (`zh`, `zh-cmn`, `en-US`, `aa-DJ`; `EN-us` gives `en-US`); its EIDR code when it is an unambiguous equivalent (`cmn` -> `zh-cmn`, `yue` -> `zh-yue`, `nan` -> `zh-nan`, `chi` -> `zh`, `de_CH` -> `de-CH`); a deprecated code's single successor (`mrd` -> `mgp`). None when the code is unknown, ambiguous (`acm`), or deprecated with several successors (`sh`) or none: never a guess. Its signature is `pair_facts.EidrLanguage`, so `pair_facts.write(..., eidr_language=language_codes.eidr_code)` refuses `cmn` naming `zh-cmn`, and refuses a code with no answer.

### `eidr_code_map`

<!-- dict:eidr_core.language_codes.eidr_code_map -->
```python
def eidr_code_map() -> Mapping[str, str]
```

Defined in `src/eidr_core/language_codes/__init__.py`.

No parameters.

**Returns** `Mapping[str, str]` -- a read-only mapping, lower-cased string -> EIDR code.
<!-- /dict -->

**Does.** The bulk form of `eidr_code`, built once: every string the table holds (EIDR codes, equivalents, canonical codes, deprecated codes) that has a single answer, keyed in lower case. `eidr_code_map().get(c.lower()) == eidr_code(c)` for every string `c` (the tests hold the two paths to it). EIDR codes map to themselves; ambiguous, split, successor-less and unknown strings are absent. So for a record value `c`: `e = m.get(c.lower())`; `e is None` is no answer, `e == c` is correct, `e.lower() == c.lower()` is a case-only difference, anything else is a different code.

### `fingerprint`

<!-- dict:eidr_core.language_codes.fingerprint -->
```python
def fingerprint() -> str
```

Defined in `src/eidr_core/language_codes/__init__.py`.

No parameters.

**Returns** `str` -- `sha256:<hex>`.
<!-- /dict -->

**Does.** The export's `registry_fingerprint`, a sha256 over the LanguageCode registry rows it was generated from. Log it beside a run's findings so an answer can be traced to the table that gave it; 0.101.0 ships `sha256:cb6ab843...` (generated 2026-12-11).

### `generic_code`

<!-- dict:eidr_core.language_codes.generic_code -->
```python
def generic_code(eidr_code: str) -> str | None
```

Defined in `src/eidr_core/language_codes/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_code` | `str` | required | An EIDR code (any case). Not an equivalent: pass `eidr_code(code)` first. |

**Returns** `str | None` -- the head's EIDR code, or None.
<!-- /dict -->

**Does.** The export's `generic_eidr_code`: the EIDR code of the head of the language's group (`zh-cmn`, `zh-yue`, `cmn-Hans` -> `zh`; `ar-EG` -> `ar`; `en-US` -> `en`; `de-CH` -> `de`). None for a head (`zh`, `ar`), for a member of an ISO 639-5 collection (a family is not a generic code), and for a group without one live head (`hbs`, whose `sh` is deprecated). One level: a generic code has none itself. A group holds regional and script forms as well as dialects; which members count as dialects is the caller's rule (`iso639_3` helps). Raises ValueError for a string that is not an EIDR code (`cmn`: the message names `zh-cmn`), because None would read as "no generic code".

### `is_eidr_code`

<!-- dict:eidr_core.language_codes.is_eidr_code -->
```python
def is_eidr_code(code: str) -> bool
```

Defined in `src/eidr_core/language_codes/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `code` | `str` | required | The string to test, exactly as written. |

**Returns** `bool` -- True when it is an EIDR code in EIDR's exact spelling.
<!-- /dict -->

**Does.** An exact, case-sensitive membership test (`en-US` True, `en-us` False). The one case-sensitive question here: whether a record already carries EIDR's spelling. To tell a case-only difference from a different code, use `resolve`.

### `iso639_3`

<!-- dict:eidr_core.language_codes.iso639_3 -->
```python
def iso639_3(eidr_code: str) -> str | None
```

Defined in `src/eidr_core/language_codes/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `eidr_code` | `str` | required | An EIDR code (any case), as for `generic_code`. |

**Returns** `str | None` -- the ISO 639-3 code, or None.
<!-- /dict -->

**Does.** The export's `iso639_3`: from the primary language subtag of the language's BCP 47 code, a three-letter subtag as it is, a two-letter one through the registry (`en` -> `eng`, `zh-cmn` -> `cmn`, `ar-EG` -> `arz`, `ar-IQ` -> `acm`). None when the language has no BCP 47 code (`ase-blasl`, `fjs`, `tpn`, `xiw` in the 2026-12-11 export). A member whose ISO 639-3 differs from its head's is a language of its own or a form of one; one whose ISO 639-3 equals its head's is a regional or script form of the head. Raises ValueError for a string that is not an EIDR code.

### `manifest`

<!-- dict:eidr_core.language_codes.manifest -->
```python
def manifest() -> Mapping[str, Any]
```

Defined in `src/eidr_core/language_codes/__init__.py`.

No parameters.

**Returns** `Mapping[str, Any]` -- a read-only mapping (nested mappings and tuples).
<!-- /dict -->

**Does.** The export's `manifest.json`: `generated`, `registry_fingerprint`, `generator`, `generator_commit`, `api_version`, `schemes`, `rulings` (the operator rulings the data reflects), `derivations` (how `generic_eidr_code` and `iso639_3` are derived) and `files` (each TSV's `rows` and `sha256`). Read-only all the way down, so no caller can change what the next caller sees.

### `resolve`

<!-- dict:eidr_core.language_codes.resolve -->
```python
def resolve(code: str, *, scheme: str | None = None) -> Resolution
```

Defined in `src/eidr_core/language_codes/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `code` | `str` | required | Any language code string, any case. Not trimmed. |
| `scheme` | `str \| None` | `None` (keyword-only) | Optional: one of the manifest's `schemes` or `DOI`, to read only that scheme's rows (then the EIDR codes). An unknown scheme raises ValueError, never a silent scheme-less answer. |

**Returns** `Resolution` -- a `Resolution`.
<!-- /dict -->

**Does.** Says what the table holds for the string and why. Without `scheme`: an EIDR code first (`eidr`, or `case` for another case; the README: a string that is an EIDR code is already correct even where one scheme's row disagrees, so `de-CH`, `sr-ME` and `mey` resolve to themselves), then a string the export marks ambiguous (`ambiguous`, candidates sorted: `acm` -> `ar-IQ`, `ar-acm`), then an equivalent (`equivalent`, or `case` when only the case differs), then a deprecated code (`deprecated`, its successors as candidates, `eidr_code` only for exactly one), else `unknown`. With `scheme`: that scheme's equivalent or deprecated row answers (`resolve("de-CH", scheme="LMT")` is `gsw`; `resolve("acm", scheme="ISO_639-3")` is `ar-IQ`, `scheme="BCP-47"` `ar-acm`), else the EIDR codes, else `unknown`. The export lists only codes that differ from their EIDR code, so a scheme cannot reject a code as not its own: `resolve("en-US", scheme="ISO_639-5")` is `eidr`. Raises TypeError for a non-str.

### `LanguageCodesError` (class)

<!-- dict:eidr_core.language_codes.LanguageCodesError -->
```python
class LanguageCodesError(RuntimeError)
```

Defined in `src/eidr_core/language_codes/__init__.py`.
<!-- /dict -->

**Does.** A RuntimeError raised on the first lookup (never at import) when the packaged files are missing, are not UTF-8 LF tab-separated text with the expected headers and field counts, or do not match the manifest's sha256 and row counts. A damaged install stops loudly instead of answering from a partial table; reinstall eidr-core. `tools/sync_language_codes.py` refuses an export by the same check.

### `Resolution` (class)

<!-- dict:eidr_core.language_codes.Resolution -->
```python
@dataclass(frozen=True)
class Resolution
```

Defined in `src/eidr_core/language_codes/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `code` | `str` | required | The string asked about, as given. |
| `status` | `str` | required | One of `STATUSES`: why the answer is what it is. |
| `eidr_code` | `str \| None` | required | The single EIDR code, or None (ambiguous, unknown, or deprecated without exactly one successor). |
| `candidates` | `tuple[str, ...]` | required | Every EIDR code the string could mean: the answer alone, a deprecated code's successors (possibly none), or an ambiguous string's disagreeing codes, sorted; empty for `unknown`. |
<!-- /dict -->

**Does.** A frozen dataclass. `eidr_code is not None` exactly when `len(candidates) == 1` (asserted over every string in the table).

### `STATUSES` (constant)

<!-- dict:eidr_core.language_codes.STATUSES -->
Defined in `src/eidr_core/language_codes/__init__.py`.

**Value** `STATUSES: tuple[str, ...] = ("eidr", "case", "equivalent", "deprecated", "ambiguous", "unknown")` -- `eidr`: an EIDR code in EIDR's spelling; `case`: differs from its EIDR code only in case (eidr-dq does not report it); `equivalent`: a different code for the same language; `deprecated`: see `candidates` for the successors; `ambiguous`: the schemes disagree, never chosen (skip with a warning); `unknown`: in no file.
<!-- /dict -->

## `eidr_core.registry_hold`

<!-- dict-module:eidr_core.registry_hold -->
Source `src/eidr_core/registry_hold.py`. Public names: 6 functions, 3 classes, 3 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** One writer of whole records at a time on a machine. Several programs change a record by reading it whole and writing it whole back; when two reach one record in the same seconds the later write undoes the earlier and both report success. Every applied production run takes this hold while it writes, and a run that finds another's hold writes nothing. Standard library only, one file, vendorable alone. Design: eidr-core-ops `designs/write-approval-DESIGN.md`, section 5 (agreed with eidr-wikidata, LanguageTool, eidr-imdb and python-tools, 2026-12-15).

**Use it when.** A run is about to write to the production registry: `with holding(program, reason, expected_end=...)` around the writing part, short runs too. A scheduled run that gets `Held` logs `str(exc)` and exits with `EXIT_HELD`. A long run calls `update` as it learns its pace.

**Do not use it when.** You want to know whether a run is allowed: this is not an approval and not a security measure, and any process can delete the file. Do not use it for dry runs or reads, which hold nothing. Do not delete another program's hold from code, dead or alive; that is for a person. It does not protect against a writer that does not take it (the Java and .NET tools, a member's own system).

**Used by.**
<!-- dict-usedby:eidr_core.registry_hold -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `holding`, (the module)
* **eidr-imdb**: `acquire`, `current`, `HoldError`, `release`, (the module)
* **eidr-tvmaze**: `current`, `holding`, (the module)
* **eidr-wikidata**: `EXIT_HELD`, `Held`, `HoldError`, `holding`, `update`, (the module)
* **LanguageTool**: `current`, `EXIT_HELD`, `Held`, `Hold`, `HoldError`, `holding`, `update`, (the module)
* **python-tools**: (vendors the module, pin `5daffa7`)
* **ShortDOI**: `acquire`, `current`, `EXIT_HELD`, `Held`, `HoldError`, `release`, (the module)
<!-- /dict-usedby -->

### `acquire`

<!-- dict:eidr_core.registry_hold.acquire -->
```python
def acquire(program: str, reason: str, *, expected_end: str | None = None, run_id: str | None = None, path: str | os.PathLike[str] | None = None) -> Hold
```

Defined in `src/eidr_core/registry_hold.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `program` | `str` | required | The program's name as the portfolio writes it (`LanguageTool`, `eidr-wikidata`). It decides whose dead hold may be replaced: only the same name's. |
| `reason` | `str` | required | What is being written, for the person or program that finds the file. |
| `expected_end` | `str \| None` | `None` (keyword-only) | The caller's estimate of when it ends, an ISO time, or `None`. The sweep mails when a live holder is an hour past it. |
| `run_id` | `str \| None` | `None` (keyword-only) | The run's own identifier, if it has one; written to the file and not interpreted. |
| `path` | `str \| os.PathLike[str] \| None` | `None` (keyword-only) | The hold file. `None` takes `EIDR_REGISTRY_HOLD`, else `DEFAULT_PATH`. |

**Returns** `Hold` -- The hold as written, read back from the file.
<!-- /dict -->

**Does.** Creates the file in one exclusive step, so two programs cannot both find it absent. Raises `Held` when any other run holds the registry: a live one always, another program's dead one too, and a holder that cannot be checked (another host, an unreadable file). Replaces only this program's own dead hold, where the process that wrote it is gone or its pid now belongs to a later process. A second call from the same process returns the hold it has. Raises `HoldError` when `program` or `reason` is empty or the file cannot be created.

### `current`

<!-- dict:eidr_core.registry_hold.current -->
```python
def current(path: str | os.PathLike[str] | None = None) -> Hold | None
```

Defined in `src/eidr_core/registry_hold.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str] \| None` | `None` | The hold file. `None` takes `EIDR_REGISTRY_HOLD`, else `DEFAULT_PATH`. |

**Returns** `Hold | None` -- The hold, dead or alive, or `None` when no file exists. An unreadable file gives a `Hold` with `readable` False.
<!-- /dict -->

**Does.** Reads the file and looks up the holder's process. A dead hold is returned, not hidden: for the scheduled sweep it means skip and tell someone, because an unfinished long list is usually to be resumed. Never writes or deletes.

### `hold_path`

<!-- dict:eidr_core.registry_hold.hold_path -->
```python
def hold_path(path: str | os.PathLike[str] | None = None) -> Path
```

Defined in `src/eidr_core/registry_hold.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str] \| None` | `None` | The hold file. `None` takes `EIDR_REGISTRY_HOLD`, else `DEFAULT_PATH`. |

**Returns** `Path` -- The path, not checked for existence.
<!-- /dict -->

**Does.** The caller's path wins, then `EIDR_REGISTRY_HOLD`, then `DEFAULT_PATH`. Vendored code should pass a path or rely on the variable, not on the default.

### `holding`

<!-- dict:eidr_core.registry_hold.holding -->
```python
def holding(program: str, reason: str, *, expected_end: str | None = None, run_id: str | None = None, path: str | os.PathLike[str] | None = None) -> Iterator[Hold]
```

Defined in `src/eidr_core/registry_hold.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `program` | `str` | required | The program's name as the portfolio writes it (`LanguageTool`, `eidr-wikidata`). It decides whose dead hold may be replaced: only the same name's. |
| `reason` | `str` | required | What is being written, for the person or program that finds the file. |
| `expected_end` | `str \| None` | `None` (keyword-only) | The caller's estimate of when it ends, an ISO time, or `None`. The sweep mails when a live holder is an hour past it. |
| `run_id` | `str \| None` | `None` (keyword-only) | The run's own identifier, if it has one; written to the file and not interpreted. |
| `path` | `str \| os.PathLike[str] \| None` | `None` (keyword-only) | The hold file. `None` takes `EIDR_REGISTRY_HOLD`, else `DEFAULT_PATH`. |

**Returns** `Iterator[Hold]` -- Yields the `Hold`.
<!-- /dict -->

**Does.** Use it around the part of a run that writes. Raises `Held` before the body runs; releases when the body ends, raises or stops early. Do not nest two in one process: the inner one's exit removes the hold.

### `release`

<!-- dict:eidr_core.registry_hold.release -->
```python
def release(path: str | os.PathLike[str] | None = None) -> bool
```

Defined in `src/eidr_core/registry_hold.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str \| os.PathLike[str] \| None` | `None` | The hold file. `None` takes `EIDR_REGISTRY_HOLD`, else `DEFAULT_PATH`. |

**Returns** `bool` -- True when this process's hold was removed; False when there was none or it is another run's.
<!-- /dict -->

**Does.** Removes the file only when this process wrote it, so a run that never got the hold can call it on its way out. Call it on every way out, an early stop included; a hold left behind keeps the sweep off until someone looks.

### `update`

<!-- dict:eidr_core.registry_hold.update -->
```python
def update(*, expected_end: str | None, path: str | os.PathLike[str] | None = None) -> Hold
```

Defined in `src/eidr_core/registry_hold.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `expected_end` | `str \| None` | required (keyword-only) | The caller's estimate of when it ends, an ISO time, or `None`. The sweep mails when a live holder is an hour past it. |
| `path` | `str \| os.PathLike[str] \| None` | `None` (keyword-only) | The hold file. `None` takes `EIDR_REGISTRY_HOLD`, else `DEFAULT_PATH`. |

**Returns** `Hold` -- The hold as rewritten.
<!-- /dict -->

**Does.** Rewrites only `expected_end`, through a file beside the hold and a rename, so a reader never sees half a file. Raises `HoldError` when this process does not hold.

### `Held` (class)

<!-- dict:eidr_core.registry_hold.Held -->
```python
class Held(HoldError)
```

Defined in `src/eidr_core/registry_hold.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(hold: Hold) -> None` | Keeps the `Hold` that was found as `hold`. |
<!-- /dict -->

**Does.** Raised by `acquire` and `holding`. `hold` is the `Hold` found; `str()` is its `describe()` line. A program run by the scheduled sweep catches it, logs the line and exits with `EXIT_HELD`.

### `Hold` (class)

<!-- dict:eidr_core.registry_hold.Hold -->
```python
@dataclass(frozen=True)
class Hold
```

Defined in `src/eidr_core/registry_hold.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `program` | `str` | required | The holder's name; empty when the file could not be read. |
| `reason` | `str` | required | What the holder said it is writing. |
| `since` | `str` | required | When the hold was taken, ISO, UTC. |
| `expected_end` | `str \| None` | required | The holder's estimate of its end, or `None`. |
| `pid` | `int \| None` | required | The holder's process ID. |
| `process_started` | `str \| None` | required | The holder process's start time as the operating system gives it; it tells the holder from a later process with the same pid. |
| `host` | `str` | required | The machine the holder runs on. |
| `run_id` | `str \| None` | required | The holder's run identifier, or `None`. |
| `path` | `Path` | required | The file this was read from. |
| `alive` | `bool` | required | False only when the holder was checked and is not running. True also when it could not be checked. |
| `checked` | `bool` | required | True when the holder's process could be looked up on this machine. |
| `readable` | `bool` | `True` | False for a file that exists and cannot be read or parsed; it still counts as a hold. |

| Method | Signature | Purpose |
|---|---|---|
| `describe` | `def describe() -> str` | One line for a log or a mail. |
<!-- /dict -->

**Does.** A frozen record of the file plus what was found about its writer. `describe()` gives one line for a log or a mail: who holds, since when, why, and whether the holder is running, not running, or could not be checked.

### `HoldError` (class)

<!-- dict:eidr_core.registry_hold.HoldError -->
```python
class HoldError(Exception)
```

Defined in `src/eidr_core/registry_hold.py`.
<!-- /dict -->

**Does.** Catch it to treat every hold failure alike; `Held` is the subclass for "someone else has it".

### `DEFAULT_PATH` (constant)

<!-- dict:eidr_core.registry_hold.DEFAULT_PATH -->
Defined in `src/eidr_core/registry_hold.py`.

**Value** `DEFAULT_PATH = Path(r"D:\Software\shared\registry-writes.hold")` -- Where the portfolio's programs meet. Another machine passes its own path or sets `EIDR_REGISTRY_HOLD`.
<!-- /dict -->

### `ENV_VAR` (constant)

<!-- dict:eidr_core.registry_hold.ENV_VAR -->
Defined in `src/eidr_core/registry_hold.py`.

**Value** `ENV_VAR = "EIDR_REGISTRY_HOLD"` -- Set it to move the hold file for every program at once, for example in a test.
<!-- /dict -->

### `EXIT_HELD` (constant)

<!-- dict:eidr_core.registry_hold.EXIT_HELD -->
Defined in `src/eidr_core/registry_hold.py`.

**Value** `EXIT_HELD = 4` -- Agreed with LanguageTool on 2026-12-15 for programs run by the sweep: 0 fine, 1 some records failed, 2 fatal, 3 stopped early on a failing registry or network, 4 held.
<!-- /dict -->

## `eidr_core.external.tvmaze`

<!-- dict-module:eidr_core.external.tvmaze -->
Source `src/eidr_core/external/tvmaze.py`. Public names: 1 function, 7 classes, 4 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The shared transport for TVmaze's public API (`https://api.tvmaze.com`): one pace for every EIDR program on the machine, the retries, and what each HTTP answer means. Every call returns the whole answer as a `TvmazeResponse` or raises a `TvmazeError`; none returns `None`. Extracted from BMR-Intake's two scripts when eidr-tvmaze became the second consumer (0.123.0). TVmaze is cleared for verify, flag, link and ingest through the public API (eidr-metadata-sources OD-74 and OD-74a).

**Use it when.** A program calls TVmaze at all. TVmaze limits requests per IP address (at least 20 per 10 seconds), so every caller on the machine must share `tvmaze_pacer`; a program pacing only itself breaks the limit for the others. Use `show` with embeds for a show and its children in one request, `updates` to see what changed, `lookup_show` to find a show by an IMDb, TheTVDB or TVRage ID.

**Do not use it when.** You want values for an EIDR record: this layer returns raw answers, which are for your own working store or for transient use (matching, verifying). Four conditions hold (ruled with eidr-metadata-sources, 2026-12-27): a raw answer is for your own working store or transient use; nothing from it reaches a record except through your own filter against the allow-list (summaries, images and personal details are never taken); fact methods, when added, return allow-listed fields only; and this layer keeps no store of response bodies shared between consumers. Do not use it to read TVmaze's website (`www.tvmaze.com`): portfolio policy bars sessions from it and this client never requests it. Do not catch `TvmazeUnavailable` and store "not found": only a response with `found` false means the thing does not exist.

**Used by.**
<!-- dict-usedby:eidr_core.external.tvmaze -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `TvmazeClient`, `TvmazeUnavailable`
* **eidr-tvmaze**: `tvmaze_pacer`, `TvmazeBadRequest`, `TvmazeClient`, `TvmazeError`, `TvmazeForbidden`, `TvmazeIncomplete`, `TvmazeResponse`, `TvmazeUnavailable`
<!-- /dict-usedby -->

### `tvmaze_pacer`

<!-- dict:eidr_core.external.tvmaze.tvmaze_pacer -->
```python
def tvmaze_pacer(min_interval: float = TVMAZE_MIN_INTERVAL, *, scope_dir: str | None = None) -> RequestPacer
```

Defined in `src/eidr_core/external/tvmaze.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `min_interval` | `float` | `TVMAZE_MIN_INTERVAL` | Seconds between request starts. Raised to `TVMAZE_MIN_INTERVAL` when smaller. |
| `scope_dir` | `str \| None` | `None` (keyword-only) | Folder for the shared state file; default is the system temp directory. For tests. |

**Returns** `RequestPacer` -- a pacer on the machine-wide scope `TVMAZE_SCOPE`, one request in flight, no slow-request pause.
<!-- /dict -->

**Does.** Builds a `RequestPacer` on the machine-wide TVmaze scope: one request in flight across every EIDR program, at least `min_interval` seconds apart and never under `TVMAZE_MIN_INTERVAL`. The floor matters because in shared mode the program that started the last request sets the next start with its own interval. No slow-request pause: a large show's answer normally takes over a second. eidr-tvmaze passes `tvmaze_pacer(1.0)`.

### `TvmazeBadRequest` (class)

<!-- dict:eidr_core.external.tvmaze.TvmazeBadRequest -->
```python
class TvmazeBadRequest(TvmazeError)
```

Defined in `src/eidr_core/external/tvmaze.py`.
<!-- /dict -->

**Does.** Raised for HTTP 400: the request itself is wrong, for example an embed name TVmaze does not know. Never retried.

### `TvmazeClient` (class)

<!-- dict:eidr_core.external.tvmaze.TvmazeClient -->
```python
class TvmazeClient
```

Defined in `src/eidr_core/external/tvmaze.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(*, user_agent: str, pacer: RequestPacer \| None = None, base_url: str = TVMAZE_API, timeout: float = 30.0, attempts: int = 4, backoff: float = 2.0, opener: Callable[..., Any] \| None = None) -> None` | `user_agent` is required and names the calling program (`ValueError` when empty; a URL is contact enough, no e-mail address is demanded). `pacer` defaults to `tvmaze_pacer()`. `attempts` and `backoff` are the retry budget (four tries from about 2 s; a 429 or 503 waits its Retry-After or 5 s). `opener` is for tests. |
| `counts` | `def counts() -> dict[str, int]` (property) | A copy of `{"requests", "rate_limited", "transient"}` for this client object: every HTTP request sent (retries and followed redirects included), the 429 answers, and every other retried failure. Read it for a run log; do not parse log lines (since 0.124.0). |
| `get` | `def get(path: str, params: Iterable[tuple[str, str]] \| None = None, *, follow_redirect: bool = False) -> TvmazeResponse` | One GET of `path` under the API base. `params` is an ordered list of `(name, value)` pairs. 200 and 404 return a response; 400 raises `TvmazeBadRequest`, 403 `TvmazeForbidden`, any other final status or an unexpected redirect `TvmazeError`, and a request that outlasts the retries `TvmazeUnavailable`. With `follow_redirect` one redirect is followed as a second paced request, only within the API host. |
| `updates` | `def updates(since: str \| None = None) -> TvmazeResponse` | `/updates/shows`: every show ID with the unix time it last changed. `since` is `"day"`, `"week"`, `"month"` or `None` for the full list. A change to an episode marks its show. |
| `show` | `def show(show_id: int \| str, embed: Iterable[str] = ()) -> TvmazeResponse` | `/shows/{id}` with any embeds in the same request. `("episodes",)` leaves specials out; `"episodeswithspecials"` brings them. Raises `TvmazeIncomplete` when a part asked for is not in `_embedded`, except the `OPTIONAL_EMBEDS`. |
| `show_episodes` | `def show_episodes(show_id: int \| str, *, specials: bool = True) -> TvmazeResponse` | `/shows/{id}/episodes`. Specials are included unless `specials=False`; TVmaze's own default leaves them out. |
| `episode` | `def episode(episode_id: int \| str) -> TvmazeResponse` | `/episodes/{id}`: one episode. |
| `lookup_show` | `def lookup_show(*, imdb: str \| None = None, thetvdb: int \| str \| None = None, tvrage: int \| str \| None = None) -> TvmazeResponse` | `/lookup/shows` by exactly one of `imdb`, `thetvdb`, `tvrage`. A match is TVmaze's redirect to the show, followed within the API host, so `data` is the show; no match is a 404 (`found` false). |
| `search_shows` | `def search_shows(query: str) -> TvmazeResponse` | `/search/shows?q=`: TVmaze's title search, a list of `{"score", "show"}`, possibly empty. Prefer `lookup_show` when an ID is known. |
<!-- /dict -->

**Does.** A read-only client for TVmaze's public API that returns raw answers. Every method returns a `TvmazeResponse` (with `found` false for a 404) or raises a `TvmazeError`. It keeps no cache, follows no redirect except the documented lookup one, and sends every request through the machine-wide pacer.

### `TvmazeError` (class)

<!-- dict:eidr_core.external.tvmaze.TvmazeError -->
```python
class TvmazeError(RuntimeError)
```

Defined in `src/eidr_core/external/tvmaze.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(message: str, *, status: int \| None = None, url: str = "") -> None` | `status` is the HTTP status when there was one, `url` the address asked for; both are kept as attributes. |
<!-- /dict -->

**Does.** The base class of every failure this client raises. Catch it to treat them alike. Raised itself for a final status the client has no rule for, and for a redirect it will not follow.

### `TvmazeForbidden` (class)

<!-- dict:eidr_core.external.tvmaze.TvmazeForbidden -->
```python
class TvmazeForbidden(TvmazeError)
```

Defined in `src/eidr_core/external/tvmaze.py`.
<!-- /dict -->

**Does.** Raised for HTTP 403: TVmaze refused this client. Never retried. Stop the run and report it; a refusal is not worked around.

### `TvmazeIncomplete` (class)

<!-- dict:eidr_core.external.tvmaze.TvmazeIncomplete -->
```python
class TvmazeIncomplete(TvmazeError)
```

Defined in `src/eidr_core/external/tvmaze.py`.

| Method | Signature | Purpose |
|---|---|---|
| `__init__` | `def __init__(message: str, *, missing: tuple[str, ...], url: str = "") -> None` | `missing` is the tuple of embed names that were asked for and did not come back. |
<!-- /dict -->

**Does.** Raised by `show` for a 200 whose `_embedded` lacks a part that was asked for, so a gap is never stored as an empty list.

### `TvmazeResponse` (class)

<!-- dict:eidr_core.external.tvmaze.TvmazeResponse -->
```python
@dataclass(frozen=True)
class TvmazeResponse
```

Defined in `src/eidr_core/external/tvmaze.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `found` | `bool` | required | False only for HTTP 404, the one answer that means "does not exist". |
| `status` | `int` | required | The HTTP status: 200 or 404. |
| `url` | `str` | required | The address finally answered; for a followed lookup, the show's. |
| `fetched_at` | `datetime` | required | When the answer arrived, in UTC. |
| `body` | `bytes` | `field(repr=False)` | The body as received, after gzip decoding. Store or fingerprint these bytes. Not shown in the repr. |
| `data` | `Any` | `field(repr=False)` | The parsed JSON of a 200, a dict or a list (an empty list is a valid answer); `None` for a 404. |
| `headers` | `Mapping[str, str]` | `field(repr=False)` | The response headers as sent. `Content-Encoding` may still say gzip although `body` is decoded. |

| Method | Signature | Purpose |
|---|---|---|
| `header` | `def header(name: str) -> str \| None` | One response header, matched without regard to case; `None` when absent. |
<!-- /dict -->

**Does.** One whole answer from the API. It is a raw answer: for the caller's own working store or transient use, never for an EIDR record without the caller's allow-list filter. TVmaze sends `Cache-Control` and usually `Last-Modified`, and no `ETag` (measured by eidr-tvmaze, 2026-12-27).

### `TvmazeUnavailable` (class)

<!-- dict:eidr_core.external.tvmaze.TvmazeUnavailable -->
```python
class TvmazeUnavailable(TvmazeError)
```

Defined in `src/eidr_core/external/tvmaze.py`.
<!-- /dict -->

**Does.** Raised when a request could not be completed: 429 or a 5xx that outlasted the retries, a timeout, a dropped connection, or a 200 whose body is torn or is not JSON. It does not mean "not found": nothing is known about the thing asked for, so nothing may be stored about it.

### `OPTIONAL_EMBEDS` (constant)

<!-- dict:eidr_core.external.tvmaze.OPTIONAL_EMBEDS -->
Defined in `src/eidr_core/external/tvmaze.py`.

**Value** `OPTIONAL_EMBEDS = frozenset({"nextepisode", "previousepisode"})` -- embeds TVmaze sends only when the thing exists, so `show` does not treat their absence as a gap.
<!-- /dict -->

### `TVMAZE_API` (constant)

<!-- dict:eidr_core.external.tvmaze.TVMAZE_API -->
Defined in `src/eidr_core/external/tvmaze.py`.

**Value** `TVMAZE_API = "https://api.tvmaze.com"` -- the API base; `TvmazeClient(base_url=)` overrides it. The website `www.tvmaze.com` is never requested.
<!-- /dict -->

### `TVMAZE_MIN_INTERVAL` (constant)

<!-- dict:eidr_core.external.tvmaze.TVMAZE_MIN_INTERVAL -->
Defined in `src/eidr_core/external/tvmaze.py`.

**Value** `TVMAZE_MIN_INTERVAL = 0.55` -- the shortest interval any pacer on the scope may use, and `tvmaze_pacer`'s default: just under TVmaze's published one request per 0.5 s (BMR-Intake's figure).
<!-- /dict -->

### `TVMAZE_SCOPE` (constant)

<!-- dict:eidr_core.external.tvmaze.TVMAZE_SCOPE -->
Defined in `src/eidr_core/external/tvmaze.py`.

**Value** `TVMAZE_SCOPE = "tvmaze-api"` -- the machine-wide `RequestPacer` scope every EIDR TVmaze client shares, because TVmaze counts requests per IP address.
<!-- /dict -->

## `eidr_core.length`

<!-- dict-module:eidr_core.length -->
Source `src/eidr_core/length.py`. Public names: 8 functions, 11 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** The operator's rule for classing a work Movie or Short by its length, and for estimating the length of a Movie that states none (rulings of 2026-12-27 and 2026-12-28, verbatim in the module docstring). Extracted from eidr-imdb when eidr-wikidata and BMR-Intake were found drawing the line elsewhere (`<= 45`, and 40 minutes). Stdlib only.

**Use it when.** You build a row or record for a NEW work and must decide Movie or Short, fill a missing length, mark it provisional, or decide whether the row may be registered. For a Series or an Episode with no length: `series_slot` for an average, `episode_estimate` for the genre value, in the order its entry gives. Call in this order: `estimate` (only when no length is stated), `add_flag`, `movie_or_short`, `refusal`. A Movie of 1922 or earlier with no stated length estimates under 45 minutes, becomes a Short, and is then refused: that is the two rulings together, not a fault.

**Do not use it when.** You merge a sheet into an EXISTING record: `merge` rule 15 applies the same line itself. You need to read a length from text (`normalize.parse_minutes`) or to read the flag (`normalize.parse_registrant_extra`). You need to decide that a source's type is TV or home video: that mapping is each program's own, and this module only sees the Referent Type you arrived at. Do not keep your own copy of the line or the table.

**Used by.**
<!-- dict-usedby:eidr_core.length -->
Scan of 2026-12-31; regenerated at each release from the consumer trees.
* **BMR-Intake**: `movie_or_short`
* **BMR-Review**: `seconds_timecode`
* **De-Dupe UI**: `seconds_timecode`
* **eidr-imdb**: `add_flag`, `episode_estimate`, `estimate`, `movie_or_short`, `PROVISIONAL_FLAG`, `refusal`, `series_slot`, `SERIES_UNROUNDED_MAX`, (the module)
* **eidr-tvmaze**: `add_flag`, `episode_estimate`, `refusal`, `series_slot`, (the module)
* **eidr-wikidata**: `estimate`, `MOVIE_MIN_MINUTES`, `movie_or_short`, `refusal`, `SECONDS_LENGTH_BELOW`, `under_30_seconds`
<!-- /dict-usedby -->

### `add_flag`

<!-- dict:eidr_core.length.add_flag -->
```python
def add_flag(extra: str | None, flag: str = PROVISIONAL_FLAG) -> str
```

Defined in `src/eidr_core/length.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `extra` | `str \| None` | required | The Registrant Extra text so far. `None` reads as empty. |
| `flag` | `str` | `PROVISIONAL_FLAG` | The marker to add, written whole with its semicolon. |

**Returns** `str` -- the text with the flag in it exactly once, stripped of outer whitespace.
<!-- /dict -->

**Does.** Appends the flag after one space, the way `merge` writes Registrant Extra, unless the text already contains it. A second call changes nothing, so a re-run never stacks duplicates. Differs from eidr-imdb's original, which joined without a space after a semicolon. Pure.

### `estimate`

<!-- dict:eidr_core.length.estimate -->
```python
def estimate(referent: str | None, year: int | None, *, tv_kind: str | None = None) -> int | None
```

Defined in `src/eidr_core/length.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `referent` | `str \| None` | required | The EIDR Referent Type of the work. |
| `year` | `int \| None` | required | The release year, or `None` when unknown. |
| `tv_kind` | `str \| None` | `None` (keyword-only) | For a standalone TV program: `movie` or `special` (a key of `TV_ESTIMATES`, case ignored), mapped by the caller from its own data. Ignored for any other type. Since 0.132.0 `comedy` and `drama` give None. |

**Returns** `int | None` -- estimated minutes, or `None` when no ruling gives this work a default.
<!-- /dict -->

**Does.** For a root record only. Returns `None` for every Referent Type but Movie and TV (a Series included: it may carry an estimate, but its value comes from the caller's data), and for a TV program whose `tv_kind` is not a key of `TV_ESTIMATES`. For a standalone TV program of a known kind: 90 minutes for `movie`, 60 for `special`, whatever the year (operator, 2026-12-30; until 0.132.0 the kinds were `comedy` 30, `drama` 60, `movie` 90). For an Episode see `episode_estimate`. For a Movie: 1 before 1900, the `EARLY_YEARS` value from 1900 through 1925, and `MOVIE_DEFAULT_MINUTES` after 1925 or when the year is unknown. The value is an estimate: mark the row with `add_flag`, pass the value through `movie_or_short` without raising it, then ask `refusal`. Differs from eidr-imdb's original, which returned 20, 60, 5 and 2 for Short, TV, Web and Supplemental and 90 for an unknown type; no ruling allows those. Pure.

### `movie_or_short`

<!-- dict:eidr_core.length.movie_or_short -->
```python
def movie_or_short(referent: str | None, minutes: Any) -> str | None
```

Defined in `src/eidr_core/length.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `referent` | `str \| None` | required | The EIDR Referent Type the caller arrived at. |
| `minutes` | `Any` | required | The length in minutes, stated or estimated: an `int` or `float`. |

**Returns** `str | None` -- `"Movie"` or `"Short"` when the type was one of those two and the length is a positive number; otherwise `referent` unchanged.
<!-- /dict -->

**Does.** A Movie or Short of `MOVIE_MIN_MINUTES` or more is a Movie, a shorter one a Short; exactly 45 minutes is a Movie. TV, Web, Supplemental, Series and every other value are never switched. A Movie or Short whose `minutes` is `None`, 0, negative, text or a `bool` keeps its type. Pure.

### `refusal`

<!-- dict:eidr_core.length.refusal -->
```python
def refusal(length: Any, provisional: bool, referent: str | None, languages: Iterable[str] | None, countries: Iterable[str] | None, *, has_parent: bool = False) -> str | None
```

Defined in `src/eidr_core/length.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `length` | `Any` | required | The row's length as the caller holds it. Only `None` and `""` count as missing; 0 does not. |
| `provisional` | `bool` | required | `True` when the length is an estimate. |
| `referent` | `str \| None` | required | The Referent Type AFTER `movie_or_short`. |
| `languages` | `Iterable[str] \| None` | required | The row's Original Language codes, compared exactly with `und`. |
| `countries` | `Iterable[str] \| None` | required | The row's Country of Origin codes, compared exactly with `XX`. |
| `has_parent` | `bool` | `False` (keyword-only) | `True` for a record with a parent in the registry or in the same set. Such a record is never refused here. |

**Returns** `str | None` -- the reason the row may not be registered, or `None` when its length does not stop it.
<!-- /dict -->

**Does.** Returns None at once when `has_parent` is true (since 0.131.0): a child inherits or adopts its parent's length, and the `und`/`XX` rule is for root records. Otherwise checks three things in order and returns the first that applies: the row has no length; the length is an estimate and the type is outside `ESTIMATED_REFERENTS` (Movie, TV and, since 0.132.0, Series); the length is an estimate and the row carries BOTH `und` and `XX` (since 0.130.0, operator 2026-12-29; until then either one refused it). This is the rule for a tool: the operator may register such a row by hand. A stated length is never refused, whatever stands beside it, and a Series or Season at 0 passes. The wording of a reason is for a person and may change; test for `None`, not for text. Pure.

### `EARLY_YEARS` (constant)

<!-- dict:eidr_core.length.EARLY_YEARS -->
Defined in `src/eidr_core/length.py`.

**Value** `EARLY_YEARS: dict[int, int] = { 1900: 2, 1901: 4, 1902: 6, 1903: 6, 1904: 6, 1905: 6, 1906: 10, 1907: 10, 1908: 20, 1...` -- estimated minutes for a Movie by release year, every year from 1900 through 1925 (2, 4, 6 through 1905, 10 through 1907, 20 through 1913, 25 through 1915, 30 through 1917, 40 through 1922, 45 through 1924, 50 for 1925). Read it through `estimate`.
<!-- /dict -->

### `ESTIMATED_REFERENTS` (constant)

<!-- dict:eidr_core.length.ESTIMATED_REFERENTS -->
Defined in `src/eidr_core/length.py`.

**Value** `ESTIMATED_REFERENTS: tuple[str, ...] = ("Movie", "TV", "Series")` -- the Referent Types of a root record that may CARRY an estimated length: Movie, TV and, since 0.132.0, Series. `refusal` reads it. It does not say `estimate` returns a value: a Series' estimate is the caller's (an average through `series_slot`, or `episode_estimate`).
<!-- /dict -->

### `MOVIE_DEFAULT_MINUTES` (constant)

<!-- dict:eidr_core.length.MOVIE_DEFAULT_MINUTES -->
Defined in `src/eidr_core/length.py`.

**Value** `MOVIE_DEFAULT_MINUTES = 90` -- the estimate for a Movie released after 1925 or with no known year.
<!-- /dict -->

### `MOVIE_MIN_MINUTES` (constant)

<!-- dict:eidr_core.length.MOVIE_MIN_MINUTES -->
Defined in `src/eidr_core/length.py`.

**Value** `MOVIE_MIN_MINUTES = 45` -- the length in minutes from which a work is a Movie and not a Short, inclusive. `merge` rule 15 uses the same line; a test compares the two.
<!-- /dict -->

### `PROVISIONAL_FLAG` (constant)

<!-- dict:eidr_core.length.PROVISIONAL_FLAG -->
Defined in `src/eidr_core/length.py`.

**Value** `PROVISIONAL_FLAG = "AL:Pro;"` -- the Registrant Extra marker for an estimated length.
<!-- /dict -->

### `seconds_timecode`

<!-- dict:eidr_core.length.seconds_timecode -->
```python
def seconds_timecode(seconds: float) -> str
```

Defined in `src/eidr_core/length.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `seconds` | `float` | required | A length in seconds, above 0. |

**Returns** `str` -- `HH:MM:SS`, with up to three decimals on the seconds when needed.
<!-- /dict -->

**Does.** Writes a length in seconds as the sheet's timecode: 21.36 gives `00:00:21.36`, 9 gives `00:00:09`. Rounded to the millisecond; decimals appear only when the value has them. `normalize.parse_minutes` reads the result back as the same length. Raises `ValueError` for a value that is not a positive number or is under a millisecond. Pure.

### `under_30_seconds`

<!-- dict:eidr_core.length.under_30_seconds -->
```python
def under_30_seconds(referent: str | None, seconds: float) -> str | None
```

Defined in `src/eidr_core/length.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `referent` | `str \| None` | required | The EIDR Referent Type of the Abstraction record. |
| `seconds` | `float` | required | The stated length in seconds, above 0 and under 30. |

**Returns** `str | None` -- the timecode to write, or None when the value is not to be used.
<!-- /dict -->

**Does.** For a stated length under `SECONDS_LENGTH_BELOW`: returns `seconds_timecode(seconds)` when the type is in `SECONDS_LENGTH_REFERENTS` (Short, Supplemental, Web), and None for every other type, where the caller goes on as for a work with no stated length (`estimate`, then `refusal`). Never rounds to zero and never rounds up to a minute. Raises `ValueError` when `seconds` is not positive or is 30 or more. Pure.

### `SECONDS_LENGTH_BELOW` (constant)

<!-- dict:eidr_core.length.SECONDS_LENGTH_BELOW -->
Defined in `src/eidr_core/length.py`.

**Value** `SECONDS_LENGTH_BELOW = 30` -- below this many seconds a length is written in seconds and never rounded to whole minutes.
<!-- /dict -->

### `SECONDS_LENGTH_REFERENTS` (constant)

<!-- dict:eidr_core.length.SECONDS_LENGTH_REFERENTS -->
Defined in `src/eidr_core/length.py`.

**Value** `SECONDS_LENGTH_REFERENTS: tuple[str, ...] = ("Short", "Supplemental", "Web")` -- the Referent Types on which a length under 30 seconds is kept; on any other type it is not used.
<!-- /dict -->

### `TV_ESTIMATES` (constant)

<!-- dict:eidr_core.length.TV_ESTIMATES -->
Defined in `src/eidr_core/length.py`.

**Value** `TV_ESTIMATES: dict[str, int] = {"movie": 90, "special": 60}` -- estimated minutes for a standalone TV program with no stated length, by kind (operator, 2026-12-30): a TV movie 90, a TV special 60. A kind not listed has no estimate. `comedy` and `drama` left this table in 0.132.0 for `EPISODE_ESTIMATES`.
<!-- /dict -->

### `episode_estimate`

<!-- dict:eidr_core.length.episode_estimate -->
```python
def episode_estimate(genre: str | None) -> int | None
```

Defined in `src/eidr_core/length.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `genre` | `str \| None` | required | `comedy` or `drama` (a key of `EPISODE_ESTIMATES`, case ignored), mapped by the caller from its own data. |

**Returns** `int | None` -- 30 for `comedy`, 60 for `drama`, None for any other value.
<!-- /dict -->

**Does.** What an Episode of that genre tends to run (operator, 2026-12-30). None for a genre he did not name, and the case of a series that is both or neither is the caller's (no value). The caller writes the value on the Series when the Series is registered in the same set and has no length of its own, so its Episodes inherit it; on the Episode itself only when its Series is already in the registry without a usable length. Either way mark the row with `add_flag`. It is the last resort: the Episode's own length, its Series' length and an average for the series (`series_slot`) come first. Kept apart from `estimate` so a standalone program can never get an Episode's value. Pure.

### `series_slot`

<!-- dict:eidr_core.length.series_slot -->
```python
def series_slot(minutes: float) -> int
```

Defined in `src/eidr_core/length.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `minutes` | `float` | required | An average length for the series, in minutes: a positive number. |

**Returns** `int` -- the average in whole minutes when it is 22 or less, otherwise one of `SERIES_SLOTS`.
<!-- /dict -->

**Does.** An average of 22 minutes or less (`SERIES_UNROUNDED_MAX`) comes back as it is, in whole minutes and never under 1 (operator, 2026-12-31; since 0.133.0). A longer one is rounded to the nearest of 30, 60, 90 and 120 (operator, 2026-12-30: "typical TV timeslots"); a value exactly between two slots goes to the longer (45 gives 60), which is this module's reading, and over 120 gives 120. Use it for an average only (TVmaze's average runtime, a mean or median of episode runtimes, a searched average) and mark the Series row with `add_flag`. Do not pass a length a source states for the Series. Raises `ValueError` for anything that is not a positive number, so a caller with no value cannot get 30. Pure.

### `EPISODE_ESTIMATES` (constant)

<!-- dict:eidr_core.length.EPISODE_ESTIMATES -->
Defined in `src/eidr_core/length.py`.

**Value** `EPISODE_ESTIMATES: dict[str, int] = {"comedy": 30, "drama": 60}` -- what an Episode tends to run, in minutes, by genre (operator, 2026-12-30). Read it through `episode_estimate`.
<!-- /dict -->

### `SERIES_SLOTS` (constant)

<!-- dict:eidr_core.length.SERIES_SLOTS -->
Defined in `src/eidr_core/length.py`.

**Value** `SERIES_SLOTS: tuple[int, ...] = (30, 60, 90, 120)` -- the lengths an estimated Series length is rounded to (operator, 2026-12-30). A stated length is never rounded.
<!-- /dict -->

### `SERIES_UNROUNDED_MAX` (constant)

<!-- dict:eidr_core.length.SERIES_UNROUNDED_MAX -->
Defined in `src/eidr_core/length.py`.

**Value** `SERIES_UNROUNDED_MAX = 22` -- the longest average, in minutes, that `series_slot` leaves as it is (operator, 2026-12-31). The slots apply above it.
<!-- /dict -->

## `eidr_core.bulk_registration`

<!-- dict-module:eidr_core.bulk_registration -->
Source `src/eidr_core/bulk_registration/__init__.py`. Public names: 6 functions, 8 classes, 14 constants (declared by `__all__`).
<!-- /dict-module -->

**Purpose.** One registration process for every bulk ingest (operator, 2026-12-29 and 2026-12-31): which rows of a set are matched, which may be sent with forced accept, which are held and why, and the workbooks for python-tools' `BMRTool`. Forced accept switches the registry's own duplicate check off, so every check that stands in for it is here once. The specification is `specs/bulk-registration.md` 1.2.0. The keys for duplicates inside a set are extracted from eidr-wikidata's `check_registration_siblings.py`.

**Use it when.** 
* Your program registers records in bulk from an outside source: `route`, then `write_workbooks`, then `BMRTool`, and `route` again after each step.
* You want the possible duplicates inside a set settled before you start: `internal_duplicates`.
* Several rows turned out to be one work, and one record takes all their IDs: `combine_ids`.

**Do not use it when.** 
* You want to send: nothing here writes to the registry. `BMRTool -m create` does, on the operator's word for that run.
* You have to decide whether a candidate is the same work: that is BMR-Review's engine, and this module takes its answer.
* Your rows are Compilations: they are refused.

**Used by.**
<!-- dict-usedby:eidr_core.bulk_registration -->
No consumer imports it directly (scan of 2026-12-31).
<!-- /dict-usedby -->

### `combine_ids`

<!-- dict:eidr_core.bulk_registration.combine_ids -->
```python
def combine_ids(rows: Sequence[Mapping[str, Any]], own_domains: Collection[str], *, on_record: Iterable[SourceId] = ()) -> CombinedIds
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rows` | `Sequence[Mapping[str, Any]]` | required | The rows that are one work, as sheet rows. The surviving row (or the one registered or first matched) comes first. |
| `own_domains` | `Collection[str]` | required | The domains of the source's OWN IDs, such as `{"tvmaze.com/episodes"}`. Only their IDs become `Duplicate`. |
| `on_record` | `Iterable[SourceId]` | `()` (keyword-only) | The Alt IDs the record already has. |

**Returns** `CombinedIds` -- what to add to the record, and what a person has to decide.
<!-- /dict -->

**Does.** Applies section 4a of `specs/bulk-registration.md` (operator, 2026-12-30): the source's own IDs of one row, the master row, are `IsSameAs`, one in each own domain; every other row's are `Duplicate`; and the rows' other Alt IDs are carried over with their relation. The master row is the one whose ID the record already has; if the record has none, the first row. When the record's ID is in none of the rows, all their own IDs are `Duplicate`. A master the record already holds under another relation is a question. A second identity value in another source's domain (two IMDb IDs) is a question and is not added, except in the domains `altidtool_io.multi_form_domains` lists. IDs already on the record are not repeated. Writes nothing.

### `internal_duplicates`

<!-- dict:eidr_core.bulk_registration.internal_duplicates -->
```python
def internal_duplicates(sheets: Mapping[str, Iterable[Mapping[str, Any]]], *, same_work: Mapping[str, str] | None = None, distinct: Iterable[tuple[str, str]] = ()) -> list[DuplicateGroup]
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `sheets` | `Mapping[str, Iterable[Mapping[str, Any]]]` | required | The whole set, `{template key: rows}`, each row `{header: value}` as `bmr_io.read_sheet` gives it. Rows that have their EIDR ID stay in it: the others are compared with them. |
| `same_work` | `Mapping[str, str] \| None` | `None` (keyword-only) | Row ID -> the Row ID of the row it is the same work as, once settled. |
| `distinct` | `Iterable[tuple[str, str]]` | `()` (keyword-only) | Pairs of Row IDs a person found to be different works. |

**Returns** `list[DuplicateGroup]` -- the groups, each with its reasons.
<!-- /dict -->

**Does.** Finds the rows of a set that may be one work (section 4): the same number under one parent, the same title with no differing date, or the same identity Alt ID. `route` finds the same groups itself; call this to have them settled before you start.

### `last_match_of`

<!-- dict:eidr_core.bulk_registration.last_match_of -->
```python
def last_match_of(rows: Iterable[Mapping[str, Any]]) -> dict[str, list[str]]
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `rows` | `Iterable[Mapping[str, Any]]` | required | The rows of the output workbooks of the read-only Match of the CHECK sheets. |

**Returns** `dict[str, list[str]]` -- Row ID -> the candidates named, for `route`'s `last_match`.
<!-- /dict -->

**Does.** Reads what the last Match named from the Assigned and Notes cells: `NO MATCH` gives an empty list, an EIDR ID that ID, `Candidates Found` every ID in the candidate line. A row Match did not answer (an error, a row it did not reach) is left out, so that `route` keeps it on `CHECK`.

**Notes.** Use it rather than your own reading. An errored row given an empty list would be sent with forced accept.

### `resemblance`

<!-- dict:eidr_core.bulk_registration.resemblance -->
```python
def resemblance(a: Mapping[str, Any], b: Mapping[str, Any], *, template_a: str, template_b: str | None = None, child: bool) -> str
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `a` | `Mapping[str, Any]` | required | A sheet row. |
| `b` | `Mapping[str, Any]` | required | Another sheet row, or a registry record as one. |
| `template_a` | `str` | required (keyword-only) | Template key of `a`. |
| `template_b` | `str \| None` | `None` (keyword-only) | Template key of `b`; None means the same. |
| `child` | `bool` | required (keyword-only) | True when the two share a parent, False when neither has one. The rows cannot say it, so the caller does. |

**Returns** `str` -- the reason in words, or `""` when they do not resemble each other.
<!-- /dict -->

**Does.** The comparison of section 4 on one pair. `route` uses it inside the set and against the registry's children.

### `route`

<!-- dict:eidr_core.bulk_registration.route -->
```python
def route(sheets: Mapping[str, Iterable[Mapping[str, Any]]], registry: RegistryReader, *, judgements: Mapping[str, Judgement] | None = None, last_match: Mapping[str, Collection[str]] | None = None, created: Collection[str] = (), fresh_parents: Collection[str] = (), same_work: Mapping[str, str] | None = None, distinct: Iterable[tuple[str, str]] = ()) -> Plan
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `sheets` | `Mapping[str, Iterable[Mapping[str, Any]]]` | required | The whole set, `{template key: rows}`, each row `{header: value}` as `bmr_io.read_sheet` gives it. Rows that have their EIDR ID stay in it: the others are compared with them. |
| `registry` | `RegistryReader` | required | Answers about the registry: the children of a record, a record as a row, the records that carry an Alt ID. |
| `judgements` | `Mapping[str, Judgement] \| None` | `None` (keyword-only) | Row ID -> what Match and the audit concluded. |
| `last_match` | `Mapping[str, Collection[str]] \| None` | `None` (keyword-only) | Row ID -> the candidates named by the read-only Match of the final sheets (`last_match_of`). A row that is not a key has not been through it. |
| `created` | `Collection[str]` | `()` (keyword-only) | Every EIDR ID this program has registered (its journal). |
| `fresh_parents` | `Collection[str]` | `()` (keyword-only) | EIDR IDs of the parents the run in progress has just registered; their children are not read here. |
| `same_work` | `Mapping[str, str] \| None` | `None` (keyword-only) | Row ID -> the Row ID of the row it is the same work as, once settled. |
| `distinct` | `Iterable[tuple[str, str]]` | `()` (keyword-only) | Pairs of Row IDs a person found to be different works. |

**Returns** `Plan` -- every row's route with its rule and reason, in the order given, and the groups of possible duplicates.
<!-- /dict -->

**Does.** Puts every row of a set on its route by `specs/bulk-registration.md`. Call it again after each step with what that step found; it keeps no state. It reads the registry through `registry` and sends nothing. Any check without an answer holds the row. Raises ValueError when the set contradicts itself: a Row ID used twice, an answer for a row that is not there, two EIDR IDs for one row, a Compilation sheet.

**Notes.** 102,000 rows take about 2 seconds without the registry reads. Each parent is read once per call.

### `write_workbooks`

<!-- dict:eidr_core.bulk_registration.write_workbooks -->
```python
def write_workbooks(plan: Plan, out_dir: str, templates: Mapping[str, str], *, extra_columns: Sequence[str] = (), limit: int = BMR_ROW_LIMIT) -> list[Workbook]
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Parameter | Type | Default | Purpose |
|---|---|---|---|
| `plan` | `Plan` | required | The answer of `route`. |
| `out_dir` | `str` | required | The folder that gets `match`, `check` and `forced`. |
| `templates` | `Mapping[str, str]` | required | `{template key: path of the blank Template-22 workbook}`. |
| `extra_columns` | `Sequence[str]` | `()` (keyword-only) | Columns of your own that the rows carry, as for `bmr_io.write_sheet`. |
| `limit` | `int` | `BMR_ROW_LIMIT` (keyword-only) | Most rows in one workbook. |

**Returns** `list[Workbook]` -- the workbooks written, in the order to run them.
<!-- /dict -->

**Does.** Writes the rows on `MATCH`, `CHECK` and `FORCED`, one route, level and template to a workbook, with the Assigned and Notes cells empty and each child's Parent cell holding its parent's EIDR ID. The children of one parent stay in one workbook, so a workbook can exceed `limit` when one parent does. Only a FORCED workbook gets the document property `EIDR-Route` = `FORCED`, without which BMRTool refuses forced accept. Raises FileExistsError when a route's folder already holds files, and ValueError for a value with no column or a template that carries the mark.

**Notes.** A FORCED workbook also lists the registry children the plan has seen, as rows that hold their EIDR ID. BMRTool never sends them, and stops a group only when a child appears that is not listed. Skip the rows whose Unique Row ID starts with `KNOWN_CHILD_PREFIX` when you read the output back.

### `CombinedIds` (class)

<!-- dict:eidr_core.bulk_registration.CombinedIds -->
```python
@dataclass(frozen=True)
class CombinedIds
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `masters` | `tuple[SourceId, ...]` | required | The source's own IDs that identify the record, one per own domain at most; empty when there are none. |
| `add` | `tuple[SourceId, ...]` | required | The Alt IDs to add, with their relations. |
| `questions` | `tuple[str, ...]` | required | What a person has to decide, in words. Nothing named here is in `add`. |
<!-- /dict -->

**Does.** The answer of `combine_ids`.

### `DuplicateGroup` (class)

<!-- dict:eidr_core.bulk_registration.DuplicateGroup -->
```python
@dataclass(frozen=True)
class DuplicateGroup
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `row_ids` | `tuple[str, ...]` | required | The rows of the group, in the set's order. |
| `reasons` | `tuple[str, ...]` | required | One line per pair that resembles each other. |
<!-- /dict -->

**Does.** Rows of a set that may be one work.

### `Judgement` (class)

<!-- dict:eidr_core.bulk_registration.Judgement -->
```python
@dataclass(frozen=True)
class Judgement
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `verdict` | `str` | required | `MATCHED`, `MISSING` or `UNDECIDED`. |
| `eidr_id` | `str` | `""` | The record it is; only with `MATCHED`. |
| `rejected` | `frozenset[str]` | `frozenset()` | Candidates looked at and found to be other works. A later Match that names one of them does not hold the row. |
<!-- /dict -->

**Does.** What Match, the audit and, where it held the row, a person concluded about one row. Raises ValueError for an unknown verdict, or an EIDR ID that is invalid or does not belong with the verdict.

### `Plan` (class)

<!-- dict:eidr_core.bulk_registration.Plan -->
```python
@dataclass
class Plan
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `rows` | `dict[str, RoutedRow]` | `field(default_factory=dict)` | Row ID -> its route. |
| `groups` | `list[DuplicateGroup]` | `field(default_factory=list)` | Possible duplicates inside the set. |
| `same_record` | `dict[str, tuple[str, ...]]` | `field(default_factory=dict)` | EIDR ID -> the rows that ended with it, where there are several (section 4a). |
| `children` | `dict[str, tuple[Child, ...]]` | `field(default_factory=dict)` | Parent EIDR ID, in capitals -> the children the registry listed. |
| `cells` | `dict[str, Mapping[str, Any]]` | `field(default_factory=dict, repr=False)` | Row ID -> the row as given, for `write_workbooks`. |

| Method | Signature | Purpose |
|---|---|---|
| `counts` | `def counts() -> dict[str, int]` | Rows per route, every route named. |
| `on` | `def on(*routes: str) -> list[RoutedRow]` | The rows on the routes named. |
<!-- /dict -->

**Does.** The answer of `route`.

### `RegistryReader` (class)

<!-- dict:eidr_core.bulk_registration.RegistryReader -->
```python
class RegistryReader(Protocol)
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Method | Signature | Purpose |
|---|---|---|
| `children` | `def children(eidr_id: str) -> Iterable[Child]` | The record's children, live: `registry.read_children`. |
| `record_row` | `def record_row(eidr_id: str) -> Mapping[str, Any]` | The record as a sheet row: `bmr_map.row_from_record` with `system_titles="drop"`. |
| `with_alt_id` | `def with_alt_id(domain: str, value: str) -> Iterable[str]` | The EIDR IDs of the live records that carry the Alt ID. The mirror may answer, at most 24 hours behind for a forced send (5.2). |
<!-- /dict -->

**Does.** The protocol `route` reads the registry through; you supply an object with these three methods, and a test supplies a fake. Each raises `registry.RegistryUnreadable` when there was no answer, and never returns nothing for a failure.

### `RoutedRow` (class)

<!-- dict:eidr_core.bulk_registration.RoutedRow -->
```python
@dataclass(frozen=True)
class RoutedRow
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `row_id` | `str` | required | Its Unique Row ID. |
| `template` | `str` | required | Its template key. |
| `route` | `str` | required | One of `ROUTES`. |
| `rule` | `str` | required | The rule of the specification that decided it (`R3`, `5.2`), or empty when its own cells did. |
| `reason` | `str` | required | Why, in words, for a report. |
| `level` | `int` | `0` | Its depth in the set; 0 has no parent row. |
| `eidr_id` | `str` | `""` | Its EIDR ID, or its surviving row's. |
| `parent_id` | `str` | `""` | The EIDR ID written in its Parent cell. |
<!-- /dict -->

**Does.** One row's route.

### `SourceId` (class)

<!-- dict:eidr_core.bulk_registration.SourceId -->
```python
class SourceId(NamedTuple)
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `value` | `str` | required | The ID. |
| `domain` | `str` | required | Its domain, or `IMDB` or `ISAN`. |
| `relation` | `str` | `""` | Its relation; empty means identity. |

| Method | Signature | Purpose |
|---|---|---|
| `key` | `def key() -> tuple[str, str]` (property) | Domain (equivalent domains folded) and value: two Alt IDs with one key are the same. |
<!-- /dict -->

**Does.** One Alt ID of a row or a record, in a sheet's three columns.

### `Workbook` (class)

<!-- dict:eidr_core.bulk_registration.Workbook -->
```python
@dataclass(frozen=True)
class Workbook
```

Defined in `src/eidr_core/bulk_registration/__init__.py`.

| Field | Type | Default | Purpose |
|---|---|---|---|
| `path` | `str` | required | The file. |
| `route` | `str` | required | Its route. |
| `level` | `int` | required | Its level; send lower levels first. |
| `template` | `str` | required | Its template key. |
| `row_ids` | `tuple[str, ...]` | required | The rows to be processed, without the listed registry children. |
| `report` | `WriteReport` | required | What `bmr_io.write_sheet` reported. |
<!-- /dict -->

**Does.** One workbook `write_workbooks` wrote.

### `CHECK` (constant)

<!-- dict:eidr_core.bulk_registration.CHECK -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `CHECK = "CHECK"` -- route: judged missing, and the final sheet needs its read-only Match.
<!-- /dict -->

### `DEFERRED` (constant)

<!-- dict:eidr_core.bulk_registration.DEFERRED -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `DEFERRED = "DEFERRED"` -- route: held, for the reason given.
<!-- /dict -->

### `DONE` (constant)

<!-- dict:eidr_core.bulk_registration.DONE -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `DONE = "DONE"` -- route: it has its EIDR ID.
<!-- /dict -->

### `DUPLICATE` (constant)

<!-- dict:eidr_core.bulk_registration.DUPLICATE -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `DUPLICATE = "DUPLICATE"` -- route: settled as the same work as another row, which takes its IDs.
<!-- /dict -->

### `FORCED` (constant)

<!-- dict:eidr_core.bulk_registration.FORCED -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `FORCED = "FORCED"` -- route: may be sent with forced accept. Also the value of `ROUTE_PROPERTY`.
<!-- /dict -->

### `KNOWN_CHILD_PREFIX` (constant)

<!-- dict:eidr_core.bulk_registration.KNOWN_CHILD_PREFIX -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `KNOWN_CHILD_PREFIX = "known-child:"` -- how the Unique Row ID begins of a row that only lists a registry child.
<!-- /dict -->

### `MATCH` (constant)

<!-- dict:eidr_core.bulk_registration.MATCH -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `MATCH = "MATCH"` -- route: ask the registry, then have the answer judged.
<!-- /dict -->

### `MATCHED` (constant)

<!-- dict:eidr_core.bulk_registration.MATCHED -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `MATCHED = "MATCHED"` -- verdict: the row is the record named.
<!-- /dict -->

### `MISSING` (constant)

<!-- dict:eidr_core.bulk_registration.MISSING -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `MISSING = "MISSING"` -- verdict: the work is confirmed not to be in the registry.
<!-- /dict -->

### `ROUTE_PROPERTY` (constant)

<!-- dict:eidr_core.bulk_registration.ROUTE_PROPERTY -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `ROUTE_PROPERTY = "EIDR-Route"` -- the document property that lets BMRTool run a workbook with forced accept (R-CREATE-12).
<!-- /dict -->

### `ROUTES` (constant)

<!-- dict:eidr_core.bulk_registration.ROUTES -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `ROUTES = (MATCH, CHECK, FORCED, WAITING, DEFERRED, DUPLICATE, DONE)` -- every route, in working order.
<!-- /dict -->

### `SPEC_VERSION` (constant)

<!-- dict:eidr_core.bulk_registration.SPEC_VERSION -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `SPEC_VERSION = "1.2.0"` -- the version of `specs/bulk-registration.md` this module implements.
<!-- /dict -->

### `UNDECIDED` (constant)

<!-- dict:eidr_core.bulk_registration.UNDECIDED -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `UNDECIDED = "UNDECIDED"` -- verdict: the candidates are not decided yet.
<!-- /dict -->

### `WAITING` (constant)

<!-- dict:eidr_core.bulk_registration.WAITING -->
Defined in `src/eidr_core/bulk_registration/__init__.py`.

**Value** `WAITING = "WAITING"` -- route: its parent has no EIDR ID yet.
<!-- /dict -->

## Specs and data files

The `specs/` directory holds language-neutral contracts. Python and
JavaScript implementations both prove conformance against them. **A change
to anything under `specs/` needs a version bump and regenerated golden-pair
expectations.** A consumer's failing conformance test is the cross-project
alert that a spec moved. `merge-rules.md` joined the versioned specs at
1.0.0 (2026-11-26).

| Spec | What it fixes | Status | Machine-readable data | Implemented or checked by |
|---|---|---|---|---|
| `specs/normalized-record.md` | The field model of an EIDR record and its canonical ordering (titles, Alt IDs, credits) | SPEC v1.4 (2026-12-04; v1 ratified 2026-07-29) | none | `eidr_core.ordering`; consumers XML_to_JSON, BMR-Review, eidr-wikidata, De-Dupe UI |
| `specs/unified-scoring.md` | The design of the one match-candidate scoring engine: layers, banded states, per-creation-type weights | approved 2026-07-27 | its runtime config is the compare-spec | BMR-Review's engine (reference), De-Dupe UI (JavaScript) |
| `specs/compare-spec.md` | The engine's tuning surface: weights, values, states, rationale, and the porting requirements | the version is the JSON's `$spec.version`: 2.33.0 on 2026-12-15 | `src/eidr_core/specs/compare-spec.json`, loaded by `eidr_core.compare.spec.load_spec` (override with `EIDR_COMPARE_SPEC`) | Authored in BMR-Review `eidr_dedup_score/config.py` and regenerated, never hand-edited; conforming: BMR-Review, De-Dupe UI |
| `specs/golden-pairs.md` | The conformance corpus formats (`pair`, `case`, `recovery_pool`), invariants, and the optional `ancestry` block | landed; 143 fixtures at compare-spec 2.44.0 (55 `pair`, 86 `case`, 2 `recovery_pool`; four carry `ancestry`) | `src/eidr_core/specs/golden_pairs/*.json`; `golden_pairs_pending/` holds fixtures that wait on an engine version; `src/eidr_core/specs/discard_vectors/discard-rules.json` (since 2.27.0; 61 cases since 2.36.0) and `line-and-work-rules.json` (rules 6 and 7; 27 cases, since 2.33.0) | Evaluator: BMR-Review `eidr_dedup_score/golden.py`; conforming: BMR-Review, De-Dupe UI |
| `specs/dedupe-worklist.md` | The De-Dupe work-list, results and supplement JSONL formats, including the per-candidate scoring payload | SPEC v2.1 (2026-11-29; `format_version` "2.0") | none | Producer BMR-Review `run_worklist.py`; consumer De-Dupe UI |
| `specs/altidtool-format.md` | The AltIDTool input line (3, 4 or 5 tab-separated columns), the actions dialect (a header-led TSV of edits, v1.7; `CLEAR_RELATION` v1.8) and the portfolio's Alt ID rules (relation, presence, rule 6) | SPEC v1.8 (2026-12-11) | `src/eidr_core/altidtool_io/multi_form_kinds.json`, read by `multi_form_domains()` | `eidr_core.altidtool_io`; producers eidr-wikidata and BMRtoAltID; vendored by python-tools |
| `specs/altid-display-order.md`, `specs/title-display-order.md` | The display order of Alt IDs and titles that the API Shim must emit | handoffs to the API Shim team, 2026-07-29 and 2026-07-30 | none | the API Shim (outside this portfolio) |
| `specs/db-schema-contracts.md` | The schema contracts of the portfolio databases: mirror, DQ, language registry, IMDb snapshot, TVmaze copy | approved and landed 2026-08-03; v1.1.1 | `src/eidr_core/specs/db_schemas/<db>/` (manifest, DDL, CHANGES), regenerated by `D:\Software\eidr-core-ops\tools\dump_db_schema.py` | `eidr_core.db_schemas.assert_tables`; every program that reads one of those databases |
| `specs/vendoring.md` | How a package that cannot depend on eidr-core carries one implementation anyway (`vendor.toml`, `sync`, `check`) | 1.1.1 (2026-11-29; contract 1.1.0) | the consumer's `vendor.toml` | `python -m eidr_core.vendor`; python-sdk vendors `ids`, python-tools vendors `altidtool_io` |
| `specs/merge-rules.md` | The MergeTool rule table: merging a supplied record into the registry record, the field keys of its report | document 1.1.1 (2026-11-29); engine `merge.SPEC_VERSION` 1.1.0; values pin `tests/merge_rules_values_pin.json` | `src/eidr_core/specs/merge_pairs/<set>/<fixture>/` (current.xml, supplied.xml or supplied_row.json, full.xml, expected.json), authored by `tools/gen_merge_pairs.py` | `eidr_core.merge`, checked by `tests/test_merge_pairs.py`; adopters python-tools (MergeTool), eidr-wikidata, BMRtoAltID |
| `specs/bulk-registration.md` | One registration process for every bulk ingest: the routes, possible duplicates inside a set, the checks before a forced send | 1.2.0 (2026-12-31); `bulk_registration.SPEC_VERSION` | `src/eidr_core/specs/bulk_registration/vectors.json` | `eidr_core.bulk_registration`, checked by `tests/test_bulk_registration.py`; adopters eidr-wikidata, eidr-tvmaze, eidr-imdb; `BMRTool` sends |

## Conventions every consumer follows

* **Pin `@main`.** Every push to eidr-core reaches your next install, so a
  behaviour change can reach you with no code change of yours. (In 0.43.0,
  for example, `multi_form_domains()` gained an entry.) eidr-core's CI is the
  gate, and eidr-core re-runs every consumer's suite after each release. If
  you run mypy over code that imports eidr-core, pin the same mypy version as
  eidr-core's CI.
* **Ask and propose by handoff.** Write a file to
  `D:\Software\eidr-core-ops\handoffs-received\`, named
  `HANDOFF-FROM-<PROJECT>-<date>-<topic>.md`. Read this dictionary first, and
  cite the entries the handoff touches. eidr-core answers with a ruling and
  its reasons, including when the answer is no.
* **A patch with tests is the best proposal, and it is still a proposal.**
  Send only the files it touches. Never send a whole-file copy of a file like
  `pyproject.toml`, which would revert whatever landed since you forked.
  Never pick the version number. Write "additive, suggest a minor bump" and
  leave the number to eidr-core.
* **Never ship a consumer that depends on a proposal that has not landed.**
  Wait for the change to land and be announced. Then adopt it, in a separate
  cycle.
* **No local copies of shared logic.** If your copy differs from eidr-core's,
  ask why before you call the difference justified. The usual cause is a
  signature gap, and widening the signature is cheaper than keeping two
  implementations.
* **An aliased Content ID resolves to its TARGET.** Resolving an ID that
  has been aliased (merged into another record) returns the target's
  metadata. The `<ID>` in the response differs from the ID you asked for,
  and from the ID in a resolver URL. Code that compares "the ID I asked
  for" with "the ID in the response" must decide which one it means. MCP
  measured this on 2026-10-02, on a ShortDOI that points at an aliased
  predecessor. For a ShortDOI, doi.org answers in two hops: the first is
  `301` to the DOI URL itself (`https://doi.org/10.5240/...`, slash NOT
  percent-encoded), and only the second goes to `resolve.eidr.org` (where
  the slash is encoded as `%2F`). An unknown ShortDOI returns `404` with no
  Location; HEAD and GET answer alike. So one `HEAD` without following
  redirects names the ID the ShortDOI was minted for (eidr-dq measured,
  2026-10-13). `ids.find_content_ids` does not find an ID inside a URL
  path: strip the path first.
* **Vendor only through the mechanism.** A package that cannot depend on
  eidr-core uses `python -m eidr_core.vendor` under `specs/vendoring.md`.
  Never copy files by hand.
