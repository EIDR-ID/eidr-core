# compare-spec — the unified engine's tuning surface (companion doc)

**The runtime file is `src/eidr_core/specs/compare-spec.json`** (inside the
package so `eidr_core.compare.spec.load_spec` finds it via importlib.resources
in any install mode; override with the `EIDR_COMPARE_SPEC` env var for
experiments). **The version is the JSON's `$spec.version`;** this document no
longer repeats it, because the copy here went stale (it read 2.0.0 until
2.18.0). 2.0.0 was the 1:1 externalization of BMR-Review's `config.py` as of
2026-07-28 (that file's annotated original is preserved in BMR-Review git
history, commit `17574c4` and earlier).

## Tuning workflow (the whole point)

**The JSON is generated; never hand-edit its values.** Since 2026-08-05
BMR-Review's `eidr_dedup_score/config.py` is the authoring surface, with the
full inline rationale, and its `regen_compare_spec.py` projects it into the
JSON here (the direction was inverted from the original "edit the JSON"
workflow, which this section described until 2.21.0).

1. Edit the constants / `config.WEIGHTS` / `config.STATE_BANDS` in
   BMR-Review's `config.py` — **per creation type** wherever possible:
   `config.WEIGHTS` is
   organized Basic / Series / Season / Episode / Edit / Compilation (+ Clip
   and Manifestation sharing Edit's object, emitted as `$alias`) precisely so
   a tune has constrained, type-scoped impact (operator requirement,
   2026-07-27).
2. Bump `config.COMPARE_SPEC_VERSION`, with its change-log comment beside it.
3. `python regen_compare_spec.py` (BMR-Review) writes this package's
   `compare-spec.json`, stamping `$spec.version` and `updated`; it
   round-trips the result through `load_spec` and writes nothing on a
   mismatch.
4. `python regen_golden_pairs.py` (BMR-Review) re-pins the golden-pair
   expectations at the new version; it refuses a pair whose lesson the tune
   breaks.
5. Add the new version's values digest to eidr-core's
   `tests/compare_spec_values_pin.json` (the test prints the line), then run
   both suites — BMR-Review's `tests/test_spec_loading.py` and
   `tests/test_golden_pairs.py` fail on any behaviour change until step 4.
6. Commit BMR-Review AND eidr-core together. The version bump is the
   cross-tool signal: golden-pair expectations regenerate against it, and
   every consumer (work-list payloads, future scoring service) reports it as
   provenance.

An **engine rule change made in eidr-core** with no value change (2.21.0 is
one) moves the version too: eidr-core stamps `$spec.version` in the same
commit as the code, and BMR-Review raises `config.COMPARE_SPEC_VERSION` to match
before its next regen, or that regen stamps the old number back.

## Structure

| Section | Contents |
|---|---|
| `$spec` | version, provenance, loader |
| `types` | container semantics (`set`/`frozenset`/`tuple`) restored by the loader — JSON arrays alone would silently change `in`/unpacking behavior |
| `weights` | per-creation-type `{thresholds: [lo, hi], weights: {field: w}}`; `$alias` entries share the target's object (tune Edit → Clip/Manifestation follow) |
| `values` | every other engine constant, unchanged names |
| `states` | q→state banding for UI payloads (identical ≥ 0.985 or exact; similar ≥ 0.75; below → mismatch on discriminative fields, else neutral; absent → neutral). Payload producers only — never used in scoring |
| `rationale_schema` | the explainability payload contract (additive changes only) |

## Key empirical rationale (curated from the original config.py)

These numbers were tuned against ~1,371 human decisions and observed upstream matcher
outcomes; the reasoning matters more than the values. When re-tuning, revisit
the reasoning, not just the number.

* **Scoring model.** Within a field, `accumulate()`: one matched element earns
  full first-match credit regardless of list length (1-of-100 == 1-of-1);
  extra matches add a diminishing bonus (`NL_MODIFIER` 0.75, Rovi lineage)
  capped by `FIELD_BONUS_CAP` so one long list can't dominate. Record level:
  weighted average over fields present on both sides; absent fields drop from
  the denominator (`ALWAYS_APPLICABLE` can keep a field in regardless; empty
  since 2.16.0, when a one-sided release date stopped penalising);
  calibrated per creation type onto the shared bands (<30 Reject, 30–<80
  Review, ≥80 Accept).
* **Cross-type candidates (2.16.0, operator ruling 2026-09-26).** Which pairs
  of different creation types are compared at all is an exhaustive list in
  BMR-Review's gate: a shared identity Alt ID (any pair; the only route for
  Clips and Manifestations); a user-titled Pilot/Special/Standalone or
  anthology Episode with Basic, and any Pilot also under its series title;
  Season with Series when the Season has a real title; Series/Season with
  Basic for mini/limited series; Series with a Series-class Compilation; an
  Edit with the siblings of its nearest Abstraction ancestor when its user
  title differs from the ancestor's or its class is in
  `GATE_EDIT_SPLIT_CLASSES` (`split`). Every such pair is scored on the Basic
  profile and capped at Review. `CROSSTYPE_REVIEW_FLOOR` is off: the older
  title-strong / related-Alt-ID floors no longer lift an agreeing pair.
* **Sibling-title ambiguity needs a shared anchor (2.17.0, BMR-Review T37,
  2026-09-30).** The auto-match blocker "multiple siblings under the same
  parent share this title" holds a sole Accept only when a look-alike sibling
  ALSO carries the submission's anchor -- the same full date or the same
  distribution number, where a trailing part letter is the same number (21A
  and 21B share 21) -- because a daily programme's episodes differ only by a
  date prefix the fuzzy title comparator cannot see, and the blocker had held
  20 rows a reviewer confirmed 20 of 20. A rule change with no value moved;
  pinned both ways by `sibling-title-lookalike-with-distinct-anchor-clears`
  and `sibling-title-lookalike-sharing-the-anchor-is-held`. **Precisely**
  (stated at 2.18.0; the engine has done this since 2.17.0): (1) the sibling
  is compared on the ONE anchor kind that picked the proposal -- full date,
  distribution number, house sequence, sequence number or end date; (2) an
  `alt-id` anchor keeps the gate as before, because identifiers copied
  across a set are the known source of wrong 100s; (3) an anchor kind the
  comparison does not recognise counts as SHARED, so the gate fires; (4) the
  part-letter strip applies only in the sibling comparison. (2) and (3)
  together are pinned by `sibling-title-lookalike-altid-anchor-is-held`
  (2.18.0, De-Dupe UI S-33): an engine that drops the alt-id exception and
  defaults an unknown kind to not-shared clears it.
* **Internal titles count, discounted (2.18.0, LanguageTool's request,
  BMR-Review T38; operator GO and "Accept both changes", 2026-10-02).**
  `INTERNAL_TITLE_DISCOUNT` (0.8): an Internal-class title -- a machine
  translation, mostly an English rendering of a non-English registered title
  -- takes part in title comparison with its similarity multiplied by the
  discount, on the normal path and on the Internal-only fallback alike
  (normalized-record 4.1: diminished, never ignored). Only the best aligned
  pair may be Internal-sourced: a further aligned Internal pair earns no
  accumulation bonus, because once the real titles are aligned a translation
  is left pairing with whatever title remains, and that is not a second
  agreeing title (eidr-core 0.44.0). `INTERNAL_TITLE_ACCEPT_REQUIRES_ALT_ID`
  (true): when the title agreement rests on an Internal title (the title
  meta's `internal_title_used`: an Internal pair strictly beats every real
  pair), an Accept-band score is capped at `REVIEW_TOP` unless an identity
  Alt ID agrees with no conflict -- a translated generic title with year,
  country and length is not identity evidence. Measured by BMR-Review over
  every labelled corpus: five labelled false positives become Reviews, 13
  correct cross-language bridges clear, 0 flips. Pinned by
  `internal-title-bridges-languages`,
  `internal-title-second-pair-earns-no-bonus` and
  `internal-title-carried-match-needs-alt-id-to-accept`.
* **Releases a source records as a movie (2.19.0, the operator's statement on
  the Medium review, BMR-Review T42, 2026-10-03).** Three more cross-type
  CANDIDATE rules, each scored on the Basic profile and capped into Review like
  every cross-type pair, never auto-matched. (1) Episode with Basic: a
  user-titled Episode of `GATE_EPISODE_TVMOVIE_MIN_MINUTES` (61) or more,
  whatever its class or its series' class -- "dramatic TV series episodes
  released as independent TV movies ... longer than 1 hour so that (with
  commercials) they fill a 90-minute or 2-hour time slot". (2) Series with
  Basic: a Series with at most `GATE_SHORT_SERIES_MAX_EPISODES` (3) live
  episodes, counted directly or through its Seasons, whatever its class --
  "short mini-series (2 or 3 episodes) ... listed as movies". (3) Series with
  Basic: a theatrical serial, released by `GATE_SERIAL_MAX_YEAR` (1956) with the
  Series record's own (chapter) length at most `GATE_SERIAL_MAX_EPISODE_MINUTES`
  (30), whatever its class (chapter plays are often classed Anthology or not at
  all). Measured on the Medium review: the reviewed true record reaches the
  reviewer 183 -> 187 of 187, wrong auto-clears 0 -> 0; on the Mediafilm
  corpus never-seen false negatives 4 -> 0 for +195 review rows; 0 flips
  anywhere. Pinned by `crosstype-feature-length-episode-meets-tv-movie-at-review`
  and `crosstype-theatrical-serial-meets-movie-at-review`, each failing on 2.18.0
  and under its own mutant only; the short-series rule needs a registry episode
  count, which a pair fixture cannot carry, so BMR-Review's tests pin it.
* **Estimated dates and one-sided episode parts (2.21.0, operator rulings
  2026-10-19; eidr-core 0.69.0).** An engine RULE bump with no value change.
  (1) Estimated-date leniency now divides the distance instead of
  multiplying the credit, so an estimated mismatch can no longer outscore
  the match; ` est` appears only where it changed the score (the Date
  profiles section below states the rule and its numbers). (2) For an
  Episode/Season pair a part number on one side only is ambiguous, not a
  conflict: `part_ambiguous` true, `part_conflict` false. In BMR-Review's
  scorer that pair takes the part-ambiguous cap (Review) instead of the
  part-conflict branch, so it loses that branch's alt-ID override and its
  related-parts floor. (3) Wording only: the Alt-ID Kind rule (below) is
  stated as the engine applies it.

**Porting requirements** (from BMR-Review's ENGINE_SYNC `BMR-20260926-1` for
2.16.0, lifted verbatim at 2.17.0 as ruled 2026-09-26). These are the places a
second engine can pass most of the corpus and still be wrong; "our" is
BMR-Review.

1. **Ancestry climbing is load-bearing.** The anthology and pilot rules test
   the SERIES, reached by climbing Episode -> Season -> Series. An engine that
   cannot climb loses real matches silently: 12 labelled anthology matches
   (Looney Tunes, Beck, Screen One, Unter Verdacht, Halifax f.p., Cinema 16)
   read as terminal no-matches in our own mirror-less harness and reach
   Review at 79.0 live. **Pinned since 2.20.0** by the three fixtures that
   carry an `ancestry` block (golden-pairs.md section 2): a port that cannot
   climb fails them, it does not pass them.
2. **The recovered sole-Accept uses only-Rejects, never the weak-rival test.**
   A port that reuses the shortlist branch's weak-rival exception clears
   `recovered-accept-with-review-rival-is-reviewed` wrongly; that fixture
   exists to refuse it.
3. **The relationship exclusion runs BEFORE scoring**, so a targeted record
   can never become the proposal by elimination; the vendor's own candidate
   list is kept for the AUTO labels.
4. **Internal titles (2.18.0, from BMR-Review's T38 execution steps).**
   Internal titles are included at the discount; only the best aligned pair
   may be Internal-sourced (further aligned Internal pairs add no bonus);
   `internal_title_used` is true only when an Internal pair strictly beats
   every real pair (a tie credits the real title); with it set, an
   Accept-band score is capped at `REVIEW_TOP` unless an identity Alt ID
   agrees with no conflict, and the note reads "title agreement rests on an
   internal (machine-translated) title: review only (no auto-accept without
   an Alt ID)".
5. **The 2.19.0 movie-release rules (from BMR-Review's T42 request).** The
   short-series rule needs an episode count from a registry source (live
   Episodes under the Series, directly or through its Seasons, not aliased);
   with no source it does not apply -- never infer the count from the records
   at hand. The serial rule reads the Series record's OWN release year and
   length. The feature-length rule needs a user-supplied title, so a
   system-generated "Season 1: Episode 3" never qualifies (pinned since
   2.20.0 by `crosstype-system-titled-long-episode-is-not-a-tv-movie`, the
   one fixture that fails when the length test runs before the title test).
6. **Estimated-date interpolation (2.21.0).** A port must reproduce the
   fractional year-gap lookup exactly as written in the Date profiles
   section, in that operation order, and compute the ` est` suffix by
   comparing against the unflagged score rather than from the flag.

7. **Aliases, the candidate union and E6 (2.24.0, 2026-11-26).** No value
   moved (digest as 2.23.0). (a) **T48** (operator, 2026-10-26 and
   2026-11-11): every alias -- the submission's parent, a candidate, a
   candidate's parent -- is followed to its live target BEFORE evaluation,
   through the record source (eidr-core `lookup.resolve_alias(es)`), and every
   same-type child pair with no common family is a family mismatch (pinned by
   `alias-parent-followed-to-the-candidates-parent`,
   `family-unknown-different-parents-rejects` and
   `family-unknown-different-parents-identity-altid-review`; the first needs
   the golden-pair `aliases` block). (b) **S-37** (operator, 2026-11-24):
   candidates are current when presented. Recovery ADDS to the offered
   shortlist and never replaces it; each presented candidate carries `origin`
   (`shortlist` | `recovery`) and, when reached through an alias,
   `resolved_from`. (c) **S-38 / E6** (operator, 2026-11-24): an UNCLASSIFIED
   Series meets a Basic with an exact title and the same year, Basic profile,
   capped at Review (four pair fixtures, both directions; a classed Series, a
   different year and a non-exact title stay ineligible).

8. **Per-item states and strict fixture keys (2.25.0, 2026-11-26).** No
   value moved. (a) **S-41** (operator, 2026-11-24, option (a)): the payload's
   additive `scoring.field_item_states` key gives one comparison state per
   list item, `{manifest key: [state, ...]}`, candidate side only,
   index-aligned with the candidate's record-view list, absent when empty,
   with no effect on `q`, the score or the field state (`format_version` 2.0
   stands: an additive key absent on old payloads). Three rules where the
   reference differs from the first request: a non-identity Alt ID is
   `neutral` even when its value is equal (the comparator never compares it);
   an extra value under a Kind that already matched is `neutral`, not
   `mismatch` (no conflict is counted there); a sort name and an
   organization's alternate names carry the state of their person or
   organization. Pinned by `item-states-list-fields` and
   `item-states-sort-and-alternate-names`. The reference implementation is
   `eidr_core.compare.states.field_item_states` (extracted from BMR-Review
   after 2.25.0, output unchanged); its title states use the comparator's own
   pairwise similarity, so a port must apply every title rule to them too.
   (b) **S-42:** the `date_ambiguous`
   Review cap (2.23.0) is an independent check AFTER the part-number chain,
   pinned by `episode-title-date-cap-holds-after-part-override`. (c) **S-43:**
   strict Alt ID / name / organization keys in fixtures (golden-pairs.md §2);
   `episode-title-date-one-sided-caps-at-review` was replaced and now compares
   its IMDb ID (`alt_id` null -> 1.0; still Review 79.0).

9. **Candidates that are never presented (2.27.0, 2026-11-29).** No value
   moved; corpus 60 -> 70, and one snapshot moved as declared
   (`family-unknown-different-parents-rejects`: the candidate it used to
   reject is now not presented, so the row reads No Match at 0.0). Two
   discard rules (operator, 2026-11-28; reference BMR-Review
   `eidr_dedup_score/discard.py`, also the API Shim's tickets):
   (a) **family:** same child creation type, no common Family ID and no
   common identity Alt ID -- the 2026-11-11 family rule, which used to reject
   the candidate but still showed it; (b) **episode number:** same-parent
   Episodes that both carry a Distribution Number, where at most one has a
   REAL title (system-generated titles and titles that say nothing but the
   record's own numbers are dropped; S-46b: a Series or Season title is not
   a real title), and the numbers differ; otherwise the pair is scored on its
   real titles only. A shared identity Alt ID overrides both (S-48): the
   candidate is presented, and a family-rule pair is held at Review. Since
   2.34.0 an episode-number pair is held at Review too (history entry 19).
   Porting
   requirements:
   * A discarded candidate is never scored or shown.
   * Rule (b) needs the parent Season's Sequence Number and every Series
     title, once per submission.
   * A discarded candidate never reaches the auto-match blockers: they see
     only presented candidates (S-47).
   * Discarding never raises the remaining candidate's verdict: a candidate
     left alone keeps the verdict its own score gives (operator, 2026-11-29).

   The discard rules have language-neutral vectors (rule 8's name test:
   `person-names.json`, entry 31) in
   `src/eidr_core/specs/discard_vectors/discard-rules.json` (S-46a, the API
   Shim's test set): 43 cases at 2.27.0, 46 at 2.28.0, 57 at 2.29.0, which
   added rules 3 and 4 (entry 11), and 58 since 2.30.0 (entry 13; unchanged
   at 2.31.0, entry 15, at 2.32.0, entry 16, and at 2.33.0, entry 17, which
   ships rules 6 and 7 in their own file, `line-and-work-rules.json`, 27
   cases). Each case gives the submitted record, the
   context resolved from its parent (Season number, Series titles), the
   candidates, and the expected kept and discarded candidates and answer.
   Since 2.29.0 a candidate under another parent may carry its own `context`
   (same shape: `season_number`, `series_titles`), and rule 3 reads that
   candidate's titles in it; a candidate under another parent without one is
   read with no Season number and no Series titles, and a candidate under the
   submission's parent always in the submission's context. Each
   `expected.discarded` entry names the rule by the engine's own name:
   `family`, `episode number`, `other parent` or `release date`. A port must
   pass every case; BMR-Review's `tests/test_discard_vectors.py` runs them
   through the reference.

10. **Discard tokens and recovery (2.28.0, 2026-11-29; De-Dupe UI S-50,
    S-51).** No value moved; the corpus is unchanged (stamps only); the
    discard vectors grow 43 -> 46 (one Devanagari Episode word, one
    Devanagari part word, one Thai Episode word). Porting requirements:
    * Title tokens for the discard rules keep combining marks (Unicode Mn
      and Mc) with their word; only punctuation and symbols become spaces.
      (Python's `\w` excludes the marks, which split `एपिसोड`, `भाग` and
      `ตอนที่` into pieces no token could equal.)
    * A recovered row re-presents the offered candidates the rules
      discarded, so their discard note survives recovery. They return as
      offered candidates (origin `shortlist`), never as recovery finds, and
      are excluded from the recovery search.

11. **Episode title rules and one date rule (2.29.0, 2026-12-02; BMR-Review's
    requests of 2026-11-30, with their two addenda, branch
    `episode-title-rules-2026-11-30` at `441540f`).** Two values removed:
    `DATE_PROFILES["Episode"]`, and `AUTOMATCH_YEAR_GAP` with its auto-match
    blocker; nothing else moved. Corpus 70 -> 77 (7 new fixtures:
    `episode-other-parent-number-titles-not-presented`,
    `episode-other-parent-real-titles-presented`,
    `episode-date-titles-same-date-different-number-presented`,
    `episode-date-titles-different-dates-not-presented`,
    `episode-number-title-is-not-a-basic-title`,
    `episode-year-only-same-year-state-identical`,
    `episode-title-date-differs-from-sibling-release-date-real-title`); 2
    invariants re-derived (`episode-estimated-year-gap-scores-below-year-match`
    from the Basic credits: `release_date` max 0.99, below the 1.00 year
    match, and min 0.71, the same gap unflagged;
    `system-title-mismatch-does-not-eliminate`: Accept, score min 80, by the
    counted-title cap); 10 snapshots move by intent. Discard vectors 46 -> 57
    (entry 9). Porting requirements:
    * **Rule 3, another parent** (operator, 2026-11-30: "For episodes, you
      only consider episodes with a different Parent ID (but same Family ID)
      when they can be matched on Title."). Two Episodes of one family under
      DIFFERENT parents: when either has no REAL title -- only a
      system-generated title, a title that says nothing but its numbers, or
      one that is nothing but its own release date -- the candidate is
      discarded (`other parent`). The candidate's titles are read in ITS
      parent's context (its Season Number and Series titles).
    * **Rule 4, date titles** (operator, 2026-11-30). Same-parent Episodes
      each titled by nothing but its own full release date (any written form,
      European or US, read both ways against that date; an Episode word or the
      Series title may stand before or after it). The titles are ignored and
      the dates decide: the release dates differ, and the Distribution Numbers
      differ too when both carry one -> discarded (`release date`); otherwise
      presented (same date, different numbers included) and scored without
      the titles. Checked before rules 3 and 2; rule 2 never decides such a
      pair. Order: `family`, `release date`, `other parent`, `episode
      number`; a shared identity Alt ID overrides every rule. The discard
      notes list every rule that fired, and the all-discarded `reason` names
      the new rules (three snapshots move on its text alone).
    * **Generic titles are not titles.** A title that is nothing but the
      record's own full release date is not a real title; two Episodes under
      different parents are compared only when both have a real title, and
      two same-parent Episodes that are both date-titled are decided by their
      dates (and Distribution Numbers), never by their titles. In scoring, two
      Episodes are compared without system and generic titles, and without
      date titles only when BOTH are date-titled.
    * **The Episode<->Basic gate needs a user title that NAMES the episode**
      (the same real-title test as the discard rules): 'Episódio 8' was
      proposed as a 1998 12-minute short titled 'Episodio' at 73.3.
    * **The counted-title cap (addendum 1).** The "no shared similar title"
      Review cap reads only a title the score COUNTED; an inherited or
      system-generated title on one side no longer holds the pair at Review
      (operator, 2026-11-30: "a record where titles aren't scored (or other
      values aren't scored for some reason) still has an opportunity to make
      it to manual review or to auto-match based on the amount of match among
      the elements that are scored").
    * **One date rule for every creation type (addendum 2).** Operator,
      2026-11-30: "The date match rule applies in all cases, not just
      Episodes. It should give full credit if both records have only a year
      and the year matches exactly, both have full dates and the dates match
      exactly, almost full credit for a year compared to a full date with the
      same year on both sides, then diminishing credit for how far two dates
      are apart (if both records have full dates) or how far two years are
      apart (if one or both only have a year). Dates that are far apart cannot
      prevent a match, they just diminish the match quality. (For example, FOX
      will often use their year of first broadcast for acquired content that
      may have been produced 10 or 20 years earlier ...)" So
      `DATE_PROFILES["Episode"]` is removed and every type takes Basic (Date
      profiles, below); `AUTOMATCH_YEAR_GAP` and its auto-match blocker are
      removed. The near-miss recovery search is part of the rule, not
      optional: recovery also runs on a row held at Review only by the
      near-miss floor (every candidate a Reject or unresolved). Without it,
      full year credit lifted a shortlist candidate to 25.3, the row became
      Review, the search stopped, and two records round 11's reviewer chose
      were never shown; with it, none.
    * **Two `exact_states` changes** (operator, 2026-11-30: "Since both are
      just years, an exact year match should count as green. If one were a
      date and one were a year with the year common to both, that would be
      yellow."). The `release_date` state follows the values as well as `q`:
      two year-only dates of the same year -> `identical`; a full date against
      a year-only date of that year -> `similar`. The glyph only, never `q` or
      the score; applied in the payload and in the golden snapshot alike, and
      pinned by the `field_states` pair invariant (golden-pairs.md §3).
    * **`year_vs_full_date_credit`**, a date-profile key, shipped INERT
      (eidr-core 0.87.0; ruled 2026-12-02). A year against a full date of that
      year earns `year_vs_full_date_credit` (almost full); only an exact
      year-only pair or an exact full date earns 1.00. Absent, the engine
      scores exactly as before (Date profiles, below). The value is
      BMR-Review's to set in its own measured cycle: 2.31.0 was reserved
      for landing it (2.30.0 was, until the S-52 corpus addition took that
      number; entry 13). **Withdrawn at 2.31.0** (entry 15): the operator
      ruled on 2026-12-08 that the same year is an exact match, so the key
      stays unset, no version is reserved for it, and such a pair scores the
      gap-0 credit, 1.00 under Basic, with the state `identical`.

12. **Wording only (document 2.29.1, 2026-12-03; Full Code Review, BMR-Review's
    challenge log of 2026-12-03).** The `$spec` version in compare-spec.json
    stays 2.29.0: no value, rule or format moved, the corpus and the discard
    vectors are unchanged, and there is nothing new to port (a wording-only
    change bumps this document's patch level only, operator ruling
    2026-11-29). The authoring rule (Date profiles) notes that
    `validate_date_profile` now also reports year-table keys that are not
    contiguous (eidr-core 0.93.0), since a gap between keys falls back to the
    legacy curve.

13. **Three case fixtures and one discard vector (2.30.0, 2026-12-04; De-Dupe
    UI S-52, ruled by eidr-core 2026-12-04; number and execution by eidr-core,
    0.94.0).** No rule or value moves (digest as 2.29.0); every existing
    fixture's snapshot is unchanged apart from its `spec_version` stamp. The
    additions pin rules that already shipped at 2.29.0 and that no fixture
    exercised. Corpus 77 -> 80, three `case` fixtures (BMR-Review
    `fixtures-pending`, `c4a5596`):
    * `basic-sole-accept-years-apart-auto-matches`: release years far apart
      only diminish the score; they no longer block a sole Accept (the
      year-gap auto-match blocker removed at 2.29.0, entry 11). Same title,
      director, cast, country, length and IMDb ID, years 2001 and 2005:
      `Accept: sole match` at 96.5, below the 99 bypass, so only the removed
      blocker could have held it.
    * `episode-generic-title-not-scored-across-parents`: a generic title
      ('Episode 5') is left out of the score for ANY Episode pair, not only a
      same-parent numbered pair. Two Episodes of one family under different
      Seasons share only Distribution Number 5 and the generic title; without
      it the candidate is rejected (`Disagree: all candidates rejected`, 20.2),
      where scoring it would lift the pair to Review.
    * `episode-one-sided-date-title-stays-in-the-score`: the scoring half drops
      date titles only when BOTH Episodes are titled by their own release date
      (rule 4). Only the submission is date-titled here, so its title stays in
      the score and the different date keeps the title low (Review, 25.5);
      dropping it from one side left the sibling nothing to be told apart by
      and proposed it at 92.1 (`Disagree: other match`), the round-12 shape.

    Discard vectors 57 -> 58: `release-date-title-after-the-series-title-discarded`
    (a date title may follow the Series title: '23/11/2026 - Melhor da Tarde'
    under the Series 'Melhor da Tarde' is a date title, so rule 4 decides by
    the dates). Nothing new to port FROM THIS ENTRY: a port that passes the
    2.29.0 rules passes these; but see entry 14, because the same eidr-core
    release changed a predicate the engine calls. The
    `year_vs_full_date_credit` reservation moves from 2.30.0
    to **2.31.0** (entry 11, Date profiles). BMR-Review had provisionally noted
    2.30.0 for its own T61 value change, which is that value; T61 now takes
    2.31.0.

14. **Wording only (document 2.30.1, 2026-12-04; De-Dupe UI's acceptance of
    eidr-core 0.94.0).** The `$spec` version stays 2.30.0: no value, rule,
    format, fixture or vector moved. Entry 13 said "nothing new to port";
    that is true of the corpus addition and false of the release that carried
    it. eidr-core 0.94.0 also shipped normalized-record v1.4, which changed
    `ordering.is_shortdoi` (a ShortDOI is decided by the Type; a Proprietary
    ID with Domain `ShortDOI` is compared and shown like any Proprietary ID;
    a Type-less Domain `ShortDOI`, the BMR sheet shape, still counts). The
    engine calls that predicate in `cmp_alt_ids`, the strong anchor, the
    auto-match blockers, the gate's identity route and the presentation
    skip, so **a port must follow it** even though this specification's
    number did not move. De-Dupe UI ported it the same day (its `05 §10`,
    `08 §5`) and added two comparator vectors
    (`shortdoi-domain-without-type-skipped`,
    `proprietary-domain-shortdoi-is-compared`). Rule from here on: when a
    release outside this specification changes a predicate the engine calls,
    this history names it as "no value moves; a port must follow", in the
    entry of the version current at that release.

15. **Year-only date states, Distribution Numbers, the number anchor and
    value-less Alt IDs (2.31.0, 2026-12-08; the operator's two rulings of
    2026-12-08 from BMR-Review's branch `dates-episode-numbers-2026-12-08` at
    `90dc84b`, and FCR core-AR-04; number and execution by eidr-core, 0.98.0).**
    No value moves (digest as 2.30.0). Corpus 80 -> 84: four fixtures
    (`release-year-only-against-full-date-same-year-is-identical`,
    `release-year-only-one-year-apart-is-similar`,
    `episode-number-match-leaves-out-untitled-others`,
    `episode-separated-number-matches-in-any-order`), each failing under its
    own mutant in BMR-Review. Two snapshots move, in the `release_date` state
    only: `basic-strong-match` (1999-03-31 against 1999) `similar` ->
    `identical`, and
    `crosstype-unclassified-series-different-year-stays-ineligible` (2023
    against 2024) `mismatch` -> `similar`. No other result of the corpus
    moves, before or after eidr-core's comparator changes below. The discard
    vectors are unchanged (58); BMR-Review extends them in the API Shim's set
    (its T65) and a later version ships them. Porting requirements:
    * **Year-only release date states** (operator, 2026-12-08: "When a
      submitted record is compared to a candidate where at least one of them
      has a year-only release date, identical years in the two records is
      considered an exact match, +/- 1 year are a similar match."). With a
      year-only date on EITHER side: the same year -> `identical`, one year
      apart -> `similar`, whatever `q` bands to; otherwise the banding. Two
      full dates keep the banding. This replaces 2.29.0's rule (entry 11)
      that a full date against a year of that year is `similar`. The glyph
      only, never `q` or the score (reference: BMR-Review
      `report.exact_states`).
    * **Distribution Numbers are alphanumeric strings** (operator,
      2026-12-08: "Distribution numbers are alphanumeric strings, not just
      integers. If the distribution number has a separator character ("/" or
      "-"), they are a match if the sub-numbers all match, regardless of
      which order the sub-numbers are on either side of the separator.").
      Two numbers are the same number when, split at `/` or `-` (spaces
      around the separator ignored), each sub-number trimmed, case folded
      and stripped of leading zeros, the SETS of non-empty sub-numbers are
      equal: `16a` = `16A`, `005` = `5`, `1-2` = `1/2`, `101/102` = `102 / 101`
      = `101-102`; `101/102` != `101`. Two empty numbers are not the same.
      Reference: eidr-core `compare.number_parts` / `compare.same_number`
      (extracted from BMR-Review `discard.number_parts` / `same_number`). It
      applies everywhere a number is compared:
      - `cmp_distribution_number` scores 1.0 (`number match`) for the same
        number. A number with no sub-number (empty, blank, a bare `/` or
        `-`) is absent. Results that move: the same number written with
        another case or another separator, or its sub-numbers in another
        order, scores 1.0 where it scored 0.0; `/` or `-` alone is absent
        where it was compared (0.0, or 1.0 against itself).
      - the episodic cross-match (half credit when any of the distribution
        number, house sequence and alternate numbers of one record is the
        same number as any of the other's) reads each number the same way.
        House sequence and Season sequence number comparisons themselves are
        unchanged.
      - discard rule 2 (`episode number`) and rule 4 (`release date`) decide
        "different number" by it, and a title is generic (says nothing but
        the record's numbers) when it carries a separated number's
        sub-numbers in any order: `Episode 102/101` for number `101/102`.
    * **Rule 5, the number anchor** (operator, 2026-12-08: "Once you have an
      episode matched by number, other potential candidates with different
      numbers or no numbers (and system-generated titles or Episode #E
      pattern titles) are not considered for match."). Applied after
      scoring, to the presented candidates. It applies when the submitted
      Episode has a Distribution Number and no title to score (every title
      system-generated or generic). An ANCHOR is a presented candidate
      Episode with no title to score and the same number. When an anchor
      exists, every other presented candidate Episode with no title to score
      and another number or none is not shown: rule `episode number match`,
      note `N candidate(s) not shown (episode number match rule): ...`. A
      candidate with a title to score is untouched, and a shared identity
      Alt ID overrides the rule as it overrides every rule (S-48). Reference:
      BMR-Review `discard.number_anchor_discards`, applied in
      `report.evaluate_case`.
    * **An Alt ID entry with no Value is skipped** (FCR core-AR-04). An entry
      whose Value is null, empty or blank is neither a match nor a conflict,
      in `cmp_alt_ids` and in the per-item states (a value-less candidate
      entry is `neutral`). Before, two value-less entries under one Kind
      scored a common Alt ID (the key was the text `none`), which counts
      toward the alt-ID bonus and `ALT_CORROBORATION_STRONG_MIN`, and a
      value-less entry against a valued one counted a conflict. No fixture
      carries such an entry; BMR-Review's record builders never build one.
    `year_vs_full_date_credit` stays unset: BMR-Review's T61 is withdrawn by
    the first ruling (entry 11), and the key is still read only when
    present.

**Shipped inert in eidr-core 0.77.0; both LANDED 2026-11-24 (2.22.0, 2.23.0).** Two title
rules from BMR-Review's handoff of 2026-11-23, approved by the operator the
same day. Each is read from an OPTIONAL parameter, as
`INTERNAL_TITLE_DISCOUNT` first was: absent, the engine scores exactly as
before. BMR-Review sets the knob in `config.py` in its own measured cycle, at
the version reserved for it, and these become porting requirements then.

* **`TITLE_BONUS_MIN_BEST` = 0.85 (LANDED at compare-spec 2.22.0, 2026-11-24; now a porting requirement).** When the
  best aligned title pair is below it, the title quality is that best pair
  alone, with no accumulation bonus. Two 0.69 pairs had added up to 1.133,
  and a different film ("A Christmas Gift of Love" against "An Antique
  Christmas", same cast, year and length) scored 94.0 Accept. Applied in
  `cmp_titles`, after the Internal-title rule; the shared
  `nonlinear.accumulate` is unchanged. The detail gains `no bonus, weak best`.
  A value outside (0, 1] is refused.
* **`TITLE_DATE_TOKENS` = true (LANDED at compare-spec 2.23.0, 2026-11-24; Episode/Season pairs only; now a porting requirement, including BMR-Review's Review cap on a `date_ambiguous` pair).** A
  date in a title is read as a date before segments and part numbers:
  `d/m/y`, `d.m.y`, `d-m-y` (same separator twice, two- or four-digit
  year), `y-m-d`, and `m/d` after an English weekday (`Mon, 6/16`); day and
  month must be plausible in either order. Dates compare literally, never
  interpreted (`2026-08-13` equals `13/08/2026`; a two-digit year matches on
  its last two digits; `m/d` against a full date is a mismatch, since d/m
  and m/d cannot be told apart). Both titles dated and equal: the rest is
  compared. Both dated and different: `COMBINATION_DIFFERS_QUALITY` (0.20).
  One side dated: the rest is compared and `cmp_titles` meta
  `date_ambiguous` is true (BMR-Review's scorer caps it at Review, as
  `part_ambiguous`). The part checks read the titles with their dates
  removed. The meta key is present only with the knob set. A non-bool value
  is refused.

**Shipped inert in eidr-core 0.81.0; LANDED 2026-11-27 (2.26.0).** Read from an OPTIONAL parameter
as above: absent, the engine scores exactly as before. BMR-Review set it in
its measured cycle at 2.26.0 (R2-episodic: 15 daily-programme rows return
to `Accept: sole match`, every other labelled corpus unchanged); it is now a
porting requirement, pinned by the golden pair
`episode-title-date-differs-from-sibling-release-date`.

* **`TITLE_DATE_VS_RELEASE_DATE` = true (operator approved 2026-11-26; BMR-Review handoff of 2026-11-24, section 1 follow-up; Episode/Season pairs only, and only with `TITLE_DATE_TOKENS` true; LANDED at compare-spec 2.26.0, 2026-11-27; now a porting requirement).**
  When exactly ONE title of a pair is dated, the undated record's own
  release date stands in for the date its title lacks: if none of the title's
  dates can be that day, the pair is two different days and scores
  `COMBINATION_DIFFERS_QUALITY` (0.20), as two differently dated titles do,
  and is not `date_ambiguous`. The case: '04/09/2026 - Esporte Total' against
  a sibling system-titled 'Esporte Total: Season 2025: Episode 182' with
  ReleaseDate 2025-09-04 is a different programme; the true record with
  ReleaseDate 2026-09-04 is not, and stays `date_ambiguous` as before. A date
  token "can be" the day under EITHER reading, d/m or m/d (`date_tokens`
  keeps a written date literally, and 09/04/2026 is the 4th of September to
  one registrant and the 9th of April to another), so an ambiguous date never
  fires; a two-digit year matches on its last two digits; a weekday `m/d`
  has no year and compares month and day only. The release date is used only
  when the record asserts a full calendar date: not year-only, not estimated
  (RD:Pro), not a 1970-01-01 epoch default, and not inherited or
  system-supplied by provenance (absent provenance counts as the record's
  own). When both titles are dated, their own dates decide and release dates
  are not read. With the knob present, `cmp_titles` meta carries
  `date_differs_from_release_date` (true when the rule met any title pair) and
  the detail gains `title date differs from release date`. The per-item title
  states read the pair under the same rule (they share the comparator's
  similarity). A non-bool value is refused; set without `TITLE_DATE_TOKENS`
  it does nothing.

**Reserved, not landed (shipped inert after eidr-core 0.82.0; no
compare-spec version assigned).** Read from an OPTIONAL parameter as above:
absent, the engine scores exactly as before. It is NOT in
`compare-spec.json`, and no porting requirement follows from it. It exists so
BMR-Review can measure the rule; if BMR-Review lands it, eidr-core assigns the
compare-spec version then and this entry moves up beside the others. The
whole golden corpus is unchanged with it absent, false, or true (no fixture
yet carries the shape).

* **`TITLE_STOPWORD_OVERLAP_NO_PARTIAL` = true/false (BMR-Review title-floor
  lead, round 11; all title pairs, not only Episode/Season).**
  `titles.fuzzy` is `max(token_set_ratio, WRatio)`. Once one title is at
  least 1.5x longer, WRatio's partial scaling scores any pair that shares ONE
  token at 100 x 0.95 x 0.9 = 85.5, so unrelated titles sharing only a
  stopword score 0.855: "Mr. & Mrs. Christmas" against "Sugar & Vice: A
  Hannah Swensen Mystery" (only "and"), "Dream in the Front, Party in the
  Back" against "Barbie: Out of the Box" (only "the"). Round 11 had 16 such
  candidates, all rejected by reviewers. With the knob true, a pair of
  normalised titles that shares at least one token, where every shared token
  is a stopword, scores `token_set_ratio` alone (0.41 and 0.52 for the two
  examples): WRatio gets no credit. A pair sharing no token at all is not
  affected. The rule applies to every fuzzy comparison inside
  `title_similarity` (the flat comparison, part bases, segments), because
  each is gated at 0.85, which 0.855 clears; `titles.fuzzy` itself, which
  persons and organisations also use, is unchanged. The stopwords are
  `normalize`'s leading-article set (`_ARTICLES`: en, fr, es, de, it) plus a
  short list of connectors in the same languages kept in
  `compare/titles.py` (`_TITLE_CONNECTORS`: and, or, of, in, on, at, to,
  for, with, from, by, vs; et, ou, de, du, au, aux, en, sur, pour, avec; y,
  e, o, del, con, por, para; und, oder, von, vom, im, mit, zu, zum, zur; di,
  della, dello, dei, da, nel, per). `normalize` holds no stopword list of its
  own. "&" and "+" are already read as "and" by `norm_title`. Pairs that
  share a content word ("Legacy" against "Legacy West", "Ludovico Einaudi -
  Le Onde" against "Le Onde") keep their score. A non-bool value is refused.
  No meta key or detail text is added.

16. **The family line, another work, and the source's own EIDR ID (2.32.0,
    2026-12-13; the operator's rulings of 2026-12-13 from BMR-Review's branch
    `family-line-2026-12-13` at `b373435`; number and execution by eidr-core,
    0.104.0).** Six values are NEW and no existing value moves:
    `DIFFERENT_WORK_ANCHOR_MIN` 99.0, `DIFFERENT_WORK_YEAR_GAP` 2,
    `DIFFERENT_WORK_NAME_MAX` 0.70, `DIFFERENT_WORK_TITLE_MAX` 0.85,
    `STATED_ID_ACCEPT` true, `STATED_ID_SOURCES` (`cited`, `alias`); 71 -> 77
    values, so the values digest moves and the pin has its own 2.32.0 line.
    Corpus 84 -> 99: fifteen `case` fixtures, each failing under its own
    mutant in BMR-Review (rule 6: `family-line-descendant-of-the-match-is-not-a-rival`,
    `family-line-own-parent-is-never-a-match`,
    `family-line-with-no-accept-presents-both`,
    `own-parent-of-the-same-type-is-held`; rule 7: the five
    `different-work-*`; the stated ID: the six `stated-id-*`). Every one of
    the 84 existing snapshots changes its `spec_version` stamp only. Two new
    optional keys on a fixture's submitted record (golden-pairs.md section
    2). The discard vectors are unchanged (58): rules 6 and 7 have no
    language-neutral vectors yet, and a later version ships them when
    BMR-Review writes them for the API Shim's set. Measured by BMR-Review on
    the 6,707 held rows of its Wikidata batch of 2026-12: 243 clear as a sole
    match, 2,406 as a stated match, 4,058 stay held, no proposal changes.
    Porting requirements:
    * **Discard rule 6, the family line** (operator, 2026-12-13: "A record
      cannot be a match to its own Parent ID or Family ID ... The fact that
      someone has said that Record A is a child of record B is their
      assertion that they are different things."). The ancestors of a record
      are its Parent ID, that record's parent and so on, then its Family ID
      (child creation types only), checksum-valid EIDR IDs only. Two halves.
      Submission against candidate: a candidate that is an ancestor of the
      submitted record, or a descendant of it, is discarded. Candidate
      against candidate: once ONE candidate scores Accept, every other
      candidate that is its ancestor or its descendant is left out; with no
      Accept both stay, and two Accepts in one line stay. **A shared identity
      Alt ID does NOT override this rule** (it overrides rules 1 to 5): a
      registrant often repeats the work's IMDb ID on its Edit, and the parent
      link still says they are two things. Rule 6 runs first.
    * **Rule 6's hold: a DEFAULT, pending the operator's D123 answer.** When
      the submission's own parent is of the SAME creation type and would
      otherwise have scored Accept or Review, the row is held as Review with
      NO MATCH proposed and a reason that names the parent
      (`own-parent-of-the-same-type-is-held`). The parent is still never
      shown or proposed. A parent of another type (a Season's Series) closes
      as before. Why a hold: a member may have named the existing record as
      its parent by mistake, and closing the row in an audit round leads to
      registration, the one step that cannot be undone. If the operator
      answers that such a row is simply No Match, the hold comes out as a
      stated change in a later version.
    * **Discard rule 7, another work** (operator, 2026-12-13, from his notes
      on 63 pairs of tied candidates). Once a candidate scores Accept AND
      shares an identity Alt ID with the submission (the match), a
      REVIEW-band candidate that shares no identity Alt ID with the
      submission or with the match is left out when one of these holds: it
      states another IMDb or Wikidata ID where the submission and the match
      share theirs, and the match scores `DIFFERENT_WORK_ANCHOR_MIN` or more;
      it is not a child record, its title is the match's with another part
      number or a number the match lacks, and its year differs; both are
      Episodes of one parent with different Distribution Numbers
      (`same_number`) and every title pair below `DIFFERENT_WORK_TITLE_MAX`;
      it is not a child record and differs from the submission AND from the
      match on director (every name pair below `DIFFERENT_WORK_NAME_MAX`),
      country (no country in common) AND year (`DIFFERENT_WORK_YEAR_GAP` or
      more apart), all three, each side stating all three
      (`different-work-director-and-country-alone-is-shown`). A candidate that
      scores Accept is never left out: two Accepts are how the registry's own
      duplicates look, and those are a reviewer's question.
    * **The source's own EIDR ID** (operator, 2026-12-13: "Yes, accept the
      Wikidata ID rule and re-run with both"). When `STATED_ID_ACCEPT` is
      true, the best candidate scores Accept, no auto-match gate fires (the
      gates a sole Accept must pass), and that candidate IS the EIDR ID the
      record's own source states, the row clears with the NEW label
      `Accept: stated match`, even beside other candidates. The label is
      distinct from `Accept: sole match` so the basis can always be told; a
      consumer that tests the `Accept:` prefix clears it without change, one
      that enumerates labels must add it. The stated ID counts only when its
      origin is in `STATED_ID_SOURCES`: `cited` (the source states this ID)
      or `alias` (it states an ID that now points to this one; the alias is
      followed before the comparison). Never: an ID from a pair this engine
      confirmed itself (circular), an untraced origin, a blank, or a sheet
      with no origin column. It only CONFIRMS: it never adds, raises,
      reorders or chooses a candidate, and it does not lift a Review-band
      candidate. Under the operator's D65 this is his ruling on what the
      audit confirms; BMR-Review's verdict export names the basis `stated`
      in `Confirmed by` (precedence `human`, `rule`, `stated`; a reviewer's
      rejection outranks it). Evidence: on his reviews of 1,154 Wikidata rows
      in August 2026, 629 of 629 rows of this shape were the same work.

17. **A common Alt ID shows a candidate whatever rule or score would hide it
    (2.33.0, 2026-12-15; the operator's rulings of 2026-12-15 from
    BMR-Review's branch `family-line-alt-id-2026-12-15` at `ddb674c`; number
    and execution by eidr-core, 0.108.0).** No value is added or moved (77
    values; the values digest is 2.32.0's). It WITHDRAWS two statements of
    entry 16: rule 6's hold of a same-type parent, and "a shared identity Alt
    ID does NOT override this rule". A port that took either from 2.32.0
    takes it out. The operator's words:
    * On a record and its own ancestor (work list v18, D123 point 1): "A
      direct ancestor is never presented as a potential match for a
      descendant (and vice versa) unless they have a common Alt ID. Match
      candidates are generally siblings, cousins, etc."
    * On how far the exception reaches (work list v19, D139): "(b) "unless
      they have a common Alt ID" is a common exception to all rules that
      might otherwise prevent a candidate from being shown. The record may
      have a very low match score (potentially 0, well below the low
      threshold), but it would still appear due to the matching Alt ID."

    Porting requirements:
    * **A common Alt ID is identity only.** The submission and the candidate
      carry an Alt ID of the same Kind and value, with the relation
      `IsSameAs` or empty on BOTH. A relation such as `IsDerivedFrom` says
      the ID belongs to another work and is not common
      (`family-line-related-alt-id-is-not-common`,
      `related-alt-id-does-not-show-a-low-score`).
    * **Test the common Alt ID first. It overrides every rule that hides a
      candidate.** Rule by rule:

      | What can hide a candidate | Shown with a common Alt ID at 2.32.0? | At 2.33.0 |
      |---|---|---|
      | Rules 1 to 4 (family, episode number, other parent, release date) | yes | unchanged |
      | Rule 5 (episode number match) | yes | unchanged |
      | Rule 6, the submission's own ancestor or descendant | no | shown; Review at most |
      | Rule 6, an ancestor or descendant of the match | no | shown |
      | Rule 7 (another work) | yes (it already skips such a candidate) | unchanged |
      | The explicit-relationship exclusion (entry 3: the film a trailer promotes) | no | shown; Review at most |
      | The low threshold: every candidate is a Reject, so the row closes as a no-match | no | the row goes to Review and proposes the candidate that has the common Alt ID |
      | The low threshold: a Reject found by the registry search is dropped from the list | no | kept |
      | The registry is not searched when something credible was offered | no | a lookup by Alt ID on every row a reviewer sees (below) |

    * **"Shown" means shown for review.** A candidate brought back for
      rule 1, rule 6, a relationship or a low score never clears a row by
      itself: an ancestor or descendant of the submission, or a relationship
      target, is capped at 79.0 (the top of the Review band) and is never
      auto-matched (`own-parent-with-a-common-alt-id-is-never-auto-matched`);
      a score below the Review band stays a Reject and is shown as one. One
      brought back for rules 2 to 5 is scored normally, as before 2.33.0,
      and can clear a row (corrected at document 2.33.1, entry 18; rule 2
      left that list at 2.34.0, entry 19). He calls it
      "a potential match", and the parent link is still the registrant's
      statement that the two are different things.
    * **Rule 6 without a common Alt ID.** The submission's own ancestor or
      descendant is not a candidate, of the same creation type or another,
      and the row is assessed on what remains. 2.32.0's hold is gone: the
      input that was held now closes as `Disagree: all candidates rejected`,
      NO MATCH, and clears (`own-parent-of-the-same-type-is-not-a-candidate`).
      Such a row goes on to registration; that is the consequence of his
      ruling, stated to him.
    * **Rule 6 between two candidates.** Once one candidate scores Accept,
      its ancestors and descendants are still left out, EXCEPT one that has a
      common Alt ID with the submission: that one is shown beside the match
      (`family-line-edit-of-the-match-with-a-common-alt-id-is-shown`, a film
      and its Edit that repeats the film's IMDb ID).
    * **Beside an Accept, a Reject with a common Alt ID is shown and the row
      still clears** (`common-alt-id-at-a-low-score-does-not-hold-the-match`).
      This rests on the operator's ruling of 2026-09-26 ("A single Accept on
      its own or accompanied only by Rejects should be processed as an
      auto-match decision"); it is BMR-Review's reading, accepted by
      eidr-core, and he has not been asked about this case by itself.
    * **A row can be `Review` while its proposed candidate's own verdict is
      `Reject`** (`common-alt-id-is-shown-whatever-its-score`). The reason
      text: "No candidate scores high enough to be a match, but <ID> has a
      common Alt ID with the submission, so it is shown whatever its score —
      confirm it is the same work, or reject it."
    * **The lookup by Alt ID.** Until 2.33.0 the registry search ran only on
      a row with no credible candidate, so on a held row a record carrying
      the submission's own Alt ID was never found. Now every row that goes
      to a reviewer is looked up once by the submission's Alt IDs (the first
      probe of the existing search, unchanged), and the row is scored again
      as the same kind with the offered candidates first; all gates apply. A
      row that clears was NOT looked up until 2.38.0; since then it is
      (history entry 23). Notes: "registry looked up by Alt
      ID: N more candidate(s) with a common Alt ID", and "registry lookup by
      Alt ID FAILED, ..." when the query fails
      (`common-alt-id-found-by-the-search-is-shown`). A port with no registry
      search of its own takes the candidates it is given; the rule it must
      reproduce is that such a candidate is kept and shown.
    * **An additive key.** Each shown candidate that has a common Alt ID
      with the submission carries `common_alt_id: true` in the row's
      candidate list. A consumer that does not know the key is unaffected.
    * **The Mabuse case stands** (operator, 2026-12-15, D123 point 2: "(a)").
      Rule 7 already skips a candidate that shares an Alt ID with the
      submission, and the record it hides on the Wikidata item of that case
      shares none.

    Corpus 99 -> 108. DELETED: `own-parent-of-the-same-type-is-held` (it
    pinned the hold). AMENDED (4), each because the candidate had a common
    Alt ID that now keeps it shown, so the candidate lost it:
    `family-line-own-parent-is-never-a-match` (invariants unchanged; the
    Series no longer carries the IMDb ID, and the old input is now
    `family-line-common-alt-id-presents-the-parent`);
    `family-line-descendant-of-the-match-is-not-a-rival` (the data is now a
    Series and its titled Season, `proposed_id_is` is the Series, the other
    invariants unchanged); `family-line-with-no-accept-presents-both`
    (invariants unchanged; the Episode is now a candidate by its Class,
    Special); `relationship-target-is-never-a-candidate` (`notes_match` adds
    `candidate(s) excluded`). NEW (10):
    `common-alt-id-is-shown-whatever-its-score`,
    `common-alt-id-found-by-the-search-is-shown`,
    `common-alt-id-at-a-low-score-does-not-hold-the-match`,
    `related-alt-id-does-not-show-a-low-score`,
    `family-line-edit-of-the-match-with-a-common-alt-id-is-shown`,
    `relationship-target-with-a-common-alt-id-is-shown`,
    `family-line-common-alt-id-presents-the-parent` (`Review`, proposes the
    Series, does not clear; the note says "have a common Alt ID" and must
    NOT say "not shown (family line rule)"),
    `family-line-related-alt-id-is-not-common`,
    `own-parent-of-the-same-type-is-not-a-candidate` (the "as its parent"
    text must not appear), `own-parent-with-a-common-alt-id-is-never-auto-matched`.
    Every one of the 94 other snapshots changes its `spec_version` stamp
    only. The pair in the low-score fixtures scores 18.8; a score of exactly
    0 is a unit test in BMR-Review, because no honest pair with a matching
    Alt ID scores 0. No fixture key is new.

    Vectors: rules 6 and 7 now have language-neutral vectors, owed since
    2.32.0, in `src/eidr_core/specs/discard_vectors/line-and-work-rules.json`
    (27 cases). They are a separate file from `discard-rules.json` because
    part of rule 6 and all of rule 7 read the score, so each candidate
    states its verdict and confidence; the API Shim's own set stays as
    posted (58). The threshold and the relationship exception are in the
    fixtures only, not in the vectors.

    Measured by BMR-Review. December Wikidata batch, live mirror, the 4,170
    rows the change can reach: 533 gain at least one candidate, 33 now clear
    (from the lookup, through the existing sole-match or stated-match gates),
    2 stop clearing. Labelled and drift sets, 83,597 rows from saved views
    (which do not run the registry search): 3 move. Audit rounds 3 to 14,
    6,974 rows from saved views: 2 move.

18. **Wording only (document 2.33.1, 2026-12-15; BMR-Review's acceptance of
    eidr-core 0.108.0).** The `$spec` version stays 2.33.0: no value, rule,
    format, fixture or vector moved, and there is nothing new to port. Entry
    17 said that a candidate "that only this exception brings back never
    clears a row by itself". That is true where 2.33.0 added the exception
    (rule 6, the explicit-relationship exclusion, the low threshold) and for
    rule 1, where the scorer holds the candidate. It is NOT true for rules 2
    to 5. There the exception is older than 2.33.0 (rule 2's dates from
    S-48), and a candidate it keeps is scored normally: two Episodes of one
    parent, Distribution Numbers 5 and 6, with one IMDb ID and one AMG ID in
    common, give `Accept: sole match` at 94.7. BMR-Review and eidr-core
    called that intended, because a true duplicate with a mistyped
    Distribution Number has exactly that shape; the operator overruled it
    the same day, and 2.34.0 (entry 19) holds such a pair at Review.
    BMR-Review measured no Accept for rules 3 and 4 in the same test
    (79.0 and 60.7), but no rule caps them. A port that capped every
    candidate with a common Alt ID at Review would be wrong for rules 2 to
    5; the fixtures and vectors never said so, only the sentence did. The
    error was in BMR-Review's handoff and eidr-core repeated it.

19. **Rule 2: mismatched numbers without real titles never auto-match,
    whatever Alt IDs are common; and an ID that cannot be loaded never hides
    a candidate (2.34.0, 2026-12-16; BMR-Review's branches
    `rule2-cap-2026-12-15` and `s57-2026-12-15`, numbered and executed by
    eidr-core).** No value is added or moved (77; the digest is 2.32.0's).

    **(a) The rule-2 hold.** Operator, 2026-12-15, on the example in entry
    18: "that assumes the episodes have titles that match exactly. If they
    don't have user-supplied titles (they have system-generated titles or
    Episode E# type titles that reduce to nothing), then the numbers are how
    you tell them apart and mismatched numbers, no matter how many Alt IDs
    in common, would not be auto-matched."
    * A candidate that rule 2 (`episode number`) would discard, and that a
      common Alt ID keeps shown, is capped at 79.0 (the top of the Review
      band) and never clears the row: the same treatment as rule 6 and a
      relationship target since 2.33.0. It is still SHOWN (D139 stands).
    * It applies exactly when rule 2 applies: same-parent Episodes that both
      carry a Distribution Number, the numbers differ, and at most one has a
      real title. So it also holds when only ONE of the two has a real
      title. A pair of date titles is left to rule 4, as in the discard
      order.
    * Two Episodes with real titles on both sides and different numbers are
      not rule 2's case and are scored on their titles as before
      (`episode-real-title-other-number-still-auto-matches`).
    * This reverses entry 18 for rule 2. Entry 18 says a port that caps
      rules 2 to 5 at Review would be wrong; from 2.34.0 a port MUST cap
      rule 2 and must still not cap rules 3 to 5.
    * Rules 3, 4 and 5 are NOT changed: a candidate a common Alt ID keeps
      under them is still scored normally. The operator's words name the
      episode number only. One case was open here and is closed by 2.35.0
      (entry 20): two Episodes titled only by the same release date, with
      different numbers and common Alt IDs, cleared at 94.7 until then.
    * Note on the row: "episode number: same parent, different Distribution
      Number (683 vs 684) and no title to tell them apart -- <ID>; shown for
      review only because they have a common Alt ID".
    * Reference: BMR-Review `discard.number_hold` (rule 2's own test read
      without the Alt ID exception, `discard.told_apart_by_number`), applied
      in `report.evaluate_case` on the code path of the rule-6 cap.

    **(b) S-57, found by De-Dupe UI while porting 2.33.0.** These are rules
    of the row assessment around the registry search and the lookup by Alt
    ID.
    1. On a row scored a second time with the registry search's finds, one
       candidate ID that could not be loaded closed the row as a no-match,
       although the search had found a Review-band candidate (since
       2.14.0). The Review cases are now tested first.
    2. A row whose only candidate could not be loaded (`Unresolved:
       candidate unavailable`) is now looked up by Alt ID like every other
       row a reviewer sees, and gets the full registry search as well: with
       no usable candidate it is no closer to a match than a row with none.
    3. The second scoring starts from the IDs as they were given, so it
       keeps a followed alias (`resolved_from` and its note) and the note on
       an excluded relationship target; the `alias followed:` notes on the
       submission's own Parent ID, Family ID and relationship targets are
       kept too. This holds for the full registry search as well.
    4. An Edit rejected on its details that has a common Alt ID has its own
       reason, in place of "No candidate scores high enough" beside a score
       of 100: "<ID> agrees with the submission on the base data and is
       rejected on its details (see the notes), but the two have a common
       Alt ID, so it is shown — confirm that it is another record, or match
       it."

    Corpus 108 -> 110. NEW (2):
    `episode-number-common-alt-ids-never-auto-match` ("Episode 683" /
    "Episode 684", an IMDb ID and an AMG ID in common: shown, `Review`, does
    not clear) and `episode-real-title-other-number-still-auto-matches` (the
    control: both titled "The Glass Harbour", clears). One existing snapshot
    gains the new note, `episode-number-shared-altid-is-presented`; its
    assessment, confidence and invariants do not change. Every other
    snapshot changes its `spec_version` stamp only. No fixture for S-57: the
    fixture format cannot say that a candidate ID cannot be loaded
    (BMR-Review suggests a key `unloadable_ids`; not decided), and points 2
    and 3 need a registry. The vectors are unchanged (58 and 27): the hold
    is in the assessment, not in the discard.

    Measured by BMR-Review. No row clears today through a rule-2 candidate
    kept by a common Alt ID, and no candidate of that shape exists, held or
    cleared, in the December batch on 2.33.0 (15,112 Episode rows), audit
    rounds 1 to 14 (4,834) or the labelled and drift sets (25,496). The
    December batch has 1,388 candidates with the same parent, a common Alt
    ID and different numbers; every one has a real title on both sides.
    S-57: 1,653 live December rows and 83,597 labelled and drift rows are
    identical before and after; of 6,974 audit rows one moves, from
    `Unresolved` to `Review` (round 11, token 1795220130043015069), by the
    full search of point 2.

20. **Rule 2's hold reaches a pair of date titles; and a row scored again
    keeps what the vendor said (2.35.0, 2026-12-16; BMR-Review's branch
    `s58-2026-12-16`, numbered and executed by eidr-core).** No value is added
    or moved (77; the digest is 2.32.0's).

    **(a) Date titles.** This closes the case entry 19 left open. Operator,
    2026-12-16, asked about two Episodes of one parent titled only by their
    release date, with different numbers and common Alt IDs: "Yes, send
    date-titled pairs to a reviewer too" (to De-Dupe UI); and to BMR-Review's
    question "Should two episodes titled only by the same date, with
    different numbers, be held for your review even when they share Alt
    IDs?": "Yes."
    * The hold of entry 19 no longer leaves a pair of date titles out: two
      same-parent Episodes titled only by the SAME date, with different
      Distribution Numbers, are capped at 79.0 and never clear the row.
    * It applies with a common Alt ID or without one; his "even when" covers
      both. Without a common Alt ID such a pair is shown by rule 4, and the
      hold changes its note, not its assessment (it was `Review` at 68.9).
      With a common Alt ID it was `Accept: sole match` at 94.7 and is now
      `Review`.
    * Rules 3 and 5, and pairs with the same number, are not touched. Two
      Episodes with DIFFERENT date titles are rule 4's discard, as before.
    * The note has a second ending for a pair with no common Alt ID:
      "episode number: same parent, different Distribution Number (683 vs
      684) and no title to tell them apart -- <ID>; shown for review, never
      an auto-match". With a common Alt ID the ending of entry 19 stands
      ("shown for review only because they have a common Alt ID").
    * Reference: BMR-Review `discard.number_hold`.

    **(b) S-58, found by De-Dupe UI.** Rules of the row around the registry
    search; scoring and gates are unchanged.
    1. A row that the registry search scored again reported the vendor's
       answer as "no match" even when the vendor had matched a record or
       offered candidates. It now keeps `tamr_kind`, `tamr_match_id` and
       `tamr_result` as they came.
    2. The four reasons that began "Tamr found no match" now begin with what
       is true of the row: "Tamr found no match", "Nothing that Tamr offered
       is a credible match", or "Tamr offered no candidate".
    3. For a record the registry created, an offered ID that is now an alias
       of that same record was scored against it (100) and left the proposal
       blank. It is left out, with a note. 4 of 4,017 registry-created audit
       rows have this shape.

    Corpus 110 -> 112. NEW (2):
    `episode-same-date-title-other-number-common-alt-id-is-held` (`Review`;
    without the hold it is `Accept: sole match` at 94.7) and
    `episode-same-date-title-other-number-is-held` (the same pair without
    Alt IDs: `Review` and the note; only the note pins it). One existing
    snapshot gains the note,
    `episode-date-titles-same-date-different-number-presented`. Every other
    snapshot changes its `spec_version` stamp only. No fixture for S-58:
    the vendor's answer and the registry search are outside the fixture
    format. The vectors are unchanged (58 and 27).

    Measured by BMR-Review: no row moves in 83,597 labelled and drift rows,
    6,974 audit rows (saved views) or 1,653 live December rows; none has the
    date-title shape with a common Alt ID. S-58 on the 1,653 live rows: 272
    get the vendor's kind back and 260 a corrected reason; no assessment,
    proposal or candidate moves.

21. **Alt ID domains that are declared equivalent are one Kind (2.36.0,
    2026-12-16; BMR-Review's branch `mpm-domains-2026-12-16`, with
    eidr-core's fold of `compare.alt_source`; numbered and executed by
    eidr-core).** No value is added or moved (77; the digest is 2.32.0's).
    Operator, 2026-12-16, to eidr-wikidata and to BMR-Review: "Treat
    wbd.com/MPM as equivalent to warnerbros.com/MPM. They are two different
    ways of expressing the same Alt ID comain." (domain)
    * **The list is data, not a rule of this document.** It is
      `altidtool_io/equivalent_domains.json` in eidr-core (0.114.0), one
      group today, each group with the ruling it rests on. A group added
      later needs no version of this spec, only a release of eidr-core that
      says so; a port must read the list, not copy today's pair.
    * **Compare by the folded key.** The Kind of an Alt ID is
      `domain_key(domain)`: trimmed, case-folded, and folded to the group's
      canonical domain. The same value under two equivalent domains is a
      common Alt ID in every sense of this document: the scorer's match and
      bonus, the per-item marks, the common-Alt-ID exception of the discard
      rules (entry 17), the cross-type candidates, the rank key.
    * **A conflict counts across the two.** Two different values under two
      equivalent domains disagree exactly as two values under one domain do
      (`alt-id-equivalent-domains-other-number-conflicts`).
    * **A domain written in the Type column takes the same fold.** Some
      submissions carry `wbd.com/MPM` as the type with no Domain; the type
      is then the namespace. A type on no list keeps its own form, and an
      opaque type with no domain still has no source.
    * **Fold at comparison, not when a record is read.** A record keeps the
      domain the registry states: the review page shows it and a merge
      writes it. A search of the registry by Alt ID asks for EVERY spelling
      (`equivalent_domains(domain)`), because a probe by the canonical form
      alone misses the records registered under the other.
    * **Nothing else is equivalent.** `wbd.com/PROPID` and
      `warnerbros.com/MPM` are not one domain; `themoviedb.org/movie` and
      `themoviedb.org/tv` stay two sources. The one malformed
      `warnerbros./MPM` in the registry is not folded; it is a data-quality
      matter.
    * **No record is rewritten.** The ruling is "compare as equal". In a
      merge, a value the surviving record already carries under an
      equivalent domain is not transferred again (ruled by eidr-core,
      stated to the operator; BMR-Review's merge tool changes separately,
      after its Sandbox 2 test).
    * Reference: `eidr_core.compare.alt_source`; BMR-Review
      `gate._identity_alt_keys`, `recover._alt_keys`.

    Corpus 112 -> 115. NEW (3): `alt-id-equivalent-domains-are-one-source`
    (the same number under the two domains: `alt_id` 1.0),
    `alt-id-equivalent-domains-other-number-conflicts` (one conflict), and
    the case `alt-id-equivalent-domains-are-a-common-alt-id` (Episodes of
    two families with the same number are shown for review; it fails when
    the gate compares the domain as written). Every other snapshot changes
    its `spec_version` stamp only. Discard vectors 58 -> 61
    (`discard-rules.json`, its `version` now 2.36.0):
    `family-equivalent-domain-shares-an-alt-id`,
    `family-equivalent-domain-other-number-is-not-shared`,
    `family-another-path-of-the-host-is-not-equivalent`. The line-and-work
    vectors are unchanged (27).

    Measured by BMR-Review. Nine labelled sets and the drift set, 83,597
    rows: none moves (no MPM numbers). Audit rounds 3 to 14 from recorded
    views, 6,974 rows: 8 move; right clears 212 -> 213, wrong clears 3 -> 3
    (the same three rows). The 1,801 audit rows with an MPM number, live: 29
    move. 4 that closed as no-match are held for review, because the search
    now finds the record with the same number; 4 go from `Review` to
    `Disagree: Tamr missed` with the same proposal and 1 to `Accept: sole
    match`, the reviewer having chosen that record in all five; 4 more
    change proposal; 16 change only in score or in the candidates shown. Of
    the 13 rows with a reviewer's answer none gets worse: nine propose the
    chosen record, against eight before, and the four where the reviewer
    said no match are still held. The December Wikidata batch has no MPM
    number. Mirror of 2026-12-15: about 187,400 Alt IDs under
    `warnerbros.com/MPM`, about 9,900 under `wbd.com/MPM`.

22. **A one-sided part number does not hold a Season or Episode that shares
    a title and its number (2.37.0, 2026-12-20; BMR-Review's branch
    `part-same-title-2026-12-20`, T68 R1; numbered and executed by
    eidr-core).** One value is added,
    `PART_AMBIGUOUS_SETTLED_BY_SAME_TITLE_AND_NUMBER` = true (78 values; a
    new digest). Operator, 2026-12-20: "Build the new Seasons and Episodes
    rule, but hold off on the new Series rule. I'm concerned about format
    sales where they continue to list the original production company (so
    also original country of origin), plus the local territory production
    company (and country of origin)."
    * **What was held, and why that was too much.** For an Episode/Season
      pair, `part_ambiguous` is true when ANY title pair has a part number
      on one side only, and the scorer caps the pair at Review (2.21.0). A
      sheet that lists a Season's title in every language nearly always has
      one such pair: "ALF: Season 2" on both sides is held because the sheet
      also lists "saison 2 d'Alf".
    * **The rule.** The cap does not apply when the two records ALSO share
      an identical title AND the same season or episode number. "Identical"
      is after normalisation; an Internal title does not count; a
      system-generated title does, on either side or both. The number is
      `sequence_number` for a Season and `distribution_number` for an
      Episode, compared at quality 1.0 in the rationale. The scorer then
      adds the note "title has a part number on one side only, but the
      records share an identical title and the same number: not held for
      it" and does not cap. "The Trial Part 1" against "The Trial" shares
      no identical title and stays held.
    * **Nothing in the comparison changes.** `cmp_titles` reports
      `part_ambiguous` exactly as before; only the scorer's use of it moves.
      A port reads the value and applies the same two conditions before its
      own cap.
    * **Not in this version:** the Series rule for countries that overlap
      but are not equal (T68 R2) is held by the operator and is not built.
    * **Corpus 115 -> 116:**
      `season-part-in-a-translation-only-is-not-held` (pair; Accept, score
      at least 80; with the value false it is 79.0 and Review). No existing
      fixture moves beyond its `spec_version` stamp.
    * **Measured by BMR-Review.** The operator's review of an 80-row sample
      of these holds (2026-12-19): the proposed record was right on 50 of
      50 Seasons and Episodes, and 48 of the 50 now clear to it (2 Seasons
      stay held by another rule). Labelled corpora unchanged (TAMR-EP,
      AMAZON, NE4, Mediafilm, NBCU, R1/R2, Medium). 16k drift guard: review
      queue 1,701 -> 1,455, 246 rows Review -> Agree, no flip, no change of
      an auto-clearing ID or of a proposal. December's held rows: 749 of
      892 clear (545 Seasons, 204 Episodes); 128 Series and 14 Seasons stay
      held. One row (Q49164408) moves from Review to `Disagree: other
      match` and still goes to a reviewer.

23. **A row that would clear is looked up by Alt ID too; three fixtures for
    2.37.0's edges (2.38.0, 2026-12-20; BMR-Review's branch
    `alt-id-sharer-2026-12-20`; numbered and executed by eidr-core).** No
    value is added or moved (78; the digest is 2.37.0's). Operator,
    2026-12-20: "Build only the narrower lookup".
    * **What changes.** Since 2.33.0 a row going to a reviewer is looked up
      once in the registry by the submission's own identity Alt IDs. A row
      that would CLEAR (`Agree`, or `Accept: ...` with a proposal) was not.
      Now it is: what the lookup finds is scored with the rest, as the same
      kind and with the offered candidates first, and the existing rules
      decide. Recovery only (BMR-Review's `--recover`).
    * **Nothing new holds a row.** The wider guard, a hold on every row
      where another record carries the submission's Alt ID, was shown to
      the operator and not built: it would override his rulings of
      2026-09-26 (a single Accept beside Rejects auto-matches) and of
      2026-12-13 (the stated-ID rule). A row is held after this change only
      where a record that was never scored before now scores into a rule
      that already holds.
    * **Found by the 2.37.0 re-run of December.** Q18040511 (3rd Rock,
      "Eat, Drink, Dick, Mary") cleared to the upstream tool's "Part 1"
      candidate; the record with the item's IMDb ID and air date had never
      been scored. Looked up, it scores 100 and the row clears to it as
      `Accept: stated match`, as it did at 2.33.0.
    * **A port with no registry search of its own** takes the candidates it
      is given, as before; nothing in the comparison or the gates changes.
    * **Corpus 116 -> 119, the edges of 2.37.0 (De-Dupe UI S-60).** Entry
      22's rule was pinned by one fixture and otherwise by BMR-Review's
      unit tests. Three `pair` fixtures now pin its conditions, each failing
      under its own change to the rule:
      `episode-part-in-a-translation-only-is-not-held` (the Episode branch;
      without it 79.0 and Review),
      `season-part-shared-internal-title-only-stays-in-review` (an Internal
      title does not count; counted, it would be 82.1 and Accept), and
      `episode-part-shared-title-other-number-stays-in-review` (the number
      must be equal; any number accepted, it would be 81.5 and Accept). No
      existing fixture moves beyond its `spec_version` stamp.
    * **Measured by BMR-Review, live, with recovery, main against the
      branch.** TAMR-EP (237): no row moves. AMAZON (645): 2 unlabelled rows
      `Agree` -> `Review`. NE4 (6,544): 28 rows move from clear to held;
      among the labelled, correct clears 256 -> 254, wrong clears 5 -> 5, no
      new wrong clear. December episodic (17,455): the 3rd Rock row is
      right again; 16 rows that cleared are held (Knight Rider Q63066884
      among them: the 1985 TV movie with the item's IMDb ID scores 54.6);
      163 keep their proposal and clear as `Accept: stated match` where they
      cleared as `Agree`, because a record with a common Alt ID now scores
      in the Review band beside the match.

24. **The Edit/Manifestation boolean: any difference is sufficient, whatever
    BOD scored (2.39.0, 2026-12-24; BMR-Review's branch
    `edit-boolean-2026-12-23`; numbered and executed by eidr-core).** No
    value is added or moved (78; the digest is 2.37.0's). Operator,
    2026-12-23: "When evaluating Edits, the Edit Info plus Version Language
    and Approximate Length are treated as Boolean evaluation factors. If
    they all match (including missing values being missing in both
    records), then the records match if the base object data also scored a
    match. If any of them are different (regardless of how closely the base
    object data matched), then the records are diffferent. This is
    summarized by the rule that "any difference is sufficient difference"
    when it comes to EditInfo + Version Language + Approximate Length (for
    Edits) and ManifestationInfo + Version Language + Approximate Length
    (for Manifestations)."
    * **What it replaces.** Two earlier rules: the boolean was consulted
      only on a BOD Accept (2026-09-08), and an Edit asserting no EditInfo
      was held for review (2026-09-17).
    * **Where it applies.** To every candidate of the submission's own type
      that BOD did not reject. Any difference: Reject, whatever BOD scored.
      Identical details: BOD's verdict stands; Accept stays Accept, Review
      stays Review and is never promoted. Cross-type pairs are skipped, as
      before.
    * **Missing values.** A value missing on both sides is identical. A
      value on one side only is a difference (the operator's ruling of
      2026-12-16). ThreeD absent is false. Case, surrounding whitespace and
      list order are not differences. Lengths compare in whole minutes,
      rounded up.
    * **The Edit key:** Parent, EditUse, EditClass, MadeForRegion (new: an
      element of `editInfoType` that was missing), EditDetails (value and
      domain), ColorType, ThreeD, Version Language, Approximate Length.
    * **The Manifestation key (new; no comparator existed):** Parent,
      ManifestationClass, MadeForRegion, ManifestationDetails, Version
      Language, Approximate Length. **The track block (Digital, Film or
      Tape) never decides alone:** it confirms identity only when both
      blocks are present with the same text (whitespace between tags
      ignored); in every other case the pair is held at Review, never
      auto-matched and never rejected on the block. BMR-Review's audit and
      sheet loaders do not read a submission's block yet, so in practice a
      Manifestation with identical details stays at Review.
    * **The near-miss floor.** A candidate the boolean rules out, whatever
      BOD scored, sorts after every other Reject and is never surfaced by
      the floor. A BOD Reject with identical details keeps the floor's
      protection, and a row with an unloadable candidate is never a
      decisive no-match.
    * **A consequence the operator is told of.** An Edit's own parent Edit
      that has a common Alt ID with it (rule 6's exception) is now rejected
      on EditInfo (parent). Beside another Accept it no longer holds the
      row; alone it is still shown at Review through the common-Alt-ID
      exception (`own-parent-with-a-common-alt-id-is-never-auto-matched`,
      the one existing fixture whose snapshot moves: notes and reason only;
      assessment, proposal and confidence unchanged).
    * **Corpus 119 -> 127.** `edit-info-absent-holds-for-review` is
      WITHDRAWN: it pinned the 2026-09-17 hold. Nine `case` fixtures are
      added: `edit-info-on-one-side-only-is-a-difference` (the withdrawn
      pair with the opposite expectation),
      `edit-info-missing-on-both-sides-is-identical`,
      `edit-review-band-rival-of-another-cut-is-rejected`,
      `edit-made-for-region-differs-rejects`,
      `edit-identical-details-do-not-promote-a-bod-review`,
      `manifestation-info-differs-rejects`,
      `manifestation-identical-details-hold-for-review`,
      `manifestation-same-track-block-matches` and
      `manifestation-track-block-on-one-side-holds-for-review`. Two record
      keys join the fixture format, `made_for_regions` and `digital_xml`
      (golden-pairs.md section 2).
    * **Measured by BMR-Review, main against the branch.** Labelled corpora
      and the 16k drift guard: unchanged (none holds an Edit or
      Manifestation submission). Audit rounds 3 to 15 (8,857 rows, 1,087
      reviewed): 42 rows move; 39 become `Accept: sole match` with the same
      ID (27 from `Disagree: Tamr missed`, 12 from Review), 2 go from
      Review to `Disagree: all candidates rejected`, 1 stays Review with
      another ID; among the reviewed, correct clears 211 -> 213 and wrong
      clears stay at 5. Round 15's Edit sheet live (348 rows): rows needing
      a reviewer 19 -> 5.

25. **Two edges of entry 24, and fixtures for five of its paths (2.40.0,
    2026-12-24; De-Dupe UI S-61; BMR-Review's branch `s61-2026-12-24`;
    numbered and executed by eidr-core).** No value is added or moved (78;
    the digest is 2.37.0's). De-Dupe UI found five changes to 2.39.0's
    engine that left all 127 fixtures passing.
    * **The near-miss floor never surfaces a candidate the boolean ruled
      out.** Entry 24 said so; one path did not do it. A row whose scored
      candidates were all ruled out, beside a candidate that could not be
      loaded, was a Review proposing the ruled-out cut: a record the rule
      calls different.
    * **Such a row is `Unresolved: candidate unavailable`.** The record
      that could not be loaded may be the match, so the row is neither a
      no-match that clears nor a Review of a ruled-out candidate.
    * **Corpus 127 -> 132.** Five fixtures, each failing under its own
      change to the engine:
      `edit-unloadable-candidate-keeps-a-rejected-row-open` (case; uses the
      new `unresolved` key),
      `edit-bod-reject-with-different-details-gets-no-floor` (case; a BOD
      Reject above the floor whose details differ is not surfaced),
      `edit-bod-reject-with-identical-details-keeps-the-floor` (case; the
      other direction),
      `edit-terminal-search-says-why-a-close-find-was-rejected`
      (recovery_pool with `invariants`; the notes of a terminal search keep
      the boolean's reason) and `manifestation-parent-differs-is-different`
      (case; Parent is part of the Manifestation key). The 2.39.0 fixture
      `edit-review-band-rival-of-another-cut-is-rejected` is corrected: its
      other cut's ID had an invalid check character (`...0007-B`, now
      `...0007-G`); its snapshot moves only where the ID appears.
    * **Two fixture-format options** (golden-pairs.md sections 4 and 5): a
      `case` fixture may list `unresolved` IDs; a `recovery_pool` fixture
      may carry `creation_type`, `tamr_kind` and `invariants`.
    * **Measured by BMR-Review.** No Edit or Manifestation row of audit
      rounds 1 to 15 has an unloadable candidate. Rounds 3 to 15 (8,857
      rows) and the rounds 1 and 2 Edit and Manifestation companions (271):
      0 rows move.

26. **An Unresolved AUTO row never proposes a ruled-out match; four
    fixtures get valid IDs (2.41.0, 2026-12-24; De-Dupe UI's question on
    entry 25, ruled by eidr-core; BMR-Review's branch
    `auto-unresolved-2026-12-24`; numbered and executed by eidr-core).** No
    value is added or moved (78; the digest is 2.37.0's).
    * **The rule.** Entry 25 holds a row at `Unresolved: candidate
      unavailable` when every scored candidate is ruled out and another
      could not be loaded. On the AUTO branch that row proposed the
      vendor's match even when the vendor's match was the ruled-out record,
      which entry 24 calls different. Now it proposes the vendor's ID only
      when that ID is the one that could not be loaded, so was never
      judged; otherwise it proposes nothing. The CANDIDATES branch already
      proposed nothing.
    * **Corpus 132 -> 133.**
      `edit-unloadable-candidate-auto-never-proposes-the-ruled-out-match`
      (case; the AUTO twin of entry 25's fixture; `proposed_id` empty). The
      other half, the vendor's own match being the unloadable record, is
      pinned by a BMR-Review unit test: a fixture cannot express it, because
      `unresolved` IDs follow the candidates.
    * **Four fixtures corrected: synthetic IDs with invalid check
      characters.** An invalid ID can silently take a fallback path.
      `crosstype-family-gate-ineligible` showed it: with invalid parents
      neither Season had a Family ID and the gate decided by the parent
      fallback; with valid ones both families are known and differ. Same
      result (10.7, Reject), now by the path the fixture is named for.
      `full-date-beyond-bands-falls-to-year-level`: one candidate ID.
      `tie-break-evidence-decides-between-duplicates` and
      `tie-break-identical-evidence-falls-back-to-id`: the corrected IDs
      keep their order, so each keeps its winner. Each corrected copy was
      shown by BMR-Review to fail under its mutants. Snapshots move only
      where the IDs appear. Every EIDR ID in the corpus now has a valid
      check character, and eidr-core's `tests/test_golden_pair_ids.py`
      keeps it so.
    * **Measured by BMR-Review.** No Edit or Manifestation row of audit
      rounds 1 to 15 has an unloadable candidate; no row moves.

27. **Between two Edits, a release date that is the only difference does
    not decide (2.42.0, 2026-12-28; operator ruling of the same day;
    BMR-Review's branch `edit-release-date-2026-12-28`; numbered and
    executed by eidr-core).** One value is added,
    `EDIT_RELEASE_DATE_ALONE_NOT_DECISIVE` (true); 79 values, and the
    digest moves for the first time since 2.37.0.
    * **The ruling, verbatim.** "For an Edit, a different release year is
      not sufficient cause to force manual review on its own. If the date
      difference is enough to force manual review were you only looking at
      the Base Object Data in a Basic or Episode review, then you manually
      review the Edit regardless of the EditIInfo."
    * **How it is read.** In a Basic or Episode review a date difference
      only lowers the score. What HOLDS a pair for its dates is one of the
      two post-scoring guards: an Episode whose full dates differ, and the
      early-cinema cap.
    * **Porting requirement.** For two Edits whose release dates differ:
      (Points 1 and 2 are corrected by entry 28: read them there.)
      1. *The date is the only difference.* Every other counted field is
         identical (the field-state identical band) and no Alt ID
         conflicts. The pair is scored again with the release date not
         counted, and that score stands. The Edit boolean of entry 24 then
         decides, as for any base-object Accept. In the payload the
         release_date row is `applicable: false` with its quality still
         reported, and `scoring.field_not_counted` names `release_date`.
      2. *A guard would hold the dates.* Apart from the date the pair
         would Accept, and either the dates are full dates that differ and
         the Edits' nearest non-Edit ancestor is an Episode, or the
         early-cinema cap applies. The pair is held at Review with the note
         `held for review on its release dates`, and the boolean does not
         decide it, whether its EditInfo is identical or differs.
      3. *Anything else differs as well.* The date counts as before.
      4. *What the Edits are Edits of is unknown.* No guard applies.
    * **Corpus 133 -> 137.** Four `case` fixtures:
      `edit-release-year-alone-does-not-decide` (round 15's shape: year-only
      dates ten years apart, Agree),
      `edit-episode-full-dates-differ-held-whatever-the-editinfo` (Review,
      not rejected, though the EditInfo differs),
      `edit-episode-full-dates-differ-held-with-identical-editinfo` (Review,
      not Agree) and `edit-of-a-basic-full-dates-differ-editinfo-decides`
      (Agree). The two `edit-episode-` fixtures carry an `ancestry` block
      and fail without it. The other two were proposed with one and are
      published without: their result does not depend on the parent, and
      every listed mutant still fails them (golden-pairs.md section 2).
    * **Six fixtures amended.** `edit-bod-reject-with-identical-details-
      keeps-the-floor`, `edit-identical-details-do-not-promote-a-bod-
      review`, `edit-review-band-rival-of-another-cut-is-rejected`,
      `edit-terminal-search-says-why-a-close-find-was-rejected`,
      `edit-unloadable-candidate-auto-never-proposes-the-ruled-out-match`
      and `edit-unloadable-candidate-keeps-a-rejected-row-open`. Their
      "other cut" differed from the work only by its release date, so under
      this rule its base object data would accept and the fixtures' Review
      band premise would be gone. The other cut's title is now
      "Bladerunner: The Final Cut" (0.86), so the date still counts. Their
      invariants are unchanged; their snapshots move where the title and
      its score appear.
    * **Measured by BMR-Review.** No labelled corpus and no row of the
      16,656-row drift guard is an Edit against an Edit, so none can move.
      Audit rounds 2 to 16 (2,352 Edit rows, live with recovery): 5 rows
      move from Review to a sole match on the proposal already shown; rows
      needing a reviewer go from 178 to 173. The Episode guard fired on no
      real row.

28. **Entry 27 corrected; the numbered-parts floor respects the
    creation-type gate; spelled-out numbers in generic Episode titles
    (2.43.0, 2026-12-28; De-Dupe UI S-62 and two operator rules from audit
    round 15; BMR-Review's branch `numbers-and-edit-dates-2026-12-28`;
    numbered and executed by eidr-core).** No value is added or moved (79;
    the digest is 2.42.0's).
    * **Entry 27, point 1, as now built.** Whenever the release date is the
      only difference between two Edits and no guard holds the pair, the
      date-free score stands, whatever verdict the counted score had. 2.42.0
      set the date aside only where it had kept the pair out of Accept, so a
      cut ten years off (counted: Review) scored 100.0 while a cut one year
      off (counted: Accept) kept 86.1, and the farther cut outranked the
      nearer. Both now score 100.
    * **Entry 27, point 2, as now built.** The guards are consulted whatever
      else differs. When, apart from the date, the pair would Accept, and
      either the dates are full dates that differ under an Episode or the
      early-cinema cap applies, the Edit is held at Review whatever its
      EditInfo. The operator's second sentence has no "on its own". Beside
      another difference the score shown keeps the date counted, floored at
      the Review band.
    * **The numbered-parts floor.** Operator, on two round 15 rows: "Why did
      1797834243927068567 (an Edit) match against Episodes with no metadata
      in common beyond a release year? 1797834237859068491 did something
      similar, matching to an unrelated movie." The gate had ruled those
      cross-type pairs ineligible; the part-conflict branch then read
      "Episode 2" against another series' "Episode 23" as one base title
      with different part numbers, and with the year matching the "numbered
      parts of the same work" floor lifted each pair to 30.0 Review. The
      floor now applies only to a pair the gate did not rule ineligible, as
      the Alt ID floor has since 2026-09-16.
    * **Spelled-out numbers; porting requirement.** Operator: "Season and
      Episode titles that reduce down to nothing (the Episode E# pattern)
      should include numbers spelled out. Since you have the distribution
      number, if the numerals don't match, you can try the number spelled
      out." A generic Episode title's numbers may be spelled out in English:
      compare the record's own Distribution (and Season) Number in numerals,
      else spelled out, with or without "and", below a million. The numbers
      are the record's own, so no title is read as a number it is not.
      Non-English number words are not read.
    * **A second kind of not-counted row.** A rationale row with a real
      quality and `applicable: false` used to mean one thing: a value that
      is not the record's own. Since 2.42.0 the release date an Edit pair
      set aside is such a row as well, recognisable by its detail text
      ("an Edit's different release date does not decide on its own ...:
      not counted"); `scoring.field_not_counted` gives it side `both`.
    * **Corpus 137 -> 142** (55 `pair`, 85 `case`, 2 `recovery_pool`).
      `edit-release-date-set-aside-when-the-pair-already-accepts` (pair;
      100, where 2.42.0 gave 86.1),
      `edit-episode-full-dates-differ-held-beside-another-difference` (case,
      with an `ancestry` block it fails without; seven fixtures carry one),
      `edit-early-short-reshot-held-whatever-the-editinfo` (case),
      `episode-spelled-out-number-titles-told-apart-by-number` (case) and
      `crosstype-ineligible-pair-not-held-by-numbered-parts-floor` (pair;
      Reject 10.7, before 30.0 Review). No existing fixture moves.
    * **Measured by BMR-Review.** No label, queue, false positive or unseen
      false negative moves on any labelled corpus or the drift guard. Live,
      audit rounds 15 and 16 (2,454 rows): rows needing a reviewer go from
      1,047 to 1,027. Round 14, view harness: 95 unreviewed Edit rows go to
      a sole match on the proposal they already showed.

29. **The early-cinema hold needs the pair to Accept apart from the date
    (2.44.0, 2026-12-28; De-Dupe UI's finding on the 2.43.0 branch;
    BMR-Review's branch `early-arm-would-accept-2026-12-28`; numbered and
    executed by eidr-core).** No value is added or moved (79; the digest is
    2.42.0's).
    * **The fault.** Entry 28 holds an Edit at Review when, apart from the
      date, the pair would Accept and a date guard applies. On the
      early-cinema arm 2.43.0 took any date-free Review as "would Accept",
      because the early-cinema cap itself always holds that score at
      Review. Once the guards ran whatever else differs, a weak pair (two
      Edits of 1900 and 1905, lengths 1 and 12 minutes, different
      directors; date-free 70.3 on its merits) was held for a reviewer
      where its EditInfo should have rejected it.
    * **Porting requirement.** On the early-cinema arm, judge "would
      Accept" on the date-free score computed with the cap's re-shot arm
      switched off and every other rule on. Hold the Edit only when that
      score Accepts.
    * **A reading, stated.** A pair that, apart from the date, is held at
      Review only by the no-corroboration cap ("no corroboration beyond
      title/year-level date") does NOT "Accept apart from the date": the
      early guard does not hold it and its EditInfo decides. This is
      BMR-Review's reading of the operator's ruling of 2026-12-28, told to
      him; if he rules the other way it is one condition and one fixture.
    * **Corpus 142 -> 143** (55 `pair`, 86 `case`, 2 `recovery_pool`).
      `edit-early-short-reshot-weak-pair-not-held` (case; all candidates
      rejected, where 2.43.0 gave a flagged Review).
      `edit-release-year-alone-does-not-decide` gains the invariant
      `notes_match: ["not decisive on its own"]`, which no fixture pinned.
      `edit-early-short-reshot-held-whatever-the-editinfo` still holds.
    * **Measured by BMR-Review.** Nothing real moves: no labelled corpus or
      drift-guard row is an Edit pair, and none of the 2,338 Edit rows of
      audit rounds 2 to 16 has a release year at or before 1915.

30. **A Cyrillic title and its Latin spelling are one title (2.45.0,
    2027-01-01; operator D190; BMR-Review's T76, branch
    `translit-2027-01-01`; numbered and executed by eidr-core).** One value
    is added, `CYRILLIC_TITLES_IN_LATIN` = true, and none is moved (80).
    * **The fault.** The two scripts share no characters, so a Cyrillic
      title scored 0 against its own Latin spelling and the registry search
      never found one from the other. Two of the three TVmaze Series that a
      sample of 2026-12-31 found already registered had that shape.
    * **Porting requirement, the score.** When one record has a Cyrillic
      title (any letter of U+0400 to U+04FF) and the other a title in
      another script, score the pair a second time on copies whose Cyrillic
      titles are written in Latin letters, every other rule unchanged. Take
      the second score only when it is higher AND reaches the Review band,
      and then at most `REVIEW_TOP` (79.0). It never lowers a score, never
      moves one inside Reject and never reaches Accept. Two exceptions: a
      record that already carries the Latin spelling keeps its Cyrillic
      title as it is, or one title would align twice and earn the
      accumulation bonus; and a pair held by the Edit release-date rule
      (entry 28) keeps its result. A note says that the title was compared
      in Latin letters.
    * **Porting requirement, the search.** Look for a submission's Cyrillic
      titles in Latin letters too, system-made titles aside: exact against
      main and alternate titles (normalized, and lower-cased as written),
      then by trigram similarity. An exact find ranks with "title", a
      similar one with "alternate title~".
    * **The table.** Lower case; a capital gives a capital first letter
      (`Щ` is `Shch`). A character outside it is kept.
      а a, б b, в v, г g, д d, е e, ё yo, ж zh, з z, и i, й y, к k, л l,
      м m, н n, о o, п p, р r, с s, т t, у u, ф f, х kh, ц ts, ч ch, ш sh,
      щ shch, ъ (nothing), ы y, ь (nothing), э e, ю yu, я ya; і i, ї yi,
      є ye, ґ g, ў u; ђ dj, ј j, љ lj, њ nj, ћ c, џ dz, ѓ gj, ќ kj, ѕ dz.
      Registrants use several schemes, so the result is compared by the
      title rules and by similarity, never by equality alone.
    * **Corpus 143 -> 146** (57 `pair`, 86 `case`, 3 `recovery_pool`).
      `cyrillic-title-and-its-latin-spelling-reach-review` and
      `transliterated-title-never-reaches-accept` (pair);
      `recovery-finds-the-latin-spelling-of-a-cyrillic-title`
      (recovery_pool).
    * **Measured by BMR-Review.** No cleared, false-positive or unseen count
      moves on the ten labeled corpora or the 16,639-row drift guard. Three
      NE4 rows stop clearing: in each, a second registered record with the
      same director and a year within one rises into Review. Of 5,590
      TVmaze Series with a Cyrillic title and judged missing, 417 are held.

31. **A film that names only other directors is another film; the per-title
    glyphs follow the Cyrillic lift (2.46.0, 2027-01-01; operator D200 and
    De-Dupe UI S-63; BMR-Review's T78 and T77, branch
    `name-screen-2027-01-01`; numbered and executed by eidr-core).** One
    value is added, `OTHER_DIRECTORS_RULE_OUT` = true, and none is moved (81).
    * **Discard rule 8, other director** (operator, 2027-01-01: "Yes, rule out
      candidates that name only other directors"). The submission is a Basic
      record, both records name a director themselves (an inherited name does
      not count), and nobody on one side may be anybody on the other. The
      candidate is then not shown; `discarded` names the rule
      `other director`. It stays a candidate when any of these holds:
      - a name on each side share one word of two or more letters, or are one
        person in two spellings (below);
      - a name is a placeholder ("Unknown", "n/a", "anonymous", "none",
        "anonyme", "inconnu", "anónimo", "unbekannt"), or cannot be read: after
        entry 30's table it still has a letter whose Unicode name does not
        begin with LATIN. That includes a Cyrillic letter outside the table, a
        modifier letter and a full-width one. It may be anybody (worded more
        exactly in document 2.46.1, from De-Dupe UI's check; no rule moved);
      - an actor is in common, by the same test of two spellings (a record
        can name a wrong director or a pseudonym; added by BMR-Review after
        its first measurement, it only keeps more candidates);
      - a title is the same, compared in Latin letters, and the years are
        within one or one is unknown;
      - an identity Alt ID is in common: the exception to every rule;
      - a registry screen found the record (2027-01-01, BMR-Review's
        `run_screens.py`; an engine without screens has no such case).
      It runs last of the rules that look at one candidate.
    * **Porting requirement, the names.** Compare names by their words in any
      order, never by opening letters. Write Cyrillic in Latin letters (entry
      30), drop accents, lower-case, map ı i, ł l, ø o, đ d, ß ss, and split at
      everything but a to z. In each word replace, in this order, sch s, ch s,
      sh s, kh k, ph f, ou u, dh d, th t, y i, w v; then write a doubled
      letter once. Two names are one person when the surnames are alike and
      the given names are alike or one is an initial, with the surname last
      or first. `specs/discard_vectors/person-names.json` (37 cases, new) is
      the test of a port: `same_person` and `nobody_in_common`, both
      symmetric.
    * **Rule 8 never makes a film "missing".** A row that closes as a
      no-match because of it is undecided for registration until the
      registry screens or a person have answered (`bulk-registration.md`,
      section 3).
    * **Porting requirement, the glyphs (S-63).** When the Cyrillic lift was
      taken, the per-title states are built from the Latin-letter copies the
      score was computed on, and shown against the titles as the record
      writes them. Before, a title said "no counterpart" on a pair that was
      in Review because of that very title.
    * **Corpus 146 -> 153** (58 `pair`, 92 `case`, 3 `recovery_pool`). New:
      `another-director-is-another-film`,
      `another-director-name-order-is-the-same-person`,
      `another-director-with-an-actor-in-common-stays`,
      `another-director-same-title-and-year-stays`,
      `another-director-placeholder-is-nobody`,
      `edit-held-by-its-release-date-is-not-lifted` (case) and
      `cyrillic-lift-inside-reject-is-not-taken` (pair).
      `cyrillic-title-and-its-latin-spelling-reach-review` gains an
      `item_states` invariant. Six older fixtures had a rival with an
      unrelated director, which rule 8 would remove before the rule they pin
      could act; the rival now shares a name word or an actor, and every
      verdict is as before.
    * **Measured by BMR-Review.** Reviewed rows: 2 of 2,204 right records and
      1,992 of 5,341 wrong candidates ruled out. Labeled corpora: fewer rows
      wait for a reviewer on six sets, no wrong clear is added on any, and
      nine rows no longer show their right record (in six of them it was
      never among the candidates). Audit rounds 3 to 16: right clears 247 ->
      270, wrong clears unchanged.

32. **Fixtures only (2.47.0, 2027-01-01; De-Dupe UI's check of entry 31,
    built by BMR-Review on branch `rule8-fixtures-2027-01-01`, numbered and
    executed by eidr-core).** No rule, value, string or result changes (81).
    Mutants of five parts of rule 8 and of the glyph fix passed the whole
    corpus; these fixtures fail them:
    * `another-director-inherited-says-nothing` (an `ancestry` block: a
      director inherited from the Series says nothing),
    * `another-director-same-title-unknown-year-stays`,
    * `another-director-same-title-in-cyrillic-stays` (case), and
    * `cyrillic-title-on-the-candidate-reads-as-similar` (pair; the view's
      titles are mapped to the copies, not only the submission's).
    `another-director-is-another-film` now pins the reason sentence, and
    `person-names.json` has 41 cases (was 37): a doubled letter, a Cyrillic
    letter outside the table, a modifier letter and a full-width letter.
    Corpus 153 -> 157 (59 `pair`, 95 `case`, 3 `recovery_pool`).

## Date profiles: one profile for every type since 2.29.0; the SHAPE is measured

`DATE_PROFILES` (compare-spec 2.8.0) maps a creation type to a table; a type
without its own entry, and every cross-type pair, takes `Basic`. **Since
2.29.0 `Basic` is the only profile, so every type takes it** (operator,
2026-11-30: "The date match rule applies in all cases, not just Episodes";
history entry 11):

<!-- VALUES-CHECKED: tests/test_spec_claims.py parses this block and
     compares it to compare-spec.json. Regenerate the numbers there,
     never here. -->
```
Basic    1.00 / 0.71 / 0.22 at year gaps 0/1/2, floor 0.17
```

A profile's keys: `year_gap_credit` (`{gap: quality}`), `year_gap_floor`
(beyond the largest gap), `full_date_bands` (`[[max_days, quality], ...]`,
both sides full dates), and, OPTIONAL since 2.29.0,
`year_vs_full_date_credit`: the quality for a year-only date against a full
date of the SAME year, neither side epoch-suspect (detail `same year (one
side year only)`). A year against a full date of that year earns
`year_vs_full_date_credit` (almost full); only an exact year-only pair or an
exact full date earns 1.00. Absent, that pair scores the gap-0 credit as two
year-only dates do, exactly as before 2.29.0; it is absent from the shipped
profile, and since 2.31.0 no version is reserved for it (BMR-Review's T61 was
withdrawn: the operator ruled on 2026-12-08 that the same year is an exact
match, history entry 15). Leniency, the
1970 handling and the no-profile legacy path are unchanged by it.
`validate_date_profile` reports a value outside
`(year_gap_credit["1"], year_gap_credit["0"]]` (`(0, 1]` when either is
missing): "almost full" sits between an exact year and a year apart.

**Two different kinds of number live in one table, and they must not be read
off each other.**

* The **ratios** are measured. BMR-Review fitted them across 3,306 human
  decisions: P(match) 0.468 / 0.332 / 0.102 at gaps 0/1/2, i.e. 1 : 0.71 :
  0.22. They describe how confidence decays with distance, and they are the
  same for every type until a type has its own labelled data.
* The **anchor** — the gap-0 value — is a judgement about that type's
  discriminating power. From 2.8.0 to 2.28.0 it differed by type: a season's
  worth of episodes shares one year, so a shared year was held weak evidence
  for an Episode (`Episode` profile 0.80 / 0.57 / 0.18, floor 0.10; 0.60
  until 2026-09-13) and strong for a film (1.00). No corpus measurement can
  supply an anchor: the ratios say nothing about what a same-year match is
  worth to begin with.

**History, kept because the reasoning is still the right test for a new
anchor.** BMR-Review authored the first 2.8.0 draft with one profile for all
types carrying the Episode anchor, and a pinned known pair caught it at 99.1
→ 93.5; the legacy code had reached 0.60 only through `creation_type ==
"Episode"`, with Basic scoring 1.0. At 2.29.0 the operator ruled the other
way for Episodes (2026-11-30): a year-only match earns full credit for every
type, and "Dates that are far apart cannot prevent a match, they just
diminish the match quality" (FOX, for one, will often use its year of first
broadcast for acquired content produced 10 or 20 years earlier). What made a shared
year weak for an Episode -- siblings sharing it -- is now carried by the
Distribution Number and the discard rules (2, 3 and 4), not by the date.
Addendum 1 had measured full year credit on Episodes alone and NOT adopted
it (drift-guard flips, reviewer records hidden); addendum 2 adopted it for
every type together with the near-miss recovery search, which brought the
hidden reviewer records on round 11 to 0.

**Adding a profile:** copy the ratios, choose the anchor deliberately, and
check the result is monotonically non-increasing. That property is what the
pre-2.8.0 constants violated — a year-only Episode MISMATCH outscored a MATCH
for every gap below 4.42 years, because the anchor and the decay curve were on
different scales.

**Beyond the last `full_date_bands` entry, the year-level table applies** —
not an exponential tail — keyed on the **distance-equivalent** year gap rather
than the calendar gap. A distant full-date pair carries no more information
than a distant year pair (0.331 at 32–365 days against 0.332 at a one-year
gap), which is why the bands stop at about a month.

Two corrections worth keeping, because the first wording of this rule caused
both:

* **Key on distance, not the calendar.** Keying on the calendar year made the
  same 32-day distance score the gap-0 anchor within one year and the gap-1
  value across New Year — same evidence, different answer.
* **The invariant is bounded to beyond the bands.** It was first stated as
  "a full-date pair must never score above its year-only equivalent". That is
  too strong and fails *correctly* inside the bands: under the pre-2.29.0
  `Episode` profile an Episode 3 days apart scored 0.95 against a year-only
  0.80, which is the whole point of day-level precision — a shared air date
  discriminates where a shared year does not.
  The form that holds is: **beyond the last band, a full-date pair scores
  exactly its year-level equivalent for that distance.**

**Estimated dates (2.21.0, operator ruling 2026-10-19).** When either side's
date is estimated, every DISTANCE is divided by `DATE_ESTIMATED_LENIENCY`
(L, read as at least 1) before it is looked up; a match (same day, same
year) is unaffected. Precisely:

* **Year-level pair, gap g ≥ 1:** read the year table at g / L. A fractional
  gap interpolates linearly between the two whole gaps around it, the step
  past the largest key being `year_gap_floor`:
  `q(lo) + (q(lo+1) - q(lo)) * (g/L - lo)`, `lo = floor(g/L)`. Cap the
  result at the gap-0 credit (a no-op on a validated table).
* **Full-date pair, d ≥ 1 days:** look up the bands at d / L. Beyond the last
  band, the fall-through gap is `max(calendar_gap / L,
  max(1, round((d / L) / 365.25)))`, read as above and clamped to the last
  band.
* **No profile, or a table that cannot answer:** the legacy curves, whose
  half-life is multiplied by L — the same scaling, which is what the
  profile paths now match.
* **The detail** carries ` est` only when the quality differs from what the
  same pair scores unflagged.

At L = 2 this reads a one-year gap halfway between the match and gap-1
credits, and a two-year gap at the gap-1 credit:

```
gap        0     1      2     3      4     5
Basic    1.00  0.855  0.71  0.465  0.22  0.195  (unflagged 1.00/0.71/0.22/0.17...)
Episode  0.80  0.685  0.57  0.375  0.18  0.14   (profile removed at 2.29.0)
```

Until 2.21.0 the year path multiplied the CREDIT by L (capped at 1.0), so an
estimated Episode pair a year apart scored 1.0 against 0.80 for an exact
year match (under the then `Episode` profile), and the band and fall-through paths ignored L while still
writing ` est`. The rule above holds the properties the ruling requires: an
estimated pair never scores above the match at the same level (year match,
or day-exact), always scores at least the same gap unflagged, and a larger
gap never scores higher.

**Authoring rule:** the last band must be at least the gap-1 credit, or the
band-to-year boundary steps UP and a pair further apart scores higher. A clamp
in `cmp_release_date` keeps a flawed profile monotonic, and
`eidr_core.compare.validate_date_profile()` reports the defect rather than
letting the clamp hide it. `Basic` failed this by 0.01 at 2.8.0 (last band
0.70 against a gap-1 credit of 0.71); BMR-Review raised the band to 0.71 at
2.10.0, so the shipped profiles validated clean from then on (both until
2.28.0, `Basic` alone since 2.29.0) and the clamp no longer binds.
Since eidr-core 0.93.0 the validator also reports year-table keys that are
not contiguous. A gap strictly between two keys has no answer in the table, so
the engine falls back to the legacy curve for it: the table looks configured
for that gap and is not. Nothing is interpolated across the gap: the only
interpolation in the year table is the estimated-date one above, and it reads
between two keys that both exist, so it falls back to the legacy curve too
when either neighbour is missing. An author must fill every gap between the
first key and the last.

## Naming the upstream matching system

**Ruling, 2026-08-31 (operator).** eidr-core is a public repository and the
commercial matching vendor's name was redacted from it. That redaction is
scoped to **prose** — comments, narrative documentation, spec text.

It explicitly does **not** extend to:

* **engine contract strings that reviewers see.** The assessment label
  `Disagree: Tamr missed`, the recovery notes, and the reviewer-facing
  `reason` strings stay verbatim. A specification's job is to describe what
  the engine actually emits; redacting the description alone would
  desynchronize it from the Python and JS implementations, and the label
  additionally drives routing, the terminal sets and the vocabulary vectors.
* **verbatim operator quotations.** Altering a quotation to satisfy a
  redaction misrepresents it.

Raised by De-Dupe UI (S-14) after finding that its redaction could not be
completed without changing what the engine reports. The alternative — a
coordinated rename in BMR-Review — is a compare-spec bump plus regenerated
vocabulary vectors plus spec and JS updated together, which is real cost for
a string that is accurate. Accepted as-is instead.

**New code should still prefer neutral phrasing** ("the upstream matching
system") wherever it is not reproducing an emitted value.

* **What counts as a COMMON Alt ID** (operator ruling, 2026-08-30) -- the
  definition both the match and the conflict paths apply, and the one thing
  in this document a consumer may not relax:
  * the **Kind** matches. The engine keys the Kind on the FULL domain when
    there is one, otherwise on the `id_type` (`alt_source`). That is the
    same rule as "`id_type` AND full domain must be equal": the registry
    gives a domain only with type `Proprietary`, so any other type has no
    domain and a domain implies Proprietary (operator ruling 2026-10-19,
    "They both mean the same thing"; wording corrected at 2.21.0, behaviour
    unchanged). A port may implement either form; on a record that breaks
    the registry rule (a non-Proprietary type WITH a domain) only the
    domain-first form reproduces this engine, so prefer it.
    `themoviedb.org/movie` and `themoviedb.org/tv` are different sources and
    may legitimately reuse the same number.
    **Since 2.36.0 the key is folded by the DECLARED list of equivalent
    domains** (`src/eidr_core/altidtool_io/equivalent_domains.json`;
    `altidtool_io.domain_key`): `wbd.com/MPM` and `warnerbros.com/MPM` are
    one Kind (operator ruling 2026-12-16; history entry 21). Only a domain
    on that list is folded; a port reads the list and does not infer
    equivalence from a shared host or a shared number.
  * the **Value** matches, compared case-insensitively.
  * the **relation** is identity: missing, null, empty, or `IsSameAs`. Any
    other relation (`IsDerivedFrom`, `IsPartOf`, `Deprecated`, ...) says the
    identifier names a DIFFERENT work, so it is evidence of nothing in
    either direction -- neither a match nor a conflict. Entries failing this
    are dropped per ENTRY, not per source, so one derived-work identifier
    cannot suppress a legitimate match under the same source.

  A **Family ID is not an Alt ID**; only third-party identifiers registered
  as AlternateID count. ShortDOIs are skipped -- a ShortDOI aliases the EIDR
  ID itself, so matching on one is circular.

  The relation clause went unenforced on the MATCH path until 2026-08-30
  (`rel_ok` was computed and consulted only for conflicts), so a shared
  Kind+Value scored a full match whatever the relation said. Because the
  same `matches` count feeds the alt-ID bonus and
  `ALT_CORROBORATION_STRONG_MIN`, a non-identity relation could release the
  unverified-alt-id and part-number Accept caps and lift a pair into Accept.
* **Alt-ID conflicts** are the only metadata-internal negative signal. The
  penalty is shaped so a SINGLE uncorroborated conflict (a registrant's
  mistyped IMDb id) costs a modest slice while accumulating conflicts compound
  toward the cap. `ALT_ID_FLOOR_MAX_CONFLICTS = 3`, not 2: suppliers like
  Mediafilm commonly attach two-or-three wrong third-party IDs to an otherwise
  matching record.
* **Accept requires corroboration** beyond title + year-level date
  (`ACCEPT_REQUIRES_CORROBORATION`): title+year collides across works
  ("State" vs "Narco State", same year). Corroborators and their minimum
  qualities are in `CORROBORATION_FIELDS_HIGH`.
* **`AUTOMATCH_SCORE_BYPASS = 99.0`:** across ~1,371 human decisions no
  unanchored wrong candidate ever scored 99+; the only 99+ wrongs (two, both
  100.0) carried corrupted SHARED alt-ids — a channel only external
  verification or registry hygiene can catch.
* **Epoch dates** (`DATE_EPOCH_*`): third-party systems default unknown dates
  to 1970/1970-01-01. A match on an epoch-suspect value is weak evidence; a
  mismatch against one shouldn't punish like a real year gap.
* **Episode dates are soft** (`DATE_YEAR_HALFLIFE_YEARS_EPISODE = 6`,
  `DATE_EPISODE_YEAR_MATCH_CREDIT = 0.6`): first-run syndication has no
  original broadcast date; streaming drops whole seasons on one day; dozens of
  sibling episodes share a release year. These two constants serve only the
  legacy path (a config without `DATE_PROFILES`); on the profile path an
  Episode takes `Basic` since 2.29.0, and siblings are told apart by the
  Distribution Number and the discard rules instead (history entry 11).
* **Early-cinema profile** (`EARLY_CINEMA_*`, both sides ≤1915 and ≤15 min):
  actuality-era corroborators are near-constant within a studio's output
  (same year/director/country/one-minute runtime), so identity rests on a
  genuinely close title (≥0.95; observed true matches ≥0.978, wrong ≤0.855)
  and alt-IDs. Re-shot subjects two+ years apart are different films
  (Sandow 1894/1896).
* **Series format-sale guard** (`SERIES_REQUIRE_COUNTRY_MATCH`): format sales
  (Love Island, Top Gear…) produce near-identical Series differing mainly by
  country and year; the full country-of-origin lists must be EQUAL (a remake
  often lists the original territory as co-production), and country codes
  compare through the SU≡SUHH crosswalk.
* **Part numbering is distinguishing** ("Show Part 2" vs "Part 3" = different
  works, capped to Review; floored back to Review — not no-match — when
  clearly related: base-title ≥ `PART_RELATED_TITLE_MIN` + matching year).
  A part number on ONE side only ("Show Part 2" vs "Show") is a conflict
  for films ("Rocky 2" vs "Rocky" is a sequel) but **ambiguous** for an
  Episode/Season pair: the title meta reports `part_ambiguous` true and
  `part_conflict` false (2.21.0, operator ruling 2026-10-19). Since 2.37.0
  the scorer's Review cap for it is lifted when the two records also share
  an identical title and the same season or episode number
  (`PART_AMBIGUOUS_SETTLED_BY_SAME_TITLE_AND_NUMBER`; history entry 22).
* **Supplemental short-form guard** (`SUPPLEMENTAL_SHORT_RATIO`): a
  Supplemental much shorter than an otherwise-matching record is its
  trailer/promo, not its duplicate.
* **Cross-type matches** (`GATE_EPISODE_CROSS_BASIC_CLASSES`,
  `GATE_ANTHOLOGY_CLASSES`, `GATE_COMPILATION_SERIES_CLASSES`): allowed under
  narrow conditions and ALWAYS capped to Review — a human resolves; ineligible
  type pairs clamp to Reject (`GATE_INELIGIBLE_CEILING`). `GATE_CROSS_REVIEW_CAP`
  stays in the spec as recorded intent (S-4) and is not applied as a value.
  The cross-season and cross-type knobs this bullet used to name were removed
  at 2.12.0 (T19): nothing read them; season adjacency is a candidate-recovery
  question.
* **IMDb reconciliation** (`IMDB_*`): an isolated date/length outlier on an
  otherwise-agreeing pair with a shared non-conflicting IMDb id is checked
  against IMDb and lifted rather than penalized when IMDb confirms same-work.
* **`NAME_MATCH_MIN = 0.80`:** below it, names are DIFFERENT people and score
  0 — different directors must not earn partial credit from incidental letter
  overlap ("Rosi" vs "Faggione").
* **System-generated titles** are dropped from the title comparison only when
  BOTH sides are system-generated (a one-sided one is compared; 0.19.0+). The
  system-title discount knob this bullet used to name was removed at 2.12.0
  (T19): it was shipped but read by nothing.
