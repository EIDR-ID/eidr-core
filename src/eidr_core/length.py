"""Movie or Short by length, and the estimate for a Movie with no length.

Extracted from eidr-imdb (``mapping.movie_or_short``, ``length.estimate``,
``length.refusal``, ``length.add_flag`` at its commit ``45ac688``) when
eidr-wikidata and BMR-Intake turned out to draw the same line in other
places: one at ``<= 45``, one at 40 minutes. A rule the operator gives once
must have one implementation, or the programs that build registration sheets
class the same work differently.

The rule is the operator's, in two rulings given in the eidr-imdb session.

2026-12-27: *"The 90-minute rule applies to movies. Episodes, shorts, and TV
programs are excluded. (We can develop other duration defaults for those.)
It's OK to use und for original language and XX for country of origin, but do
not use them in combination with an estimated duration."*

2026-12-28: *"keep the table. Anything 45 minutes or longer can be classed
Movie (unless it's believed to be TV or home video, when it's TV). Anything
less than 45 minutes will be Short (unless it's TV/home video, supplemental,
or Web)."* "The table" is the estimate by release year below.

2026-12-29 (work-list D173): *"Never round to zero. ... Short, Supplemental,
and Web durations on Abstraction records less than 30 seconds should be
rendered as seconds using timecode format: 00:00:00.000, where seconds can
have up to 3 decimals of precision, if needed (to account for lengths
accurate to the frame). ... You can use estimated durations unless BOTH
country = XX and original language = und. A human operator may choose to go
ahead and use estimated durations in these cases, but the automated tools
should not."* This narrows the 12-27 refusal: an estimate is refused only
beside ``und`` AND ``XX`` together, no longer beside either one.

2026-12-29 (work-list D176): *"A non-episodic TV record would have its own
estimate based on genre (if known) -- comedy 30 minutes, drama 60 minutes, TV
movie 90 minutes. An episodic record should inherit from its ancestors, if
possible. ... NOTE: The XX and und rule for estimates applies to root
records. Child records can always adopt their parent record's duration."*
So a TV program is estimated too, but only when its kind is known
(``TV_ESTIMATES``), and nothing in ``refusal`` applies to a record that has a
parent.

2026-12-30, refining that answer: *"Standalone TV shows (such as comedy
specials) will have their own default durations. Episodes tend to be 30
mintues for comedies and 60 minutes for dramas. (There are exceptions, which
is why these have to be flagged in registrant extra.)"* Asked what the
standalone defaults are, he chose: a TV special 60 minutes whatever its
genre, a TV movie 90, and no estimate for home video or any other standalone
show. Asked where the Episode value is written, he chose: on the Series when
the Series is registered in the same set and has no length of its own, and
on the Episode itself, marked, only when its Series is already in the
registry without a usable length. The same day, allowing a Series' length to
be estimated from an average (TVmaze's, or one worked out from episode
runtimes): *"round estimated series durations to 30, 60, 90, 120 (typical TV
timeslots)"*.

So since 0.132.0 the genre values are no longer a standalone TV program's
(``TV_ESTIMATES`` holds ``movie`` and ``special``); they are
``EPISODE_ESTIMATES``, read through ``episode_estimate``; ``series_slot``
does the rounding; and a Series may carry an estimate.

2026-12-31 (work-list D184), on series whose episodes run about 22 minutes or
less: such an average is kept as it is, in whole minutes, still marked; the
slots apply from 23 minutes up. And a length the source itself states for
the series (TVmaze's ``runtime``) is a stated length: not rounded, not
marked, and used before any average.

2027-01-01 (work-list D198, questions 4 and 10, asked by eidr-wikidata about
new works from Wikidata: *"Yes to all"*): a Short with no stated length is
estimated at 1 minute before 1900, 5 before 1910, 12 before 1920 and 20 after
that (``SHORT_ESTIMATES``; the 20 became 10 the same day, below), and a film
before 1923 with no stated length is registered as a Short with its value from
the film table. Both are marked.
The questions named no other source, so a caller has to say that the ruling
covers its works: ``short_estimates=True`` on ``estimate`` and ``refusal``.
Without it nothing changes.

2027-01-01, later (work-list D205: *"Yes to the IMDb films and the Shorts
lengths"*), on eidr-imdb's comparison with the lengths its Shorts state: the
values before 1920 fit (medians 1, 4 and 11), and from 1920 on, or with no
year, a Short is estimated at 10 minutes instead of 20 (medians 10 to 13). It
covers new works from Wikidata and from IMDb. An IMDb FILM before 1923 with no
stated length stays out: IMDb calls it a film, and its films of those years
that state a length run 50 to 60 minutes. So a caller for IMDb passes
``short_estimates=True`` for the titles IMDb itself calls shorts, and not for
its films.

2027-01-01 (given to eidr-metadata-sources, OD-105a), on when the marker goes
on: *"When a source provides a direct value, do not mark it, even if it's a
timeslot duration. When a value has been estimated or defaulted based on other
rules, mark it as provisional. In rare cases, a source itself may mark a value
as estimated/provisional, in which case so will we. We must also do this when
converting from durations given in feet, meters, or reels to minutes"*. No
function here converts feet, meters or reels; a caller that does marks the
result with ``add_flag``.

Together:

1. ``movie_or_short``: a Movie or Short of 45 minutes or more is a Movie, a
   shorter one a Short. A stated length and an estimate are treated alike,
   and an estimate is never raised to reach 45. Every other Referent Type is
   left as it is.
2. ``estimate``: a Movie is estimated from its release year, a standalone
   TV program from its kind when that is known. The caller marks the value
   with ``PROVISIONAL_FLAG`` (``add_flag``).
3. ``refusal``: a root row that still has no length, an estimate on a type
   outside ``ESTIMATED_REFERENTS``, and an estimate on a record whose
   language is ``und`` AND whose country is ``XX`` may not be registered by
   a tool.
4. ``under_30_seconds``: a length under 30 seconds is kept, written in
   seconds as a timecode, on a Short, Supplemental or Web; on any other type
   it is not a usable length, and the caller treats the work as having none.
5. ``episode_estimate`` and ``series_slot``: what an Episode of a known genre
   tends to run, and the timeslot an averaged Series length is rounded to.
   The caller decides where the value is written (the Series, or the Episode
   under a Series it cannot change) and in what order the sources are tried:
   the Episode's own length, its Series' length, an average for the series,
   and the genre value last.

The order matters and is the caller's: estimate, then ``movie_or_short``,
then ``refusal``. A Movie of 1922 or earlier with no stated length estimates
under 45 minutes, becomes a Short at step 1, and is refused at step 3,
because a Short may carry an estimate only with ``short_estimates=True``. That
is the rulings' consequence, not a fault.

Which source type counts as "TV or home video" is each program's own mapping
(IMDb's ``tvMovie``, Wikidata's classes); this module only sees the EIDR
Referent Type the program arrived at.

``eidr_core.merge`` rule 15 applies the same line to a record whose length a
sheet changed. It keeps its own 45 (``merge`` is vendored with a closed
module list), and ``tests/test_length.py`` holds the two paths against each
other.

Stdlib only.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

__all__ = [
    "EARLY_YEARS",
    "EPISODE_ESTIMATES",
    "ESTIMATED_REFERENTS",
    "MOVIE_DEFAULT_MINUTES",
    "MOVIE_MIN_MINUTES",
    "PROVISIONAL_FLAG",
    "SECONDS_LENGTH_BELOW",
    "SECONDS_LENGTH_REFERENTS",
    "SERIES_SLOTS",
    "SERIES_UNROUNDED_MAX",
    "SHORT_DEFAULT_MINUTES",
    "SHORT_ESTIMATES",
    "TV_ESTIMATES",
    "add_flag",
    "episode_estimate",
    "estimate",
    "movie_or_short",
    "refusal",
    "seconds_timecode",
    "series_slot",
    "under_30_seconds",
]

#: The length, in minutes, from which a work is a Movie and not a Short
#: (operator, 2026-12-28). Inclusive: exactly 45 minutes is a Movie.
MOVIE_MIN_MINUTES = 45

#: The Registrant Extra marker for an estimated length ("Approximate Length:
#: Provisional"). ``normalize.parse_registrant_extra`` and merge rules 4-6
#: and 15 read it.
PROVISIONAL_FLAG = "AL:Pro;"

#: Below this many seconds a length is written in seconds, never rounded to
#: whole minutes: rounding would give 0, which the registry refuses and which
#: is not the work's length (operator, 2026-12-29).
SECONDS_LENGTH_BELOW = 30

#: The Referent Types on which a length under ``SECONDS_LENGTH_BELOW`` is
#: believed and kept. On any other type so short a length is far more likely
#: a unit mistake at the source (minutes typed as seconds) than a real one.
SECONDS_LENGTH_REFERENTS: tuple[str, ...] = ("Short", "Supplemental", "Web")

#: The Referent Types of a root record that may carry an estimated length:
#: a Movie (operator, 2026-12-27), a standalone TV program whose kind is
#: known (2026-12-29) and, since 0.132.0, a Series, whose estimate is an
#: average or a genre value its Episodes inherit (2026-12-29, 2026-12-30).
#: Membership says an estimate is ALLOWED on the type, and ``refusal`` reads
#: it for that. It does not say ``estimate`` returns one: a TV program of
#: unknown kind and every Series get ``None`` there, because a Series' value
#: comes from the caller's data, never from a table. A Short is not here: it
#: may carry one only for a caller that passes ``short_estimates=True``.
ESTIMATED_REFERENTS: tuple[str, ...] = ("Movie", "TV", "Series")

#: The estimate in minutes for a standalone (non-episodic) TV program with
#: no stated length, by kind (operator, 2026-12-30): a TV movie 90, a TV
#: special 60 whatever its genre. The keys are this module's words, not a
#: source's: each program maps its own data to one of them (IMDb's
#: ``tvMovie`` and Wikidata's "television film" to ``movie``; IMDb's
#: ``tvSpecial`` to ``special``) or to none. Home video and every other kind
#: have no estimate. Until 0.132.0 this table also held ``comedy`` and
#: ``drama``; those are what Episodes run, and moved to
#: ``EPISODE_ESTIMATES``.
TV_ESTIMATES: dict[str, int] = {"movie": 90, "special": 60}

#: What an Episode tends to run, in minutes, by genre (operator, 2026-12-30:
#: "Episodes tend to be 30 mintues for comedies and 60 minutes for dramas").
#: Kept apart from ``TV_ESTIMATES`` so that a standalone show can never be
#: given an Episode's value by passing the wrong key, which is the confusion
#: 0.131.0 had built in.
EPISODE_ESTIMATES: dict[str, int] = {"comedy": 30, "drama": 60}

#: The lengths an ESTIMATED Series length is rounded to (operator,
#: 2026-12-30: "typical TV timeslots"). A stated Series length is never
#: rounded.
SERIES_SLOTS: tuple[int, ...] = (30, 60, 90, 120)

#: The longest average, in minutes, that ``series_slot`` leaves as it is
#: (operator, 2026-12-31, D184). The slots apply above it. 22 is where a
#: half-hour program's episodes end: a 22-minute average is a short series,
#: a 23-minute one is on its way to the 30-minute slot.
SERIES_UNROUNDED_MAX = 22

#: The estimate for a Movie released after the table's last year, or with no
#: known release year.
MOVIE_DEFAULT_MINUTES = 90

#: Estimated minutes by release year for the years before features settled
#: at their modern length (IMDb Mapping Rules v0.04, kept by the operator on
#: 2026-12-28). A year before the first key estimates at 1 minute; a year
#: after the last at ``MOVIE_DEFAULT_MINUTES``. Every year in between is a
#: key, so a lookup never falls through.
EARLY_YEARS: dict[int, int] = {
    1900: 2,
    1901: 4,
    1902: 6,
    1903: 6,
    1904: 6,
    1905: 6,
    1906: 10,
    1907: 10,
    1908: 20,
    1909: 20,
    1910: 20,
    1911: 20,
    1912: 20,
    1913: 20,
    1914: 25,
    1915: 25,
    1916: 30,
    1917: 30,
    1918: 40,
    1919: 40,
    1920: 40,
    1921: 40,
    1922: 40,
    1923: 45,
    1924: 45,
    1925: 50,
}

#: The estimate for a Short with no stated length, as (released before this
#: year, minutes), in order (operator, 2027-01-01, D198). Only for a caller
#: that passes ``short_estimates=True``.
SHORT_ESTIMATES: tuple[tuple[int, int], ...] = ((1900, 1), (1910, 5), (1920, 12))

#: The same for a Short released later, or with no known release year.
SHORT_DEFAULT_MINUTES = 10

_FIRST_YEAR = min(EARLY_YEARS)
_LAST_YEAR = max(EARLY_YEARS)


def _is_minutes(value: Any) -> bool:
    # bool is an int in Python; True must not read as a one-minute film.
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def movie_or_short(referent: str | None, minutes: Any) -> str | None:
    """Movie or Short by length; every other Referent Type as it is.

    ``minutes`` is a number of minutes, stated or estimated. A Movie or Short
    of ``MOVIE_MIN_MINUTES`` or more comes back "Movie", a shorter one
    "Short". TV, Web, Supplemental, Series and any other value, ``None``
    included, are returned unchanged: the ruling never switches them. So is
    a Movie or Short whose ``minutes`` is not a positive number (``None``,
    0, text), because with no length there is nothing to decide by. Pure.
    """
    if referent not in ("Movie", "Short") or not _is_minutes(minutes):
        return referent
    return "Movie" if minutes >= MOVIE_MIN_MINUTES else "Short"


def estimate(
    referent: str | None,
    year: int | None,
    *,
    tv_kind: str | None = None,
    short_estimates: bool = False,
) -> int | None:
    """The estimated length in minutes for a root work with no stated length.

    ``None`` wherever no ruling gives a default, because a number there would
    let a caller register a guess nobody approved: every Referent Type but
    Movie and TV (a Series included, although it may CARRY an estimate: see
    ``ESTIMATED_REFERENTS``), and a TV program whose ``tv_kind`` is not a
    key of ``TV_ESTIMATES``. A Short has one only with
    ``short_estimates=True``, which says that the ruling of 2027-01-01 covers
    the caller's works: ``SHORT_ESTIMATES`` by release year, then
    ``SHORT_DEFAULT_MINUTES``, also when ``year`` is ``None``.

    For a Movie: 1 before 1900, the ``EARLY_YEARS`` value through 1925,
    ``MOVIE_DEFAULT_MINUTES`` after that or when ``year`` is ``None``;
    ``tv_kind`` is ignored. For a TV program: ``TV_ESTIMATES[tv_kind]``
    (compared without regard to case), whatever the year; the year table is
    a film's and does not apply. Since 0.132.0 ``comedy`` and ``drama`` are
    not kinds of a standalone program and give ``None``.

    This is for a record with no parent. An Episode, Season, Edit or
    Manifestation takes its length from the record above it; for an Episode
    with nothing to inherit see ``episode_estimate``.

    The value is an estimate: mark the row with ``add_flag``, pass the value
    through ``movie_or_short`` (never raise it to reach 45; a TV program
    comes back unchanged), then ask ``refusal``. Pure.
    """
    if referent == "TV":
        return TV_ESTIMATES.get((tv_kind or "").strip().lower())
    if referent == "Short" and short_estimates:
        if year is not None:
            for before, minutes in SHORT_ESTIMATES:
                if year < before:
                    return minutes
        return SHORT_DEFAULT_MINUTES
    if referent != "Movie":
        return None
    if year is None or year > _LAST_YEAR:
        return MOVIE_DEFAULT_MINUTES
    if year < _FIRST_YEAR:
        return 1
    return EARLY_YEARS[year]


def episode_estimate(genre: str | None) -> int | None:
    """What an Episode of this genre tends to run, in minutes, or ``None``.

    ``EPISODE_ESTIMATES[genre]``, compared without regard to case; ``None``
    for any other genre, ``None`` or ``""``. Mapping a source's genres to
    ``comedy`` or ``drama`` is the caller's, and so is the case of a series
    that is both or neither (no value: the ruling names two genres).

    Where the value is written is the operator's ruling of 2026-12-30 and
    the caller's to carry out: on the Series, when the Series is registered
    in the same set and has no length of its own, so that its Episodes
    inherit it; on the Episode itself only when its Series is already in the
    registry without a usable length, since a registration cannot change
    that record. Either way the row is marked with ``add_flag``, and the
    value is the LAST resort: the Episode's own length, its Series' length
    and an average for the series (``series_slot``) all come first.

    The values are already ``SERIES_SLOTS`` members, so they need no
    rounding. Pure.
    """
    return EPISODE_ESTIMATES.get((genre or "").strip().lower())


def series_slot(minutes: float) -> int:
    """An estimated Series length: kept when short, else rounded to a typical
    TV timeslot.

    An average of ``SERIES_UNROUNDED_MAX`` (22) minutes or less comes back as
    it is, in whole minutes and never under 1 (operator, 2026-12-31, D184:
    of the 81,215 series eidr-tvmaze would register, 10,368 average 22
    minutes or less, most often 10, 2 and 5, and a slot of 30 would be far
    from the truth for them). A longer one goes to the nearest of
    ``SERIES_SLOTS``; a value exactly between two slots goes to the longer
    (45 gives 60, 75 gives 90), which is this module's reading, and anything
    over 120 gives 120.

    For an average only: TVmaze's average runtime, a mean or median of
    episode runtimes, a searched average. The result is an estimate either
    way, so the Series row is marked with ``add_flag``. A length a source
    STATES for the Series (TVmaze's ``runtime`` field, by the same ruling)
    is not passed through here.

    ``ValueError`` for a value that is not a positive number: there is no
    slot for "no length", and a caller that has none must not get one. Pure.
    """
    if not _is_minutes(minutes):
        raise ValueError(f"an average must be a positive number of minutes, not {minutes!r}")
    if minutes <= SERIES_UNROUNDED_MAX:
        # Half goes up (int(x + 0.5)), unlike round()'s banker's rounding, so
        # 2.5 is 3 on every run; and never 0, which is not a length.
        return max(1, int(minutes + 0.5))
    # Ties go up: min() keeps the first of equals, so offer the longer first.
    return min(reversed(SERIES_SLOTS), key=lambda slot: abs(slot - minutes))


def refusal(
    length: Any,
    provisional: bool,
    referent: str | None,
    languages: Iterable[str] | None,
    countries: Iterable[str] | None,
    *,
    has_parent: bool = False,
    short_estimates: bool = False,
) -> str | None:
    """Why a row may not be registered for its length, or ``None``.

    Call it last, with the Referent Type AFTER ``movie_or_short``: a Movie
    whose estimate fell under 45 minutes is a Short by then, and is refused
    here as an estimate on a Short unless ``short_estimates`` is true. Pass
    ``True`` only for works the ruling of 2027-01-01 covers (see the module
    docstring), and then to ``estimate`` as well.

    ``length`` is the row's length as the caller holds it; only ``None`` and
    ``""`` count as missing, so a Series or Season submitted at 0 passes.
    ``provisional`` says the length is an estimate. ``languages`` and
    ``countries`` are the row's Original Language and Country of Origin
    codes, compared exactly (``und``, ``XX``).

    The three reasons, in the order checked: no length at all; an estimate on
    a type outside ``ESTIMATED_REFERENTS``; an estimate on a row that states
    BOTH ``und`` and ``XX`` (since 0.130.0; until then either one refused
    it). A stated length is never refused here, whatever stands beside it.

    A Series may carry an estimate since 0.132.0 (an average for the
    series, or the genre value its Episodes inherit), so a provisional
    length on a Series passes the second check and meets the third like any
    root record.

    ``has_parent`` (since 0.131.0): pass ``True`` for a record with a parent
    in the registry or in the same set. Such a record is never refused here:
    with no length of its own it inherits its parent's, a length copied from
    the parent may carry ``AL:Pro;``, and the ``und``/``XX`` rule is for root
    records only (operator, 2026-12-29: "Child records can always adopt their
    parent record's duration"). Whether the parent itself has a usable
    length is the parent row's own question.

    This is the rule for a tool. The operator may register such a row by
    hand; a program must not decide that for him. Pure.
    """
    if has_parent:
        return None
    if length is None or length == "":
        return "no length, and none could be estimated for this type"
    if not provisional:
        return None
    allowed = (*ESTIMATED_REFERENTS, "Short") if short_estimates else ESTIMATED_REFERENTS
    if referent not in allowed:
        return (
            f"estimated length on a {referent or 'work'}; "
            "only a Movie's, a TV program's or a Series' length is estimated"
        )
    if "und" in set(languages or ()) and "XX" in set(countries or ()):
        return "estimated length beside both und and XX"
    return None


def add_flag(extra: str | None, flag: str = PROVISIONAL_FLAG) -> str:
    """Append a Registrant Extra flag once, keeping what is already there.

    Registrant Extra accumulates markers (``RT:Adult;``, ``RD:Pro;``), so the
    flag joins them after one space; a second call changes nothing, which
    keeps a re-run from stacking duplicates. ``None`` reads as empty. Pure.
    """
    existing = (extra or "").strip()
    if flag in existing:
        return existing
    return f"{existing} {flag}" if existing else flag


def seconds_timecode(seconds: float) -> str:
    """A length in seconds as the sheet's timecode, ``HH:MM:SS`` with up to
    three decimals on the seconds.

    Decimals are written only when needed (21.36 gives ``00:00:21.36``, 9
    gives ``00:00:09``), so a length accurate to the frame keeps its
    precision and a whole number gains no false one. Rounded to the
    millisecond. ``ValueError`` for a value that is not positive: zero is
    never a length. Pure.
    """
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds <= 0:
        raise ValueError(f"a length must be a positive number of seconds, not {seconds!r}")
    millis = round(seconds * 1000)
    if millis <= 0:
        raise ValueError(f"{seconds!r} seconds is under a millisecond; not a length")
    whole, frac = divmod(millis, 1000)
    hours, rest = divmod(whole, 3600)
    minutes, secs = divmod(rest, 60)
    text = f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{text}.{frac:03d}".rstrip("0") if frac else text


def under_30_seconds(referent: str | None, seconds: float) -> str | None:
    """What to write for a stated length under ``SECONDS_LENGTH_BELOW``.

    The timecode (``seconds_timecode``) when the work is a Short, Supplemental
    or Web: such a work can really run a few seconds, and the value is kept
    exactly. ``None`` for every other Referent Type: there the value is not
    used, and the caller goes on as for a work with no stated length
    (``estimate``, then ``refusal``). It is never rounded to zero and never
    rounded up to a minute.

    ``ValueError`` when ``seconds`` is not positive or is 30 or more: the
    function answers only the case it is named for, so a caller cannot use
    it to drop a normal length by mistake. Pure.
    """
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds <= 0:
        raise ValueError(f"a length must be a positive number of seconds, not {seconds!r}")
    if seconds >= SECONDS_LENGTH_BELOW:
        raise ValueError(f"{seconds!r} seconds is not under {SECONDS_LENGTH_BELOW}")
    if referent in SECONDS_LENGTH_REFERENTS:
        return seconds_timecode(seconds)
    return None
