"""ascii_fold's fast paths must give exactly the original answer.

0.88.x (FCR core-AP-02) rewrote ascii_fold with a module-level
``str.translate`` table and two ``isascii()`` early returns. The rewrite is
only worth having if it changes nothing, and a wrong fold is SILENT: every
title, name and cmp_key built on it would shift and still look plausible.
Per CLAUDE.md's two-paths rule this compares the shipped function against
the original three-line body, kept here as the reference, rather than
pinning a handful of outputs.
"""
from __future__ import annotations

import unicodedata

import pytest

from eidr_core.normalize import _LIGATURES, ascii_fold


def _ascii_fold_reference(s: str) -> str:
    """The body of ascii_fold before 0.88.x, verbatim. Do not optimise it:
    it is the reference the shipped function is compared against."""
    if not s:
        return s
    s = "".join(_LIGATURES.get(ch, ch) for ch in s)
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


_ASCII = [
    "",
    " ",
    "The Matrix",
    "Ocean's Eight (2018) -- Part 2: The_Return!",
    "".join(chr(c) for c in range(0x20, 0x7F)),
    "\t\n\x00\x1f\x7f",
]
_LATIN_DIACRITICS = [
    "é", "Café crème", "Ångström", "Fañch", "Øresund", "Šárka", "Łódź",
    "Ça va", "naïve", "Dvořák", "Ærøskøbing", "Straße", "İstanbul", "ı",
    "Þórr", "Ðuro Đaković", "ĳsselmeer", "ﬁnal ﬂight", "Œuvre",
    "á",          # decomposed e-acute form already
    "ẛ̣",     # long s with dot above + dot below (NFKD to 's')
    "ｆｕｌｌｗｉｄｔｈ",  # compatibility forms fold under NFKD
    "x²³ ½",
]
_NON_LATIN_WITH_MARKS = [
    "が", "ガンダム", "パ", "東京", "한국어", "й", "Ёлка", "Йошкар-Ола",
    "Ἀθῆναι", "ά", "עִבְרִית", "العَرَبِيَّة", "हिन्दी",
]
_MIXED = [
    "Amélie / アメリ",
    "Æon Flux — Москва ёж",
    "The ﬁrst Café in 東京 (2001)",
    "Ø 1 ß 2 Ð 3 Ł 4",
    "Spinal Tap ü ø",
]
_CASES = (
    _ASCII
    + list(_LIGATURES)                       # every ligature key on its own
    + ["".join(_LIGATURES)]                  # and all of them in one string
    + ["x" + k + "y" for k in _LIGATURES]    # and inside a word
    + _LATIN_DIACRITICS
    + _NON_LATIN_WITH_MARKS
    + _MIXED
)


@pytest.mark.parametrize("s", _CASES)
def test_ascii_fold_equals_the_reference_body(s: str) -> None:
    assert ascii_fold(s) == _ascii_fold_reference(s)


def test_every_latin1_and_latin_extended_code_point_agrees() -> None:
    # Exhaustive over Latin-1 Supplement and Latin Extended-A/B: the block
    # where the ligature table and the diacritic fold both act.
    for cp in range(0x80, 0x250):
        ch = chr(cp)
        assert ascii_fold(ch) == _ascii_fold_reference(ch), hex(cp)
        assert ascii_fold("a" + ch + "b") == _ascii_fold_reference("a" + ch + "b"), hex(cp)


def test_no_ligature_key_is_ascii() -> None:
    # The first isascii() early return is exact only while this holds.
    assert not any(k.isascii() for k in _LIGATURES)


def test_none_and_empty_pass_through() -> None:
    assert ascii_fold(None) is None
    assert ascii_fold("") == ""
