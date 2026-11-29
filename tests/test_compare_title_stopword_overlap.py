"""The reserved, unlanded title knob ``TITLE_STOPWORD_OVERLAP_NO_PARTIAL``.

BMR-Review's title-floor lead (round 11): ``titles.fuzzy`` is
``max(token_set_ratio, WRatio)``, and once one title is at least 1.5x longer
WRatio scores any pair sharing ONE token at 100 x 0.95 x 0.9 = 85.5. Unrelated
titles that share only a stopword or connector therefore score 0.855 ("Mr. &
Mrs. Christmas" against "Sugar & Vice: A Hannah Swensen Mystery" share only
"and"); 16 such candidates in round 11, all rejected by reviewers.

The knob is inert: absent from compare-spec.json, so every consumer scores
as before. These tests pin both halves, because each wrong answer is silent
(a plausible title quality): absent means 0.855 exactly and the whole golden
corpus unchanged; on means the two measured examples fall well below 0.7
while pairs that share a CONTENT token keep their score.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from importlib.resources import files
from types import SimpleNamespace

import pytest

pytest.importorskip("rapidfuzz")

import eidr_core.compare as ec  # noqa: E402
from eidr_core.compare import _params, cmp_titles, set_params  # noqa: E402
from eidr_core.compare.spec import load_spec  # noqa: E402
from eidr_core.compare.titles import fuzzy, title_similarity  # noqa: E402

KNOB = "TITLE_STOPWORD_OVERLAP_NO_PARTIAL"
STOPWORD_ONLY = [
    ("Mr. & Mrs. Christmas", "Sugar & Vice: A Hannah Swensen Mystery"),        # "and"
    ("Dream in the Front, Party in the Back", "Barbie: Out of the Box"),       # "the"
]
CONTENT_SHARED = [
    ("Legacy", "Legacy West"),
    ("Ludovico Einaudi - Le Onde", "Le Onde"),           # Artist - Title vs Title
    ("Le Grand Bleu - The Big Blue", "The Big Blue"),    # bilingual title vs one language
]


@dataclass
class _Title:
    text: str
    lang: str | None = None
    title_class: str | None = None
    system_generated: bool = False


@dataclass
class _Rec:
    titles: list = field(default_factory=list)
    creation_type: str = "Basic"
    release_date: str | None = None
    date_estimated: bool = False


@pytest.fixture(autouse=True)
def _restore_source():
    before = _params.get_source()
    yield
    set_params(before)


def _params_with(**knobs):
    # The packaged spec does not carry KNOB (no compare-spec number until
    # BMR-Review measures it); strip it anyway so this stays true after.
    spec = load_spec()
    spec.pop(KNOB, None)
    set_params(SimpleNamespace(**{**spec, **knobs}))


def test_the_knob_is_not_in_the_packaged_spec():
    # Reserved, not landed: adding it to compare-spec.json is BMR-Review's
    # measured cycle, at a version eidr-core assigns then.
    assert KNOB not in load_spec()


@pytest.mark.parametrize("a,b", STOPWORD_ONLY)
def test_absent_the_stopword_only_pair_still_scores_0855(a, b):
    assert title_similarity(a, b) == pytest.approx(0.855)
    _params_with()
    r = cmp_titles(_Rec([_Title(a)]), _Rec([_Title(b)]))
    assert r.meta["best_sim"] == pytest.approx(0.855)


@pytest.mark.parametrize("a,b", STOPWORD_ONLY)
def test_on_the_stopword_only_pair_drops_well_below_07(a, b):
    assert title_similarity(a, b, stopword_overlap_no_partial=True) < 0.6
    _params_with(**{KNOB: True})
    r = cmp_titles(_Rec([_Title(a)]), _Rec([_Title(b)]))
    assert r.meta["best_sim"] < 0.6


@pytest.mark.parametrize("a,b", CONTENT_SHARED)
def test_on_a_pair_sharing_a_content_token_is_unaffected(a, b):
    off = title_similarity(a, b)
    assert off >= 0.9
    assert title_similarity(a, b, stopword_overlap_no_partial=True) == off
    _params_with(**{KNOB: True})
    on = cmp_titles(_Rec([_Title(a)]), _Rec([_Title(b)]))
    _params_with()
    assert on.quality == cmp_titles(_Rec([_Title(a)]), _Rec([_Title(b)])).quality


def test_fuzzy_itself_is_unchanged():
    # Persons and organisations build on fuzzy; the rule is for titles only.
    assert fuzzy("mr and mrs christmas", "sugar and vice a hannah swensen mystery") == \
        pytest.approx(0.855)


def test_the_rule_reaches_segments_and_part_bases_too():
    # Segments and part bases are matched at 0.85, which the 85.5 artefact
    # clears; one function serves every fuzzy call in title_similarity.
    a = "Mr. & Mrs. Christmas / Holiday Inn"
    b = "Sugar & Vice: A Hannah Swensen Mystery / Holiday Inn"
    assert title_similarity(a, b) == 1.0
    assert title_similarity(a, b, stopword_overlap_no_partial=True) < 1.0


@pytest.mark.parametrize("bad", ["true", 1, 0.0])
def test_a_malformed_knob_fails_loudly(bad):
    _params_with(**{KNOB: bad})
    with pytest.raises(ValueError, match=KNOB):
        cmp_titles(_Rec([_Title("A")]), _Rec([_Title("A")]))


# --- the golden corpus -------------------------------------------------------

def _corpus_record_pairs():
    root = files("eidr_core") / "specs" / "golden_pairs"
    for p in sorted(root.iterdir(), key=lambda p: p.name):
        if not p.name.endswith(".json"):
            continue
        fx = json.loads(p.read_text(encoding="utf-8"))
        if fx.get("mode") == "recovery_pool":
            continue
        cands = ([fx["candidate"]] if (fx.get("mode") or "pair") == "pair"
                 else fx.get("candidates") or [])
        for c in cands:
            yield fx["id"], fx["submitted"], c


def _titled(d):
    ts = [_Title(t) if isinstance(t, str) else
          _Title(t["text"], t.get("lang"), t.get("title_class"), bool(t.get("system_generated")))
          for t in d.get("titles") or []]
    r = _Rec(ts, d.get("creation_type") or "Basic", d.get("release_date"),
             bool(d.get("date_estimated")))
    if d.get("provenance"):
        r.eidr_provenance = dict(d["provenance"])
    return r


def test_the_golden_corpus_is_unchanged_with_the_knob_absent_or_false(monkeypatch):
    """Absent, title_similarity is never even passed the flag (the call is
    the call before the knob existed); absent and false give identical
    results on every record pair in the corpus."""
    passed = []
    real = ec.title_similarity

    def spy(*a, **k):
        passed.append("stopword_overlap_no_partial" in k)
        return real(*a, **k)

    monkeypatch.setattr(ec, "title_similarity", spy)
    pairs = [(fid, _titled(s), _titled(c)) for fid, s, c in _corpus_record_pairs()]
    assert len(pairs) > 50
    for fid, a, b in pairs:
        _params_with()
        absent = cmp_titles(a, b)
        _params_with(**{KNOB: False})
        off = cmp_titles(a, b)
        assert (absent.quality, absent.detail, absent.meta) == (
            off.quality, off.detail, off.meta), fid
    assert passed and not any(passed)
