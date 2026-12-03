"""Table tests for normalize surfaces whose wrong answer is silent.

FCR core-AR-13 (b), 2026-12-02: cmp_key, ascii_fold's ligature table,
norm_country's SU/SUHH crosswalk and parse_registrant_extra had no direct
local test. Each feeds a comparison key or a flag, so a regression returns a
plausible value instead of an error. The comparators built on them are
spec-driven and covered by the golden pairs; these pin only the primitives.
"""
from __future__ import annotations

import pytest

from eidr_core.normalize import ascii_fold, cmp_key, norm_country, parse_registrant_extra


@pytest.mark.parametrize("raw,expected", [
    ("", ""),
    ("The Matrix", "thematrix"),
    ("the_matrix", "thematrix"),            # underscores go with punctuation
    ("THE MATRIX!!", "thematrix"),
    ("Æon Flux: The_Movie!", "aeonfluxthemovie"),
    ("Ça va", "cava"),
    ("Straße", "strasse"),                  # casefold after the ß -> ss fold
    ("Ocean's 8", "oceans8"),
    ("東京 物語", "東京物語"),               # non-Latin letters are kept
])
def test_cmp_key(raw: str, expected: str) -> None:
    assert cmp_key(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("æ", "ae"), ("Æ", "AE"), ("œ", "oe"), ("Œ", "OE"), ("ø", "o"), ("Ø", "O"),
    ("ß", "ss"), ("þ", "th"), ("Þ", "Th"), ("ð", "d"), ("Ð", "D"), ("đ", "d"),
    ("Đ", "D"), ("ł", "l"), ("Ł", "L"), ("ŋ", "ng"), ("ı", "i"), ("İ", "I"),
    ("ĳ", "ij"), ("Ĳ", "IJ"), ("ﬁ", "fi"), ("ﬂ", "fl"), ("ﬀ", "ff"),
    ("ﬃ", "ffi"), ("ﬄ", "ffl"), ("ﬆ", "st"),
    ("Smørrebrød", "Smorrebrod"),
])
def test_ascii_fold_ligatures(raw: str, expected: str) -> None:
    assert ascii_fold(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("SU", "suhh"), ("su", "suhh"), (" su ", "suhh"),   # obsolete alpha-2 -> alpha-4
    ("SUHH", "suhh"), ("suhh", "suhh"),                  # already alpha-4
    ("CS", "cshh"), ("YU", "yucs"), ("DD", "ddde"),
    ("RU", "ru"), ("DE", "de"),                          # current codes untouched
    ("XX", ""), ("", ""),                                # wildcard / absent
])
def test_norm_country_crosswalk(raw: str, expected: str) -> None:
    assert norm_country(raw) == expected


def test_norm_country_su_and_suhh_compare_equal() -> None:
    assert norm_country("SU") == norm_country("SUHH")


@pytest.mark.parametrize("raw,expected", [
    (None, (False, False)),
    ("", (False, False)),
    ("AL:Pro", (True, False)),
    ("RD:Pro", (False, True)),
    ("al:pro rd:pro", (True, True)),
    ("AL:Pro;RD:Pro", (True, True)),
    ("AL:Exact", (False, False)),
    ("something else", (False, False)),
])
def test_parse_registrant_extra(raw: object, expected: tuple[bool, bool]) -> None:
    assert parse_registrant_extra(raw) == expected
