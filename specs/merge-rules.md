# merge-rules — merging a supplied record into the current registry record

**Status: LANDED 1.4.0 (2026-12-13, eidr-core 0.103.0); document 1.4.4 (2027-01-01, wording only).** Implemented by
`eidr_core.merge` (S3, `merge.SPEC_VERSION` 1.4.0; a wording-only change
bumps this document's patch level and never the engine's version, operator
ruling 2026-11-29); golden fixtures under
`src/eidr_core/specs/merge_pairs/` (section 7); values pin
`tests/merge_rules_values_pin.json` (the two knobs, the rule order, the held
list and the field-key families, hashed per version by
`merge.spec_values_digest()`). This file is the canonical home of the rule
table as ruled on 2026-09-23 (register row "MergeTool design ... RULED"),
the operator's Pro-flag rulings of 2026-09-30, section 4.2 of 2026-10-02,
the field-key ruling of 2026-11-26 (section 5.1) and the rulings of
2026-11-28 that shipped or retired every held item (section 5) and closed
the open readings (sections 3.2, 3.3), and the operator's decisions of
2026-12-06 for the Python BMR tool's Merge (OC-19 Approximate Length, OC-20
inherited values, OC-21 the Registrant Extra separator, OC-22 the
modification base; eidr-core-ops `designs/python-bmr-REQUIREMENTS.md`), his
decision D67 of 2026-12-09 (OC-19's guard on an inherited length), and his
ruling of 2026-12-13 that Merge keeps what the record holds (section 1.1). From 1.0.0 it is
versioned exactly like `compare-spec.md`: eidr-core assigns the version, a
rule, knob or field-key change is a version bump with a new values-pin line
and regenerated fixtures, and consumers' conformance tests are the
propagation mechanism. Change history: section 8.

Sources: eidr-wikidata's design handoff of 2026-09-23 (sections 2 to 5), its
follow-up of the same day, python-tools' review of section 5 (no conflicts),
the eidr-core ruling of 2026-09-23, eidr-wikidata's two Pro-flag
handoffs of 2026-09-30, and the operator's confirmation of section 4.2
(2026-10-02).

## 1. Purpose and placement

The .NET BMR tool's Merge mode was the only implementation of "compare a
supplied record with the current registry record under merge rules; submit
nothing if nothing changes, a Modify if something does". It is .NET and it
loses Alt IDs (section 6). This spec replaces it.

| Piece | Home | State |
|---|---|---|
| The rules | this file | 1.4.0 (2026-12-13) |
| Engine `eidr_core.merge` | eidr-core; pure (no I/O, SDK or registry), stdlib `xml.etree` only so it can be vendored (closure `merge`, `bmr_map`, `bmr_io`, `inheritance`, `ids`, `ordering`, `mddf_json`, `altidtool_io`, `normalize`, `codes`; tests/test_vendor.py) | built (S3, 2026-11-26) |
| BMR row to supplied record (B5) | eidr-core, from XML_to_JSON; acceptance criteria are python-tools' interface (register, 2026-09-23) | built: `bmr_map.record_from_row` (0.49.0), families read sparsely on `bmr_io.family_layout` |
| `MergeTool` (public CLI) | python-tools, vendoring `merge`, `bmr_io` and B5 through `vendor.toml` | not built (S4) |
| Unattended caller | eidr-wikidata, for confirmed Wikidata to EIDR pairs (`bmr_confirmed_*.xlsx`) | not built (S6) |
| Identity gate (audit / subset / resolve) | BMRtoAltID, narrowed and renamed; its output is the verified sheet MergeTool takes | S5, after S4 |

"Supplied" is the sheet row's record. "EIDR" is the current registry record
fetched for the Modify: its **modification base**, the registry's own
editable form of the record and exactly what a Modify replaces, which the
caller fetches from the registry (python-tools: GetModBaseTool), not a
resolve of the self-defined view (operator OC-22, 2026-12-06).

### 1.1 Engine contract (from v1)

```
merge(current, supplied, MergeOptions(replace=False, altids_only=False,
                                      multi_form_domains=None), *, full=None) -> ChangeReport
```

`current` is the registry's XML for the record and must hold its
`SelfDefinedMetadata`, which is the modification base (above); it may also
hold the `FullMetadata` (a resolve message carrying both), or `full=` gives
it. The FullMetadata is read for comparison only, to know what the record
inherits (section 4.2): no value in it reaches `merged_xml` unless the
supplied record carries it too (tests/test_merge.py checks this). `supplied` is XML (a
self-defined or full block, or a creation element such as `Basic`) or a
standard record from B5 (`bmr_map.record_from_row`). A `FullMetadata`
without its `SelfDefinedMetadata` is refused: the .NET tool merged into
FullMetadata and submitted it, baking inherited values into the record.

| `ChangeReport` field | Meaning |
|---|---|
| `changed` | `False` means the caller submits nothing |
| `merged_xml` | the modification base with the edits applied, every element in schema order; `None` when `changed` is `False` |
| `changes` | `(rule, field, action, old, new, value)` per edit, in rule order; `field` is the key of section 5.1, `action` is `add`, `replace` or `remove`, `value` the normalised value |
| `conflicts` | `(rule, field, code, detail)`, e.g. `ALT_ID_RELATION_CONFLICT`; never written |
| `skipped` | `(rule, field, reason)`, e.g. "similar title present" |
| `altid_lines` | one AltIDTool line per Alt ID rule 18 added (18.6); empty when the record has no ID |
| `spec_version` | this file's version |

`merged_xml` is written in `bmr_map.record_from_xml`'s normal form, and that
is intended: a Modify carries the registry's canonical form. Reading the
modification base drops a duplicate language (same code and mode) and empty
elements, and writing it puts every element in schema order. Those
normalisations are not rule edits and no `Change` reports them; they reach
the registry only when some rule's edit makes `changed` True (a record whose
only defect is one of them is not submitted).

Merge never silently deletes what the record holds (1.4.0, operator
2026-12-13: "We're deprecating the language type, so it's OK if it does not
appear in the templates. For Merge, keep it if it already exists in the
record (Merge does not silently delete data)."). The modification base is
read with `record_from_xml(..., language_type=True)`, so:

* A deprecated language `@type` on the base stays on its entry. An entry is
  identified by (code, mode): the Type stays with it wherever the supplied
  record lists that language, and through rule 2's change of mode to
  `Visual` (the same entry). When copies of one (code, mode) differ in Type,
  the surviving entry (the first) keeps the first Type any copy states.
* A supplied Type is never written. The supplied record is read without it,
  so a language rule 9 or 10 adds has none, and no rule sets or changes a
  Type. A Type is not a field of section 5.1 and no `Change` names it; a
  record whose only difference from the supplied one is a Type is not
  changed.
* An Associated Org keeps every part of `md:OrgName-type` it holds:
  `DisplayName`, `SortName`, each `AlternateName`, and the `organizationID`,
  `idType` and `role` attributes. Until 1.4.0 the reader dropped the
  language `@type` and the org's `SortName`, so any merge that changed
  something else deleted them from the registry.

The report is a contract from v1 (ruled 2026-09-23): MergeTool's `-f json`
output (`ChangeReport.as_dict()`) and eidr-wikidata's two-phase contribution
ledger read it. `detail` and `reason` are prose for a human and are not part
of the contract; the codes and keys are.

`MergeOptions.multi_form_domains` is rule 18.5's exempt set: `None` reads
`altidtool_io.multi_form_domains()`, which a vendored copy cannot (package
data), so a vendoring caller passes the set; it is read only when a
Proprietary identity value needs it.

### 1.2 Switches (MergeTool; all existing suite switches)

| Switch | Effect |
|---|---|
| *(none)* | add-only rules; writes by default, like every suite tool (no `--apply`) |
| `--replace` | also runs the replace-class rules (class `replace` below: 2, 4, 5, 6, 7 and the post-process title swap `post.1`), `MergeOptions(replace=True)`. Held in 1.0.0 (the engine raised); shipped in 1.1.0 on the operator's ruling of 2026-11-28 ("Ship fixed"), section 5 |
| `--altids-only` | rule 18 only (BMRtoAltID's standard mode, which retires once shown equivalent on a real sheet); wins over `--replace` |
| `--dryrun PREFIX` | write what would be submitted; submit nothing |
| `-dd accept` | forced de-dupe Accept; superparty only, otherwise an error (no `--accept` alias: operator, 2026-09-23, "keep with the established conventions") |
| `--registry` / `-c` | required; no default registry |

## 2. Comparison classes

| Class | Applies to | Rule |
|---|---|---|
| exact | controlled vocabularies: Mode, codes, classes, ReferentType, types, relations | equal after case-fold |
| normalized-exact | countries, language codes, org IDs, roles | strip diacritics and punctuation, normalize whitespace, upper-case, then equal |
| per rule 18 | Alt IDs | NOT normalized-exact (the .NET class, deliberately not carried): the Kind `(Type, Domain)` is compared exactly, the domain as the registry stores it, and the value under BMRtoAltID's rules -- see 18.1 |
| fuzzy | every other text field: titles, director/actor display names (nickname-in-quotes tolerant), org names | normalize as above, then Levenshtein distance; "different" means distance > `FUZZY_THRESHOLD` |

| Constant | Value | Status |
|---|---|---|
| `FUZZY_THRESHOLD` | 4 | the .NET constant, carried verbatim; a reviewable knob, NOT a ruling |
| `FUZZY_THRESHOLD_ORG` | 6 (org names, "Company"/"Co") | the .NET constant, carried verbatim; a reviewable knob, NOT a ruling |

An add rule adds a supplied element only when its condition holds against
**every** existing element, those it added in the same merge included (so a
value supplied twice is added once). Per-family caps are the `maxOccurs` of
the bundled EIDR 2.7.0 schema (`common.xsd`, and EIDR's `md-v28-eidr.xsd`
for SequenceInfo), read by the engine, never the .NET hardcoded caps; a value
refused at a cap is reported in `skipped`.

The normalisation is the .NET `CompareString.Compare`: diacritics folded
(`normalize.ascii_fold`, the portfolio's fold, standing in for the .NET
`ascii-fold.txt` table), its punctuation table (`&` reads `and`, dashes become
spaces, the rest go), whitespace collapsed, upper-cased.

## 3. The rules

Baseline is the .NET order and semantics ("verbatim first") with the
operator's 2026-09-23 revisions applied. Rules run in this order. The
unattended path is add-only; class `replace` runs only under `--replace`.
Rule 15's flagged replace is NOT replace-class: it replaces a value the
record itself flags as a placeholder, and runs unconditionally. Section 4
modifies rules 4, 5, 6, 15 and 17; read it with the table. Rule ids are
strings: `1a` runs after `1` (its .NET position), `post.1` after `28`.

| # | Rule | Field(s) | Behaviour | Class |
|---|---|---|---|---|
| 1 | ReplaceTitleLanguage | title `@lang` | EIDR title lang `und` and a supplied title with a real lang that is normalized-exact the same text: copy the lang | add |
| 1a | AddTitleClass | title `@titleClass` | an EIDR title (main, then alternates) with no `titleClass` takes the class of the first supplied title (main, then alternates) with normalized-exact equal text that carries one. Never overwrites a class; never copies onto or from a system-generated title (1.1.0, operator 2026-11-28) | add |
| 2 | ReplaceMode | Mode | overwrite from supplied; then, if the final Mode is `Visual`, set every OriginalLanguage/VersionLanguage `@mode` to `Visual` and discard resulting duplicates. A supplied Mode identical to the one the record inherits is not written (section 4.2) | replace |
| 3 | AddMissingTitle | AlternateResourceName | add each supplied title fuzzy-different from every EIDR title (primary and alternates) | add |
| 4 | ReplaceReleaseYear1 | ReleaseDate (year) | supplied year < EIDR year - 1: overwrite. Not when supplied carries `RD:Pro;` (section 4) | replace |
| 5 | ReplaceReleaseYear2 | ReleaseDate | supplied full date whose year <= EIDR's year-only value: overwrite with the full date. Not when supplied carries `RD:Pro;` | replace |
| 6 | ReplaceReleaseDate | ReleaseDate | both full, supplied earlier: overwrite. Not when supplied carries `RD:Pro;` | replace |
| 7 | ReplaceCountryOfOrigin | CountryOfOrigin[1] | EIDR `XX`, supplied neither `XX` nor `AQ`: overwrite | replace |
| 8 | AddMissingCountryOfOrigin | CountryOfOrigin | add supplied codes not present (normalized-exact); then, if the list holds `XX` plus anything else, drop `XX`. Rules 8 to 13 on a field the record inherits: section 4.2 | add |
| 9 | AddMissingOriginalLanguage | OriginalLanguage (+`@mode`) | add (code, mode) pairs not present; then drop `und` if anything else is present, and drop `zxx` if anything else is present. 8 runs before 9, so `XX` + `zxx` keeps `zxx` | add |
| 10 | AddMissingVersionLanguage | VersionLanguage | as rule 9 | add |
| 11 | AddMissingAssociatedOrg | AssociatedOrg | add when no (orgID normalized-exact, or name fuzzy) + role match is present | add |
| 12 | AddMissingDirector | Credits/Director | add when the DisplayName is fuzzy-absent (nickname tolerant) | add |
| 13 | AddMissingActor | Credits/Actor | as rule 12 | add |
| - | SetStructuralType | StructuralType | retired (1.1.0, section 5) | - |
| 14 | SetPublicationStatus | Status | skipped: the registry will not allow it | - |
| 15 | ReplaceApproxLength | ApproximateLength, RegistrantExtra, ReferentType | **Replace** (OC-19, 1.2.0): the supplied length replaces the record's own when the supplied record has one, the SUPPLIED RegistrantExtra does not contain `AL:Pro;`, and the supplied length is not a whole multiple of 10 minutes (a round figure is taken as an estimate); `AL:Pro;` then leaves the record's RegistrantExtra. Under `--replace` that is the rule. Add-only keeps the 2026-09-30 flagged replace (only a length the record flags `AL:Pro;` is replaced) under the same OC-19 guard. **Add:** a record with no length of its own takes the supplied one; one that inherits a length takes it only when it differs from the inherited one and passes OC-19's guard: a supplied length that is a whole multiple of 10 minutes never overrides an inherited length (1.3.0, D67; section 4.2). Never brings in a supplied length flagged `AL:Pro;` (section 4). ReferentType is preserved, except `Movie` with resulting length < 45 min becomes `Short`, and `Short` with resulting length >= 45 min becomes `Movie` | add (+ replace: flagged in add-only, OC-19 under `--replace`) |
| 16 | AddMissingDescription | Description + DescriptionLanguage | supplied has a description and EIDR has none: add the description AND its language (one is invalid without the other) | add |
| 17 | AddMissingRegistrantExtra | RegistrantExtra | parse both sides at `;` into `key:value` pairs (the final pair may lack its `;`, OC-21); every pair written ends with `;`; add supplied pairs whose key is absent in EIDR; honour removals other rules make (`AL:Pro;` by rule 15, `RD:Pro;` when a replace-class date rule replaces a provisional date). Never copies a supplied `RD:Pro;` or `AL:Pro;` (section 4) | add |
| 18a | AddMissingMetadataAuthority | Administrators/MetadataAuthority | restored (was commented out): add party IDs not present, schema cap | add |
| 18 | AddMissingAlternateID | AlternateID | BMRtoAltID's rules, section 3.1 (an intentional departure from verbatim) | add |
| 19 | AddMissingSeriesInfo | SeriesInfo flags | skipped: SeriesInfo must already exist on a Series | - |
| 20 | AddMissingSeriesClass | SeriesInfo/SeriesClass | add all when EIDR has none | add |
| 21 | AddMissingEndDate | SeriesInfo/EndDate | add the supplied date when EIDR has none (a Series has no parent, so section 4.2 does not apply); fixes the dead .NET condition | add |
| 22 | AddMissingSeasonNumber | SeasonInfo/SequenceNumber | add when EIDR has none | add |
| 23 | AddMissingSeasonClasses | SeasonInfo/SeasonClass | add every supplied class not present (exact) | add |
| 24 | AddMissingEpisodeClasses | EpisodeInfo/EpisodeClass | add every supplied class not present (exact; no fuzzy) | add |
| 25 | AddMissingDistributionNumber | SequenceInfo/DistributionNumber | add when EIDR has none | add |
| 26 | AddMissingHouseNumber | SequenceInfo/HouseSequence (+domain) | add when EIDR has none | add |
| 27 | AddMissingAlternateNumbers | SequenceInfo/md:AlternateNumber | add when the (number, domain) pair, case-insensitive, is not present | add |
| 28 | AddMissingTimeSlot | EpisodeInfo/TimeSlot | add when EIDR has none | add |

### 3.1 Rule 18 — Alt IDs (BMRtoAltID's rules)

The identity model is `specs/altidtool-format.md`, "Identity, relation and
what already on the record means" (v1.2, 2026-09-23; rule 6 at v1.4). It is
cited, not restated; where this list and that file disagree, that file wins.

| # | Rule |
|---|---|
| 18.1 | Identity is Kind + value. Kind = `(Type, Domain)` compared exactly, the domain as the registry stores it; a null Domain matches only a null Domain. Never by resolved URL; never a `uri_mapping.json` collision check (register R8, closed) |
| 18.2 | "Already present" is Kind + value + relation. A blank relation, the mirror's `''` and `NULL` all read as `IsSameAs` (ruled into this spec 2026-09-23; a consumer must be right under either stored value) |
| 18.3 | Same Kind + value, same relation: skipped silently (no change) |
| 18.4 | Same Kind + value, different relation: `ALT_ID_RELATION_CONFLICT` in `conflicts`, not written, per Alt ID; the row's other Alt IDs still go. Never re-add a present value under a second relation; never hide one |
| 18.5 | Same-kind conflict (altidtool-format.md rule 6; ruled into the engine 2026-09-23): a supplied `IsSameAs` value whose Kind EIDR already holds under `IsSameAs` with a DIFFERENT value is withheld and reported as a conflict, never written, except on the Kinds `eidr_core.altidtool_io.multi_form_domains()` declares (v1.4; ruled entries v1.5, `src/eidr_core/altidtool_io/multi_form_kinds.json`). The engine calls the function; it keeps no copy of the list |
| 18.6 | Every AltIDTool-format line (the `--altids-only` report) is composed by `eidr_core.altidtool_io.format_line` |
| 18.7 | Values are validated with the AltIDTool rule set already in the portfolio (URI-safe value, named-type regex after corrections, length); the engine reports, never silently drops, and a correction it applies is reported too (3.3) |

### 3.2 Pre-process (on the fetched EIDR record; ON in v1, benign de-dup)

Remove alternate titles equal to the primary; remove duplicate directors,
actors, org party IDs and metadata-authority IDs; `CleanCountryOfOrigin`;
`CleanStructuralType`. Rule ids `pre.1` to `pre.7` in that order. Equal is
normalized-exact. `pre.1` compares an alternate with the main title and the
earlier alternates only (the .NET compared it with every earlier sibling, so
an alternate "Movie" went beside ReferentType Movie). `pre.4` compares
(role, party ID) among orgs with `idType` EIDRPartyID; an org without one is
never a duplicate. `pre.6` verbatim: a lone `AQ` becomes `XX`; with more than
one country every `XX` goes. `pre.7` verbatim: a Season or Series is an
Abstraction, and so is a record whose SeasonInfo names no Parent.

A pre-process edit is a `Change` like any other and makes `changed` True: a
pre-process-only edit is a Modify (RULED by the operator, 2026-11-28,
verbatim: "Where is the cleanup being run? If it's in data obtained from an
external source, then only the cleaned record would be submitted to the
registry. If it's data obtained from the mirror or the registry, then it
will need to be corrected in the registry (which takes a Modify).").
Pre-process runs on the fetched EIDR record, so its edits are registry
corrections. The supplied side needs no cleanup pass: it is never submitted
as it stands, and the add rules add a value supplied twice once (section 2).
The fixture `pre_process/pre1-alternate-equal-to-main-removed` pins a
pre-process-only Modify.

### 3.3 Readings settled when the engine was built (1.0.0, 1.1.0)

Where the table leaves a choice open, the engine reads it so; the .NET
source (`CompareEidrRecord.cs`, read 2026-11-26 and 2026-11-28) settled each
where it could, and this file governs where they differ. None is open.

| Rule | Reading |
|---|---|
| 1 | the first supplied title (main, then alternates) with a real lang and the same normalized text wins |
| 1a | the .NET rule never fired (it tested `titleClass` as a child element; it is an attribute) and its condition never compared the titles' text; both fixed. An EIDR title whose class differs from a same-text supplied title's is reported as skipped |
| 2 | the .NET `ReplaceMode`: a non-empty supplied Mode that differs (exact class) overwrites. "Final Mode Visual" is read at rule 2's position: every language then present takes `@mode` `Visual`, a language with no mode included, and the later copy of a resulting duplicate (same code) goes. Rules 9 and 10 run after it and still add a supplied language in another mode (a supplied record contradicting its own Mode) |
| 4, 5, 6 | the .NET conditions: 4, both year-only (`yyyy`) and supplied < EIDR - 1; 5, EIDR year-only and supplied a full date (`yyyy-mm-dd`) whose year <= EIDR's; 6, both full dates and supplied earlier. A `/`-separated date is no schema date and fires none. They run in order on the current value. When a condition holds and section 4 stops it (supplied `RD:Pro;`; an inherited date), the rule reports a skip, as rule 15 does; a record with a parent, no own date and no FullMetadata given is skipped ("unknown") by each rule whose supplied shape it is. Replacing a date the record flags `RD:Pro;` removes that flag (a `Change` of the same rule), and rule 17 does not put an `RD` pair back |
| 7 | the .NET `cond_CoOAQnotAQ` on the first country of each side; after pre.6, EIDR's `XX` is a lone placeholder, so rule 7 replaces it in place and rule 8 adds the rest |
| 3 | a supplied main title counts as a candidate alternate; a near match (distance 1 to `FUZZY_THRESHOLD`) is reported as skipped, an exact one is silent; a system-generated supplied title is never added |
| 8 | a supplied `XX` is never added (the .NET `cond_CountryMismatch`) |
| 9, 10 | a supplied `und` is never added (`cond_OriginalLanguageMatch`); "drop `und`/`zxx` if anything else is present" is read **within one mode**, as the .NET `CleanOriginalLanguage` reads it, so a silent Audio track beside Visual intertitles keeps both. Where the .NET kept `zxx` and dropped the rest, this table drops `zxx` |
| 11 | roles must agree (normalized-exact); then both party IDs present: they decide; otherwise both names present: fuzzy on `FUZZY_THRESHOLD_ORG` (the .NET used `FUZZY_THRESHOLD` when only the supplied org had an ID); a supplied org with neither is ignored |
| 12, 13 | the .NET nickname steps verbatim: full names, then without the first quoted span, then from the first quote on |
| 15 | the .NET round-figure replacement (EIDR 10, 15, 30, 60, 90 or 120 minutes replaced by a non-round supplied value) is not carried; OC-19 (1.2.0) looks at the SUPPLIED value instead: a supplied length that is a whole multiple of 10 minutes, or that cannot be read as a length, never replaces one on the record (reported as skipped when the replace would otherwise have run). **The 2026-09-30 flagged replace and OC-19:** a record flagged `AL:Pro;` with an unflagged supplied length that is a multiple of 10 used to be replaced; under 1.2.0 it is not, because the operator's newer rule wins, and its length and flag stay. In add-only mode an unflagged record length is still never replaced (OC-19 runs in full under `--replace`, the Python BMR tool's "adds and replaces", OC-9). The Movie/Short switch applies only when rule 15 changed the length; an inherited length identical to the supplied one adds nothing, a differing one is added as the record's own (since 1.2.0; until then it was reported as skipped) unless OC-19's guard stops it: since 1.3.0 (operator D67 "(a)", 2026-12-09) a supplied length that is a whole multiple of 10 minutes, or that cannot be read as a length, never overrides an inherited length either, in add-only mode and under `--replace` alike, and is reported as skipped. A non-round differing length is added as before, and a supplied `AL:Pro;` length is still never brought in. The guard protects a length that exists: a record that inherits none (a FullMetadata given without one) takes a round length as before; a record with a parent, no own length and no FullMetadata given is skipped ("unknown"), never filled |
| 16 | a supplied description without a language is skipped (one is invalid without the other) |
| 17 | tokens split at `;`, each `key:value` split at the first `:`; keys compare case-insensitively; a key present with another value is reported as skipped; the result is written `k:v; k:v;`. OC-21 (operator 2026-12-06): the `;` is required when a value is written and may be missing after the final pair of an existing value without that being an error, so `RT:Podcast` reads as one pair and a merge that adds to it writes `RT:Podcast; XY:Z;` (fixture `rx-final-pair-without-semicolon`). A RegistrantExtra no rule edits is not rewritten. `bmr_map.record_from_row` adds a missing final `;` to the row's value when it builds a record (0.97.0) |
| 18 | C5's relation-aware rules (2026-11-24) on the supplied side too: an exact repeat is written once; one Kind+value offered under two relations withholds every copy (`ALT_ID_RELATION_CONFLICT`); two identity values of one single-form Kind offered together are both withheld (`SAME_KIND_CONFLICT`); a value under a non-identity relation never makes a rule-6 conflict. The helpers are C5's own (`altidtool_io.AltId`, `kind_key`, `is_audited`, `is_single_form`, `same_relation`, and since 1.1.0 `offered_once`, the one implementation of the repeat/two-relation rule, which C5 calls too), and tests/test_merge.py runs the same cases through both and compares |
| 18.7 | in order: eidr-wikidata's corrections (`altidtool_io.apply_altid_corrections`, extracted 1.1.0: `AMG` first letter upper-cased; an `ISAN` of twelve characters without dashes and spaces becomes `Proprietary` in `isan.org/serial`), each reported in `skipped` under the key the value was supplied with, the corrected value then judged and added as any other; `altidtool_io.emission_problem`, the check C5 and BMRtoAltID refuse through too (no Type `MISSING_ALT_ID_TYPE`; a supplied `ShortDOI`, which the registry assigns, `ALT_ID_SYSTEM_ASSIGNED`; a non-blank relation not exactly one of the schema's, `ALT_ID_INVALID_RELATION`; non-ASCII `NON_ASCII_VALUE`); then the schema: a known type (`ALT_ID_UNKNOWN_TYPE`), a value present and within `string1024Type`, each named type's patterns and `maxLength` (`ALT_ID_INVALID_VALUE`), a Proprietary domain present and matching `constrainedURIType` (`ALT_ID_MISSING_DOMAIN`, `ALT_ID_INVALID_DOMAIN`); last, on a Proprietary value only, eidr-wikidata's URI-safety check (`altidtool_io.value_uri_problem`, extracted 1.1.0: internal whitespace, `{ } [ ] \| \ ^` backtick and angle brackets, entity-reference syntax; `ALT_ID_INVALID_VALUE`). A named type is held to its schema pattern instead (a SICI-style DOI holds `<` and `>`). eidr-wikidata's source policies (excluded domains, a Wikidata property as domain, its case-insensitive copy of the patterns) stay in eidr-wikidata |
| post.1 | the swap (section 3.4) compares primary language subtags case-insensitively (`en-US` fits `en`); OriginalLanguage is the merged record's own, else the FullMetadata's (inherited counts as present, 4.2); the special codes `und`, `zxx`, `mul`, `mis` give no signal (so an `und` alternate is never promoted). No OriginalLanguage or no fitting alternate: nothing, silently; several fitting alternates, or a system-generated title on either side: a `skipped` entry on `title:primary`. The swap exchanges the two elements' whole content and keeps the alternate's position. It is reported per element and attribute, main title first: `title:primary` and `title:alternate` (`replace`, old and new text), then `title_language:*` and `title_class:*` where they differ (`replace`, or `add`/`remove` where one side had none), each with `value` the element's new text |
| 20, 21 | a Series without a SeriesInfo block gets one; SeriesClass occurs once in the schema, so "add all" adds the first |
| 22 to 28 | apply only where the record has the info block (SeasonInfo, EpisodeInfo); SequenceInfo is created inside an EpisodeInfo that lacks it |

### 3.4 Post-process

| .NET step | v1 |
|---|---|
| `CorrectMismatchedTitleLanguageCountryOfOrigin` (meant to swap the primary title with an alternate when the primary's lang does not match the first country; executed only `rn.Value = arn.Value`, so the alternate's TEXT went into the primary, which kept its `lang`, the alternate stayed, and with no `break` the last match won) | `post.1`, replace-class, corrected (1.1.0, operator 2026-11-28): swap the main title with an alternate only when the main title's language fits NONE of the record's OriginalLanguage codes (the operator chose OriginalLanguage over Country of Origin) and EXACTLY ONE alternate's does; the two exchange their whole content (text, `lang`, `titleClass`); never a system-generated title. Readings in 3.3 |
| `CorrectTransliteratedTitle`, `RemoveSeasonEpisodeRecord` | stubs in .NET; not ported |

## 4. Data-quality flags on the supplied side (operator, 2026-09-30)

`RD:Pro;` and `AL:Pro;` in RegistrantExtra mark an uncertain or estimated
Release Date or Approximate Length. The rule table as ruled on 2026-09-23
read them on the EIDR side only. On the SUPPLIED side they are instructions
to the merge.

The operator, 2026-09-30, verbatim (relayed by eidr-wikidata):

> Continue using RD:Pro; and AL:Pro; to mark the use of uncertain or
> estimated data from an external source. This will be used if a new
> record is created from the resulting BMR sheet. If we use data merge to
> augment existing records, the tags indicate that those values should not
> be brought into the EIDR record and that the existing values should be
> retained.

> Release Date and Approximate Length are required fields, so they will
> always be present in every record (inherited or self-defined).
> Provisional (Pro) values are only recorded when a better value is not
> available for a required field, so the situation of a Pro-flagged value
> populating an Empty field in an EIDR registry record will never come up.

The operator, 2027-01-01, verbatim (given to eidr-metadata-sources, OD-105a),
on which supplied values carry the flags. The programs that write the rows
apply it; nothing in this engine changes:

> When a source provides a direct value, do not mark it, even if it's a
> timeslot duration. When a value has been estimated or defaulted based on
> other rules, mark it as provisional. In rare cases, a source itself may mark
> a value as estimated/provisional, in which case so will we. We must also do
> this when converting from durations given in feet, meters, or reels to
> minutes (...).

### 4.1 Effect on the rules

| Rule | Supplied row carries | Effect |
|---|---|---|
| 4, 5, 6 | `RD:Pro;` | do not fire; the existing date is retained (also under `--replace`) |
| 15 | `AL:Pro;` | never brings in the supplied length; the existing length is retained |
| 15 | no flag, a length that is a whole multiple of 10 minutes, the record inheriting a differing length | not added; the record keeps inheriting (1.3.0, operator D67, 2026-12-09; section 4.2) |
| 15 | `AL:Pro;`, EIDR also flagged `AL:Pro;` | EIDR's value stays (and so does its flag) |
| 15 | no flag, EIDR flagged `AL:Pro;` | replace and drop EIDR's flag, when the supplied length is not a multiple of 10 minutes (OC-19, 1.2.0); a round supplied length leaves both |
| 17 | `RD:Pro;` or `AL:Pro;` | never copied onto the record: the flag describes the supplied value, which rules 4 to 6 and 15 declined, so copying it would mark the record's own retained value as an estimate |
| 17 | `RT:Podcast;`, `RT:MusicVideo;` | unaffected; still eligible |
| all | a `Pro`-flagged supplied value against an empty EIDR field | no gap-fill branch exists: Release Date and Approximate Length are required and always present (inherited or self-defined) |

### 4.2 Inherited values (RULED by the operator: 2026-10-02, revised 2026-12-06)

**1.2.0 (OC-20, operator 2026-12-06), verbatim:** "Merge does not fill in a
missing inheritable value with a value that is identical to the current
inherited value." The requirements state the other half (R-MERGE-4): "when
the row's value differs from the inherited one, it is added as the record's
own value". This replaces the 2026-10-02 ruling ("Yes. Inherited counts as
present.") for the fill decision: an inherited value is still what the
supplied one is compared with, but it no longer stops a differing value
being added. The engine needs the full record (`eidr_core.inheritance`'s
fields, `INHERITABLE_FIELDS`) to know what is inherited; FullMetadata is read
for that comparison only.

For an inheritable field the record does not hold itself:

| Rule | Field | 1.1.0 | 1.2.0 |
|---|---|---|---|
| 15 | ApproximateLength | an inherited length counted as present: nothing added, a differing one reported as skipped | identical: nothing (the record keeps inheriting); differing: added as the record's own (`AL:Pro;` on the supplied side still stops it); since 1.3.0 a differing length that is a whole multiple of 10 minutes is not added either (below) |
| 4, 5, 6 (`--replace`) | ReleaseDate | compared with the inherited date and never overridden (skipped) | compared with the inherited date; where the rule's condition holds, the supplied date is added as the record's own (action `add`); where it does not, nothing |
| 2 (`--replace`) | Mode | a supplied Mode was written whenever the record had none of its own | a supplied Mode identical to the inherited one is not written |
| 8, 9, 10, 11, 12+13 | CountryOfOrigin, OriginalLanguage, VersionLanguage, AssociatedOrg, Credits | compared with the record's own values only, so an inherited value was added as the record's own | see below |
| post.1 | OriginalLanguage (read) | an inherited OriginalLanguage is the swap's signal | unchanged (a reading, not a fill) |
| 3, 16, 17, 18, 18a, 20 to 28 | AlternateResourceName, Description, RegistrantExtra, AlternateID, Administrators, ExtraObjectMetadata | not inheritable | unchanged |

Rules 8 to 13 add to LIST fields, and inheritance is per field (rule 3 of
`eidr_core.inheritance`): one value of the record's own stops the whole
inherited list. Credits is one field holding both Director and Actor, so
rules 12 and 13 decide together. So, where the record inherits the field:

* every supplied value is among the inherited ones (the rule's own
  comparison): nothing is added, silently;
* the supplied record brings something new AND every inherited value: the
  rule runs and the supplied values become the record's own (they are the
  supplied record's values, so nothing is copied from the parent);
* it brings something new but lacks an inherited value: nothing is added and
  the rule reports a skip naming what is lacking, because adding would stop
  the record inheriting that value, and Merge never removes a value because
  the row leaves it blank (R-MERGE-7).

**1.3.0 (operator D67, 2026-12-09), the question and his answer "(a)":** "your rule says a row's Approximate Length replaces the record's when the row has no `AL:Pro;` and the value is not a multiple of 10. As built, that guard protects a length the record holds itself. For a child that only inherits its length (an Episode inheriting 30 minutes from its Series), a differing row value is added as the Episode's own length even when it is round (for example 40). Choice (a): apply the same guard there too: a round row value never overrides an inherited length." Adding a differing length as the record's own overrides the inherited one, so it takes the guard a replace of an own length takes. Rule 15, where the record inherits a length and the supplied one differs from it:

| Supplied length | 1.2.0 | 1.3.0 |
|---|---|---|
| flagged `AL:Pro;` | skipped, not added | unchanged |
| unflagged, not a multiple of 10 minutes | added as the record's own | unchanged |
| unflagged, a multiple of 10 minutes, or unreadable | added as the record's own | skipped, not added (the record keeps inheriting) |

In both modes (the add runs in add-only and under `--replace` alike). A length the record holds itself is unchanged by 1.3.0. A record that inherits no length (a FullMetadata given without one) is not overriding anything and takes a round length as before; an identical length adds nothing, as before.

A record with a parent, none of its own in the field and no FullMetadata
given is skipped ("unknown") by each rule whose field the supplied record
fills; rule 15 has done this since 1.0.0, rules 8 to 13 since 1.2.0. Rule 21
(SeriesInfo/EndDate) is unaffected: it applies to a Series, which has no
parent to inherit from.

Until 1.2.0 (2026-10-02 to 2026-12-06), for rule 15 and the date rules 4
to 6, an inherited value counted as present and was the record's value for
the comparison, so a supplied value never overrode inheritance; eidr-wikidata
proposed that reading and the operator confirmed it on 2026-10-02.

## 5. Held for review

Nothing is held since 1.1.0 (`merge.HELD_RULES` is empty). The S3 report of
2026-11-26 listed what each held item would have done on the fixture pairs;
the operator ruled on 2026-11-28, "Ship fixed", once the causes were found
in the .NET source.

| Item | Held since | Decided |
|---|---|---|
| AddTitleClass | 2026-09-23 | SHIPPED fixed as rule `1a`, add-only (2026-11-28). Cause: it tested `titleClass` as an element (it is an attribute), so it never fired, and its condition never compared the titles' text |
| the post-process primary-title overwrite | 2026-09-23 | SHIPPED fixed as `post.1`, replace-class (2026-11-28). Cause: it copied only the alternate's text into the main title (an English main title became "Un film d'exemple" still tagged `en` in the S3 dry run); the operator chose the OriginalLanguage signal (section 3.4) |
| SetStructuralType | 2026-09-23 | RETIRED, neither held nor shipped (2026-11-28). It has no condition referring to the supplied record: it forced every record to Abstraction (a Performance became one even when the supplied record said Performance). `pre.7` already makes Season, Series and parentless-SeasonInfo records Abstraction, which is the only case a structural type is determined by rule |
| Replace-class rules 2, 4, 5, 6, 7 | 2026-09-23 | SHIPPED behind `--replace` exactly as the rule table and sections 4.1 (a supplied `RD:Pro;` stops 4 to 6, also under `--replace`) and 4.2 (an inherited date counts as present: compared, never overridden) say (2026-11-28). `MergeOptions(replace=True)` no longer raises |
| `FUZZY_THRESHOLD` 4 / `FUZZY_THRESHOLD_ORG` 6 | 2026-09-23 | reviewable knobs, carried verbatim (operator, 2026-11-26), and still reviewable; a change is a version bump with a values-pin line |

### 5.1 The field key (RULED 2026-11-26)

The operator, 2026-11-26, adopted eidr-wikidata's proposal of 2026-09-23: a
key stable across sheet and record, Alt IDs as `alt_id:<type>|<domain>` (its
ledger's convention), a documented equivalent for every other family, and
the normalised value. Every `Change`, `Conflict` and `Skip` carries it in
`field`; `Change.value` is the value `strip().lower()` (the ledger's
`value_norm`). `<x>` parts are lowercased. The table is
`eidr_core.merge.FIELD_KEYS`:

| Key | Element | `value` |
|---|---|---|
| `title:primary` | ResourceName | its text |
| `title:alternate` | an AlternateResourceName | its text |
| `title_language:primary`, `title_language:alternate` | a title's `lang` (old/new are the codes) | the title's text |
| `title_class:primary`, `title_class:alternate` | a title's `titleClass` (rule 1a, post.1) | the title's text |
| `structural_type`, `referent_type`, `status`, `mode`, `release_date` | the element (`mode` is rule 2's, `release_date` rules 4 to 6's) | the value |
| `country_of_origin` | one CountryOfOrigin | the code |
| `original_language`, `version_language` | one language | `code`, or `code\|mode` when a mode is set |
| `associated_org:<role>` | one AssociatedOrg | its party ID, else its name |
| `director`, `actor` | one credit | its DisplayName |
| `approximate_length` | ApproximateLength | the length |
| `description:<lang>` | Description with its lang | its text |
| `registrant_extra:<key>` | one `key:value;` pair of RegistrantExtra | the pair's value |
| `metadata_authority` | one MetadataAuthority | the party ID |
| `alt_id:<type>\|<domain>` | one AlternateID (domain empty for a named type: `alt_id:imdb\|`) | the Alt ID value |
| `series_info` | SeriesInfo flags (rule 19 reports only) | - |
| `series_class`, `end_date` | SeriesInfo children | the value |
| `season_number`, `season_class` | SeasonInfo SequenceNumber / one SeasonClass | the value |
| `episode_class`, `time_slot` | EpisodeInfo children | the value |
| `distribution_number:<domain>`, `house_sequence:<domain>`, `alternate_number:<domain>` | SequenceInfo numbers | the number |

## 6. .NET defects the engine must not carry

Each is a regression fixture (section 7).

| .NET location | Defect | Engine |
|---|---|---|
| `SpreadsheetData.cs` sheet to XML | the Alt ID loop stops at the first blank `Alt ID N`, losing every Alt ID to its right; a blank `Domain N` beside a value throws and fails the row; Country of Origin has the same stop-at-first-blank loop | B5 must read families sparsely, as `bmr_io.family_layout` does; a gap never ends a family |
| same | named Alt ID types are a hardcoded list of 25; anything else becomes `Proprietary` with the type as the domain | Alt ID types from the schema, never a hardcoded list |
| `CompareEidrRecord.cs` | hardcoded caps (2 directors, 4 actors, 16 orgs, 32 countries, 32/64 languages, 1 episode class, 1 alternate number, 128 titles) | `SCHEMA_MAX` from `common.xsd` |
| `AddMissingEndDate` | condition null-derefs (`ssi == null && ssi.Element(...)`); never fires | rule 21 as ruled |
| `AddMissingSeasonClasses` | condition copies the season-NUMBER condition; dead | rule 23 as ruled |
| `AddMissingSeriesInfo` | writes malformed XML (`<NumberRequired>false</NumberRequired`) | rule 19 skipped |
| `ReplaceApproxLength` | silently overwrites ReferentType from the sheet | rule 15 preserves it (Movie/Short switch only) |
| `SetPublicationStatus` | ignores the supplied value and forces `valid` | rule 14 skipped |
| throughout | element insertion is `// TODO: ensure location correct` | insertion in schema order |

## 7. Golden fixtures

Landed with the engine (S3, 2026-11-26) with 90 fixtures; 117 in 1.1.0, 129 in 1.2.0, 133 in 1.3.0, 139 since 1.4.0, under
`src/eidr_core/specs/merge_pairs/<set>/<id>/`, each `current.xml` (the
registry's SelfDefinedMetadata) + `supplied.xml` (or `supplied_row.json`, a
Template-22 row read by `bmr_map.record_from_row`), optionally `full.xml`
(FullMetadata), and `expected.json`: `rule`, `why`, `mutation`, `options`
and the version-independent invariants of `golden-pairs.md` section 6 --
`changed`, every `changes` entry in order, the `conflicts` codes and
`skipped` keys (never the prose), named values of the merged record,
`altid_lines` where it matters, and the schema order of every merged
element. Named values are read from `merged_xml` with
`bmr_map.record_from_xml(..., language_type=True)` (1.4.0), so a language
entry's `_type` is part of the value a fixture states. `tools/gen_merge_pairs.py` authors them (each expectation stated by
hand, never computed by the engine); eidr-core's `tests/test_merge_pairs.py`
checks the engine against them, checks the files equal the generator's
output, and disables each fixture's rule to prove the fixture then fails.

| Set (directory) | Fixtures |
|---|---|
| `per_rule` | 83: every rule, firing and not firing where a condition exists, plus the identical pair; each replace-class rule also once without `--replace` (rule 2, `post.1`); 1.2.0 adds OC-19 under `--replace` (`r15-*`), OC-20 on list fields and Mode (`inh-*`) and OC-21 (`rx-final-pair-without-semicolon`); 1.3.0 adds D67 under `--replace` (`r15-round-row-length-never-overrides-inherited`) |
| `pre_process` | 8: every pre-process step (`pre.6` twice) |
| `net_regression` | 11: every section 6 defect (the sheet-reading one three times: Alt ID gap, Country gap, blank Domain); the type-from-schema one now also shows a supplied ShortDOI refused |
| `rule_18` | 15: 1.1.0 adds a relation outside the schema, the URI-safety check, and the AMG and ISAN corrections |
| `kept_data` | 6 (1.4.0): what the modification base holds and no rule addresses survives a merge: language Types kept on their (code, mode) entries when a sheet row reorders and adds languages (`kept-original-language-types-row-reorders-and-adds`) and when a supplied record does (`kept-version-language-types-supplied-reorders-and-adds`); a supplied Type never written (`kept-supplied-language-type-never-written`); the first stated Type of a duplicate (`kept-first-stated-type-of-a-duplicate`); an Associated Org's SortName and AlternateNames (`kept-org-sort-name-and-alternate-names`); a Type alone changes nothing (`kept-language-type-alone-changes-nothing`) |
| `pro_flags` | 18: the `RD:Pro;` cases run under `--replace` since 1.1.0; 1.2.0 renames the two inheritance fixtures (`pro-inherited-length-differing-added`, `pro-inherited-date-earlier-added`) and adds their identical/later counterparts and the round-length case; 1.3.0 adds D67's inherited cases (`pro-inherited-length-round-not-added`, `pro-inherited-length-flagged-not-added`, `pro-nothing-inherited-round-length-added`) |

The plan the sets were built to:

| Set | Fixtures |
|---|---|
| Per rule | one pair per rule in section 3 (both firing and not firing where a condition exists), and one per pre-process step |
| .NET regressions | one per defect in section 6 |
| Rule 18 | 18.2 with each of blank, `''` and `NULL` relation; 18.4 relation conflict with the row's other Alt IDs still written; 18.5 withheld on an ordinary Kind and written on a declared multi-form Kind |
| Pro flags (section 4) | supplied `RD:Pro;` against each of rules 4, 5, 6 under `--replace` (no change); supplied `AL:Pro;` vs unflagged EIDR (no change); both flagged (EIDR stays); unflagged supplied vs flagged EIDR (replaced, flag removed); rule 17 with supplied `RD:Pro;` / `AL:Pro;` (not copied) beside `RT:Podcast;` (copied); an Episode whose length is inherited (rule 15 does not fire) |

## 8. Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-11-26 | First version, with `eidr_core.merge` (S3) and 90 golden fixtures. The field key ruled (5.1, eidr-wikidata's proposal); the knobs carried verbatim; the held items not shipped (`--replace` raises); readings settled in 3.3; Status DRAFT -> landed |
| 1.1.0 | 2026-11-28 | The operator's rulings of 2026-11-28. Held items: AddTitleClass shipped fixed as rule `1a` (add); the title swap shipped fixed as `post.1` (replace-class, OriginalLanguage signal); replace-class rules 2, 4, 5, 6, 7 shipped behind `--replace` with sections 4.1 and 4.2 (date rules report a skip when a flag or inheritance stops them, and drop the record's `RD:Pro;` when they replace its date); SetStructuralType retired; `HELD_RULES` empty. 3.2: a pre-process-only edit is a Modify (ruled). 18.7: a supplied ShortDOI and a relation outside the schema refused through `altidtool_io.emission_problem` (shared with C5 and BMRtoAltID); eidr-wikidata's URI-safety check and AMG/ISAN corrections extracted into `altidtool_io` and applied, corrections reported in `skipped`; the repeat/two-relation rule is `altidtool_io.offered_once`, shared with C5. 3.3 readings closed (9/10, 15). 1.1 documents `merged_xml`'s normal form. 117 fixtures |
| 1.1.1 | 2026-11-29 | Wording only; `merge.SPEC_VERSION` and the values pin stay 1.1.0. 18.5 names the new home of `multi_form_kinds.json` (`altidtool_io`, eidr-core 0.85.0). No rule, fixture or value changed |
| 1.2.0 | 2026-12-07 | The operator's decisions of 2026-12-06 (eidr-core 0.97.0). Rule 15: OC-19 (a supplied length that is a multiple of 10 minutes or flagged `AL:Pro;` never replaces; under `--replace` any other differing supplied length does; add-only keeps the flagged replace under the same guard). Section 4.2: OC-20 replaces "inherited counts as present" for the fill decision (rules 2, 4 to 6, 8 to 13, 15; table there). Rule 17: OC-21 (a final pair without `;` is read; every pair written ends with `;`). Section 1: OC-22 (the base is the modification base; FullMetadata for comparison only). The values pin's digest is unchanged (no knob, rule order, held item or field key moved), and the pin file gains the 1.2.0 line as every version does. Fixtures: 129. Moved: `net7-referent-type-preserved` and `pro-al-flagged-eidr-replaced` supply 95 minutes instead of the default 100 (OC-19 would now refuse 100, and both pin other lessons); `pro-inherited-length-counts-as-present` became `pro-inherited-length-differing-added` (now an add) and `pro-inherited-date-never-overridden` became `pro-inherited-date-earlier-added` (now an add). Twelve added |
| 1.3.0 | 2026-12-09 | The operator's decision D67 "(a)" of 2026-12-09 (eidr-core 0.100.0). Rule 15: OC-19's guard now also protects an inherited length. Where the record inherits a length and the supplied one differs, a supplied length that is a whole multiple of 10 minutes (or unreadable) and not flagged `AL:Pro;` is no longer added as the record's own; it is reported as skipped, in add-only mode and under `--replace`. A non-round or flagged supplied length, an identical one, a length the record holds itself and a record that inherits no length behave as in 1.2.0 (sections 3.3, 4.1, 4.2). The values pin gains the 1.3.0 line with the same digest (no knob, rule order, held item or field key moved). Fixtures: 133; none moved; four added (`r15-round-row-length-never-overrides-inherited`, `pro-inherited-length-round-not-added`, `pro-inherited-length-flagged-not-added`, `pro-nothing-inherited-round-length-added`) |
| 1.4.0 | 2026-12-13 | The operator's ruling of 2026-12-13 (eidr-core 0.103.0): "We're deprecating the language type, so it's OK if it does not appear in the templates. For Merge, keep it if it already exists in the record (Merge does not silently delete data)." Section 1.1: the modification base keeps a language `@type` on its (code, mode) entry, through rule 2's Visual re-mode too, and an Associated Org's `SortName` (both were dropped on reading, so a merge that changed anything else deleted them); a supplied Type is never written, so an added language has none; duplicate languages and empty elements are still dropped; when copies of one (code, mode) differ in Type, the first stated Type stays. Section 7: named merged values are read with `language_type=True`. No rule, knob, held item or field key moved: the values pin gains the 1.4.0 line with the same digest. Fixtures: 139; none moved; six added in the new set `kept_data` (`kept-original-language-types-row-reorders-and-adds`, `kept-version-language-types-supplied-reorders-and-adds`, `kept-supplied-language-type-never-written`, `kept-first-stated-type-of-a-duplicate`, `kept-org-sort-name-and-alternate-names`, `kept-language-type-alone-changes-nothing`) |
| 1.4.1 | 2026-12-30 | Fixture inputs only; `merge.SPEC_VERSION` and the values pin stay 1.4.0 (eidr-core 0.132.1). Four `current.xml` files of Series records that hold no Series field gain `<ExtraObjectMetadata><SeriesInfo/>` (r19-series-info-flags-not-merged, r20-series-class-added, r21-end-date-added, net6-series-info-flags-never-written), because `bmr_map.record_to_xml` now always writes the element the schema requires on a Series. No rule, value, expected result or refusal changes; the fixtures now show a record the registry could hold. |
| 1.4.2 | 2026-12-30 | 1.4.1 withdrawn; `merge.SPEC_VERSION` and the values pin stay 1.4.0 (eidr-core 0.132.2). The four `current.xml` files are as they were at 1.4.0: the registry refuses an empty `<SeriesInfo/>`, so the writer no longer produces one. No rule, value, expected result or refusal changes. |
| 1.4.3 | 2026-12-31 | Fixture inputs only; `merge.SPEC_VERSION` and the values pin stay 1.4.0 (eidr-core 0.133.0). Four `current.xml` files of Series records that hold no Series field gain `<SeriesInfo><NumberRequired>false</NumberRequired></SeriesInfo>` (r19-series-info-flags-not-merged, r20-series-class-added, r21-end-date-added, net6-series-info-flags-never-written): the writer now gives such a Series the operator's default (D185, 2026-12-31), without which the registry refuses it. No rule, value, expected result or refusal changes. |
| 1.4.4 | 2027-01-01 | Wording only; `merge.SPEC_VERSION` and the values pin stay 1.4.0 (eidr-core 0.150.0). Section 4 quotes the operator's ruling on which supplied values carry `RD:Pro;` and `AL:Pro;`. |
