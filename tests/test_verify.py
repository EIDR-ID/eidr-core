"""verify: the three silent wrong answers the 2026-10-02 dictionary audit found.

Why (0.68.0): each returned a plausible result instead of an error -- an
unknown ``mode`` ran the window rule, agreeing date fields got a
self-contradicting arbitration note, and a scalar runtime ``"90"`` became
two runtimes, 9 and 0. A DQ finding built on any of them looks like a real
one, which is the class of bug this repo's local tests exist for.
"""
from __future__ import annotations

from datetime import date

import pytest

from eidr_core.verify import (
    compare_release_date,
    compare_runtime,
    compare_year_arbitration,
    runtime_candidates,
)

FACTS = {"release_date": "2000-06-01"}


@pytest.mark.parametrize("mode", ["exactdate", "Window", "", "year_arbitration"])
def test_compare_release_date_refuses_an_unknown_mode(mode):
    with pytest.raises(ValueError, match="unknown mode"):
        compare_release_date(date(2000, 1, 1), 2000, FACTS, mode=mode)
    # Refused even when there is no fact to compare: a typo in a rule config
    # must not hide until the first record that has external data.
    with pytest.raises(ValueError, match="unknown mode"):
        compare_release_date(date(2000, 1, 1), 2000, {}, mode=mode)


@pytest.mark.parametrize("mode,want", [
    ("exact_date", "mismatch"), ("year", "match"), ("window", "mismatch"),
])
def test_compare_release_date_known_modes_unchanged(mode, want):
    assert compare_release_date(date(2000, 1, 1), 2000, FACTS, mode=mode)[0] == want


def test_year_arbitration_with_agreeing_fields_has_nothing_to_arbitrate():
    assert compare_year_arbitration(date(2000, 1, 1), 2000, FACTS) == (
        "insufficient", "release_date and release_year agree; nothing to arbitrate")


def test_year_arbitration_still_names_the_outlier():
    verdict, note = compare_year_arbitration(date(2000, 1, 1), 1999, FACTS)
    assert verdict == "mismatch" and "release_year (1999) is the outlier" in note


@pytest.mark.parametrize("facts,want", [
    ({"runtime_minutes": "90"}, [90.0]),           # was [9.0, 0.0]
    ({"runtime_minutes": 90}, [90.0]),             # was TypeError
    ({"runtime_minutes": 90.5, "episode_runtime_minutes": [22, "24"]}, [90.5, 22.0, 24.0]),
    ({"runtime_minutes": [100.0, 95]}, [100.0, 95.0]),
    ({"runtime_minutes": None, "episode_runtime_minutes": []}, []),
    ({}, []),
])
def test_runtime_candidates_reads_a_scalar_as_one_runtime(facts, want):
    assert runtime_candidates(facts) == want


def test_compare_runtime_on_a_string_runtime():
    assert compare_runtime(90.0, {"runtime_minutes": "90"})[0] == "match"


def _f(release_date, precision=None):
    facts = {"release_date": release_date}
    if precision is not None:
        facts["release_date_precision"] = precision
    return facts


# Window mode's precision branches (FCR core-BR-03, 2026-12-02): eidr-dq runs
# RELEASE_DATE_TOO_EARLY/TOO_LATE through them with Wikidata facts of day,
# month or year precision, and a wrong branch answers "match" or "mismatch"
# plausibly. Characterisation tests: each pins the full (verdict, note) for
# the current code. The tolerance_days=28 adjacent-month case is the one that
# catches a ">= 28" -> "> 28" change; the two-months-apart case catches an
# adjacency test widened beyond one month.
@pytest.mark.parametrize("reg_date,reg_year,facts,kw,want", [
    # (a) day precision: the tolerance is inclusive
    (date(2000, 1, 1), None, _f("2000-01-31"), {"tolerance_days": 30},
     ("match", "date 2000-01-31 vs 2000-01-01 (30d, match)")),
    (date(2000, 1, 1), None, _f("2000-02-01"), {"tolerance_days": 30},
     ("mismatch", "date 2000-02-01 vs 2000-01-01 (31d, mismatch)")),
    (date(2000, 1, 1), None, _f("2000-01-01", "day"), {},
     ("match", "date 2000-01-01 vs 2000-01-01 (0d, match)")),
    # (b) month precision
    (date(2000, 6, 30), None, _f("2000-06-01", "month"), {},
     ("match", "month 2000-06 vs 2000-06 (match)")),
    (date(2000, 5, 15), None, _f("2000-06-01", "month"), {"tolerance_days": 28},
     ("match", "month 2000-06 vs 2000-05 (match)")),
    (date(2000, 5, 15), None, _f("2000-06-01", "month"), {"tolerance_days": 30},
     ("match", "month 2000-06 vs 2000-05 (match)")),
    (date(2000, 5, 15), None, _f("2000-06-01", "month"), {"tolerance_days": 27},
     ("mismatch", "month 2000-06 vs 2000-05 (mismatch)")),
    (date(1999, 12, 31), None, _f("2000-01-01", "month"), {"tolerance_days": 28},
     ("match", "month 2000-01 vs 1999-12 (match)")),        # adjacent across a year
    (date(2000, 4, 15), None, _f("2000-06-01", "month"), {"tolerance_days": 30},
     ("mismatch", "month 2000-06 vs 2000-04 (mismatch)")),  # two months apart
    # (c) year precision with a full registry date: years only
    (date(2000, 12, 31), None, _f("2000-01-01", "year"), {},
     ("match", "year 2000 (match)")),
    (date(2001, 1, 1), None, _f("2000-01-01", "year"), {},
     ("mismatch", "year 2000 vs 2001 (mismatch)")),
    # (d) no full registry date: the year decides, whatever the precision
    (None, 2000, _f("2000-06-01"), {},
     ("match", "year 2000 (match)")),
    (None, 1999, _f("2000-06-01", "month"), {},
     ("mismatch", "year 2000 vs 1999 (mismatch)")),
    (None, None, _f("2000-06-01"), {},
     ("insufficient", "registry has no date")),
])
def test_window_mode_honours_the_external_precision(reg_date, reg_year, facts, kw, want):
    assert compare_release_date(reg_date, reg_year, facts, mode="window", **kw) == want


@pytest.mark.parametrize("precision", ["month", "year"])
def test_exact_date_mode_refuses_a_coarse_external_fact(precision):
    # (e) a month- or year-precision fact cannot answer a same-day question.
    assert compare_release_date(date(2000, 6, 1), 2000, _f("2000-06-01", precision),
                                mode="exact_date") == (
        "insufficient", f"external precision {precision}")
