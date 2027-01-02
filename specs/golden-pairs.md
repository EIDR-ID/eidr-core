# Golden-pair corpus — fixture formats

**Status:** all three modes LANDED — `pair` 2026-07-29; `case` ratified 2026-09-10 (S-26),
evaluator 2026-09-11; `recovery_pool` ratified 2026-09-10 (S-9), first captured instance and
evaluator 2026-09-11 (BMR-Review T17). Corpus: 59 `pair`, 95 `case`, 3 `recovery_pool` (157) at compare-spec 2.47.0
(60 at 2.26.0, 70 at 2.27.0, 77 at 2.29.0, which added seven and the `field_states` pair invariant, §3;
2.30.0 added three `case` fixtures, De-Dupe UI S-52; 2.31.0 added two `pair` and two `case` fixtures,
the operator's rulings of 2026-12-08; 2.32.0 added fifteen `case` fixtures and two optional keys on a
submitted record, `stated_eidr_id` and `stated_id_source`, the operator's rulings of 2026-12-13;
2.33.0 deleted one `case` fixture, amended four and added ten, with no new key, the operator's
rulings of 2026-12-15, compare-spec.md entry 17; 2.39.0 withdrew one `case` fixture and added nine,
with two optional record keys, `made_for_regions` and `digital_xml`, the operator's ruling of
2026-12-23, compare-spec.md entry 24; 2.40.0 added four `case` fixtures and one `recovery_pool`,
with the optional `unresolved` list of a case, §4, and optional `invariants` on a recovery pool, §5,
De-Dupe UI S-61, compare-spec.md entry 25; 2.41.0 added one `case` fixture and gave four older
fixtures valid check characters, entry 26; 2.42.0 added four `case` fixtures and amended six,
the operator's ruling of 2026-12-28, entry 27; 2.43.0 added two `pair` and three `case` fixtures,
entry 28; 2.44.0 added one `case` fixture and one invariant on an existing fixture, entry 29;
2.45.0 added two `pair` fixtures and one `recovery_pool` fixture, entry 30; 2.46.0 added one `pair`
and six `case` fixtures and amended seven, entry 31; 2.47.0 added one `pair` and three `case`
fixtures and amended one, entry 32).
**Owner of the format:** eidr-core. **Owner of the evaluator:** BMR-Review
(`eidr_dedup_score/golden.py`). **Conforming implementation:** De-Dupe UI,
in JavaScript, with no database.

The corpus lives at `src/eidr_core/specs/golden_pairs/*.json` and is the
only thing that pins cross-language engine behaviour. Every fixture carries
one *learned lesson*, and the lesson must be stated in `why` — including the
fixture's **scope**, which is what a later rewrite most easily loses.

---

## 1. Why three shapes, and why not one

A `pair` runs the **pair scorer** (`score_pair`) on one submitted record and
one candidate and pins field qualities, states, and the score band. That is
everything the corpus covered until 2026-09-09, and it decides *presentation*
and *score*.

It cannot pin the **verdict layer** — `report.evaluate_case` is never
entered. So nothing in the corpus could express: any assessment string, or
which of them clear without a reviewer; `TERMINAL_NOMATCH`, and therefore
which rows get a registry search before they close; the Edit gate in either
direction; the sole-Accept and controversial paths; or anything about
candidate *sets*, since a pair is one candidate by definition. Three of De-Dupe
UI's fourteen specification files (`09`, `10`, half of `11`) were therefore
**unpinned by construction, not by omission** — and those are the files that
decide *outcomes*.

That layer is also where the last three silent defects lived. A wrong verdict
string reads correctly (`"Disagree: no match"` is better English than
`"Disagree: all candidates rejected"`, and only the second clears without a
reviewer). A set-membership error has no symptom at all. Hence `case`.

`recovery_pool` is separate again: recovery needs a candidate *pool* that a
mirror returned, and under-recall is the one defect that produces a wrong
**outcome** rather than a worse-presented one — the reviewer sees nothing,
confirms No Match, and the match stays in the registry.

## 2. Common fields

```json
{
  "id":    "<kebab-case, unique, names the lesson>",
  "added": "YYYY-MM-DD",
  "why":   "<the lesson, the defect it pins, and the fixture's SCOPE>",
  "mode":  "pair" | "case" | "recovery_pool",
  "expected": { "spec_version": "...", ... },
  "invariants": { ... }
}
```

* `mode` absent means `"pair"`. **Every fixture that existed before
  2026-09-10 is unchanged and the loader stays backward compatible.**
* `expected` is a **regenerated snapshot** stamped with `spec_version`.
  Never hand-edit it; `regen_golden_pairs.py` writes it. A stale
  `spec_version` is the designed post-tune alert.
* `invariants` are **version-independent lessons**, hand-written, and are
  what a fixture is *for*. See §6.
* **Records carry ExtraObjectMetadata where the lesson needs it.** A record
  in `submitted` / `candidate(s)` may carry `edit_use`, `edit_classes`,
  `edit_details`, `color_type` and `three_d` (and the other per-type extra
  fields), and the loader MUST build them onto the record. Found by
  BMR-Review implementing `case` (2026-09-11): the loader silently produced
  Edits with NO extra info, so every Edit-gate fixture would have landed on
  the absent-info branch and `edit-info-absent-holds-for-review` (withdrawn
  at 2.39.0) would have
  **passed for the wrong reason** — the exact failure §6 exists to prevent.
  A conforming JavaScript loader has the same obligation.
* **A record may carry `made_for_regions` and `digital_xml`** (2.39.0,
  2026-12-24). `made_for_regions` is a list of strings: the Made-for
  Regions of an Edit's EditInfo or a Manifestation's ManifestationInfo,
  part of the boolean key (compare-spec.md, history entry 24). `digital_xml`
  is a Manifestation's track block as XML text; two blocks are the same
  when their text is equal with the whitespace between tags ignored. Both
  are optional, on the submitted record or a candidate. On a Manifestation
  the existing keys `edit_classes` and `edit_details` carry
  ManifestationClass and ManifestationDetails. A loader that ignores
  `made_for_regions` fails `edit-made-for-region-differs-rejects` (the pair
  would auto-match); one that ignores `digital_xml` fails
  `manifestation-same-track-block-matches` (the row would stay at Review).
* **A title may be a plain string or an object** `{"text", "lang",
  "is_resource", "title_class", "system_generated"}` (documented 0.40.0,
  2026-09-30; the evaluator already read every one of them): `title_class`
  is the registry's `titleClass` (`Internal` = a system-generated machine
  translation, operator 2026-09-30) and `system_generated` marks a title the
  registry built from the record's structure -- the two flags the title
  comparator's inclusion and both-sides-drop rules read, so a loader that
  drops either scores a different pair than the fixture states.
* **`is_resource: true` marks the record's ResourceName, its main title;
  every other title is an AlternateResourceName** (eidr-core 0.76.0). "The
  ResourceName (user-supplied, generated, or inherited) is always treated as
  the main title. AlternateResourceName (if any) is always the alternate
  titles" (operator, 2026-11-16). Position never makes a title the main one,
  and a plain string, which cannot carry the mark, is an alternate. So a
  record that has a main title marks exactly one; a record with no marked
  title is a child that has only alternates, whose main title the shared
  builder inherits or generates. A loader keeps the mark as given and never
  infers it. The eight seed pairs' sixteen single-title records carried no
  mark until 0.76.0 and gained it then; no expectation changed.
* **Records may carry a `provenance` map where the lesson needs it**
  (2.13.0, 2026-09-23): `"provenance": {"<EIDR field>": "self" | "inherited"
  | "system"}` -- the shared builder's map, which the loader sets on the
  attribute `eidr_core.inheritance.provenance()` reads. The
  inherited-vs-self-defined asymmetry (an inherited value that mismatches
  must not eliminate; system-generated titles count as inherited) cannot be
  pinned by any fixture without it. A loader that ignores the block makes
  the two mismatch pairs (`inherited-date-mismatch-does-not-eliminate`,
  `system-title-mismatch-does-not-eliminate`) FAIL LOUDLY -- 57.9 and 53.2
  against `score_min` 90 / 70 -- rather than pass; and
  `inherited-date-match-still-confirms` exists so a loader that exempts
  everything inherited fails too. A record with no map is self-asserted
  throughout: unknown never earns the exemption. A conforming JavaScript
  loader has the same obligation.
* **A submitted record may carry `related_targets`** (2.16.0, 2026-09-26):
  `[[eidr_id, kind]]`, kind `Compilation` | `Composite` | `Lightweight` --
  the records it TARGETS by an explicit relationship, which are excluded from
  every comparison before scoring (`relationship-target-is-never-a-candidate`).
  A loader that ignores the field makes that fixture fail loudly (the vendor's
  match to the target reads `Agree` at 100), not pass.
* **A submitted record may carry `stated_eidr_id` and `stated_id_source`**
  (2.32.0, 2026-12-13): the EIDR ID the record's own SOURCE states (a
  Wikidata item's EIDR statement) and where the sheet says that ID came
  from. Both are optional strings, on the submitted record only; a candidate
  never carries them. The ID counts only when `stated_id_source`, trimmed
  and case folded, is one of compare-spec's `STATED_ID_SOURCES` (`cited`,
  `alias`); any other origin, or none, is no evidence
  (`stated-id-from-a-confirmed-pair-is-no-evidence`,
  `stated-id-of-unknown-origin-is-no-evidence`). It is never scored and
  never makes a candidate: it confirms the best candidate when that scores
  Accept and passes the auto-match gates (compare-spec.md, history entry
  16). Under the strict-key rule (S-43) a loader that does not know the two
  keys FAILS on the six `stated-id-*` fixtures, which is the intended
  signal; a loader that reads and ignores them fails
  `stated-id-confirms-the-top-candidate` (the row would stay at Review).
* **A `pair` or `case` fixture may carry a top-level `ancestry` block**
  (defined at 2.17.0, 2026-09-30; De-Dupe UI S-32):
  `"ancestry": [ { "eidr_id": "...", <rendered view> }, ... ]` -- the parent
  chain of the submitted record and of any candidate (Episode -> Season ->
  Series; an Edit's nearest Abstraction ancestor and that ancestor's
  siblings), inline, in the SAME rendered-view shape `recovery_pool.pool`
  uses (§5: captured views, not EIDR-JSON), keyed by `eidr_id` and resolved
  by id when the engine climbs. It exists because the 2.16.0 cross-type rules
  (anthology series, a pilot under its Series' title, an Edit against its
  ancestor's siblings) are decided by records that are neither the
  submission nor a candidate, so without it no fixture can pin them and a
  port that cannot climb loses those matches silently (compare-spec.md,
  porting requirement 1). Rule, as for `related_targets`: a loader that
  ignores the block must make its fixture FAIL loudly, never pass. So a
  fixture carries the block only when its verdict depends on it. **Seven
  fixtures carry it:** since 2.20.0
  `crosstype-anthology-episode-meets-basic-at-review`,
  `crosstype-pilot-meets-basic-under-series-title` and
  `crosstype-retitled-edit-meets-ancestor-sibling-at-review`; since 2.27.0
  `episode-series-season-title-same-number-is-not-counted` (S-46b: a Season
  or Series title, found by climbing, is not a real title); since 2.42.0
  `edit-episode-full-dates-differ-held-whatever-the-editinfo` and
  `edit-episode-full-dates-differ-held-with-identical-editinfo` (the Edits'
  nearest non-Edit ancestor is an Episode, which is what holds full dates
  that differ); since 2.43.0
  `edit-episode-full-dates-differ-held-beside-another-difference`. Each fails with
  its block removed (BMR-Review's `tests/test_golden_ancestry.py` checks
  this on the live corpus). At 2.27.0 seven discard fixtures arrived with
  a Season/Series block they did not depend on: each held without it, and
  each rules-off or override-off mutant failed with or without it. The block
  was removed from those seven so that the rule above stays true. At 2.42.0
  the same was done for two Edit fixtures proposed with a parent block that
  changed nothing (`edit-release-year-alone-does-not-decide`,
  `edit-of-a-basic-full-dates-differ-editinfo-decides`). An engine's record source must hand out a FRESH record per
  `load`: the engine materializes records in place, so a shared object leaks
  between comparisons. The pilot fixture's episode is user-titled "Pilot",
  not system-titled as S-32 first described it: a pilot's system title
  (`<Series>: Season 1: Episode 1`) already contains the Series' title, so
  that shape passed with the block ignored and could pin nothing.
* **Alt IDs, names and organizations have fixed keys** (2.25.0, 2026-11-26;
  De-Dupe UI S-43 and S-41). An Alt ID is
  `{"value", "id_type", "domain", "relation"}`. A person's name is a string or
  `{"display", "sort_name"}`; an organization is a string or
  `{"name", "party_id", "alt_names"}`. A loader must FAIL on any other key, by
  the same rule as `ancestry`: the corpus once carried an Alt ID written
  `{"type": ...}`, which a loader reading `id_type` loaded with no Kind and
  never compared, though the fixture's `why` said the IDs agreed. The dict
  forms exist because the S-41 item-state list is index-aligned with the
  record view, which lists each sort name and each alternate name as its own
  entry.
* **A `pair` or `case` fixture may carry a top-level `aliases` block**
  (defined at 2.24.0, 2026-11-26; BMR-Review T48):
  `"aliases": { "<alias eidr_id>": "<live target eidr_id>", ... }`. The engine
  follows an alias only through its record source (the operator, 2026-10-26
  and 2026-11-11: follow ID aliases to their eventual target, BEFORE
  evaluating), so without the block no fixture can say which id is an alias.
  An evaluator's source offers it as its alias lookup (BMR-Review:
  `alias_target`). Rule, as for `ancestry`: a loader that ignores the block
  must make its fixture FAIL loudly, never pass;
  `alias-parent-followed-to-the-candidates-parent` fails with the block
  removed.
* **A `mode` the evaluator does not yet implement must fail LOUDLY**, naming
  what it waits for, rather than being absent. (`recovery_pool` raised
  `NotImplementedError` for the one day between ratification and its first
  captured instance.) A fixture that arrives before its evaluator must fail,
  not silently skip — and a conforming implementation that has not built a
  mode yet must throw on it, not pass over it.
* Synthetic IDs use the `FEED-` prefix with a correct check character where
  validity matters to the lesson (`is_valid_eidr_id` rejects `GOLD-`, which
  is not hex). Only pairs whose lesson depends on validity need valid IDs;
  the rest may keep `GOLD-` and the inconsistency is deliberate.

## 3. `mode: "pair"` (default)

```json
{
  "submitted": { <record> },
  "candidate": { "eidr_id": "...", <record> },
  "expected": {
    "spec_version": "2.11.0", "confidence": 94.6, "verdict": "Accept",
    "field_qualities": { ... }, "field_states": { ... }, "alt_id_conflicts": 0
  },
  "invariants": { "verdict_in": [...], "score_min": 80.0, ... }
}
```

Invariant vocabulary: `verdict_in`, `verdict_not_in`, `score_min`,
`score_max`, `field_quality_min {field: q}`, `field_quality_max {field: q}`,
`item_states`, `field_states`, `alt_id_conflicts_min`. `expected.field_qualities` holds the engine's **counted**
qualities: `null` on a field that left the denominator (not applicable). That is
deliberately NOT the payload's post-0.38.0 semantics, where the glyph bands on
the quality whatever `applicable` says: `inherited-date-match-still-confirms` can
only pin "a matching inherited field is counted" because a dropped field reads
`null` here and fails its `field_quality_min`. Do not align the two blocks.
`item_states {manifest key: [state, ...]}` (2.25.0, S-41) checks EXACT
equality with the evaluator's per-item states for that key
(`scoring.field_item_states`: one state per list item, candidate side,
index-aligned with the record view). An evaluator adds `field_item_states` to
its snapshot only for a fixture that declares this invariant, so no other
fixture's `expected` changes.
`field_states {UI key: state}` (2.29.0, BMR-Review 2026-11-30) checks EXACT
equality of `expected.field_states[key]` (the UI field-manifest key, not the
engine field name) with the given state, one key at a time; a key the
snapshot lacks reads as missing and fails. Optional, and nothing new is
snapshotted: `field_states` was always in `expected`. It exists because a state
can follow the VALUES as well as `q` -- BMR-Review's `report.exact_states`
makes a pair with a year-only date on either side `identical` in the same year
and `similar` one year apart (since 2.31.0; at 2.29.0 a full date against a
year of that year was `similar`), whatever `q` bands to -- so a quality bound
cannot pin it. The evaluator applies the same adjustment to the snapshot as
to the payload. First used by `episode-year-only-same-year-state-identical`.
Prefer `verdict_not_in` over `verdict_in` and a
`field_quality_max` over a pinned value: **a property survives a retune, a
value must be re-approved at each one.**

## 4. `mode: "case"` — the verdict layer

```json
{
  "id": "edit-info-on-one-side-only-is-a-difference",
  "mode": "case",
  "creation_type": "Edit",
  "tamr_kind": "AUTO",
  "submitted": { <record> },
  "candidates": [ { "eidr_id": "...", <record> }, ... ],
  "expected": { "spec_version": "...", "assessment": "...", "proposed_id": "...", "notes": [...], "reason": "..." },
  "invariants": {
    "assessment_not_in": ["Agree", "Accept: sole match", "Review"],
    "clears_without_review": true,
    "notes_match": ["EditInfo differs", "edit use", "demonstrably different"]
  }
}
```

Rules, each of which comes from a defect that already happened:

* **`creation_type` is explicit**, never inferred from a candidate.
  `evaluate_case` takes it as an argument, and inferring it is exactly the
  kind of helpfulness that makes a fixture pass for the wrong reason.
* **`candidates` is a list.** Candidate-*set* behaviour (sole-Accept,
  controversy, sibling pools) is the point of the mode.
* **A case may list `unresolved` IDs** (2.40.0, 2026-12-24; De-Dupe UI
  S-61): `"unresolved": ["10.5240/..."]`, EIDR IDs that were offered AFTER
  the candidates and that nobody could load. They carry no record. An
  evaluator appends them to the offered order and its lookup returns
  nothing for them, as for a record the registry would not serve. Without
  the key no fixture could reach the rules for an unloadable candidate
  (`edit-unloadable-candidate-keeps-a-rejected-row-open`). Under the
  strict-key rule a loader that does not know the key fails on that
  fixture, which is the intended signal; one that reads and ignores it
  fails it too (the row would close as a no-match).
* **`clears_without_review` is COMPUTED from the terminal set**, never
  written as a literal string. It pins the *consequence* — did a reviewer
  see this row — rather than the *label*, and the label is precisely what
  moved under both engines in September 2026 without the consequence
  changing. A fixture that literalised `"Disagree: all candidates rejected"`
  would need re-approval for a change that altered no behaviour.
* **`assessment_not_in` beats `assessment_in`** for the same reason
  `verdict_not_in` does.
* **`notes_match` / `notes_not_match` read everything a reviewer is SHOWN:
  the assessment's `notes` AND its `reason`** (2.18.0). Blocker texts such as
  "multiple siblings under the same parent share this title" live in the
  reason, never in notes, so a notes-only check made a `notes_not_match` on a
  blocker vacuous: `sibling-title-lookalike-with-distinct-anchor-clears`
  carried one that could never fire (found by BMR-Review, 2026-10-02). An
  evaluator joins the notes and the reason and matches against both;
  `expected` snapshots the reason as `reason`.
* **`notes_match` / `notes_not_match` take substrings (or patterns), never
  exact text.** Two reasons. Wording must stay free to improve without
  re-pinning every fixture. And exact text is *impossible* here anyway: the
  Edit-gate note embeds the candidate's EIDR ID mid-sentence, so no fixture
  could carry a string that survives a different candidate.
* **`notes_match` exists because `assessment_not_in` and
  `clears_without_review` cannot distinguish a correct outcome from a
  correct outcome reached for no stated reason.** The `notes[]` entry is the
  reviewer's only visible explanation. A row closed as rejected with no note
  is indistinguishable from an ordinary shortlist rejection; an
  implementation emitting the right assessment and silently skipping the
  note passes every other invariant and is wrong in exactly the place a
  human sees. *A reviewer must never be closed out by a difference the
  interface cannot show them — here, closed out with no reason shown.*
* **`notes_not_match` exists because a gate needs a fixture for NOT
  firing.** Until 2.39.0 the Edit gate did not run on a BOD `Review`
  (operator, 2026-09-08). Since 2.39.0 it does, and may reject there, but
  identical details must never PROMOTE a Review
  (`edit-identical-details-do-not-promote-a-bod-review`). An implementation
  that gets this wrong can land on the same assessment by coincidence and
  pass every positive invariant. This is the 2026-09-02 both-directions lesson applied
  to notes: without it, "passes" only means "agreed by accident".

**Scope statement, so consumers do not assume coverage:** notes are IN scope
via the two invariants above. Anything a `case` fixture does not name in
`invariants` is not covered by that fixture, whatever `expected` happens to
snapshot.

The two fixtures already drafted against this mode, both traps where a wrong
implementation passes every positive test:

1. `edit-info-absent-holds-for-review` — WITHDRAWN at 2.39.0. One side
   asserted no EditInfo and the pair had to reach Review. The operator's
   ruling of 2026-12-23 reverses it: a value on one side only is a
   difference and rejects (`edit-info-on-one-side-only-is-a-difference`),
   and two empty keys ARE equal
   (`edit-info-missing-on-both-sides-is-identical`). The presence guard no
   longer gates.
2. `edit-approximate-length-normalisation` — differs only in
   `ApproximateLength`, expressed as a float (XML adapter) on one side and
   ISO-8601 text (mirror) on the other, same displayed minutes. Must be
   EQUAL. Comparing raw demoted 115 of 264 Edit rows whose displayed lengths
   were identical.
3. `edit-three-d-absent-equals-false` (2026-09-12) — identical EditInfo
   except one side OMITS ThreeD and the other states `false`. Must
   auto-match: booleans default to false when unstated, so absence is not
   a difference. The trap fails CLOSED — a raw comparison reports
   `EditInfo differs (3D)` and `decisive_nomatch` closes the identical pair
   as `Disagree: all candidates rejected` with no reviewer.
4. `edit-three-d-true-vs-false-rejects` (2026-09-12) — the other direction
   for the same field, per §6 rule 2: `true` against `false` must reject
   without review. Read with 3: together they pin that ThreeD IS compared
   and that absence is NOT a difference. Raised by De-Dupe UI, whose spec
   said "booleans pass through untouched" and would have built the closed
   failure in JavaScript; the rule had been pinned in one engine's unit test
   only.

## 5. `mode: "recovery_pool"` — recovery search

```json
{
  "id": "episode-sibling-under-same-parent",
  "mode": "recovery_pool",
  "why": "...",
  "submitted": { <rendered view> },
  "pool": [ { <rendered view> }, ... ],
  "expect": { "recall": "10.5240/FEED-..." }
}
```

* **Captured, not queried.** A fixture is recorded once from a real mirror
  run (`run_assessment.py --record-canon PATH`, BMR-Review T17) and replays
  offline forever after. That is what makes it portable to JavaScript with
  no database — the whole point of S-9.
* **Records are rendered VIEWS, not EIDR-JSON**, deliberately. EIDR-JSON
  would need a second serializer that inverts `loaders.from_json`, free to
  drift from the parser it must mirror. A rendered view is already the
  payload De-Dupe UI consumes. The inverse (`canon.from_view`) is pinned by a
  round-trip assertion against `render_record` itself rather than field by
  field, so it cannot pass by agreeing with itself.
* **`pool` holds candidates AND parents.** A fixture that cannot resolve the
  parent chain cannot reproduce the family gate, and the family gate decides
  whether a recovered candidate was eligible at all.
* **The invariant is `recall`, and it is REPLAYED, not checked for
  containment.** Not a score. Under-recall produces a wrong *outcome*; a
  score produces a worse-presented one. A recall assertion survives every
  retune; a score must be re-pinned at each one, which is how a fixture
  becomes noise.
* **Replay semantics — the pool IS the registry, and the search is RE-RUN
  against it.** "The correct record is in the pool" read as a containment
  check is **true by construction and pins nothing**: the pool was recorded
  from a run in which the search already found the record. The evaluator
  therefore stands the pool in for the registry, runs the recovery search
  over it, and asserts the `recall` target **comes back**. A search too
  narrow to reach a sibling fails even though the sibling sits in the
  simulated registry — which is the T11 defect exactly. Mutation-tested:
  disabling the structural pool returns 0 candidates from a 10-record
  registry. A conforming implementation that satisfies §5 without running
  its search does not conform.
* **The recall target is operator-confirmed, never the engine's own
  proposal.** Otherwise the fixture asserts that the engine agrees with
  itself.
* **What a replaying pool source must do** (BMR-Review `canon.PoolSource`;
  a JavaScript port has the same two obligations):
  * answer queries by **table and predicate, never by alias** — the search
    uses several aliases for the same table across queries, and keying on
    one of them silently returns nothing for the others;
  * **RAISE on a query it cannot answer, never return empty.** An empty
    pool from an unmodelled query is indistinguishable from an engine
    defect; the evaluator reports unanswered queries as a *distinct*
    failure ("the replay narrowed the search for reasons unrelated to the
    engine"). BMR-Review lost a cycle to exactly this.

* **A recovery pool may carry `invariants`, with `creation_type` and
  `tamr_kind`** (2.40.0, 2026-12-24; De-Dupe UI S-61). The invariants are
  in the `case` vocabulary (§4) and are evaluated over the WHOLE path a
  reviewer sees: the row is first assessed on what was offered
  (`tamr_kind`, default `NOMATCH`, with nothing offered), then the
  registry search runs over the pool and its verdict is the result
  (BMR-Review `report.recover_nomatch`). `creation_type` is then required
  and explicit, as in a case. `expected` gains the case keys
  (`assessment`, `proposed_id`, `confidence`, `clears_without_review`,
  `notes`, `reason`) ONLY for a fixture that carries `invariants`, so a
  fixture without them keeps the snapshot it had. `recall` is still
  checked when `expect` states one. First instance:
  `edit-terminal-search-says-why-a-close-find-was-rejected`, which pins
  that the notes of a terminal search say why a close find was rejected.

**Status:** LANDED 2026-09-11. First captured instance
`episode-sibling-under-same-parent` (10 records: 8 candidates and 2
ancestors; row 1787669628429059202 of the 2026-08 audit correction sheet)
and the evaluator landed against it rather than against this document.

## 6. What every fixture must satisfy before it lands

**Every EIDR ID in a fixture has a valid check character** (2.41.0,
2026-12-24), synthetic IDs included. An invalid ID can silently take a
fallback path: `crosstype-family-gate-ineligible` reached its Reject for
years through "no Family ID" instead of "different Family ID", because its
parents' IDs did not validate. `tests/test_golden_pair_ids.py` in this
repository fails on any ID that does not validate. A fixture whose LESSON
is an invalid ID must be added to that test's exemptions with the reason.

1. **Mutation-tested, and the mutation named in `why`.** Disable the rule
   the fixture pins and confirm the fixture FAILS while every other pair
   stays green. A fixture that passes its own mutation test is worse than
   no fixture — it certifies a lesson it does not hold. (First parent pair,
   2026-09-04: used different seasons, would have passed with the family
   gate broken; replaced.)
2. **Both directions for a gate.** The positive case alone pins the
   *absence* of the gate equally well. `season-resolved-parent-is-comparable`
   sat alone from 2026-09-05 and the corpus was blind to `_same_series`
   entirely until `crosstype-family-gate-ineligible` landed — during which
   De-Dupe UI downgraded that gap's severity on the strength of coverage
   that could not detect the thing it was crediting.
3. **One lesson per fixture.** Starve a fixture of anything that would let
   it pass for a *different* reason (the family-gate pair carries no Alt ID,
   because a common Alt ID would floor it to Review through Guard 7 — that
   is a separate lesson with its own pair).
4. **Scope stated when it is narrower than it looks.**
   `episode-compound-title-separator` fails against the full pre-0.26.0
   comparator but cannot isolate the `;` delimiter, because normalisation
   strips `;` and the fallback rescues it. That is in its `why` so that a JS
   implementation which also strips `;` does not read a green pair as proof
   it added the delimiter.
5. **Properties over values in `invariants`.** See §3.

## 7. Versioning and regeneration

`COMPARE_SPEC_VERSION` lives in BMR-Review's `config.py` (the authoring
surface). A tuning change: bump it there → `regen_compare_spec.py` → this
repo's `compare-spec.json` → `regen_golden_pairs.py` → every `expected`
re-stamped → commit BMR-Review and eidr-core together. The failing-snapshot
alert in between is designed, not a defect.

A **rule** change (a new verdict, a widened terminal set) is not a retune
and should not be absorbed into a corner of an unrelated cycle: it gets its
own bump, its own fixtures, and an ENGINE_SYNC handoff naming the corpus
*content* that changed — not just the count. Two pairs were replaced and an
invariant added on 2026-09-08 while the count stayed at 14 and the summary
said "regenerated: no"; that is the failure this paragraph exists to prevent.

**An ORDER change among equal scores is reviewer-visible** (it decides which
record is proposed; S-4) **and becomes a rule change the moment a fixture pins
it** (ruled 2026-09-26, BMR-20260925-1 / De-Dupe UI S-30). BMR-Review's
evidence-first tie-break moved no verdict and no existing fixture, so on its own
there was nothing for a stamp to distinguish; but a behaviour the corpus cannot
see is a behaviour a second engine need not have, so the two fixtures that pin it
landed with it, and the version moved with the fixtures (2.15.0). Test for any
future change: if reverting it would leave the whole corpus green, add the
fixture before deciding the bump.
