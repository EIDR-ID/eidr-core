"""normalize widenings accepted from LanguageTool (proposal 1, 2026-11-24;
ruled 2026-11-26): norm_title(trailing_articles=), title_numbers,
romanization_key.

Each one's wrong answer is silent -- a key that merges two titles, or
fails to merge one title written two ways, is a plausible string, not an
error -- which is what this thin suite covers.

The cases are LanguageTool's (tests/test_text.py: test_near_duplicates,
test_not_duplicates, test_romanization_scheme_fold,
test_numbers_reads_large_roman_numerals). Those tests assert on
dedupe.similarity, a rapidfuzz score above 0.85; eidr_core.normalize has no
fuzzy scorer, so they are ported as the statements about KEYS that the
score rests on: equal keys mean similarity 1.0, unequal title_numbers mean
0.0, and anything else is left to the caller's fuzzy stage.
"""
from __future__ import annotations

import pytest

from eidr_core.normalize import norm_title, romanization_key, title_numbers


def _key(s: str) -> str:
    """LanguageTool's dedupe.fold, as it would read after adoption."""
    return norm_title(s, trailing_articles=True)


# --- ported: test_near_duplicates ---------------------------------------------


@pytest.mark.parametrize("a,b", [
    ("The Matrix", "Matrix, The"),
    ("The Matrix", "Matrix"),
    ("AKIRA", "ＡＫＩＲＡ"),
    ("Encyclopaedia", "Encyclopædia"),
    ("Amélie", "Amelie"),
    ("Rocky II", "Rocky 2"),
    ("Spider-Man: Homecoming", "Spider Man - Homecoming"),
])
def test_near_duplicates_share_a_key(a, b):
    assert _key(a) == _key(b)
    assert title_numbers(_key(a)) == title_numbers(_key(b))


def test_spelling_variant_is_left_to_the_fuzzy_stage():
    # LanguageTool's eighth near-duplicate pair. Not equal as keys (no alias
    # maps colour/color); equal numbers, so the fuzzy ratio decides.
    a, b = _key("The Colour Purple"), _key("The Color Purple")
    assert a != b
    assert title_numbers(a) == title_numbers(b) == []


# --- ported: test_not_duplicates ----------------------------------------------


@pytest.mark.parametrize("a,b", [
    ("Rocky II", "Rocky III"),
    ("Treehouse of Horror XXI", "Treehouse of Horror XXII"),
    ("Part 1", "Part 2"),
    ("Rocky XIII", "Rocky XIV"),        # past norm_title's i..xii fold
])
def test_a_number_change_is_a_different_title(a, b):
    assert title_numbers(_key(a)) != title_numbers(_key(b))


def test_unrelated_titles_are_left_to_the_fuzzy_stage():
    a, b = _key("Pantin de chair"), _key("Flesh Puppet")
    assert a != b
    assert title_numbers(a) == title_numbers(b)


# --- ported: test_numbers_reads_large_roman_numerals --------------------------


def test_numbers_reads_large_roman_numerals():
    assert title_numbers(_key("Treehouse of Horror XXI")) == [21]


# --- ported: test_romanization_scheme_fold ------------------------------------


@pytest.mark.parametrize("a,b", [
    ("Kazoku o omou toki", "kazoku wo omou toki"),     # particle wo/o
    ("Tōkyō monogatari", "Toukyou monogatari"),        # macron vs ou
    ("Tokyo monogatari", "Toukyou monogatari"),
    ("Shichinin no samurai", "Sitinin no samurai"),    # Hepburn vs Kunrei
    ("Fuji", "Huzi"),
    ("Shimbun", "Shinbun"),                            # m before a labial
])
def test_romanization_schemes_share_a_key(a, b):
    assert romanization_key(_key(a)) == romanization_key(_key(b))


def test_romanization_key_is_needed_for_those_pairs():
    # Without it the keys differ: the fold is a separate step on purpose.
    assert _key("Kazoku o omou toki") != _key("kazoku wo omou toki")
    assert _key("Tōkyō monogatari") != _key("Toukyou monogatari")


def test_romanization_key_merges_real_distinctions_in_ordinary_text():
    # The documented reason it is NOT inside norm_title.
    assert romanization_key("you") == "yo"
    assert romanization_key("door") == romanization_key("dor")


def test_romanization_key_empty():
    assert romanization_key("") == ""


# --- norm_title(trailing_articles=) ------------------------------------------


@pytest.mark.parametrize("raw", [
    "Matrix, The", "Huis, Het", "Amour, L'", "Good, the Bad and the Ugly, The",
    "Robot, I", "Promessi sposi, I",
])
def test_default_leaves_the_comma_form_alone(raw):
    # The compatibility promise: the default is the pre-keyword behaviour,
    # so no existing key or golden pair moves.
    assert norm_title(raw) == norm_title(raw, trailing_articles=False)
    assert norm_title("Matrix, The") == "matrix the"


@pytest.mark.parametrize("inverted,proper", [
    ("Matrix, The", "The Matrix"),
    ("Amour, L’", "L'Amour"),                     # curly apostrophe
    ("Huis, Het", "Het Huis"),                    # not in _ARTICLES: kept, both ways
    ("Good, the Bad and the Ugly, The", "The Good, the Bad and the Ugly"),
    ("Hobbit, Lo", "Lo Hobbit"),
])
def test_trailing_article_folds_like_the_title_proper(inverted, proper):
    assert _key(inverted) == norm_title(proper)


def test_italian_rule_still_decides_i_after_un_inverting():
    # The 0.69.0 rule runs on the un-inverted title: 'i' is stripped only
    # before an Italian plural, so the English pronoun keeps its old key.
    assert _key("Promessi sposi, I") == "promessi sposi" == norm_title("I promessi sposi")
    assert _key("Matrix, I") == "1 matrix"
    assert _key("Robot, I") == norm_title("I, Robot") == "1 robot"


def test_trailing_articles_with_strip_articles_false():
    kept = norm_title("Matrix, The", strip_articles=False, trailing_articles=True)
    assert kept == "the matrix" == norm_title("The Matrix", strip_articles=False)


@pytest.mark.parametrize("raw,expected", [
    ("Paris, Texas", "paris texas"),          # not an article
    ("Love, Them", "love them"),              # only a whole final word counts
    ("Matrix,The", "matrix"),                 # no space after the comma
    ("The", "the"),                           # one word: nothing to move
])
def test_trailing_article_edges(raw, expected):
    assert _key(raw) == expected


def test_trailing_articles_is_keyword_only():
    with pytest.raises(TypeError):
        norm_title("Matrix, The", True, True)  # type: ignore[misc]


def test_strip_articles_is_keyword_only():
    # FCR core-AM-18 (0.94.0): a bare boolean at a call site says nothing.
    with pytest.raises(TypeError):
        norm_title("The Matrix", False)  # type: ignore[misc]


# --- title_numbers ------------------------------------------------------------


@pytest.mark.parametrize("text,expected", [
    ("", []),
    ("rocky", []),
    ("treehouse of horror xxi", [21]),
    ("TREEHOUSE OF HORROR XXI", [21]),         # any case
    ("rocky xiii", [13]),
    ("mcmxc", [1990]),
    ("2 fast 2 furious", [2, 2]),              # a multiset, sorted
    ("ocean s 13 xlii", [13, 42]),
    ("dial m for murder", []),                 # one letter: an initial
    ("a civil action", []),                    # not well formed: not a number
    ("mild", []),
    ("did", []),
    ("mix", [1009]),                           # well formed: counts (known limit)
])
def test_title_numbers(text, expected):
    assert title_numbers(text) == expected


def test_title_numbers_reads_single_letters_only_through_the_key():
    assert title_numbers("Rocky V") == []
    assert title_numbers(norm_title("Rocky V")) == [5]
    assert title_numbers(norm_title("Rocky Five")) == [5]


def test_mild_and_wild_are_not_a_number_change():
    # LanguageTool's numbers() read 'mild' as 1449, so this one-letter typo
    # scored 0 (a number change). The well-formed test is the fix.
    assert title_numbers(_key("Mild Things")) == title_numbers(_key("Wild Things"))


# --- the norm_title cache (FCR core-AP-01, 2026-12-02) ----------------------
# Two code paths that must agree: the memoised public norm_title and the
# undecorated body (__wrapped__). A cache cannot change a pure function's
# answer, but a body that read mutable state, or a guard moved to the wrong
# side of the cache, would make a hit differ from a fresh computation -- a
# plausible key, silently wrong. Asked twice so the second answer is a hit.
_CACHE_TITLES = ["The Matrix", "Matrix, The", "L'Auberge espagnole", "Rocky II",
                 "I Love Lucy", "I promessi sposi", "Promessi sposi, I", "A&E",
                 "Amélie", "Æon Flux", "straße", "Se7en", "x", " "]


@pytest.mark.parametrize("strip_articles", [True, False])
@pytest.mark.parametrize("trailing", [True, False])
def test_the_cached_norm_title_agrees_with_its_uncached_body(strip_articles, trailing):
    from eidr_core.normalize import _norm_title_cached

    body = _norm_title_cached.__wrapped__
    for t in _CACHE_TITLES:
        want = body(t, strip_articles, trailing)
        for _ in range(2):
            assert norm_title(t, strip_articles=strip_articles,
                              trailing_articles=trailing) == want, t


def test_falsy_titles_never_reach_the_cache():
    from eidr_core.normalize import _norm_title_cached

    _norm_title_cached.cache_clear()
    assert norm_title("") == "" and norm_title(None) == ""  # type: ignore[arg-type]
    assert _norm_title_cached.cache_info().currsize == 0


def test_non_str_titles_are_stringified_before_the_cache():
    # 1, 1.0 and True are equal as dict keys; without the str() step the
    # first one seen would answer for all three (FCR core-AP-01 review).
    from eidr_core.normalize import _norm_title_cached, norm_title
    _norm_title_cached.cache_clear()
    first = [norm_title(1), norm_title(1.0), norm_title(True)]
    _norm_title_cached.cache_clear()
    second = [norm_title(True), norm_title(1.0), norm_title(1)][::-1]
    assert first == second == ['1', '1 0', 'true']
    assert norm_title(['x']) == norm_title(str(['x']))  # unhashable: stringified, never a TypeError
