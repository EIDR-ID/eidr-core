"""
Field comparators -> FieldResult(quality in [0, 1+bonus]).

Within-field aggregation for titles, codes and Alt IDs uses
nonlinear.accumulate(): one match = full first-match credit (independent of
list length), additional matches add a diminishing, capped bonus. People and
associated organisations use ``_proportional`` instead: matched strength
divided by the smaller list's length, capped at 1.0. Quality may exceed 1.0;
the record-level average is clamped.

Only Alt-IDs are a negative signal (conflict). Dates and durations never go
negative -- distant values just earn little credit.

Extracted from BMR-Review ``eidr_dedup_score/compare.py`` (unified-scoring.md
migration step 1, 2026-07-28) together with ``titles`` and ``nonlinear``; the
L1 normalizers moved to ``eidr_core.normalize``. This is the portfolio's ONE
comparator library (L2): per-field continuous qualities consumed by the
scoring engine and, as banded states, by the De-Dupe UI payloads. Tuning
constants are read through ``_params`` — a reader registers its parameter
object via ``set_params``. BMR-Review registers its ``config.py``, the
authoring surface from which its ``regen_compare_spec.py`` generates
``compare-spec.json`` (direction ratified by the operator 2026-12-02; see
``spec``); De-Dupe UI's vector generator inherits that registration through
BMR-Review's shim; eidr-core's own tests register
``SimpleNamespace(**load_spec())``. BMR-Review keeps thin re-export shims so
its internal imports and the engine-tuning workflow are unchanged.
"""
import math
import re
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from typing import Any

from eidr_core.altidtool_io import domain_key

# The shared Alt-ID predicates (0.47.0), not private copies: these two tests
# were written out across the portfolio and had already diverged once.
# Imported at the top since FCR core-AA-14: altidtool_io, inheritance and
# ordering import only the standard library, so no cycle is involved.
from eidr_core.altidtool_io import is_identity_relation as rel_ok
from eidr_core.inheritance import provenance
from eidr_core.normalize import (
    days_between,
    norm_country,
    norm_lang,
    norm_name,
    parse_date,
    parse_minutes,
)
from eidr_core.ordering import is_shortdoi as _is_shortdoi

from . import _params as config
from . import nonlinear
from ._params import set_source as set_params  # the public registration API, re-exported
from .titles import (
    _any_one_sided_date_differs,
    _numbered_parts_conflict,
    date_tokens,
    dates_ambiguous,
    fuzzy,
    is_internal,
    parse_part,
    parts_ambiguous,
    parts_conflict,
    select_titles,
    title_similarity,
)

# The public surface, as DICTIONARY.md documents it (2026-10-02).
# BMR-Review's compare shim star-imports this module; without an __all__
# it also handed the shim `config` (this package's _params alias, easily
# mistaken there for BMR-Review's own config), `fuzz`, `partial`, `dataclass`
# and the normalize helpers.
__all__ = [
    "COMPARATORS",
    "DATE_PROFILE_DEFAULT",
    "alt_source",
    "cmp_actors",
    "cmp_alt_ids",
    "cmp_assoc_orgs",
    "cmp_countries",
    "cmp_directors",
    "cmp_distribution_number",
    "cmp_end_date",
    "cmp_house_sequence",
    "cmp_length",
    "cmp_original_language",
    "cmp_release_date",
    "cmp_sequence_number",
    "cmp_time_slot",
    "cmp_titles",
    "cmp_version_language",
    "date_profile",
    "FieldResult",
    "fuzzy",
    "number_parts",
    "same_number",
    "set_params",
    "validate_date_profile",
]


# Typing of the public comparators (0.94.0; De-Dupe UI runs `mypy --strict`
# over code that calls them, which flagged every call as untyped). A record
# argument is `Any` on purpose: the comparators are duck-typed over whatever
# record object the caller has -- BMR-Review's CanonicalRecord, the golden
# fixtures' built records, a SimpleNamespace in a test -- and read some
# attributes with getattr and a default, so no Protocol would be truthful
# for every caller. Annotations only: no runtime change.
@dataclass
class FieldResult:
    field: str
    quality: float | None
    detail: str = ""
    conflict: int = 0
    meta: dict[str, Any] | None = None


# The composed similarity had three identical bodies here and in titles
# (_fuzzy twice, _title_base_ratio); one public function, ``fuzzy``, since
# 0.47.0 (S-35). ``_fuzzy`` is only this module's internal spelling of it, not
# a compatibility surface: no program imports it (grep 2026-12-03).
_fuzzy = fuzzy


def _greedy_align(a_norm, b_norm, simf=None):
    simf = simf or _fuzzy
    pairs = []
    for i, x in enumerate(a_norm):
        for j, y in enumerate(b_norm):
            pairs.append((simf(x, y), i, j))
    pairs.sort(reverse=True)
    used_a, used_b, qs = set(), set(), []
    for q, i, j in pairs:
        if i in used_a or j in used_b:
            continue
        used_a.add(i); used_b.add(j); qs.append(q)
    return qs


def _greedy_align_pairs(n_a, n_b, simf):
    """`_greedy_align` over indices, keeping WHICH pair each quality came from:
    [(q, i, j)], best first. The Internal-title path needs the pairing to
    tell an Internal pair from a real one."""
    pairs = sorted(((simf(i, j), i, j) for i in range(n_a) for j in range(n_b)),
                   reverse=True)
    used_a, used_b, out = set(), set(), []
    for q, i, j in pairs:
        if i in used_a or j in used_b:
            continue
        used_a.add(i); used_b.add(j); out.append((q, i, j))
    return out


# -------- titles (episode-aware: part/segment rules, system-gen filtering) --------
# Similarity of two already-normalised part BASE titles: the same body.
# An internal spelling of ``fuzzy`` that names its role at the call site;
# nothing outside this module uses it.
_title_base_ratio = fuzzy

def _internal_title_discount():
    """The Internal-title discount from the registered parameters, or ``None``.

    ``None`` (knob absent) means today's behaviour, byte for byte: Internal
    titles are fallback-only. The knob is read OPTIONALLY -- unlike every
    other constant, its absence is not an error -- because BMR-Review
    registers its config.py as the source and does not define it yet: the
    mechanism ships inert and BMR-Review adds the knob in its own measured
    cycle (eidr-core ruling on LanguageTool's handoff of 2026-09-30, split as
    T3 was). No registered source at all also reads as absent, so a caller
    that reaches the drop branch below without params behaves as before.

    A present value must be a number in (0, 1]: zero would be exclusion under
    another name (section 4.1: "never ignored"), and above one would make a
    machine translation outweigh a real title. Malformed tuning fails loudly,
    as ``compare.spec.load_spec`` does, rather than scoring with a guess.
    """
    if config.get_source() is None:
        return None
    d = getattr(config, "INTERNAL_TITLE_DISCOUNT", None)
    if d is None:
        return None
    if isinstance(d, bool) or not isinstance(d, (int, float)) or not 0.0 < d <= 1.0:
        raise ValueError(
            f"INTERNAL_TITLE_DISCOUNT must be a number in (0, 1], got {d!r}")
    return float(d)


def _title_date_tokens():
    """Is date-token reading on for Episode/Season titles? (0.77.0)

    Read OPTIONALLY, as ``INTERNAL_TITLE_DISCOUNT`` is: absent (or no source
    registered) means today's behaviour byte for byte. The mechanism ships
    inert and BMR-Review turns it on in its own measured cycle, at the
    compare-spec version eidr-core reserved for it (2.23.0; BMR-Review handoff
    of 2026-11-23, operator approved the same day). A present value must be a
    bool: a truthy string or 1 would be a guess about what the tuner meant.
    """
    if config.get_source() is None:
        return False
    v = getattr(config, "TITLE_DATE_TOKENS", None)
    if v is None:
        return False
    if not isinstance(v, bool):
        raise ValueError(f"TITLE_DATE_TOKENS must be true or false, got {v!r}")
    return v


def _title_date_vs_release_date():
    """Does a one-sided title date meet the other record's release date?

    Read OPTIONALLY, as ``TITLE_DATE_TOKENS`` is: absent (or no source
    registered) means today's behaviour byte for byte. Shipped inert; the
    operator approved the rule on 2026-11-26 (BMR-Review handoff of
    2026-11-24, section 1 follow-up) and BMR-Review sets the knob in its own
    measured cycle. A present value must be a bool. It acts only where title
    dates are read at all, i.e. with ``TITLE_DATE_TOKENS`` true on an
    Episode/Season pair; set without it, it is validated and does nothing,
    so an arm that switches date tokens off need not also unset this.
    """
    if config.get_source() is None:
        return False
    v = getattr(config, "TITLE_DATE_VS_RELEASE_DATE", None)
    if v is None:
        return False
    if not isinstance(v, bool):
        raise ValueError(f"TITLE_DATE_VS_RELEASE_DATE must be true or false, got {v!r}")
    return v


def _title_stopword_overlap_no_partial():
    """Does a title pair sharing only stopwords lose WRatio's partial credit?

    RESERVED, NOT LANDED: no compare-spec value, no version assigned. Read
    OPTIONALLY, as ``TITLE_DATE_VS_RELEASE_DATE`` was before it landed:
    absent (or no source registered) means today's behaviour byte for byte.
    BMR-Review measured the lead (title floor, round 11): ``titles.fuzzy`` is
    ``max(token_set_ratio, WRatio)``, and once one title is 1.5x longer
    WRatio scores any pair sharing one token at 100 x 0.95 x 0.9 = 85.5, so
    "Mr. & Mrs. Christmas" against "Sugar & Vice: A Hannah Swensen Mystery"
    (sharing only "and") scored 0.855; 16 such candidates, all rejected by
    reviewers. The knob exists so BMR-Review can measure the rule; the
    compare-spec number is assigned only after it has. A present value must
    be a bool. Applies to every title pair (not only Episode/Season).
    """
    if config.get_source() is None:
        return False
    v = getattr(config, "TITLE_STOPWORD_OVERLAP_NO_PARTIAL", None)
    if v is None:
        return False
    if not isinstance(v, bool):
        raise ValueError(f"TITLE_STOPWORD_OVERLAP_NO_PARTIAL must be true or false, got {v!r}")
    return v


def _release_day(rec):
    """``rec``'s release date as (y, m, d) when it may stand for the day an
    undated title would name, else None.

    Only a full date the record ASSERTS: a year-only date names no day; an
    estimated one (RD:Pro) is by its own flag not the known day; a 1970-01-01
    epoch default is two systems defaulting, not a broadcast; and an
    inherited or system-supplied date is the parent's, so a child's title
    date differing from it proves nothing. Provenance absent is unknown and
    counts as the record's own, as everywhere else in the engine. Each guard
    makes the rule fire less, never more.
    """
    y, ymd = parse_date(getattr(rec, "release_date", None))
    if ymd is None or getattr(rec, "date_estimated", False) or _epoch_suspect(y, ymd):
        return None
    if provenance(rec).get("release_date") in ("inherited", "system"):
        return None
    return ymd


def _title_simf(a, b):
    """The pairwise title similarity ``cmp_titles`` applies to records a, b.

    ``(simf, episodic, dates_on, release_dates)``. One place, so the
    comparator and the per-item states (``compare.states.field_item_states``)
    can never read a title pair under different rules: while the item states
    lived in BMR-Review they rebuilt these flags themselves, and a new rule
    here would silently have missed them.

    ``release_dates`` is None unless ``TITLE_DATE_VS_RELEASE_DATE`` is on and
    dates are read for this pair; it is never computed otherwise, so the
    knob-absent path does not even parse a release date.
    """
    episodic = ((getattr(a, "creation_type", None) or "") in ("Episode", "Season")
                and (getattr(b, "creation_type", None) or "") in ("Episode", "Season"))
    # Date tokens are an Episode/Season rule (operator, 2026-11-23), like the
    # compound-title and part rules this flag already gates. Both knobs are
    # read (and validated) for every compared pair, so a malformed knob fails
    # on the first comparison, not on the first Episode.
    dates_on = _title_date_tokens() and episodic
    vs_release = _title_date_vs_release_date()
    release_dates = None
    if dates_on and vs_release:
        days = (_release_day(a), _release_day(b))
        release_dates = days if days != (None, None) else None
    # Read for every pair, like the knobs above, so a malformed value fails
    # on the first comparison. Passed only when on, so the knob-absent call
    # is exactly the call before it existed.
    stop = _title_stopword_overlap_no_partial()
    simf = partial(title_similarity, episodic=episodic, dates=dates_on,
                   release_dates=release_dates,
                   **({"stopword_overlap_no_partial": True} if stop else {}))
    return simf, episodic, dates_on, release_dates


def _title_bonus_min_best():
    """The weakest best title pair that still earns the accumulation bonus,
    or ``None`` (0.77.0).

    ``nonlinear.accumulate`` adds a diminishing bonus for every further
    aligned pair, which turned two 0.69 title pairs into a title quality of
    1.133: a different film ("A Christmas Gift of Love" against "An Antique
    Christmas", same cast, year and length) scored 94.0 Accept. Below this
    cut the title quality is the best pair alone (BMR-Review handoff of
    2026-11-23, measured on its labelled corpora; operator approved the same
    day at 0.85, the similarity this module treats as "the same title"
    throughout). The cut lives here, not in ``accumulate``, which serves
    every list field. Optional like the other knobs, reserved for
    compare-spec 2.22.0; a present value must be a number in (0, 1].
    """
    if config.get_source() is None:
        return None
    v = getattr(config, "TITLE_BONUS_MIN_BEST", None)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0.0 < v <= 1.0:
        raise ValueError(f"TITLE_BONUS_MIN_BEST must be a number in (0, 1], got {v!r}")
    return float(v)


def _title_texts(titles):
    """The non-empty texts of ``titles``, in order: what cmp_titles compares."""
    return [t.text for t in titles if t.text]


def _title_drop_reason(a_raw, b_raw, a_fb, b_fb):
    """Why ``cmp_titles`` leaves the title out of the score, or ``None``.

    Drop the title only when BOTH sides fall back, or one has no text.

    Operator ruling 2026-08-30, raised by BMR-Review: "If BOTH a
    submitted record and a candidate have system-generated titles, you
    ignore the titles entirely ... There is nothing in the title that
    isn't derived from the record metadata. The only time you USE a
    system-generated title is when one of the records has a
    system-generated title but the other has a user-supplied title.
    Then it must be used (and will likely be quite different.)"

    The both-sides justification is unchanged and still sound: a
    generated title restates series/season/episode structure that
    parent/family/distribution number already compare, so scoring it
    double-counts. That argument does NOT extend to the one-sided case,
    where the other side carries information the structure does not --
    and a real title beside a generated one is usually VERY different,
    which is exactly the discriminating signal. Until 2026-08-30 the
    test was `or`, so that signal was discarded.

    Deliberately parent-UNAWARE, at BMR-Review's request: the "only when
    they share a common parent" half of the ruling is already handled by
    its scorer._inherited_discount, which drops a field both records
    inherited from the SAME parent. Keeping that here would duplicate the
    rule and make the comparator depend on more than its two arguments.

    With INTERNAL_TITLE_DISCOUNT set, Internal titles are not fallback
    (select_titles(include_internal=True)), so this drop fires only when
    both sides hold system-generated titles alone -- the ruling's own
    scope. Two records whose only titles are Internal translations ARE
    compared (discounted): a translation is not derived from the
    record's structure, so the double-counting argument does not apply.
    """
    if not a_raw or not b_raw:
        return "no real title to compare"
    if a_fb and b_fb:
        return "system-generated titles only - ignored"
    return None


def _align_discounted(a_use, b_use, a_raw, b_raw, simf, discount):
    """``(qs, internal_used)`` with every pair involving an Internal title
    multiplied by ``discount`` BEFORE alignment.

    The greedy alignment takes the global best pair first, so a real-title
    match is never reduced by Internal titles beside it: the Internal pair
    only wins when its DISCOUNTED similarity beats every real pair.

    An Internal pair earns FIRST-MATCH credit only, never the accumulation
    bonus (operator, 2026-10-02, on BMR-Review's measurement).
    `nonlinear.accumulate` adds every positive aligned pair, and once real
    titles are aligned an Internal translation is left pairing with whatever
    submitted title remains -- typically a foreign-language subtitle at a
    fraction of its discount. That is not a second agreeing title. Measured:
    a labelled no-match (real title 0.96, then the Internal "White blood"
    against a French subtitle at 0.26) rose 0.957 -> 1.153 and auto-matched;
    Internal titles are common on candidate records, so the path fires
    constantly. So the best aligned pair counts whatever its kind; further
    aligned pairs count only when both titles are real.
    """
    a_int = [is_internal(t) for t in a_use if t.text]
    b_int = [is_internal(t) for t in b_use if t.text]
    sims = _discounted_sims(a_raw, b_raw, a_int, b_int, simf, discount)
    aligned = _greedy_align_pairs(len(a_raw), len(b_raw),
                                  lambda i, j: sims[i][j])
    qs = [q for k, (q, i, j) in enumerate(aligned)
          if k == 0 or not (a_int[i] or b_int[j])]
    return qs, _internal_beats_real(sims, a_int, b_int)


def _discounted_sims(a_raw, b_raw, a_int, b_int, simf, discount):
    """The pairwise similarity matrix, ``[i][j]``, each pair involving an
    Internal title multiplied by ``discount``."""
    return [[simf(x, y) * (discount if (a_int[i] or b_int[j]) else 1.0)
             for j, y in enumerate(b_raw)]
            for i, x in enumerate(a_raw)]


def _internal_beats_real(sims, a_int, b_int):
    """``internal_title_used``: the best Internal-involving pair STRICTLY
    beats the best real pair.

    Strictly greater: on a tie the real title carries the match, so the
    flag (and a reviewer's reading of the rationale) never credits a
    translation with what a real title already established.
    """
    pairs = [(sims[i][j], a_int[i] or b_int[j])
             for i in range(len(a_int)) for j in range(len(b_int))]
    best_real = max((q for q, via in pairs if not via), default=0.0)
    best_int = max((q for q, via in pairs if via), default=0.0)
    return best_int > best_real


def _part_base_match(a_pt, b_pt):
    """The best similarity of two numbered titles' BASES, for a part conflict.

    The numbered serial case ("<Show> Part 2" vs "<Show> Part 3"): the raw
    best_sim is near zero once the differing part numbers are accounted for,
    so downstream "related parts" handling needs this base-level signal
    rather than best_sim to tell a same-work serial from two unrelated films
    that merely share a numbered-title shape.
    """
    base_match = 0.0
    pa = [parse_part(x) for x in a_pt]
    pb = [parse_part(x) for x in b_pt]
    for x in pa:
        if not x:
            continue
        for y in pb:
            if not y:
                continue
            base_match = max(base_match, _title_base_ratio(x[0], y[0]))
    return base_match


def _part_signals(a_raw, b_raw, episodic, dates_on):
    """``(part_conflict, part_base_match, part_ambiguous)`` for cmp_titles.

    They read the same raw lists as scoring. With INTERNAL_TITLE_DISCOUNT
    absent those are exactly the pre-knob lists; with it present they include
    Internal texts too, so a translated "Part 2" can raise a part conflict.
    Deliberate, and part of what BMR-Review measures before the knob lands.

    For an Episode/Season pair a part number on ONE side only ("Show Part 2"
    vs "Show") is AMBIGUOUS, not a conflict (operator ruling 2026-10-19,
    "That's ambiguous"; 0.69.0) -- the un-numbered title may be any one part
    or all of them. title_similarity already scored it so (0.70, the
    2026-09-01 ruling), but parts_conflict counted numbered-vs-bare-base as
    a conflict, so the meta said part_conflict=True and part_ambiguous
    (computed only without a conflict) almost never fired. Only DIFFERENT
    numbers on the same base conflict for episodes; films keep both halves.
    With dates on, the part checks read the titles with their dates
    removed, as title_similarity does, so a date never stands in front of
    a part number ("13/08/2026 - Show Part 2" is "Show Part 2").
    """
    a_pt = [date_tokens(x)[1] for x in a_raw] if dates_on else a_raw
    b_pt = [date_tokens(x)[1] for x in b_raw] if dates_on else b_raw
    pconf = (_numbered_parts_conflict(a_pt, b_pt) if episodic
             else parts_conflict(a_pt, b_pt))
    base_match = _part_base_match(a_pt, b_pt) if pconf else 0.0
    pamb = episodic and (not pconf) and parts_ambiguous(a_pt, b_pt)
    return pconf, base_match, pamb


def _knob_present(name):
    """Is the optional knob ``name`` registered at all (any value)?

    Decides only whether a meta key is reported, never how a pair scores:
    the meta for a knob-absent configuration stays identical to the release
    before that knob existed.
    """
    return config.get_source() is not None and getattr(config, name, None) is not None


def _weak_best(best, quality, cut):
    """TITLE_BONUS_MIN_BEST's test: the best pair is below the cut and the
    accumulation bonus raised the quality above it (``cut`` None: off)."""
    return cut is not None and 0.0 < best < cut and quality > best


def _title_meta(best, pconf, base_match, pamb, optional):
    """The ``cmp_titles`` meta: the four keys every comparison reports, then
    ``optional``'s ``(present, key, value)`` entries in their fixed order,
    each only when present (the knob-absent meta stays as it was before the
    knob existed)."""
    meta = {"best_sim": best, "part_conflict": pconf,
            "part_base_match": base_match,
            "part_ambiguous": pamb}
    for present, key, value in optional:
        if present:
            meta[key] = value
    return meta


def _date_signals(a_raw, b_raw, dates_on, release_dates):
    """``(date_ambiguous, date_differs_from_release_date)`` for cmp_titles.

    The second asks whether a one-sided title date met a release day it
    cannot be, on ANY title pair (not only the best). Reported so a reviewer
    can see why an otherwise close title scored 0.20, and so BMR-Review can
    count firings.
    """
    damb = dates_on and dates_ambiguous(a_raw, b_raw, release_dates=release_dates)
    rdiff = release_dates is not None and _any_one_sided_date_differs(
        a_raw, b_raw, release_dates)
    return damb, rdiff


def _title_detail(best, qs, pamb, damb, rdiff, weak):
    """The ``cmp_titles`` detail string, flags in their fixed order."""
    return (f"best={best:.2f} matches={sum(1 for q in qs if q>0)}"
            + (" part-ambiguous" if pamb else "")
            + (" date-ambiguous" if damb else "")
            + (" title date differs from release date" if rdiff else "")
            + (" no bonus, weak best" if weak else ""))


def cmp_titles(a: Any, b: Any) -> FieldResult:
    # Internal-class titles (LanguageTool, 2026-09-30: Internal = system-
    # generated, a machine translation; ~450,000 registry-wide, 11% of a 2%
    # mirror sample) are the cross-language bridge -- often the only English on
    # a French-registered record. normalized-record.md section 4.1 (ratified
    # 2026-07-29) says they are diminished, never ignored; section 7 gap 1
    # records that select_titles ignores them whenever a real title exists.
    # With INTERNAL_TITLE_DISCOUNT registered they are INCLUDED and every pair
    # involving one is multiplied by the discount -- on the normal path and on
    # what used to be the fallback path alike (a record whose only titles are
    # Internal was compared at FULL weight via the fallback; with the knob it
    # is discounted like any Internal title, for consistency). Without the
    # knob nothing below changes. Mechanism here, knob + measurement in
    # BMR-Review (the T3 split).
    #
    # The steps live in private helpers (FCR core-AM-04, 0.94.0; radon F 63
    # before). The knob reads stay here, in their original order, because a
    # malformed knob raises and the order decides which error a tuner sees
    # first; the helpers read no knob.
    discount = _internal_title_discount()
    inc = discount is not None
    a_use, a_fb = select_titles(a.titles, include_internal=inc)
    b_use, b_fb = select_titles(b.titles, include_internal=inc)
    a_raw = _title_texts(a_use)
    b_raw = _title_texts(b_use)
    why = _title_drop_reason(a_raw, b_raw, a_fb, b_fb)
    if why is not None:
        return FieldResult("title", None, why, meta={})
    # The flags and the pairwise similarity come from _title_simf, which the
    # per-item states share (see there).
    dates_knob = _knob_present("TITLE_DATE_TOKENS")
    vs_release_knob = _knob_present("TITLE_DATE_VS_RELEASE_DATE")
    simf, _ep, dates_on, release_dates = _title_simf(a, b)
    internal_used = False
    if discount is None:
        qs = _greedy_align(a_raw, b_raw, simf=simf)
    else:
        qs, internal_used = _align_discounted(a_use, b_use, a_raw, b_raw, simf, discount)
    best = max(qs) if qs else 0.0
    pconf, base_match, pamb = _part_signals(a_raw, b_raw, _ep, dates_on)
    damb, rdiff = _date_signals(a_raw, b_raw, dates_on, release_dates)
    quality = nonlinear.accumulate(qs)
    cut = _title_bonus_min_best()
    weak = _weak_best(best, quality, cut)
    if weak:
        quality = best
    detail = _title_detail(best, qs, pamb, damb, rdiff, weak)
    meta = _title_meta(best, pconf, base_match, pamb, (
        # Only with the knob present, so the knob-absent meta stays identical
        # to 0.76.x. Like part_ambiguous, a one-sided date is AMBIGUOUS (the
        # undated title may be any day's broadcast): BMR-Review's scorer caps
        # it at Review.
        (dates_knob, "date_ambiguous", damb),
        # Likewise only with TITLE_DATE_VS_RELEASE_DATE present (False
        # whenever dates are not read for the pair), so the meta without it
        # is unchanged.
        (vs_release_knob, "date_differs_from_release_date", rdiff),
        # Only with INTERNAL_TITLE_DISCOUNT present, so the knob-absent meta
        # and rationale stay identical to 0.39.0. best_sim is the DISCOUNTED
        # value: any gate that reads it sees the diminished evidence, which
        # is the point of a discount (BMR-Review measures the gates too).
        (inc, "internal_title_used", internal_used),
    ))
    if inc and internal_used:
        detail += " internal title, discounted"
    return FieldResult("title", quality, detail, meta=meta)


def _proportional(qs, n_a, n_b):
    """Field quality = matched strength / size of the smaller list, in [0,1].
    A fully-matched smaller list -> 1.0 (tolerates an incomplete other side);
    a partial overlap (e.g. 1 of 4 shared) -> ~0.25; no overlap -> 0 (but the
    field is still present on both sides, so it stays in the denominator)."""
    denom = min(n_a, n_b)
    if not denom:
        return None
    return min(1.0, sum(qs) / denom)


# -------- people --------
def _cmp_people(a_names, b_names, field):
    a_norm = [norm_name(p.display) for p in a_names if p.display]
    b_norm = [norm_name(p.display) for p in b_names if p.display]
    if not a_norm or not b_norm:
        return FieldResult(field, None, "absent")
    qs = [q if q >= config.NAME_MATCH_MIN else 0.0
          for q in _greedy_align(a_norm, b_norm)]
    q = _proportional(qs, len(a_norm), len(b_norm))
    return FieldResult(field, q,
                       f"matches={sum(1 for x in qs if x>0)}/{min(len(a_norm),len(b_norm))}")


def cmp_directors(a: Any, b: Any) -> FieldResult:
    return _cmp_people(a.directors, b.directors, "director")


def cmp_actors(a: Any, b: Any) -> FieldResult:
    return _cmp_people(a.actors, b.actors, "actor")


# -------- code lists --------
def _cmp_codes(a_codes, b_codes, field, normf):
    A = [normf(c.code) for c in a_codes]; B = [normf(c.code) for c in b_codes]
    A = [c for c in A if c]; B = [c for c in B if c]
    if not A or not B:
        return FieldResult(field, None, "absent")
    bset = list(B); qs = []
    for c in A:
        if c in bset:
            qs.append(1.0); bset.remove(c)
    return FieldResult(field, nonlinear.accumulate(qs),
                       f"matches={len(qs)}/{min(len(A),len(B))}")


def cmp_countries(a: Any, b: Any) -> FieldResult:
    # norm_country (NOT norm_code) so a "SU" record matches a "SUHH" candidate:
    # same country, different EIDR code set. Register Phase 1.1; crosswalk is
    # single-homed in eidr_core.codes. Re-applied 2026-07-27 after a parallel
    # engine-improvement pass rebuilt this file from a pre-1.1 baseline —
    # pinned by BMR-Review tests/test_country_normalization.py, do not swap back.
    return _cmp_codes(a.countries, b.countries, "country", norm_country)


def cmp_original_language(a: Any, b: Any) -> FieldResult:
    return _cmp_codes(a.original_languages, b.original_languages,
                      "original_language", norm_lang)


def cmp_version_language(a: Any, b: Any) -> FieldResult:
    return _cmp_codes(a.version_languages, b.version_languages,
                      "version_language", norm_lang)


# -------- associated orgs --------
def cmp_assoc_orgs(a: Any, b: Any) -> FieldResult:
    if not a.assoc_orgs or not b.assoc_orgs:
        return FieldResult("assoc_org", None, "absent")
    # Each name is normalised once, not once per pair (FCR core-AP-04):
    # norm_name is pure, and the pool keeps each org beside its normalised
    # name, so the greedy order, the first-wins ties and the pop are as before.
    qs = []; bpool = [(ob, norm_name(ob.name or "")) for ob in b.assoc_orgs]
    for oa in a.assoc_orgs:
        best, bi = 0.0, None
        na = norm_name(oa.name or "")
        for i, (ob, nb) in enumerate(bpool):
            if oa.party_id and ob.party_id and oa.party_id == ob.party_id:
                q = 1.0
            else:
                q = _fuzzy(na, nb)
            if q > best:
                best, bi = q, i
        if bi is not None and best >= config.NAME_MATCH_MIN:
            qs.append(best); bpool.pop(bi)
    q = _proportional(qs, len(a.assoc_orgs), len(b.assoc_orgs))
    return FieldResult("assoc_org", q, f"matches={sum(1 for x in qs if x>0)}/"
                       f"{min(len(a.assoc_orgs),len(b.assoc_orgs))}")


# -------- release date (non-linear, never negative, two modes) --------
def _epoch_suspect(y, ymd):
    """True when the date looks like a Unix-epoch default: year-only 1970, or
    exactly 1970-01-01. A specific 1970 date (e.g. 1970-06-15) is genuine."""
    if y != config.DATE_EPOCH_YEAR:
        return False
    return ymd is None or ymd == (config.DATE_EPOCH_YEAR, 1, 1)


DATE_PROFILE_DEFAULT = "Basic"


def date_profile(a_ct: object, b_ct: object) -> Mapping[str, Any] | None:
    """The date-comparison profile for a pair, or ``None`` for legacy config.

    THE SHAPE eidr-core reads, authored in the consumer's config as
    ``DATE_PROFILES`` -- a mapping of creation type to:

    ===================  ====================================================
    ``year_gap_credit``  ``{gap_in_years: quality}`` for year-level comparison
    ``year_gap_floor``   quality for any gap beyond the largest key above
    ``full_date_bands``  ``[(max_days, quality), ...]``, ascending; both sides
                         full dates. Beyond the last band the YEAR-LEVEL table
                         applies, keyed on the year gap -- a distant full-date
                         pair carries no more information than a distant year
                         pair (measured: 0.331 at 32-365 days against 0.332 at
                         a one-year gap).
    ===================  ====================================================

    and one OPTIONAL key (compare-spec 2.29.0):

    ``year_vs_full_date_credit``
        quality for a year-only date against a full date of the SAME year
        ("almost full credit", operator 2026-11-30). Absent, that pair scores
        ``year_gap_credit[0]`` exactly as two year-only dates do -- the
        behaviour before 2.29.0, to the byte. :func:`validate_date_profile`
        requires it in ``(year_gap_credit[1], year_gap_credit[0]]``.

    A table rather than a curve because the measured data is not exponential:
    across 3,306 human decisions the 1->2 year drop is far steeper than 0->1
    (P(match) 0.468 / 0.332 / 0.102). It also ports to JavaScript without a
    transcendental, which matters for the De-Dupe UI implementation.

    ``"Basic"`` is the default profile and the fallback for any creation type
    without its own. A CROSS-type pair also uses it: capping cross-type pairs
    below Accept is the creation-type gate's job upstream, so the comparator
    needs no special case for them.

    Returns ``None`` when the registered config predates ``DATE_PROFILES``, so
    the caller keeps the legacy flat constants and no consumer is forced to
    adopt the new shape in the same cycle it lands.
    """
    profiles = getattr(config, "DATE_PROFILES", None)
    if not profiles:
        return None
    key = a_ct if (a_ct and a_ct == b_ct) else DATE_PROFILE_DEFAULT
    return profiles.get(key) or profiles.get(DATE_PROFILE_DEFAULT)


def _profile_year_quality(profile, gap):
    """Quality for a year-level gap from a profile's table, or ``None``.

    Keys are normalised to ``int`` before lookup. A profile authored in
    Python may key by integer; the SAME profile read back from
    compare-spec.json is keyed by STRING, because JSON object keys are
    strings and nothing else. Both must behave identically, or the tuning
    surface means one thing to this engine and another to every consumer
    that loads the versioned artifact -- including the De-Dupe UI's
    JavaScript engine, which can only ever see the JSON shape.

    Without the normalisation the string form fails ``gap in credits``
    silently, returns None, and the caller falls back to the legacy
    exponential -- so the profile would appear to be configured and have no
    effect. And ``max()`` over string keys compares lexicographically, so a
    table with a gap of 10 would treat "2" as its largest key and apply the
    floor to everything above 2.
    """
    raw = profile.get("year_gap_credit") or {}
    credits = {}
    for key, value in raw.items():
        try:
            credits[int(key)] = float(value)
        except (TypeError, ValueError):
            continue
    if gap in credits:
        return credits[gap]
    if credits and gap > max(credits):
        return float(profile.get("year_gap_floor", 0.0))
    return None


def _profile_year_quality_at(profile, gap):
    """:func:`_profile_year_quality` for a gap that may be FRACTIONAL.

    A fractional gap arises only from estimated-date leniency (the gap divided
    by ``DATE_ESTIMATED_LENIENCY``). It reads the table by linear
    interpolation between the two whole gaps around it, the step past the
    largest key being the floor: ``q(lo) + (q(lo+1) - q(lo)) * (gap - lo)``,
    in that order so a second engine reproduces it to the bit. A whole gap is
    exactly the integer lookup, so an unflagged pair is unaffected. ``None``
    when either neighbour is unanswerable (the caller falls back to the
    legacy curve, as for a whole gap).

    Interpolation, not rounding, because rounding a halved one-year gap down
    to zero hands an estimated mismatch the full year-MATCH credit -- the
    defect this replaces (operator ruling 2026-10-19; 0.69.0) -- and rounding
    it up gives no leniency at all.
    """
    lo = math.floor(gap)
    if gap == lo:
        return _profile_year_quality(profile, int(lo))
    q_lo = _profile_year_quality(profile, int(lo))
    q_hi = _profile_year_quality(profile, int(lo) + 1)
    if q_lo is None or q_hi is None:
        return None
    return q_lo + (q_hi - q_lo) * (gap - lo)


def _lenient(leniency):
    """The divisor an estimated pair's distances are scaled by on the profile
    paths: ``DATE_ESTIMATED_LENIENCY``, never below 1. A value below 1 would
    make an estimated date count AGAINST the pair, the opposite of what the
    flag says (operator ruling 2026-10-19; 0.69.0)."""
    return max(1.0, float(leniency))


def _profile_full_date_quality(profile, days):
    for max_days, quality in profile.get("full_date_bands") or []:
        if days <= max_days:
            return float(quality)
    return None


def _equivalent_year_gap(days):
    """The year gap a day distance is EVIDENCE for, not the calendar gap.

    Keying the fall-through on the calendar year made the same distance score
    differently either side of New Year: 32 days apart scored the gap-0 anchor
    within one year and the gap-1 value across it. Same distance, same
    evidence, different answer -- an artefact of the calendar, not of the data.
    """
    return max(1, round(days / 365.25))


def _fallthrough_quality(profile, days, calendar_gap, leniency=1.0):
    """Quality for a full-date pair BEYOND the last band.

    ``leniency`` > 1 (an estimated pair) divides both distances before the
    lookup, as everywhere else in :func:`cmp_release_date`; the year gap may
    then be fractional and is read by :func:`_profile_year_quality_at`. The
    minimum of one year still holds: a pair beyond the bands is beyond them
    on its scaled distance, which is one-year evidence or more.

    Two rules, and both are load-bearing:

    1. Key on the DISTANCE-equivalent year gap, taking the larger of that and
       the calendar gap so a genuinely distant pair is never credited upward.
       The measurement is what forces this: P(match) is 0.331 at 32-365 days
       against 0.332 at a one-year gap, so a 32-day pair IS one-year evidence.
    2. Never exceed the last band. Monotonicity is the property this whole
       structure exists to guarantee -- `DATE_PROFILES` replaced flat constants
       precisely because a mismatch could outscore a match -- and it must not
       be reintroduced at the band boundary.

    Rule 2 binds only when a profile is authored with its last band BELOW its
    gap-1 credit, which is an authoring defect :func:`validate_date_profile`
    reports. When the numbers are consistent the clamp is a no-op, and the
    result is exactly the distance-equivalent year value.
    """
    lenient = _lenient(leniency)
    gap = max(calendar_gap / lenient, _equivalent_year_gap(days / lenient))
    q = _profile_year_quality_at(profile, gap)
    if q is None:
        return None
    bands = profile.get("full_date_bands") or []
    if bands:
        q = min(q, float(bands[-1][1]))
    return q


def _check_year_vs_full_date_credit(profile, credits, name):
    """Problems with a profile's optional ``year_vs_full_date_credit``.

    "Almost full credit" (operator, 2026-11-30) sits BETWEEN an exact year
    match and a year apart, so the value must lie in ``(gap-1, gap-0]``: at or
    below gap-1 a same-year mixed-precision pair would score no better than
    two dates a year apart, and above gap-0 it would outscore an exact year
    match -- the inversion class profiles exist to prevent. Without both
    anchors in the table, only ``(0, 1]`` can be required.
    """
    if "year_vs_full_date_credit" not in profile:
        return []
    v = profile["year_vs_full_date_credit"]
    # bool is an int subclass; True is not a credit someone meant to author.
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return [f"{name}: year_vs_full_date_credit {v!r} is not a number"]

    def _g(gap):
        if gap in credits:
            return float(credits[gap])
        if str(gap) in credits:
            return float(credits[str(gap)])
        return None

    g0, g1 = _g(0), _g(1)
    if g0 is not None and g1 is not None:
        lo, hi = g1, g0
    else:
        lo, hi = 0.0, 1.0
    if not (lo + 1e-9 < float(v) <= hi + 1e-9):
        return [f"{name}: year_vs_full_date_credit {v} is outside ({lo}, "
                f"{hi}] -- it must score above a year apart and no higher "
                f"than an exact year match"]
    return []


def validate_date_profile(profile: Mapping[str, Any], name: str = "profile") -> list[str]:
    """Authoring problems in a date profile, as a list of strings.

    Empty means the profile is sound. Not raised at runtime: a consumer
    mid-scoring should not die over tuning constants, and the clamp in
    :func:`_fallthrough_quality` already keeps a flawed profile monotonic.
    Call it from a test, or when loading a spec.

    Checks the two properties the structure depends on:

    * the year table is monotonically non-increasing -- the inversion that
      motivated profiles in the first place;
    * the last full-date band is at least the gap-1 credit, so the band-to-year
      boundary does not step UP. ``Basic`` failed this by 0.01 until
      compare-spec 2.10.0 raised its last band; the shipped profiles (Basic
      alone since 2.29.0) validate clean, so the clamp is a no-op for them
      and remains a guard for a future tune.

    And, when the optional ``year_vs_full_date_credit`` is present (2.29.0),
    that it is a number in ``(year_gap_credit[1], year_gap_credit[0]]`` --
    ``(0, 1]`` if the table lacks either gap.

    Also that the year-table keys are contiguous. A gap strictly between two
    keys has no answer in the table, so the engine falls back to the legacy
    exponential for it (:func:`_profile_year_quality` returns ``None``) --
    configured-looking, and silently not used for that gap.
    """
    problems = []
    credits = profile.get("year_gap_credit") or {}
    # Normalise exactly as the engine does (_profile_year_quality): any key
    # int() reads, so "01" and " 1" mean gap 1 here as they do at scoring
    # time. Looking up only the spellings 1 and "1" made such a table raise
    # KeyError/TypeError instead of being reported.
    try:
        keyed = {int(k): v for k, v in credits.items()}
    except (TypeError, ValueError):
        return [f"{name}: year_gap_credit keys must be integers"]
    try:
        norm = {g: float(v) for g, v in keyed.items()}
    except (TypeError, ValueError):
        return [f"{name}: year_gap_credit values must be numbers"]
    gaps = sorted(norm)
    if gaps and gaps != list(range(gaps[0], gaps[-1] + 1)):
        problems.append(
            f"{name}: year_gap_credit keys are not contiguous ({gaps}); gaps "
            f"between keys fall back to the legacy curve")
    prev = None
    for g in gaps:
        v = norm[g]
        if prev is not None and v > prev + 1e-9:
            problems.append(
                f"{name}: year_gap_credit is not monotonic -- gap {g} scores "
                f"{v} against {prev} for the closer gap")
        prev = v
    problems.extend(_check_year_vs_full_date_credit(profile, norm, name))
    floor = profile.get("year_gap_floor")
    if floor is not None and prev is not None and float(floor) > prev + 1e-9:
        problems.append(
            f"{name}: year_gap_floor {floor} exceeds the last credit {prev}")
    bands = profile.get("full_date_bands") or []
    if bands and 1 in norm:
        last = float(bands[-1][1])
        g1 = norm[1]
        if last < g1 - 1e-9:
            problems.append(
                f"{name}: last full_date_band {last} is below the gap-1 credit "
                f"{g1}, so the band-to-year boundary steps UP; the clamp masks "
                f"it, but raise the band to {g1} (or lower gap-1 to {last})")
    return problems


def _full_date_gap_quality(profile, dd, calendar_gap, leniency):
    """Quality for two DIFFERENT full dates ``dd`` days apart.

    ``leniency`` is 1.0 for an unflagged pair, else DATE_ESTIMATED_LENIENCY:
    the day distance (and, past the bands, the year gap) is divided by it
    before the lookup -- the same scaling the legacy curve has always applied
    through its half-life (operator ruling 2026-10-19; 0.69.0).
    """
    if profile:
        lenient = _lenient(leniency)
        banded = _profile_full_date_quality(profile, dd / lenient)
        if banded is not None:
            return banded
        # BEYOND THE LAST BAND, FALL THROUGH TO THE YEAR-LEVEL TABLE. A
        # distant full-date pair carries no more information than a
        # distant year pair: the measured likelihood is 0.331 at 32-365
        # days against 0.332 at a one-year gap, which is why the bands
        # stop at about a month in the first place.
        #
        # 0.24.0 documented this and then fell through to the legacy
        # exponential instead, so the finding was never in effect: two
        # full dates seven weeks apart scored 0.938, where the same two
        # records with year-only precision scored their profile's gap-0
        # value. It over-credited distant full dates -- wrong in the safe
        # direction (costing precision, not recall), which is why
        # BMR-Review shipped 2.8.0 without holding for it, but wrong.
        gap_q = _fallthrough_quality(profile, dd, calendar_gap, leniency)
        if gap_q is not None:
            return gap_q
    # No profile at all, or a profile whose year table cannot answer: the
    # legacy curve, unchanged (a longer half-life is the same gap scaling).
    hl = config.DATE_FULL_HALFLIFE_DAYS * leniency
    return 0.5 ** (dd / hl)


def _year_gap_quality(profile, gap, episode, leniency):
    """Quality for two year-level dates ``gap`` (>= 1) years apart.

    ESTIMATED-DATE LENIENCY (operator ruling 2026-10-19, "Fix this"; 0.69.0):
    the GAP is divided by ``leniency`` and the table read at that, possibly
    fractional, gap (:func:`_profile_year_quality_at`), capped at the gap-0
    credit. Until 0.69.0 the CREDIT was multiplied instead (capped at 1.0),
    so with RD:Pro on one side an Episode pair a year apart scored 1.0 while
    an exact Episode year match scored 0.80 -- the inversion DATE_PROFILES
    exist to prevent. Scaling the gap keeps every property the table has:
    an estimated pair never beats the year match, still beats the same gap
    unflagged, and a larger gap never scores higher. It is also what the
    legacy curve below has always done (half-life times leniency).
    """
    if profile:
        lenient = _lenient(leniency)
        pq = _profile_year_quality_at(profile, gap / lenient)
        if pq is not None:
            # A measured table, not a curve. Under the legacy constants a
            # year-only Episode MISMATCH outscored a MATCH for every gap below
            # ~4.4 years (0.6 against 0.891 at gap 1) because the match credit
            # and the decay were on different scales. A monotonic table cannot
            # invert. The cap is a no-op on a table validate_date_profile
            # passes; it keeps an unvalidated one from crediting a lenient
            # mismatch above the match.
            top = _profile_year_quality(profile, 0)
            return min(pq, top) if top is not None else pq
    hl_years = (config.DATE_YEAR_HALFLIFE_YEARS_EPISODE
                if episode
                else config.DATE_YEAR_HALFLIFE_YEARS)
    return 0.5 ** (gap / (hl_years * leniency))


def cmp_release_date(a: Any, b: Any) -> FieldResult:
    """Release-date quality: exact and same-year matches, then a distance
    that decays through the pair's date profile (``date_profile``).

    When either side is estimated (``date_estimated``) every distance is
    divided by ``DATE_ESTIMATED_LENIENCY`` before it is looked up -- days in
    the full-date bands, years in the year table (fractional gaps
    interpolated) -- and a match is unaffected. The detail carries " est"
    only when that changed the quality: the flag alone is not a reason to
    say leniency applied (operator ruling 2026-10-19; 0.69.0).

    Same year, one side a full date and the other year-only: when the pair's
    profile carries ``year_vs_full_date_credit`` that credit is returned,
    detail ``same year (one side year only)``; without the key the pair takes
    the gap-0 year credit, like two year-only dates (compare-spec 2.29.0). An
    epoch-suspect 1970 side takes the epoch credits first, as before.
    """
    ay, aymd = parse_date(a.release_date)
    by, bymd = parse_date(b.release_date)
    if ay is None or by is None:
        return FieldResult("release_date", None, "absent")
    epoch_a = _epoch_suspect(ay, aymd)
    epoch_b = _epoch_suspect(by, bymd)
    epoch = epoch_a or epoch_b
    estimated = a.date_estimated or b.date_estimated
    leniency = config.DATE_ESTIMATED_LENIENCY if estimated else 1.0
    profile = date_profile(a.creation_type, b.creation_type)
    if aymd and bymd:
        if aymd == bymd:
            if epoch:      # both 1970-01-01: likely two systems defaulting
                return FieldResult("release_date", config.DATE_EPOCH_MATCH_CREDIT,
                                   "1970-01-01 epoch match (default-date suspect)")
            return FieldResult("release_date", 1.0, "exact")
        dd = days_between(aymd, bymd)
        q = _full_date_gap_quality(profile, dd, abs(ay - by), leniency)
        if epoch:
            q = max(q, config.DATE_EPOCH_MISMATCH_FLOOR)
            return FieldResult("release_date", q, f"{dd}d apart (1970 epoch suspect)")
        # " est" only where leniency moved the answer: scored once more as
        # if unflagged and compared. Until 0.69.0 the band and fall-through
        # paths ignored leniency yet still said " est".
        est = estimated and q != _full_date_gap_quality(profile, dd, abs(ay - by), 1.0)
        return FieldResult("release_date", q, f"{dd}d apart"
                           + (" est" if est else ""))
    gap = abs(ay - by)
    # Legacy path only: a flat per-type flag, kept so a config without
    # DATE_PROFILES behaves exactly as before.
    episode = (a.creation_type == "Episode" or b.creation_type == "Episode")
    if gap == 0:
        if epoch_a and epoch_b:    # 1970 == 1970: two defaults agreeing proves little
            return FieldResult("release_date", config.DATE_EPOCH_MATCH_CREDIT,
                               "1970 epoch match (default-date suspect)")
        if epoch:                  # a suspect side agreeing with a GENUINE 1970 date
            return FieldResult("release_date", config.DATE_EPOCH_MIXED_MATCH_CREDIT,
                               "1970 year match (one side epoch suspect)")
        # ONE SIDE A FULL DATE, THE OTHER ITS YEAR (compare-spec 2.29.0). The
        # operator's one-date rule (2026-11-30) gives full credit only to an
        # exact year-only pair or an exact full date, and "almost full credit
        # for a year compared to a full date with the same year on both
        # sides"; BMR-Review's request of the same day asked for the mechanism
        # as an optional profile key. Read only when present: absent, the pair
        # falls to the gap-0 credit below, exactly as before. The value is
        # BMR-Review's to set in its own measured cycle; eidr-core ships no
        # default. Since 2.31.0 nothing is reserved for it: the operator ruled
        # on 2026-12-08 that the same year is an exact match (T61 withdrawn).
        # Past the full-date branch above at most one side has a full date,
        # so `!=` means exactly one.
        if profile and (aymd is None) != (bymd is None):
            mixed = profile.get("year_vs_full_date_credit")
            if mixed is not None:
                return FieldResult("release_date", float(mixed),
                                   "same year (one side year only)")
        if profile:
            pq = _profile_year_quality(profile, 0)
            if pq is not None:
                return FieldResult("release_date", pq, "year match (year-only)")
        if episode:                # year-only match between episodes: weak evidence
            return FieldResult("release_date", config.DATE_EPISODE_YEAR_MATCH_CREDIT,
                               "year match (year-only; weak for episodes)")
        return FieldResult("release_date", 1.0, "year match")
    q = _year_gap_quality(profile, gap, episode, leniency)
    if epoch:
        q = max(q, config.DATE_EPOCH_MISMATCH_FLOOR)
        return FieldResult("release_date", q, f"{gap}yr apart (1970 epoch suspect)")
    est = estimated and q != _year_gap_quality(profile, gap, episode, 1.0)
    return FieldResult("release_date", q, f"{gap}yr apart"
                       + (" est" if est else ""))


# -------- duration (absolute AND relative; lenient) --------
def cmp_length(a: Any, b: Any) -> FieldResult:
    am = parse_minutes(a.length_minutes); bm = parse_minutes(b.length_minutes)
    if not am or not bm:
        return FieldResult("length", None, "absent")
    estimated = a.length_estimated or b.length_estimated
    hl = config.DUR_ABS_HALFLIFE_MIN * (config.DUR_ESTIMATED_LENIENCY if estimated else 1.0)
    diff = abs(am - bm)
    credit_abs = 0.5 ** (diff / hl)
    credit_rel = min(am, bm) / max(am, bm)
    q = max(credit_abs, credit_rel)            # benefit of the doubt
    return FieldResult("length", q, f"{am:.0f}/{bm:.0f}m d={diff:.0f}"
                       + (" est" if estimated else ""))


# -------- episodic identity --------
def _cmp_token(av, bv, field):
    if av in (None, "") or bv in (None, ""):
        return FieldResult(field, None, "absent")
    q = 1.0 if str(av).strip() == str(bv).strip() else 0.0
    return FieldResult(field, q, f"{av}|{bv}")


def _strip_num(v):
    """Normalize a number token for boolean comparison: strip whitespace and
    leading zeros ('05' -> '5', '007' -> '7', '0' -> '0')."""
    if v in (None, ""):
        return None
    s = str(v).strip()
    return (s.lstrip("0") or "0") if s else None


def cmp_sequence_number(a: Any, b: Any) -> FieldResult:
    """Season sequence number: Boolean comparison after stripping leading zeros."""
    av, bv = _strip_num(a.sequence_number), _strip_num(b.sequence_number)
    if av is None or bv is None:
        return FieldResult("sequence_number", None, "absent")
    return FieldResult("sequence_number", 1.0 if av == bv else 0.0,
                       f"{a.sequence_number}|{b.sequence_number}")


# DISTRIBUTION NUMBERS ARE ALPHANUMERIC STRINGS (operator, 2026-12-08;
# compare-spec 2.31.0): "Distribution numbers are alphanumeric strings, not
# just integers. If the distribution number has a separator character ("/" or
# "-"), they are a match if the sub-numbers all match, regardless of which
# order the sub-numbers are on either side of the separator." EXTRACTED from
# BMR-Review eidr_dedup_score/discard.py (number_key, number_parts,
# same_number; branch dates-episode-numbers-2026-12-08 at 90dc84b), where the
# discard rules 2 and 4, the generic-title test and rule 5 use it, so that the
# rules deciding which candidate is shown and the comparator scoring it read a
# number the same way. Until 2.31.0 this comparator compared ``_strip_num``
# strings: case-sensitive with no separator rule, so '16a' against '16A', or
# '1-2' against '1/2', scored 0.0 while the discard rules called them the same
# number (BMR-Review's 16k drift guard: 5 rows). Public because BMR-Review's
# discard rules need the parts themselves (an 'Episode 102/101' title is
# generic for number '101/102'), which no comparator result carries; with
# these it can drop its own copy.
_NUMBER_SEPARATORS = re.compile(r"\s*[/-]\s*")


def _number_key(value):
    """One number token for comparison: trimmed, case folded, leading zeros
    dropped ('005' -> '5', '0' stays '0', '16A' -> '16a'). Empty -> ''."""
    s = str(value if value is not None else "").strip().casefold()
    if not s:
        return ""
    return s.lstrip("0") or "0"


def number_parts(value: Any) -> tuple[str, ...]:
    """A Distribution Number as its sub-numbers, each trimmed, case folded and
    without leading zeros, sorted: '101/102' and '102 / 101' -> ('101',
    '102'); '1-2' -> ('1', '2'); '016A' -> ('16a',); None, '' or a bare
    separator -> ().

    Two numbers are the same number exactly when their parts are equal and
    not empty (:func:`same_number`). The parts are sorted, so the order of
    the sub-numbers never matters, and '101/102' is never '101' (a different
    set). A separator with nothing on one side contributes no part, so
    '5/' reads as '5'."""
    s = str(value if value is not None else "").strip()
    if not s:
        return ()
    return tuple(sorted(k for k in (_number_key(x) for x in _NUMBER_SEPARATORS.split(s)) if k))


def same_number(a: Any, b: Any) -> bool:
    """Two Distribution Numbers match: equal after trimming, case folding and
    dropping leading zeros, or, when either has a separator ('/' or '-'), the
    same sub-numbers in any order. Two empty numbers do not match: no number
    is no evidence. The rule :func:`cmp_distribution_number` scores 1.0."""
    pa = number_parts(a)
    return bool(pa) and pa == number_parts(b)


def _epnums(rec):
    """A record's episodic numbers -- distribution number, house sequence, and
    alternate numbers -- each as its :func:`number_parts` (since 2.31.0; they
    were ``_strip_num`` strings), so the cross-match below reads a number the
    same way as the direct comparison: '16A' meets '16a', '2-1' meets '1/2'."""
    out = set()
    for v in [rec.distribution_number, rec.house_sequence]:
        p = number_parts(v)
        if p:
            out.add(p)
    for n in (rec.alt_numbers or []):
        p = number_parts(n[0])
        if p:
            out.add(p)
    return out


def cmp_distribution_number(a: Any, b: Any) -> FieldResult:
    """Episode distribution number: Boolean, by :func:`same_number` (trimmed,
    case folded, leading zeros dropped, and with '/' or '-' the sub-numbers in
    any order; compare-spec 2.31.0, operator 2026-12-08). A number with no
    part (empty, blank, or a bare separator) is absent.
    When both records carry a distribution number it is always applicable, so a
    mismatch stays in the denominator with 0 credit (it degrades the score).
    Half credit is given for a likely renumbering:
      - any episodic number matches across the cross-product of
        {distribution number, house sequence, alternate number}; or
      - both records carry FULL release dates (day-level) that match exactly --
        air dates are effectively unique within a series, so an exact-date pair
        with differing numbers is usually the same episode numbered by a
        different scheme (validated against operator review decisions)."""
    da, db = number_parts(a.distribution_number), number_parts(b.distribution_number)
    if not da or not db:
        return FieldResult("distribution_number", None, "absent")
    if da == db:
        return FieldResult("distribution_number", 1.0, "number match")
    if _epnums(a) & _epnums(b):
        return FieldResult("distribution_number", 0.5,
                           "episodic number cross-match (dist differs)")
    _, ymd_a = parse_date(a.release_date)
    _, ymd_b = parse_date(b.release_date)
    if ymd_a is not None and ymd_a == ymd_b:
        return FieldResult("distribution_number", 0.5,
                           "dist differs but full release dates match exactly "
                           "(likely renumbering)")
    return FieldResult("distribution_number", 0.0,
                       f"distribution number mismatch "
                       f"({a.distribution_number} != {b.distribution_number})")


def cmp_house_sequence(a: Any, b: Any) -> FieldResult:
    """House number: Boolean after stripping leading zeros ('0415' == '415')."""
    av, bv = _strip_num(a.house_sequence), _strip_num(b.house_sequence)
    if av is None or bv is None:
        return FieldResult("house_sequence", None, "absent")
    return FieldResult("house_sequence", 1.0 if av == bv else 0.0,
                       f"{a.house_sequence}|{b.house_sequence}")


def cmp_time_slot(a: Any, b: Any) -> FieldResult:
    return _cmp_token(a.time_slot, b.time_slot, "time_slot")


def cmp_end_date(a: Any, b: Any) -> FieldResult:
    ay, _ = parse_date(a.end_date); by, _ = parse_date(b.end_date)
    if ay is None or by is None:
        return FieldResult("end_date", None, "absent")
    gap = abs(ay - by)
    if gap == 0:
        return FieldResult("end_date", 1.0, "year match")
    q = 0.5 ** (gap / config.DATE_YEAR_HALFLIFE_YEARS)
    return FieldResult("end_date", q, f"{gap}yr apart")


# -------- alt ids (only negative signal) --------

# Opaque registry-internal id types (no cross-source meaning unless domain-scoped).
_ALT_OPAQUE = {"proprietary", "baseline", "other", "eidr", ""}


def alt_source(a: Any) -> str | None:
    """Namespace key for an Alt-ID: the domain as presented, or the id_type
    when the type itself names the source. Nothing is stripped or guessed --
    the FULL domain identifies the namespace, so 'themoviedb.org/movie' and
    'themoviedb.org/tv' are different sources and may reuse the same number.
    Comparison is case-insensitive, and a domain on the DECLARED list of
    equivalent domains keys as its group (``altidtool_io.domain_key``;
    operator, 2026-12-16: wbd.com/MPM and warnerbros.com/MPM are one domain),
    so the same value under the two spellings is a common Alt ID and two
    different values are a conflict, as inside one domain. Nothing else is
    folded: malformed or non-standard domains are a data-quality matter
    handled by the DQ review, not corrected here. Returns None for opaque
    registry ids that carry no domain (not a cross-source identifier)."""
    t = (a.id_type or "").strip().casefold()
    d = domain_key(a.domain)
    if t in _ALT_OPAQUE:
        return d or None
    # Some submissions write the domain in the Type column ("wbd.com/MPM" as
    # the type, no Domain). The type then IS the namespace, so it takes the
    # same fold; a type in no group keeps its own form (BMR-Review, 2026-12-16:
    # its gate and its registry probe fold it, and the scorer must agree).
    return d or domain_key(t) or None


def _alt_value(x):
    """An Alt ID entry's Value as the common-Alt-ID test compares it: trimmed
    and case folded; '' when the entry has none.

    A VALUE-LESS ENTRY IS NO EVIDENCE (FCR core-AR-04, compare-spec 2.31.0).
    ``str(None)`` is 'none', so two records each carrying an entry under one
    Kind with no value used to share the key (Kind, 'none') and score a
    common Alt ID -- a match that feeds the alt-ID bonus and
    ALT_CORROBORATION_STRONG_MIN -- while a value-less entry against a valued
    one counted as a conflict. Both are plausible answers to a data defect.
    The operator's definition of a common Alt ID is Kind, Value and relation
    (2026-08-30), and an entry with no Value has none to agree or disagree
    with, so callers skip it: neither a match nor a conflict. Shared with
    ``states._item_alt_ids`` so the per-item glyphs read entries the way the
    comparator does."""
    v = x.value
    return "" if v is None else str(v).strip().casefold()


def cmp_alt_ids(a: Any, b: Any) -> FieldResult:
    """Compare third-party identifiers; a shared one is identity evidence.

    A **common Alt ID** requires all three of these (operator ruling,
    2026-08-30). They are the definition; nothing here may relax them:

    * the **Kind** matches. The Kind is :func:`alt_source`: the full domain
      when there is one, otherwise the ``id_type``. That is the same rule as
      "``id_type`` AND full domain must be equal", because the registry
      gives a domain only with type ``Proprietary`` -- any other type has no
      domain, and a domain implies Proprietary (operator ruling 2026-10-19,
      "They both mean the same thing"; wording fixed in 0.69.0, behaviour
      unchanged). A non-conforming record such as ``IMDB`` WITH a domain is
      keyed on its domain, like the Proprietary entry it should have been.
      ``themoviedb.org/movie`` and ``themoviedb.org/tv`` are different
      sources and may legitimately reuse the same number.
    * the **Value** matches, compared case-insensitively.
    * the **relation** is identity: missing, null, empty, or ``IsSameAs``.
      Any other relation (``IsDerivedFrom``, ``IsPartOf``, ...) says the
      identifier names a DIFFERENT work, so it is not evidence that these
      two records are the same one.

    **A Family ID is not an Alt ID.** Only third-party identifiers
    registered as AlternateID count here.

    **An entry with no Value is skipped** (None, empty or blank; compare-spec
    2.31.0, core-AR-04): it is neither a match nor a conflict.

    ShortDOIs are skipped: a ShortDOI is an alias of the EIDR ID itself, not
    a third-party identifier, so matching on one is circular.
    """
    # rel_ok and _is_shortdoi are the shared predicates imported at the top.
    def is_shortdoi(x):
        return _is_shortdoi(getattr(x, "id_type", None), getattr(x, "domain", None))
    # {Kind: {(Kind, casefolded value)}} per side.
    av: defaultdict[str, set[tuple[str, str]]] = defaultdict(set)
    bv: defaultdict[str, set[tuple[str, str]]] = defaultdict(set)

    def collect(rec, into):
        for x in rec.alt_ids:
            if is_shortdoi(x):                   # ShortDOI = alias of the EIDR id; ignore
                continue
            s = alt_source(x)
            if s is None:                        # opaque registry id; not cross-source
                continue
            # THE RELATION GATE (operator ruling; see the docstring). An entry
            # whose relation is not identity names a DIFFERENT work, so it is
            # not a candidate for commonality and is dropped here -- before it
            # can produce either a match or a conflict.
            #
            # Filtered per ENTRY, deliberately. Until 2026-08-30 the relation
            # was accumulated into a per-SOURCE boolean that the match branch
            # never consulted, so a shared Kind+Value scored 1.0 even when the
            # relation said IsDerivedFrom or IsPartOf (reported by BMR-Review:
            # 58 of 62,646 shared pairs, and the same `matches` count drives
            # the alt-ID bonus and ALT_CORROBORATION_STRONG_MIN, so a
            # non-identity relation could lift a pair to Accept). Simply
            # consulting that per-source flag in the match branch would have
            # traded the false positive for a worse false NEGATIVE: one
            # IsDerivedFrom entry would poison every legitimate IsSameAs match
            # under the same source. Per-entry filtering has neither failure.
            if not rel_ok(x.relation):
                continue
            v = _alt_value(x)
            if not v:                            # no Value, no evidence (core-AR-04)
                continue
            into[s].add((s, v))

    collect(a, av)
    collect(b, bv)
    shared = set(av) & set(bv)
    if not shared:
        return FieldResult("alt_id", None, "no shared source", meta={"matches": 0})
    qs, conflicts = [], 0
    for k in shared:
        # It is the FULL domain that identifies an Alt ID namespace:
        # themoviedb.org/movie and themoviedb.org/tv are different sources and
        # may legitimately reuse the same number. The key is the full
        # casefolded domain, so a bare "themoviedb.org" is its own namespace
        # and does NOT line up with "themoviedb.org/movie" or "/tv" (the
        # earlier wording said it did; dictionary audit 2026-10-02).
        if {v for _f, v in av[k]} & {v for _f, v in bv[k]}:
            qs.append(1.0)
        else:
            # Both sides name this source with identity relations (anything
            # else never reached `av`/`bv`) and the values disagree.
            conflicts += 1
    q = nonlinear.accumulate(qs) if qs else None
    return FieldResult("alt_id", q, f"match={len(qs)} conflict={conflicts}",
                       conflict=conflicts, meta={"matches": len(qs)})


COMPARATORS = {
    "title": cmp_titles, "director": cmp_directors, "actor": cmp_actors,
    "country": cmp_countries, "original_language": cmp_original_language,
    "version_language": cmp_version_language, "assoc_org": cmp_assoc_orgs,
    "release_date": cmp_release_date, "length": cmp_length,
    "sequence_number": cmp_sequence_number,
    "distribution_number": cmp_distribution_number,
    "house_sequence": cmp_house_sequence, "time_slot": cmp_time_slot,
    "end_date": cmp_end_date,
}
