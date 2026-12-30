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
So a TV programme is estimated too, but only when its kind is known
(``TV_ESTIMATES``), and nothing in ``refusal`` applies to a record that has a
parent.

Together:

1. ``movie_or_short``: a Movie or Short of 45 minutes or more is a Movie, a
   shorter one a Short. A stated length and an estimate are treated alike,
   and an estimate is never raised to reach 45. Every other Referent Type is
   left as it is.
2. ``estimate``: only a Movie may be estimated, from its release year. The
   caller marks the value with ``PROVISIONAL_FLAG`` (``add_flag``).
3. ``refusal``: a row that still has no length, an estimate on anything that
   is not a Movie, and an estimate on a record whose language is ``und`` AND
   whose country is ``XX`` may not be registered by a tool.
4. ``under_30_seconds``: a length under 30 seconds is kept, written in
   seconds as a timecode, on a Short, Supplemental or Web; on any other type
   it is not a usable length, and the caller treats the work as having none.

The order matters and is the caller's: estimate, then ``movie_or_short``,
then ``refusal``. A Movie of 1922 or earlier with no stated length estimates
under 45 minutes, becomes a Short at step 1, and is refused at step 3,
because a Short may not carry an estimate. That is the ruling's consequence,
not a fault.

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
    "ESTIMATED_REFERENTS",
    "MOVIE_DEFAULT_MINUTES",
    "MOVIE_MIN_MINUTES",
    "PROVISIONAL_FLAG",
    "SECONDS_LENGTH_BELOW",
    "SECONDS_LENGTH_REFERENTS",
    "TV_ESTIMATES",
    "add_flag",
    "estimate",
    "movie_or_short",
    "refusal",
    "seconds_timecode",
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

#: The Referent Types whose missing length may be estimated: a Movie
#: (operator, 2026-12-27) and, since 0.131.0, a non-episodic TV programme
#: whose kind is known (operator, 2026-12-29). Membership says an estimate
#: is ALLOWED on the type; ``estimate`` still returns ``None`` for a TV
#: programme of unknown kind.
ESTIMATED_REFERENTS: tuple[str, ...] = ("Movie", "TV")

#: The estimate in minutes for a non-episodic TV programme with no stated
#: length, by kind (operator, 2026-12-29: "comedy 30 minutes, drama 60
#: minutes, TV movie 90 minutes"). The keys are this module's words, not a
#: source's: each program maps its own data to one of them (IMDb's
#: ``tvMovie`` and Wikidata's "television film" to ``movie``; a genre of
#: Comedy or Drama to ``comedy`` or ``drama``) or to none. A kind that is
#: not here has no estimate: the ruling names three and says "if known".
TV_ESTIMATES: dict[str, int] = {"comedy": 30, "drama": 60, "movie": 90}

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
    referent: str | None, year: int | None, *, tv_kind: str | None = None
) -> int | None:
    """The estimated length in minutes for a root work with no stated length.

    ``None`` wherever no ruling gives a default, because a number there would
    let a caller register a guess nobody approved: any Referent Type outside
    ``ESTIMATED_REFERENTS``, and a TV programme whose ``tv_kind`` is not a key
    of ``TV_ESTIMATES``.

    For a Movie: 1 before 1900, the ``EARLY_YEARS`` value through 1925,
    ``MOVIE_DEFAULT_MINUTES`` after that or when ``year`` is ``None``;
    ``tv_kind`` is ignored. For a TV programme: ``TV_ESTIMATES[tv_kind]``
    (compared without regard to case), whatever the year; the year table is
    a film's and does not apply.

    This is for a record with no parent. An Episode, Season, Edit or
    Manifestation takes its length from the record above it and is never
    estimated here.

    The value is an estimate: mark the row with ``add_flag``, pass the value
    through ``movie_or_short`` (never raise it to reach 45; a TV programme
    comes back unchanged), then ask ``refusal``. Pure.
    """
    if referent == "TV":
        return TV_ESTIMATES.get((tv_kind or "").strip().lower())
    if referent not in ESTIMATED_REFERENTS:
        return None
    if year is None or year > _LAST_YEAR:
        return MOVIE_DEFAULT_MINUTES
    if year < _FIRST_YEAR:
        return 1
    return EARLY_YEARS[year]


def refusal(
    length: Any,
    provisional: bool,
    referent: str | None,
    languages: Iterable[str] | None,
    countries: Iterable[str] | None,
    *,
    has_parent: bool = False,
) -> str | None:
    """Why a row may not be registered for its length, or ``None``.

    Call it last, with the Referent Type AFTER ``movie_or_short``: a Movie
    whose estimate fell under 45 minutes is a Short by then, and is refused
    here as an estimate on a Short.

    ``length`` is the row's length as the caller holds it; only ``None`` and
    ``""`` count as missing, so a Series or Season submitted at 0 passes.
    ``provisional`` says the length is an estimate. ``languages`` and
    ``countries`` are the row's Original Language and Country of Origin
    codes, compared exactly (``und``, ``XX``).

    The three reasons, in the order checked: no length at all; an estimate on
    a type outside ``ESTIMATED_REFERENTS``; an estimate on a row that states
    BOTH ``und`` and ``XX`` (since 0.130.0; until then either one refused
    it). A stated length is never refused here, whatever stands beside it.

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
    if referent not in ESTIMATED_REFERENTS:
        return (
            f"estimated length on a {referent or 'work'}; "
            "only a Movie's or a TV programme's length is estimated"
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
