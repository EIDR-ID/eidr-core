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
NEVER_ESTIMATED = ["Short", "Web", "Supplemental", "Series", "Episode", "", None]


class TestShortEstimates:
    """Operator, 2027-01-01 (D198, D205), for the works of a caller that says so."""

    @pytest.mark.parametrize("year,minutes", [
        (1888, 1), (1899, 1), (1900, 5), (1909, 5), (1910, 12), (1919, 12), (1920, 10),
        (2026, 10), (None, 10)])
    def test_by_year(self, year, minutes):
        assert L.estimate("Short", year, short_estimates=True) == minutes
        assert L.movie_or_short("Short", minutes) == "Short"
        assert L.refusal(minutes, True, "Short", ["fr"], ["FR"], short_estimates=True) is None

    def test_an_early_film_becomes_a_short_and_passes(self):
        for year in (1895, 1905, 1922):
            minutes = L.estimate("Movie", year, short_estimates=True)
            assert minutes == L.estimate("Movie", year)  # the film table, as before
            assert L.movie_or_short("Movie", minutes) == "Short"
            assert L.refusal(minutes, True, "Short", ["fr"], ["FR"], short_estimates=True) is None

    def test_nothing_else_opens(self):
        for referent in ("Web", "Supplemental", "Episode", None):
            assert L.estimate(referent, 1950, short_estimates=True) is None
            assert L.refusal(20, True, referent, ["fr"], ["FR"], short_estimates=True)
        assert L.refusal(20, True, "Short", ["und"], ["XX"], short_estimates=True)
        assert L.refusal(None, False, "Short", ["fr"], ["FR"], short_estimates=True)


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
    def test_no_estimate_outside_movie_and_tv(self, referent, year):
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

    @pytest.mark.parametrize("referent", ["Short", "Web", "Supplemental", "Episode", None])
    def test_an_estimate_on_any_other_type_is_refused(self, referent):
        assert "only a Movie's, a TV program's or a Series'" in L.refusal(
            20, True, referent, ["en"], ["US"]
        )

    def test_an_estimate_may_not_stand_beside_und_or_xx(self):
        assert L.refusal(90, True, "Movie", ["en"], ["US"]) is None
        # Operator, 2026-12-29: "You can use estimated durations unless BOTH
        # country = XX and original language = und." Until 0.130.0 either one
        # refused the row.
        assert L.refusal(90, True, "Movie", ["und"], ["US"]) is None
        assert L.refusal(90, True, "Movie", ["en"], ["XX"]) is None
        assert "und and XX" in L.refusal(90, True, "Movie", ["und"], ["XX"])
        assert "und and XX" in L.refusal(90, True, "Movie", ["en", "und"], ["US", "XX"])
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


class TestUnder30Seconds:
    """Operator, 2026-12-29 (D173): never round to zero; a Short, Supplemental
    or Web under 30 seconds keeps its length in seconds as a timecode; on any
    other type the value is not used."""

    @pytest.mark.parametrize(
        ("seconds", "expected"),
        [
            (21.36, "00:00:21.36"),
            (9, "00:00:09"),
            (9.42, "00:00:09.42"),
            (18.125, "00:00:18.125"),
            (0.5, "00:00:00.5"),
            (29.9996, "00:00:30"),
            (75.04, "00:01:15.04"),
            (3661, "01:01:01"),
        ],
    )
    def test_timecode_keeps_only_the_decimals_it_needs(self, seconds, expected):
        assert L.seconds_timecode(seconds) == expected

    @pytest.mark.parametrize("bad", [0, -1, 0.0001, True, None, "21"])
    def test_zero_is_never_a_length(self, bad):
        with pytest.raises(ValueError):
            L.seconds_timecode(bad)

    def test_the_timecode_reads_back_as_the_same_length(self):
        # The sheet reader and this writer must agree, or a length written
        # here would be registered as another one.
        from eidr_core.normalize import parse_minutes

        for seconds in (21.36, 9, 0.5, 18.125):
            back = parse_minutes(L.seconds_timecode(seconds))
            assert back == pytest.approx(seconds / 60, abs=6e-4)

    @pytest.mark.parametrize("referent", ["Short", "Supplemental", "Web"])
    def test_kept_on_the_three_types_that_can_run_seconds(self, referent):
        assert L.under_30_seconds(referent, 21.36) == "00:00:21.36"

    @pytest.mark.parametrize("referent", ["Movie", "TV", "Series", "Season", "", None])
    def test_not_used_on_any_other_type(self, referent):
        assert L.under_30_seconds(referent, 21.36) is None

    @pytest.mark.parametrize("seconds", [30, 31, 5400, 0, -3])
    def test_answers_only_the_case_it_is_named_for(self, seconds):
        with pytest.raises(ValueError):
            L.under_30_seconds("Short", seconds)


class TestTvEstimate:
    """Operator, 2026-12-30: a TV special 60 minutes whatever its genre, a TV
    movie 90, no estimate for any other standalone TV program."""

    @pytest.mark.parametrize(
        ("kind", "expected"),
        [("movie", 90), ("special", 60), ("Special", 60), (" MOVIE ", 90)],
    )
    def test_the_two_standalone_kinds(self, kind, expected):
        assert L.estimate("TV", 1994, tv_kind=kind) == expected

    @pytest.mark.parametrize("kind", [None, "", "documentary", "news", "tv movie", "video"])
    def test_an_unknown_kind_has_no_estimate(self, kind):
        assert L.estimate("TV", 1994, tv_kind=kind) is None

    @pytest.mark.parametrize("kind", ["comedy", "drama", "Comedy"])
    def test_an_episodes_value_is_never_a_standalone_programs(self, kind):
        # 0.131.0 returned 30 and 60 here. He said those are what Episodes
        # run; a caller still passing the old key must get nothing, not 30.
        assert L.estimate("TV", 1994, tv_kind=kind) is None

    def test_the_two_tables_share_no_key(self):
        # The comparison is the guard: a key in both would let one call
        # return a standalone value and the other an Episode's for one word.
        assert not set(L.TV_ESTIMATES) & set(L.EPISODE_ESTIMATES)

    @pytest.mark.parametrize("year", [1895, 1910, 1922, 1950, None])
    def test_the_year_table_is_a_films_and_never_a_tv_programs(self, year):
        assert L.estimate("TV", year, tv_kind="movie") == 90

    def test_a_movie_ignores_the_tv_kind(self):
        assert L.estimate("Movie", 1994, tv_kind="special") == 90
        assert L.estimate("Movie", 1910, tv_kind="movie") == 20

    @pytest.mark.parametrize("referent", ["Short", "Web", "Supplemental", "Series", "Episode"])
    def test_the_kind_gives_no_other_type_an_estimate(self, referent):
        assert L.estimate(referent, 1994, tv_kind="movie") is None

    def test_a_tv_estimate_goes_through_the_whole_chain(self):
        minutes = L.estimate("TV", 2001, tv_kind="special")
        referent = L.movie_or_short("TV", minutes)
        assert (referent, minutes) == ("TV", 60)
        assert L.refusal(minutes, True, referent, ["en"], ["US"]) is None
        assert "und and XX" in L.refusal(minutes, True, referent, ["und"], ["XX"])


class TestEpisodeEstimate:
    """Operator, 2026-12-30: "Episodes tend to be 30 mintues for comedies and
    60 minutes for dramas." """

    @pytest.mark.parametrize(
        ("genre", "expected"),
        [("comedy", 30), ("drama", 60), ("Comedy", 30), (" DRAMA ", 60)],
    )
    def test_the_two_genres_he_named(self, genre, expected):
        assert L.episode_estimate(genre) == expected

    @pytest.mark.parametrize("genre", [None, "", "documentary", "movie", "special", "comedy drama"])
    def test_any_other_genre_has_none(self, genre):
        assert L.episode_estimate(genre) is None

    def test_the_values_are_slots_already(self):
        for minutes in L.EPISODE_ESTIMATES.values():
            assert L.series_slot(minutes) == minutes


class TestSeriesSlot:
    """Operator, 2026-12-30: "round estimated series durations to 30, 60, 90,
    120 (typical TV timeslots)"."""

    @pytest.mark.parametrize(
        ("minutes", "expected"),
        [
            (23, 30), (22.1, 30), (30, 30), (44, 30), (44.9, 30),
            (45, 60), (46, 60), (60, 60), (74, 60), (75, 90), (90, 90),
            (104, 90), (105, 120), (120, 120), (121, 120), (600, 120),
        ],
    )  # fmt: skip
    def test_the_nearest_slot_and_a_tie_goes_up(self, minutes, expected):
        assert L.series_slot(minutes) == expected

    @pytest.mark.parametrize(
        ("minutes", "expected"),
        [(0.2, 1), (1, 1), (2, 2), (2.5, 3), (5, 5), (10, 10), (11.4, 11), (21.5, 22), (22, 22)],
    )
    def test_a_short_series_keeps_its_average_in_whole_minutes(self, minutes, expected):
        # Operator, 2026-12-31 (D184): 22 minutes or less is kept as it is;
        # the slots apply from 23 up. Never 0: zero is not a length.
        assert L.series_slot(minutes) == expected

    def test_the_line_between_kept_and_slotted(self):
        assert L.SERIES_UNROUNDED_MAX == 22
        assert (L.series_slot(22), L.series_slot(22.01), L.series_slot(23)) == (22, 30, 30)

    @pytest.mark.parametrize("bad", [0, -5, None, "", "45", True])
    def test_no_slot_for_no_length(self, bad):
        with pytest.raises(ValueError):
            L.series_slot(bad)


class TestASeriesMayCarryAnEstimate:
    """D176 (c) and 2026-12-30: a provisional value on the Series, which its
    Episodes inherit. 0.131.0 refused it."""

    def test_a_provisional_series_length_passes(self):
        assert L.refusal(30, True, "Series", ["en"], ["US"]) is None

    def test_the_und_xx_rule_applies_to_it_as_to_any_root_record(self):
        assert "und and XX" in L.refusal(30, True, "Series", ["und"], ["XX"])

    def test_estimate_itself_never_invents_a_series_value(self):
        assert L.estimate("Series", 2001) is None
        assert L.estimate("Series", 2001, tv_kind="movie") is None

    def test_an_episodes_own_estimate_passes_as_a_child(self):
        # The Episode under a Series already registered without a length.
        assert L.refusal(30, True, "Episode", ["en"], ["US"], has_parent=True) is None


class TestRefusalIsForRootRecords:
    """Operator, 2026-12-29: "The XX and und rule for estimates applies to root
    records. Child records can always adopt their parent record's duration." """

    @pytest.mark.parametrize("referent", ["Movie", "TV", "Short", "Episode", "Season", None])
    def test_a_child_is_never_refused(self, referent):
        for length, provisional in ((None, False), ("", False), (90, True), (22, True)):
            got = L.refusal(length, provisional, referent, ["und"], ["XX"], has_parent=True)
            assert got is None, (referent, length, provisional)

    def test_a_root_record_still_is(self):
        assert L.refusal(None, False, "Movie", ["en"], ["US"]) is not None
        assert L.refusal(90, True, "Movie", ["und"], ["XX"]) is not None
        assert L.refusal(20, True, "Short", ["en"], ["US"]) is not None
