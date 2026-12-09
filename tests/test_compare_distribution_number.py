"""Distribution Numbers as alphanumeric strings (compare-spec 2.31.0).

Operator, 2026-12-08: "Distribution numbers are alphanumeric strings, not
just integers. If the distribution number has a separator character ("/" or
"-"), they are a match if the sub-numbers all match, regardless of which order
the sub-numbers are on either side of the separator."

A wrong answer here is SILENT: a number scored 0.0 that is the same number
holds a true Episode match at Review (BMR-Review's 16k drift guard found five
such rows, all case or separator: '16a'/'16A', '6a'/'6A', '24a'/'24A',
'1-2'/'1/2'), and a number scored 1.0 that is not the same number lifts a
sibling Episode. So the cases BMR-Review measured are pinned here, and the
two code paths that read a number -- the direct comparison and the episodic
cross-match through ``_epnums`` -- are tested against each other and against
``same_number``, the rule BMR-Review's discard rules call.
"""
from __future__ import annotations

import itertools
from types import SimpleNamespace

import pytest

pytest.importorskip("rapidfuzz")

from eidr_core.compare import (  # noqa: E402
    _epnums,
    cmp_distribution_number,
    number_parts,
    same_number,
)


def _ep(dn=None, *, house=None, alt=(), release_date=None):
    return SimpleNamespace(distribution_number=dn, house_sequence=house,
                           alt_numbers=list(alt), release_date=release_date,
                           creation_type="Episode")


# BMR-Review's measured rows (drift guard, 2026-12-08) and the operator's own
# examples. Each scored 0.0 before 2.31.0.
SAME = [
    ("16a", "16A"),
    ("6a", "6A"),
    ("24a", "24A"),
    ("1-2", "1/2"),
    ("101/102", "102/101"),
    ("101/102", "102 / 101"),
    ("101/102", "101-102"),
    ("005", "5"),
    (" 7 ", "7"),
    ("0", "00"),
    ("016A", "16a"),
]
DIFFERENT = [
    ("101/102", "101"),      # a different SET of sub-numbers, never a subset match
    ("101", "101/102"),
    ("1/2", "1/2/3"),
    ("A", "B"),
    ("3", "1/7"),
    ("10", "1-0"),           # ('10',) against ('0', '1')
]


@pytest.mark.parametrize(("a", "b"), SAME)
def test_the_same_number_written_another_way_scores_full(a, b):
    r = cmp_distribution_number(_ep(a), _ep(b))
    assert (r.quality, r.detail) == (1.0, "number match")
    assert same_number(a, b) and same_number(b, a)


@pytest.mark.parametrize(("a", "b"), DIFFERENT)
def test_a_different_number_is_a_mismatch(a, b):
    r = cmp_distribution_number(_ep(a), _ep(b))
    assert r.quality == 0.0
    assert r.detail == f"distribution number mismatch ({a} != {b})"
    assert not same_number(a, b)


@pytest.mark.parametrize("empty", [None, "", "   ", "/", "-", " / "])
def test_a_number_with_no_part_is_absent(empty):
    # A bare separator has no sub-number: no evidence, so absent rather than
    # a mismatch (before 2.31.0 '/' against '5' scored 0.0, '-' against '-'
    # 1.0). Two empty numbers never match.
    assert cmp_distribution_number(_ep(empty), _ep("5")).quality is None
    assert cmp_distribution_number(_ep(empty), _ep(empty)).quality is None
    assert number_parts(empty) == ()
    assert not same_number(empty, empty)


def test_number_parts_examples():
    assert number_parts("101/102") == ("101", "102")
    assert number_parts("102 / 101") == ("101", "102")
    assert number_parts("1-2") == ("1", "2")
    assert number_parts("016A") == ("16a",)
    assert number_parts("5/") == ("5",)
    assert number_parts(7) == ("7",)


def test_cross_match_reads_numbers_the_same_way():
    # A house sequence or alternate number written another way still
    # cross-matches the other record's distribution number (half credit).
    r = cmp_distribution_number(_ep("10", house="16A"), _ep("16a"))
    assert (r.quality, r.detail) == (0.5, "episodic number cross-match (dist differs)")
    r = cmp_distribution_number(_ep("10", alt=[("2-1", "x")]), _ep("1/2"))
    assert r.quality == 0.5


def test_full_date_renumbering_credit_is_unchanged():
    r = cmp_distribution_number(_ep("3", release_date="2020-05-01"),
                                _ep("4", release_date="2020-05-01"))
    assert r.quality == 0.5
    assert "likely renumbering" in r.detail


# The two paths must agree (CLAUDE.md, testing conventions): over every pair
# of a grid of spellings, the direct comparison scores 1.0 exactly when
# same_number holds, and the cross-match finds a number in common exactly
# when same_number holds. A per-path test cannot catch one path drifting
# from the other; this comparison can.
_GRID = ["5", "05", " 5 ", "5a", "5A", "1/2", "2-1", "2 / 1", "1/2/3", "12",
         "1-2-3", "3/2/1", "0", "00", "a", "A", "/", "", None, "101/102", "101"]


def test_the_direct_comparison_and_the_cross_match_agree():
    for a, b in itertools.product(_GRID, repeat=2):
        same = same_number(a, b)
        q = cmp_distribution_number(_ep(a), _ep(b)).quality
        if number_parts(a) and number_parts(b):
            assert (q == 1.0) is same, (a, b, q)
        else:
            assert q is None, (a, b, q)
        # The cross-match path: a's number carried as the house sequence of
        # a record whose own distribution number matches nothing.
        shared = bool(_epnums(_ep("999999", house=a)) & _epnums(_ep(b)))
        assert shared is same, (a, b)
