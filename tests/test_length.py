"""eidr_core.length: Movie or Short by length, and the Movie estimate.

Every wrong answer here is silent: a work classed Short instead of Movie, or
registered with a guessed length, looks like any other row. So the line, the
table's edges and the refusals are pinned, and merge rule 15 is held against
``movie_or_short`` because the two must class the same length the same way.
"""

from __future__ import annotations

import pytest

from eidr_core import length as L
from eidr_core import merge

NEVER_SWITCHED = ["TV", "Web", "Supplemental", "Series", "Season", "", None]
NEVER_ESTIMATED = ["Short", "TV", "Web", "Supplemental", "Series", "Episode", "", None]


class TestMovieOrShort:
    @pytest.mark.parametrize(
        ("referent", "minutes", "expected"),
        [
            # The operator's line is inclusive: "45 minutes or longer".
            ("Movie", 45, "Movie"),
            ("Short", 45, "Movie"),
            ("Movie", 44, "Short"),
            ("Short", 44, "Short"),
            ("Movie", 44.9, "Short"),
            ("Short", 45.0, "Movie"),
            ("Movie", 1, "Short"),
            ("Short", 240, "Movie"),
        ],
    )
    def test_the_line_is_45_minutes_inclusive(self, referent, minutes, expected):
        assert L.movie_or_short(referent, minutes) == expected

    @pytest.mark.parametrize("referent", NEVER_SWITCHED)
    @pytest.mark.parametrize("minutes", [1, 44, 45, 300])
    def test_no_other_type_is_ever_switched(self, referent, minutes):
        assert L.movie_or_short(referent, minutes) == referent

    @pytest.mark.parametrize("minutes", [None, 0, -5, "", "90", True])
    @pytest.mark.parametrize("referent", ["Movie", "Short"])
    def test_without_a_positive_number_the_type_stays(self, referent, minutes):
        assert L.movie_or_short(referent, minutes) == referent


class TestEstimate:
    @pytest.mark.parametrize(
        ("year", "expected"),
        [
            (1850, 1), (1899, 1), (1900, 2), (1901, 4), (1902, 6), (1905, 6),
            (1906, 10), (1907, 10), (1908, 20), (1913, 20), (1914, 25),
            (1915, 25), (1916, 30), (1917, 30), (1918, 40), (1922, 40),
            (1923, 45), (1924, 45), (1925, 50), (1926, 90), (2026, 90),
            (None, 90),
        ],
    )  # fmt: skip
    def test_the_table_the_operator_kept(self, year, expected):
        assert L.estimate("Movie", year) == expected

    def test_every_year_of_the_table_is_a_key(self):
        # A gap would raise KeyError for that year instead of estimating.
        assert sorted(L.EARLY_YEARS) == list(range(1900, 1926))

    @pytest.mark.parametrize("referent", NEVER_ESTIMATED)
    @pytest.mark.parametrize("year", [1895, 1920, 1994, None])
    def test_only_a_movie_is_estimated(self, referent, year):
        assert L.estimate(referent, year) is None

    def test_the_consequence_of_the_two_rulings_together(self):
        """Through 1922 a Movie's estimate is under the line, so it is a Short,
        and a Short may not carry an estimate; from 1923 it stays a Movie."""
        for year in range(1880, 1930):
            minutes = L.estimate("Movie", year)
            referent = L.movie_or_short("Movie", minutes)
            reason = L.refusal(minutes, True, referent, ["en"], ["US"])
            if year <= 1922:
                assert referent == "Short" and reason is not None, year
            else:
                assert referent == "Movie" and reason is None, year


class TestRefusal:
    @pytest.mark.parametrize("missing", [None, ""])
    def test_no_length_is_refused_for_every_type(self, missing):
        for referent in ("Movie", "Short", "TV", None):
            assert "no length" in L.refusal(missing, False, referent, ["en"], ["US"])

    def test_a_stated_length_is_never_refused(self):
        assert L.refusal(90, False, "Movie", ["und"], ["XX"]) is None
        assert L.refusal(12, False, "Short", ["und"], ["XX"]) is None
        # A Series at 0 is a real answer, not a missing one.
        assert L.refusal(0, False, "Series", ["und"], ["XX"]) is None

    @pytest.mark.parametrize("referent", ["Short", "TV", "Web", "Supplemental", "Episode", None])
    def test_an_estimate_on_anything_but_a_movie_is_refused(self, referent):
        assert "only a Movie" in L.refusal(20, True, referent, ["en"], ["US"])

    def test_an_estimate_may_not_stand_beside_und_or_xx(self):
        assert L.refusal(90, True, "Movie", ["en"], ["US"]) is None
        assert "und or XX" in L.refusal(90, True, "Movie", ["und"], ["US"])
        assert "und or XX" in L.refusal(90, True, "Movie", ["en", "und"], ["US"])
        assert "und or XX" in L.refusal(90, True, "Movie", ["en"], ["XX"])
        assert L.refusal(90, True, "Movie", None, None) is None


class TestAddFlag:
    def test_added_once(self):
        once = L.add_flag("")
        assert once == "AL:Pro;" == L.PROVISIONAL_FLAG
        assert L.add_flag(once) == once
        assert L.add_flag(None) == once

    def test_joins_what_is_there_the_way_merge_writes_it(self):
        got = L.add_flag("RT:Adult;")
        assert got == "RT:Adult; AL:Pro;"
        assert L.add_flag(got) == got

    def test_the_flag_reads_back_as_provisional(self):
        # The writer and the readers must agree on the marker.
        assert merge._has_pro(L.add_flag("RD:Pro;"), "al")


class TestMergeRule15Agrees:
    """Two paths class a work by its length: a sheet builder calls
    ``movie_or_short`` for a new record, and merge rule 15 switches an
    existing record whose length a sheet changed. Compared directly, since a
    test of each alone cannot see them drift apart."""

    @pytest.mark.parametrize("referent", ["Movie", "Short", "TV", "Web", "Supplemental"])
    @pytest.mark.parametrize("minutes", [1, 30, 31, 40, 44, 45, 46, 90])
    def test_same_answer_for_the_same_length(self, referent, minutes):
        ctx = merge._Ctx(
            bod={"ReferentType": referent}, eom={}, s_bod={}, s_eom={}, f_bod=None,
            has_parent=False, opts=merge.MergeOptions(),
        )  # fmt: skip
        merge._referent_switch(ctx, f"PT{minutes}M")
        assert ctx.bod["ReferentType"] == L.movie_or_short(referent, minutes)
