# eidr-core

Shared library and specifications for the EIDR tool portfolio, in two tiers:

1. **LIBRARY** (`src/eidr_core/`) — Python modules extracted from the
   individual EIDR projects so identical logic exists exactly once.
   Node.js projects do NOT consume this code — they consume the spec tier.
2. **SPEC** (`specs/`) — versioned, language-neutral contracts: the
   normalized-record specification, the record-comparison rules/weights
   (compare-spec), the golden-pair conformance corpus, and shared file
   formats (AltIDTool TSV, De-Dupe work-list/results). Python and JS
   implementations each prove conformance against the corpus; a spec
   version bump that a consumer hasn't adopted shows up as that consumer's
   failing conformance test — that failure is the cross-project change
   alert.

The organizing principle: **a piece of logic moves here when it has a
second consumer.** Until then it stays in its home project. Anything here
is, by construction, used by at least two programs.

**Looking for something? Read [`DICTIONARY.md`](DICTIONARY.md) first.** It
lists every public function, class and constant, with each parameter's type,
default and purpose, the return value, what the name does, and per module
when to use it and when not. Every project is asked to read it before it
asks eidr-core a question or proposes a change. Its signatures are generated
from the source, and the test suite keeps it current.

## Installing

eidr-core is **not on PyPI** — it installs straight from this repo:

```
pip install "eidr-core[bmr,aws] @ git+https://github.com/EIDR-ID/eidr-core.git@main"
```

or as a line in `requirements.txt` / `pyproject.toml` `dependencies`, with
whichever extras the consumer actually needs (table below).

**Check which copy you import.** A plain (non-editable) copy installed
earlier can shadow the checkout or the `@main` install whenever the editable
link goes missing, and every tool then runs on that old copy without an
error (2026-10-16: a 0.17.0 copy in the system site-packages, 40 versions
behind). After installing, run
`python -c "import eidr_core; print(eidr_core.__version__, eidr_core.__file__)"`
and confirm the version and path are the ones you expect.

**Pin to `@main`, not a version tag.** Consumers are expected to track
eidr-core's tip, so that a change to shared logic reaches every consumer in
the same work cycle rather than waiting on a release bump in each one. What
makes that safe is this repo's CI gate: ruff + mypy (a typed contract is
published via `py.typed`) + the full test suite, on both ends of the
supported Python range, with tool versions pinned exactly. Where a
reproducible build genuinely matters, pin a commit SHA (`@<sha>`) instead
and say why in a comment.

If you run mypy against your own code, pin the **same** mypy version this
repo's CI uses. A typed contract written under one mypy and read under
another produces findings in eidr-core's annotations that redden your build
while this repo's CI stays green.

### Extras

The base install has **no third-party dependencies** — every module listed
under "(none)" is stdlib-only.

| Extra | Pulls | Needed for |
|---|---|---|
| *(none)* | — | `codes`, `db_schemas`, `altidtool_io`, `ordering`, `normalize`, `external` (including the retry/failover chassis), `verify`, `inheritance`, `altid_audit` (it runs python-tools' AltIDTool, which the caller's interpreter must have), `lookup`, `swap` (the mirror connection is the caller's), `bmr_rows`, `confirmed_pairs` (the connection and its driver are the caller's), `uri_mapping`, `merge`, `length`, `mail`, `helpdesk`, `registry_fault`, `registry_children`, `registry_hold`, and `registry.operation_status` |
| `compare` | rapidfuzz | `eidr_core.compare` (imported at module load) |
| `bmr` | openpyxl | `eidr_core.bmr_io.read_sheet` / `open_sheet` / `write_sheet` / `subset_rows` (lazy). `read_headers` / `family_layout` / `families_for` / `template_for_creation_type` need no extra — they take an already-open worksheet or plain names |
| `aws` | boto3 | `eidr_core.secrets_loader` AWS path (lazy) |
| `scripts` | regex | `eidr_core.scripts` (lazy: `UNSPACED` and the import work without it; every function needs it) |
| `registry` | `eidr[client,trust]>=1.4.0` (the EIDR Python SDK, from PyPI, with truststore for system TLS trust) | `eidr_core.registry.get_registry_client` (lazy) |

Extras are additive: `eidr-core[compare,bmr]`.

### Dependency direction

```
consumers ──► eidr-core ──► eidr (the Python SDK, on PyPI)
```

The arrow points one way. The EIDR Python SDK is published to PyPI and
depends only on external packages — never on eidr-core. `eidr_core.registry`
is the model: it wraps `eidr.Client` and imports it lazily.

### For local development on eidr-core itself

```
pip install -e ".[dev]"
pytest tests/ -q
```

Note that an editable install freezes the distribution *metadata* at install
time, so `importlib.metadata.version("eidr-core")` can report a stale number
after a later `git pull`. `eidr_core.__version__` reads the checkout's own
`pyproject.toml` in that mode and is always current — trust it over
`pip show eidr-core`.

## Module map

| Module | Contents |
|---|---|
| `eidr_core.bmr_io` | Workbook surgery (writer primitives: HEADER_ROW, read/count/rightmost/expand family, transplant, fix_shared_strings) **+** the reader half — `open_sheet` (streaming context manager, lazy rows with absolute sheet row numbers), `read_sheet` (a `list()` over it), `read_headers`, sparse `family_layout`, shared `RepeatPlan`/`pad_groups` **+** the writer composition (0.29.0) — `write_sheet` over rows already mapped to `{column: value}`, `TEMPLATES`/`families_for`/`SCHEMA_MAX` (Template-22 facts, registry maxima from the schema), `template_for_creation_type` (routing), `header_map` (the header-row policy over a plain row). Mapping (what a row says) stays per consumer; the writer reports every value it could not place **+** `subset_rows` (0.30.0) — row-subset COPY of a BMR sheet onto a copy of the source workbook, template resolved from the tab name, conformance to `Template.headers` checked at emit, `blank_columns=` the one sanctioned edit |
| `eidr_core.bmr_map` | Standard record <-> Template-22 BMR row (B5, 0.49.0): `row_from_record` / `row_from_blocks` (record -> row, the documented defaults: Alt-ID promotion, main title, Party-ID-only Metadata Authority, Administrators from Provenance else the block), `record_from_row` (row -> self-defined record on `family_layout`), `select_blocks`, `PRODUCED_BASES` / `NEVER_PRODUCED` for template guardrails; `record_from_xml` / `record_to_xml` (registry XML <-> standard record, schema order, for `-bmrin` submissions). Routing, expansion, row IDs, parent resolution and Full construction stay in `bmr_io` / `inheritance` / the caller. Vendorable with `bmr_io`, `inheritance`, `ids`, `ordering`, `mddf_json` |
| `eidr_core.merge` | The merge engine (S3, `specs/merge-rules.md` 1.4.0): `merge(current, supplied, MergeOptions(), *, full=None)` -> `ChangeReport` (`changed`; `merged_xml`, the Modify in schema order; `changes` / `conflicts` / `skipped` keyed by the ruled field keys, Alt IDs as `alt_id:<type>\|<domain>`; `altid_lines`). The ruled rule table, the pre-process steps, the `RD:Pro;`/`AL:Pro;` rulings, the 2026-12-06 decisions (round lengths never replace, nor override an inherited length (1.3.0); a value identical to the inherited one not added; pass FullMetadata; the base is the modification base); the base keeps what no rule addresses, a deprecated language Type and an org SortName included (1.4.0); rule 18 on C5's helpers. Replace-class rules (2, 4 to 7, the title swap) under `replace=True` (1.1.0); nothing held. Caps, Alt ID types and patterns from the bundled schema. Pure; vendorable with `bmr_map`, `bmr_io`, `inheritance`, `ids`, `ordering`, `mddf_json`, `altidtool_io`, `normalize`, `codes` (a vendored copy passes `multi_form_domains`). Golden fixtures in `specs/merge_pairs/` |
| `eidr_core.verdicts` | BMR-Review's verdicts read back off an assessed and reviewed BMR sheet (C4, 0.53.0): `resolve_sheet` / `resolve_row` -> `Resolution` (CONFIRMED, NO_MATCH, UNRESOLVED, NEEDS_REVIEW, NOT_CLEARED, INVALID), `fill_map`, the reviewer's `RELATION:` line, `assigned_id_role` member/proposal. Vendorable with `bmr_io`, `ids` |
| `eidr_core.altid_audit` | The Alt-ID audit ladder (C5, 0.54.0): `audit_rows` / `audit` check a source's Alt IDs against the mirror and return the AltIDTool lines safe to write plus structured findings; `MirrorClient` is the batched reader on a connection the caller opens (no driver declared); `quarantine` row/alt_id; the `contributed` ledger gate |
| `eidr_core.mddf_json` | XML <-> JSON under the MovieLabs MDDF JSON Encoding Best Practice (0.70.0, `specs/mddf-json.md`): `xml_to_json` (the standalone form by default, or MovieLabs v9's API profile with `profile="api"` and named embedding, 0.97.0, spec 1.1.0, `SPEC_VERSION`; `api=True`, the pre-v9 API mode, is deprecated; arrays per parent type from the schema; signed XML refused unless `allow_signed=True`; a DOCTYPE refused), `json_to_xml` (schema order; null -> `<X/>` / `x=""`; both forms), `embed_xml` (UTF-8), `dumps` (the corpus byte form), `eidr_schema()` (EIDR 2.7.0 + EIDR's md 2.8, bundled; python-sdk's bundle is the source and this set follows it), `SchemaSet` for other schema files. Stdlib only, vendorable |
| `eidr_core.lookup` | Registry lookups against the mirror (C1, 0.57.0): `resolve_aliases` (`AliasResult` with outcome live/tombstoned/cycle/missing/exceeded), `live_status`, `claimants` / `claimants_of` (every identity claimant, never chosen), `seasons_under` (R9) |
| `eidr_core.confirmed_pairs` | The confirmed-pair history (C6): every adjudicated source-ID / EIDR-ID pair, confirmed or rejected, as append-only rows (a changed verdict gets an ending row; nothing is edited or deleted). `PairRecord`, the reference `ddl()` (PostgreSQL, DuckDB, SQLite), `record` / `end_pairs` with an `on_write` hook, `in_force` (as of any time), `history`, `is_confirmed` / `is_rejected` / `ever_rejected`, `follow_aliases` (through `lookup.resolve_aliases`, rows untouched), `pairs_from_verdicts` (C4 verdicts to pairs). Storage stays with each consumer |
| `eidr_core.pair_facts` | The OD-58 pair file (operator D22, 0.100.0): one TSV per source (`pair-facts.<wikidata|imdb>.<date>.tsv`), one row per confirmed (EIDR ID, source ID) pair with how it was confirmed and the source's release date, length, original languages, countries of origin and directors, each Wikidata value with the items it cites. Last column `pair_reference` (0.101.0): `<authority>:<reference>`, required on `external` rows, optional on `human` / `rule`, empty on `import`. `write` (refuses anything outside the format; EIDR language codes only, through the writer's `eidr_language`, which is `language_codes.eidr_code`), `read`, `latest`, `verify_facts`. eidr-wikidata and eidr-imdb write, eidr-dq reads and compares |
| `eidr_core.swap` | The non-Abstraction swap (C9, 0.59.0): `is_work_level` (an Abstraction, or a Compilation at either level; 0.116.0), `abstraction_ancestors`, `plan_swaps` (keep / swap / Help-Desk, `verified` never re-pointed), `swap_note` / `SWAP_NOTE` (the fixed form BMR-Review parses) |
| `eidr_core.bmr_rows` | Inbound BMR row helpers (C2, 0.60.0): the R1 unconfirmed-ID columns and `registry_ids_cell`, `number_families`, `chunk_rows` (at most 5,000 rows per file, Series trees whole), `join_notes` |
| `eidr_core.bulk_registration` | One registration process for every bulk ingest (0.134.0, `specs/bulk-registration.md`): `route` decides per row what is matched, what may be sent with forced accept and what is held; `write_workbooks` writes the sheets for python-tools' `BMRTool`; `combine_ids` gives one record the IDs of rows that are one work. Sends nothing. Needs the `bmr` extra only to write |
| `eidr_core.bulk_send` | The run that sends forced workbooks (0.144.0): one at a time through python-tools' `BMRTool`, every record read back and compared, stop above 1% |
| `eidr_core.vendor` | The vendoring mechanism (0.31.0, `specs/vendoring.md`) for packages that cannot depend on eidr-core (the SDK, the CLI tools): `python -m eidr_core.vendor sync|check --config vendor.toml` copies pinned-commit modules, rewrites imports to the consumer's package, refuses a module list not closed under imports, and `check` is the consumer's CI gate against drift. The copy imports with no other eidr-core file present. Stdlib only |
| `eidr_core.compare` | The L2 comparator library: field comparators (`COMPARATORS`, `FieldResult`), episode-aware `titles`, `nonlinear` accumulation; parameters via `set_params()`, driven by `compare-spec.json` (see `compare.spec`) **+** the Internal-title mechanism (0.40.0): when the registered parameters carry the OPTIONAL knob `INTERNAL_TITLE_DISCOUNT` (a number in (0, 1]), `cmp_titles` includes Internal-class titles with each such pair's similarity multiplied by it and records `internal_title_used` in the title meta; absent, behaviour is 0.39.0's exactly. Inert until BMR-Review lands the knob in a compare-spec version (`select_titles(include_internal=)`, `titles.is_internal`) |
| `eidr_core.normalize` | L1 normalization: fold/case/alias/numeral, name/title/code normalizers incl. `norm_country`/`canon_country`, date/duration parsing, `sanitize_field`, `word_alias.csv` **+** `norm_title(trailing_articles=)` (un-inverts `Matrix, The`), `title_numbers` (digits and any Roman numeral), `romanization_key` (transliteration-only folds), from LanguageTool |
| `eidr_core.scripts` | Unicode script profiling (`[scripts]` extra, regex): `char_script`, `profile` -> `ScriptProfile` (counts, dominant script, share, tokens, Kana over Han), `is_non_latin`, `UNSPACED`. Mechanics only; which language a script implies stays in LanguageTool |
| `eidr_core.ordering` | Canonical + display ordering key functions per the normalized-record spec (title three-bucket, alt-ID kind/value + display rule, ShortDOI test) |
| `eidr_core.altidtool_io` | AltIDTool input-line format (variable 3/4/5-col compose, tolerant parse; contract in `specs/altidtool-format.md`) **+** `parse_edit_line` / `AltIdRemoval` (spec v1.1, 0.32.0): the edit-file superset with removal lines **+** `multi_form_domains()` (spec v1.4, 0.39.0; v1.5, 0.43.0, adds operator-ruled entries: `mediafilm.ca`): the declared rule-6 exemption list, `altidtool_io/multi_form_kinds.json` (in the module since 2026-11-29, so a vendored copy carries it) **+** `format_removal`: the writer for the two removal lines v1.6 accepts, refusing every form `parse_edit_line` refuses **+** C5's per-Alt-ID identity helpers (`AltId`, `kind_key`, `is_audited`, `is_single_form`, `same_relation`, `IS_SAME_AS`), moved here from `altid_audit` (which re-exports them) so the merge engine can vendor them **+** `emission_problem` (refuses a supplied ShortDOI and a relation outside `ALT_ID_RELATIONS`, 2026-11-28) and `offered_once` (exact repeats out; one Kind+value under two relations named for withholding), shared by C5 and merge **+** `value_uri_problem` / `apply_altid_corrections`, extracted from eidr-wikidata's `bmr/validator.py` and applied by merge rule 18.7 **+** the actions dialect (spec v1.7, 0.94.0): `parse_actions` / `format_action` / `write_actions` / `action_problem` over a header-led TSV of seven actions (ADD, REMOVE, REMOVE_TYPE, REMOVE_DOMAIN, RETYPE, SET_RELATION, and `CLEAR_RELATION`, spec v1.8, 0.102.0) |
| `eidr_core.registry` | The SDK client factory (sandbox2 default, credential precedence incl. `.secrets.json` registry section, superparty gate, lazy SDK import) **+** `operation_status` — the three-way success / failed-with-reason / no-verdict-yet parse that mitigates an SDK defect where a rejected write can report as PENDING |
| `eidr_core.registry_hold` | The hold file that keeps two programs from writing whole registry records at the same time (and, since 0.137.0, a second one for runs that only create records, `create_hold_path`): `acquire`, `update`, `release`, `current`, `holding`. Standard library only and vendorable alone. Not an approval and not a security measure |
| `eidr_core.registry_fault` | `is_registry_fault(answer)`: is a failed write the registry's own fault (try again later) or the record's (a person looks). Standard library only and vendorable alone; `eidr_core.registry` re-exports it |
| `eidr_core.registry_children` | `read_children(client, eidr_id)`: the children the registry lists for a record now; a failure raises `RegistryUnreadable` and is never an empty list. Standard library only (the SDK is the caller's) and vendorable alone; `eidr_core.registry` re-exports it |
| `eidr_core.inheritance` | Full-record construction: what a child record inherits from its parent (schema `inheritedBaseObjectInfoGroup`) plus the four system-generated title patterns. Two shape adapters over one policy — `build_full_base` (registry JSON) and `build_full_record` (record objects) — plus a per-field **`provenance(rec)`** map — `{field: 'self' | 'inherited' | 'system'}`, carried on the returned record and `{}` for a record the builder never touched, so "unknown" stays distinguishable from "self". eidr-core imports neither consumer's model |
| `eidr_core.ids` | EIDR **Content ID** syntax + ISO 7064 Mod 37,36 check character (`check_character`, `is_valid_eidr_id`, `fault`) **+** Party (`10.5237/`), service (`10.5239/`) and user (`10.5238/`) IDs: `is_valid_party_id` / `is_valid_service_id` / `is_valid_user_id`, `category`, the `*_SUFFIX` / `*_RE` constants; `TOMBSTONE_ID` **+** `find_content_ids` / `CONTENT_ID_SEARCH_RE` (0.32.0): every content ID mentioned in free text, check-character-validated by default |
| `eidr_core.language_codes` | The EIDR language code for any code (operator D70; 0.101.0): LanguageCode's EIDR-code export (`exports/eidr-codes/`) packaged byte for byte and read offline, because the Language API's `?out=EIDR` is wrong for most languages. `eidr_code(code)` (`cmn` -> `zh-cmn`, `aa-DJ` stays `aa-DJ`; None when unknown, ambiguous or a split; a `pair_facts.EidrLanguage`), `resolve(code, *, scheme=None)` -> `Resolution` (status `eidr` / `case` / `equivalent` / `deprecated` / `ambiguous` / `unknown`, `candidates`), `generic_code`, `iso639_3`, `is_eidr_code`, `eidr_code_map()` for sweeps, `fingerprint()` / `manifest()`. Case-insensitive, answers in EIDR's spelling. Refreshed by `tools/sync_language_codes.py`, which checks every file against the export's manifest first. Stdlib only |
| `eidr_core.codes` | `normalize_country_code`, including the SU→SUHH crosswalk **+** `country_list` (0.60.0): XX only alone, empty means XX |
| `eidr_core.secrets_loader` | One secrets loader (AWS Secrets Manager + local `.secrets.json`, one section layout) |
| `eidr_core.length` | Movie or Short by length, and the estimate for a Movie with no length (operator rulings 2026-12-27 and 2026-12-28; extracted from eidr-imdb): `movie_or_short(referent, minutes)` (45 minutes or more is a Movie, no other type is switched), `estimate(referent, year)` (a Movie only, by release year), `refusal(...)` (why a row may not be registered for its length), `add_flag(extra)` (`AL:Pro;` once). `merge` rule 15 draws the same line, held equal by a test. Stdlib only |
| `eidr_core.mail` | One SMTP sender (operator ruling 2026-12-02; extracted from eidr-dq's `dq.emailing` and eidr-imdb's `helpdesk.send`): `send(message \| to/subject/body, *, config=None, dry_run=False)` -> the rendered message; `MailConfig` from the shared `smtp` secrets section (`from_secrets`, `load_config`); port 465 implicit TLS, else STARTTLS when `starttls`; login only with both credentials; every failure one `MailError` with the cause. Who receives mail (operator ruling 2026-12-08): three top-level secrets keys in every program's own file, `HELPDESK_TO` (mail that requires an action; support@eidr.org), `NOTIFY_TO` (informational; alerts@eidr.org) and `MAIL_REPLY_TO` (the Reply-To on both; alerts@eidr.org), read by `recipients(secrets, key)` and `reply_to(secrets)` with no fallback; `send(..., reply_to=...)`. Stdlib only. EIDR MCP keeps its own sender by ruling |
| `eidr_core.helpdesk` | The shared record-validation-error ledger and its daily Help Desk digest (operator requirement 2026-12-02, LanguageTool and ShortDOI first): `record_validation_error(eidr_id, message, *, source)` appends one JSON line to the shared ledger (never raises for I/O); `send_digest()` / `python -m eidr_core.helpdesk send` sends ONE "Record Validation Errors" email of the due IDs with their full messages, each ID at most once per 7 days, through `mail`. Ledger `HELPDESK_LEDGER`; the digest asks the Help Desk to act, so it goes to the secrets key `HELPDESK_TO` with Reply-To `MAIL_REPLY_TO` (both required, no environment variable, no built-in address). Once a day is the scheduler's job |
| `eidr_core.verify` | External-fact verification primitives — categorical, precision-aware comparison (release-date precision is the asymmetry that makes this a separate engine from `compare`) |
| `eidr_core.db_schemas` | Schema-contract assertions (`assert_tables`) against packaged manifests for the portfolio databases Four databases since 0.32.0: `imdb_snapshot_db` added (eidr-imdb); five since 0.126.0: `tvmaze_db` (eidr-tvmaze) |
| `eidr_core.external` | The shared external-source chassis: `FactCache` protocol + `Null`/`Dict`/`JsonFactCache` (0.35.0) implementations and the fact-dict contract; retry/backoff + endpoint failover (`external/failover.py`), which honours `Retry-After` on 429/503 (0.42.0: 5 s floor without the header; a caller-owned `cooldowns` memo, like the outage memo, keeps later calls in an operation off a cooling endpoint) **+** `RequestPacer(shared_scope=)` (0.61.0): one pace for every process on the machine **+** `external.wikimedia` (0.63.0, C8 part 1): Wikimedia's Action API rules once (`user_agent`, `action_api_pacer`, `action_api_json`) and SPARQL (0.65.0-0.66.0: `sparql_select` over WDQS with QLever as a per-request fallback, under the machine-wide `sparql_pacer`) **+** `external.wikidata` (0.64.0-0.66.0, C8 part 2-3): an entity read into BMR template fields (`bmr_facts`), `external_ids` with the OD-43 retired-ID rule, `imdb_qids` **+** `external.tmdb` (C8, TMDb): `TmdbClient` (`find_imdb`, `facts`, `credits`, `bmr_facts`) on the chassis, the caller's User-Agent, `credentials_from_secrets`, the machine-wide `tmdb_pacer` |
| `eidr_core.uri_mapping` | Alt ID resolvability over `uri_mapping.json` (extracted from eidr-wikidata): `UriMapping.resolvable(alt_type, domain, value) -> Resolvability(url, reason, kind, detail)`; `load(path, fetch_fallback=fetch_published)` for the `ui.eidr.org` published copy. Carries no copy of the data (R8) |

Per-source external clients are **not** here until a genuine second
consumer appears; each source has exactly one implementation home until
then. Wikidata reached that point (C8, 0.64.0: `external.wikidata`), and
TMDb did when eidr-imdb joined eidr-dq and BMR-Review (`external.tmdb`);
TVmaze did when eidr-tvmaze joined BMR-Intake (`external.tvmaze`, 0.123.0:
the transport and one machine-wide pace, because TVmaze limits requests per
IP address); TheTVDB has one client from the start, because the operator
named three uses at once (`external.thetvdb`, 0.143.0); IMDb has not.

## Repository layout

- `src/eidr_core/` — the LIBRARY tier.
- `specs/` — the SPEC tier: narrative contracts consumable from both Python
  and Node.js. See `specs/README.md`.
- `tests/` — deliberately thin: spec-driven modules are verified by
  consumers' conformance tests instead. Local tests cover the safety
  surfaces whose wrong answer is *silent* (`registry.operation_status`,
  `external.failover`, `inheritance`).

## Contributing

See [`CLAUDE.md`](CLAUDE.md) for the rules that govern changes to shared
code — in particular: propose a change before adopting it, and never ship a
consumer that depends on a proposal that hasn't landed here yet.

## License

MIT — free to use with attribution. See [`LICENSE`](LICENSE).
