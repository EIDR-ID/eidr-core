"""eidr_core.pair_facts: the OD-58 pair file (0.100.0; pair_reference 0.101.0).

Why these tests. The file has two writers (eidr-wikidata, eidr-imdb) and one
reader (eidr-dq), and a wrong answer is SILENT: a refs slot shifted by one
moves an IMDb citation onto another value, a code written as ``cmn`` instead
of ``zh-cmn`` reads as a contradiction, an empty refs slot that meant "not
recorded" reads as "independent". So:

* the writer is tested against the reader on every column (two paths that
  must agree), and the section 3.6 example is a fixture both must reproduce
  byte for byte;
* every refusal ``write`` makes has its own case, and ``read`` refuses what
  ``write`` refuses;
* where the module must agree with another module (``confirmed_pairs``'s
  vocabulary, ``verify``'s fact shape, ``normalize``'s placeholder test), the
  two are run against each other.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from eidr_core import language_codes
from eidr_core import pair_facts as pf
from eidr_core.codes import normalize_country_code
from eidr_core.confirmed_pairs import DECIDERS
from eidr_core.normalize import norm_lang
from eidr_core.pair_facts import (
    COLUMNS,
    PAIR_BASES,
    SOURCES,
    PairFacts,
    PairFactsError,
    file_name,
    latest,
    read,
    verify_facts,
    write,
)
from eidr_core.verify import compare_release_date, compare_runtime

FIXTURES = Path(__file__).resolve().parent / "pair_facts"
E1 = "10.5240/7791-8534-2C23-9030-8610-5"
E2 = "10.5240/0D7A-3B2C-1E5F-8A90-6C4D-A"
IMDB_ITEM = "Q37312"   # IMDb's Wikidata item: the one citation that disqualifies (D65)

# The writers' language authority, the real one (0.101.0): LanguageCode's
# EIDR-code export as eidr_core.language_codes packages it, which is what the
# operator's D70 names (cmn's EIDR code is zh-cmn, yue's zh-yue, zh is
# undifferentiated Chinese; a split code, sh, has no single EIDR code). Until
# 0.101.0 this was a stand-in dict whose comment cited the Language API's
# /resolve/<code>?out=EIDR, which is wrong for most languages (it trims aa-DJ
# to aa). Using the table here means every test also checks that the two
# modules agree on the codes it writes.
eidr_language = language_codes.eidr_code


def wd(**over) -> PairFacts:
    base = PairFacts(eidr_id=E1, source="wikidata", source_id="Q172241",
                     source_url="https://www.wikidata.org/wiki/Q172241",
                     source_as_of="2026-11-30", pair_basis="rule",
                     pair_confirmed_at="2026-09-12", release_date="1994-09-10",
                     release_date_refs=(("Q328",),))
    return base._replace(**over)


def imdb(**over) -> PairFacts:
    base = PairFacts(eidr_id=E1, source="imdb", source_id="tt0111161",
                     source_url="https://www.imdb.com/title/tt0111161/",
                     source_as_of="2026-12-06", pair_basis="human", length_minutes=142)
    return base._replace(**over)


def _path(tmp_path: Path, source: str = "wikidata") -> Path:
    return tmp_path / file_name(source, date(2026, 12, 9))


# -- writer against reader ------------------------------------------------

FULL_WD = PairFacts(
    eidr_id=E2, source="wikidata", source_id="Q42", source_url="https://www.wikidata.org/wiki/Q42",
    source_as_of="2026-11-30", pair_basis="import", pair_confirmed_at="",
    release_date="1994-09", release_date_refs=((),),
    length_minutes=97, length_minutes_refs=(("Q328", IMDB_ITEM),),
    original_languages=("zh-cmn", "en", "zh"), original_languages_refs=((), ("Q9",), ("Q10",)),
    countries_of_origin=("SUHH", "US", "150"), countries_of_origin_refs=(("Q328",), (), ()),
    directors=("Frank Darabont", "Акира Куросава"), directors_refs=((IMDB_ITEM,), ()))
# FULL_WD is an import row, which carries no reference; this human row
# carries every column, pair_reference with a '#' in the sheet name too.
FULL_HUMAN = FULL_WD._replace(
    source_id="Q43", source_url="https://www.wikidata.org/wiki/Q43", pair_basis="human",
    pair_confirmed_at="2026-12-01",
    pair_reference="bmr-review:BMR #7 2026-12-01.xlsx#12")


def test_round_trip_every_column(tmp_path):
    rows = [wd(), FULL_WD, FULL_HUMAN, wd(source_id="Q7", source_url="https://www.wikidata.org/wiki/Q7",
                              release_date="1994", release_date_refs=((),),
                              pair_basis="external", pair_confirmed_at="2026-12-01",
                              pair_reference="jira:SUP-12345")]
    path = _path(tmp_path)
    assert write(path, rows, eidr_language=eidr_language) == 4
    back = list(read(path, eidr_language=eidr_language))
    # Sorted by eidr_id, then source_id, as text (E2 "0D7A..." < E1 "7791...";
    # "Q172241" < "Q7"), so two files diff cleanly.
    assert back == sorted(rows, key=lambda r: (r.eidr_id, r.source_id))
    # Every column took part: each field of FULL_HUMAN differs from its default.
    full = next(r for r in back if r.source_id == "Q43")
    assert all(getattr(full, f) != PairFacts._field_defaults.get(f, object())
               for f in PairFacts._fields)
    # Writing what was read gives the same bytes: the reader loses nothing.
    again = tmp_path / "again" / path.name
    again.parent.mkdir()
    write(again, back, eidr_language=eidr_language)
    assert again.read_bytes() == path.read_bytes()


def test_round_trip_imdb_rows_have_empty_refs(tmp_path):
    rows = [imdb(original_languages=("en", "fr"), countries_of_origin=("US", "FR"),
                 directors=("A", "B"), release_date="1994")]
    path = _path(tmp_path, "imdb")
    write(path, rows, eidr_language=eidr_language)
    assert list(read(path)) == rows
    line = path.read_text(encoding="utf-8").split("\n")[1].split("\t")
    assert [line[COLUMNS.index(c)] for c in COLUMNS if c.endswith("_refs")] == [""] * 5


def test_columns_are_the_namedtuple_fields():
    # The header and the record are one list: a field added to one only would
    # shift every column after it.
    assert PairFacts._fields == COLUMNS and len(COLUMNS) == 18
    # pair_reference is last (design 10.7): the 17 columns before it are
    # where version 1 had them.
    assert COLUMNS[-1] == "pair_reference"


def test_one_unreferenced_value_and_no_value_are_told_apart_by_the_value(tmp_path):
    # Both write an empty refs cell; the value column decides how many slots.
    rows = [wd(release_date="1994", release_date_refs=((),)),
            wd(source_id="Q8", source_url="https://www.wikidata.org/wiki/Q8",
               release_date="", release_date_refs=(), length_minutes=90,
               length_minutes_refs=((),))]
    path = _path(tmp_path)
    write(path, rows, eidr_language=eidr_language)
    back = {r.source_id: r for r in read(path)}
    assert back["Q172241"].release_date_refs == ((),)
    assert back["Q8"].release_date_refs == () and back["Q8"].length_minutes_refs == ((),)


def test_rows_without_facts_are_left_out_and_sorted(tmp_path):
    empty = wd(source_id="Q1", source_url="https://www.wikidata.org/wiki/Q1",
               release_date="", release_date_refs=())
    path = _path(tmp_path)
    n = write(path, [FULL_WD, empty, wd()], eidr_language=eidr_language)
    assert n == 2
    assert [r.eidr_id for r in read(path)] == [E2, E1]


def test_an_empty_file_is_a_header_and_reads_as_nothing(tmp_path):
    # eidr-imdb's file is empty until its first confirmed pair (D64).
    path = _path(tmp_path, "imdb")
    assert write(path, [], eidr_language=eidr_language) == 0
    assert path.read_bytes() == ("\t".join(COLUMNS) + "\n").encode()
    assert list(read(path)) == []


def test_codes_are_never_folded(tmp_path):
    # D70's open question (zh on the record against zh-cmn from a source:
    # contradiction or refinement?) belongs to the comparison. The file must
    # keep both as given so either answer stays possible.
    path = _path(tmp_path)
    write(path, [wd(original_languages=("zh", "zh-cmn"), original_languages_refs=((), ()))],
          eidr_language=eidr_language)
    assert next(read(path)).original_languages == ("zh", "zh-cmn")


# -- the section 3.6 example ----------------------------------------------

def test_section_3_6_example(tmp_path):
    w_path = FIXTURES / "pair-facts.wikidata.2026-12-07.tsv"
    i_path = FIXTURES / "pair-facts.imdb.2026-12-07.tsv"
    (w,) = read(w_path, eidr_language=eidr_language)
    (i,) = read(i_path, eidr_language=eidr_language)
    assert w == PairFacts(
        eidr_id=E1, source="wikidata", source_id="Q172241",
        source_url="https://www.wikidata.org/wiki/Q172241", source_as_of="2026-11-30",
        pair_basis="rule", pair_confirmed_at="2026-09-12",
        release_date="1994-09-10", release_date_refs=(("Q328",),),
        length_minutes=142, length_minutes_refs=((IMDB_ITEM,),),
        original_languages=("en",), original_languages_refs=((),),
        countries_of_origin=("US",), countries_of_origin_refs=(("Q328",),),
        directors=("Frank Darabont",), directors_refs=((),))
    assert i == PairFacts(
        eidr_id=E1, source="imdb", source_id="tt0111161",
        source_url="https://www.imdb.com/title/tt0111161/", source_as_of="2026-12-06",
        pair_basis="human", pair_confirmed_at="2026-11-20", release_date="1994-09-10",
        length_minutes=142, original_languages=("en",), countries_of_origin=("US",),
        directors=("Frank Darabont",))
    # The writer reproduces both files byte for byte.
    for row, src in ((w, w_path), (i, i_path)):
        out = tmp_path / src.name
        write(out, [row], eidr_language=eidr_language)
        assert out.read_bytes() == src.read_bytes()
    # The example's reading. The record says 1995 and 120 minutes. Both
    # sources contradict both fields; the release date is reported (Wikidata
    # cites Q328, not IMDb: independent under D65 "(a)"), the length is not
    # (Wikidata's value cites IMDb, so it is one opinion). The format carries
    # exactly what that test needs: the citation per value.
    for row in (w, i):
        facts = verify_facts(row)
        assert compare_release_date(None, 1995, facts)[0] == "mismatch"
        assert compare_runtime(120, facts)[0] == "mismatch"
    assert IMDB_ITEM not in w.release_date_refs[0]
    assert IMDB_ITEM in w.length_minutes_refs[0]


# -- write's refusals, one each ---------------------------------------------

REFUSALS = [
    ("eidr_id", wd(eidr_id="10.5240/7791-8534-2C23-9030-8610-6"), "not an EIDR content ID"),
    ("eidr_id", wd(eidr_id=E2.lower()), "canonical form"),
    ("source", imdb(), "one source per file"),
    ("source_id", wd(source_id="tt0111161"), "not a wikidata ID"),
    ("source_url", wd(source_url="http://www.wikidata.org/wiki/Q172241"), "must be"),
    ("source_as_of", wd(source_as_of="2026-11"), "not YYYY-MM-DD"),
    ("source_as_of", wd(source_as_of="2026-02-30"), "not YYYY-MM-DD"),
    ("pair_basis", wd(pair_basis="registry_alt_id"), "not one of"),
    ("pair_confirmed_at", wd(pair_confirmed_at="12/01/2026"), "not YYYY-MM-DD"),
    ("release_date", wd(release_date="1994-13"), "not YYYY"),
    ("release_date", wd(release_date="94"), "not YYYY"),
    ("length_minutes", wd(length_minutes=0, length_minutes_refs=((),)), "positive"),
    ("length_minutes", wd(length_minutes=True, length_minutes_refs=((),)), "positive"),
    ("length_minutes", wd(length_minutes="142", length_minutes_refs=((),)), "positive"),
    ("original_languages", wd(original_languages=("und",), original_languages_refs=((),)),
     "placeholder"),
    ("original_languages", wd(original_languages=("xx",), original_languages_refs=((),)),
     "placeholder"),
    ("original_languages", wd(original_languages=("English",), original_languages_refs=((),)),
     "not a language code"),
    ("original_languages", wd(original_languages=("cmn",), original_languages_refs=((),)),
     "use 'zh-cmn'"),
    ("original_languages", wd(original_languages=("sh",), original_languages_refs=((),)),
     "no EIDR language code"),
    ("original_languages", wd(original_languages="en", original_languages_refs=((),)),
     "must be a tuple"),
    ("countries_of_origin", wd(countries_of_origin=("SU",), countries_of_origin_refs=((),)),
     "not an EIDR country code"),
    ("countries_of_origin", wd(countries_of_origin=("us",), countries_of_origin_refs=((),)),
     "not an EIDR country code"),
    ("countries_of_origin", wd(countries_of_origin=("XKV",), countries_of_origin_refs=((),)),
     "not an EIDR country code"),
    ("countries_of_origin", wd(countries_of_origin=("XX",), countries_of_origin_refs=((),)),
     "placeholder"),
    ("directors", wd(directors=("A\tB",), directors_refs=((),)), "control character"),
    ("directors", wd(directors=("A\nB",), directors_refs=((),)), "control character"),
    ("directors", wd(directors=("A\rB",), directors_refs=((),)), "control character"),
    ("directors", wd(directors=("A|B",), directors_refs=((),)), "list separator"),
    ("directors", wd(directors=("",), directors_refs=((),)), "empty"),
    ("directors", wd(directors=(" A",), directors_refs=((),)), "surrounding spaces"),
    ("directors", wd(directors=("A", "A"), directors_refs=((), ())), "repeats"),
    ("release_date_refs", wd(release_date_refs=()), "0 slot(s) for 1 value"),
    ("directors_refs", wd(directors=("A", "B"), directors_refs=((),)), "1 slot(s) for 2"),
    ("length_minutes_refs", wd(length_minutes_refs=((),)), "1 slot(s) for 0"),
    ("release_date_refs", wd(release_date_refs=(("P248",),)), "not a Wikidata item ID"),
    ("release_date_refs", wd(release_date_refs=(("Q328|Q1",),)), "not a Wikidata item ID"),
    ("release_date_refs", wd(release_date_refs=(("Q37312", "Q328"),)), "ascending"),
    ("release_date_refs", wd(release_date_refs=(("Q328", "Q328"),)), "distinct"),
    ("release_date_refs", wd(release_date_refs=("Q328",)), "a slot must be a tuple"),
]


@pytest.mark.parametrize("column, row, said", REFUSALS,
                         ids=[f"{c}-{i}" for i, (c, _, _) in enumerate(REFUSALS)])
def test_write_refuses(tmp_path, column, row, said):
    path = _path(tmp_path)
    with pytest.raises(PairFactsError) as info:
        write(path, [row], eidr_language=eidr_language)
    assert info.value.column == column and said in str(info.value), str(info.value)
    assert info.value.row == 1 and info.value.file == str(path)
    assert not list(tmp_path.iterdir()), "a refused write leaves nothing behind"


def test_write_refuses_refs_on_an_imdb_row(tmp_path):
    with pytest.raises(PairFactsError, match="IMDb is its own source") as info:
        write(_path(tmp_path, "imdb"), [imdb(length_minutes_refs=((),))],
              eidr_language=eidr_language)
    assert info.value.column == "length_minutes_refs"


def test_write_refuses_a_second_row_for_one_pair(tmp_path):
    with pytest.raises(PairFactsError, match="a second row") as info:
        write(_path(tmp_path), [wd(), wd(length_minutes=1, length_minutes_refs=((),))],
              eidr_language=eidr_language)
    assert info.value.row == 2


def test_write_refuses_a_name_latest_would_never_find(tmp_path):
    for name in ("facts.tsv", "pair-facts.tmdb.2026-12-09.tsv",
                 "pair-facts.wikidata.2026-13-09.tsv"):
        with pytest.raises(PairFactsError, match="file name"):
            write(tmp_path / name, [wd()], eidr_language=eidr_language)


def test_write_refuses_what_is_not_a_row(tmp_path):
    with pytest.raises(PairFactsError, match="must be a PairFacts"):
        write(_path(tmp_path), [tuple(wd())], eidr_language=eidr_language)  # type: ignore[list-item]


def test_a_refused_write_keeps_the_previous_file(tmp_path):
    path = _path(tmp_path)
    write(path, [wd()], eidr_language=eidr_language)
    before = path.read_bytes()
    with pytest.raises(PairFactsError):
        write(path, [wd(pair_basis="nobody")], eidr_language=eidr_language)
    assert path.read_bytes() == before and list(tmp_path.iterdir()) == [path]


def test_an_authority_that_cannot_answer_writes_nothing(tmp_path):
    def down(code: str) -> str | None:
        raise ConnectionError("lang.eidr.org unreachable")

    with pytest.raises(ConnectionError):
        write(_path(tmp_path), [wd(original_languages=("en",), original_languages_refs=((),))],
              eidr_language=down)
    assert not list(tmp_path.iterdir())


def test_the_authority_is_asked_once_per_code(tmp_path):
    asked: list[str] = []

    def counting(code: str) -> str | None:
        asked.append(code)
        return eidr_language(code)

    rows = [wd(source_id=f"Q{n}", source_url=f"https://www.wikidata.org/wiki/Q{n}",
               original_languages=("en", "fr"), original_languages_refs=((), ()))
            for n in range(1, 6)]
    write(_path(tmp_path), rows, eidr_language=counting)
    assert sorted(asked) == ["en", "fr"]


# -- read's refusals -------------------------------------------------------

def _good_text() -> str:
    return (FIXTURES / "pair-facts.wikidata.2026-12-07.tsv").read_text(encoding="utf-8")


@pytest.mark.parametrize("mangle, said", [
    (lambda t: ("\ufeff" + t), "byte-order mark"),
    (lambda t: t.replace("\n", "\r\n"), "CR"),
    (lambda t: t[:-1], "line end"),
    (lambda t: t.replace("directors_refs", "directors_refs\tnotes", 1), "version 1 is"),
    (lambda t: t.replace("\tFrank Darabont\t", "\tFrank Darabont\t\textra"), "19 fields"),
    (lambda t: t + "\n", "1 fields"),
    (lambda t: t.replace("\ten\t", "\tcmn\t"), "use 'zh-cmn'"),
    (lambda t: t.replace("\ten\t", "\tund\t"), "placeholder"),
    (lambda t: t.replace("\t142\tQ37312\t", "\t142\t\t").replace("\ten\t\t", "\ten\tQ1|Q2\t"),
     "2 slot(s) for 1"),
    (lambda t: t.replace("\t142\t", "\t0142\t"), "positive whole number"),
    (lambda t: t.replace("\trule\t", "\tregistry_alt_id\t"), "not one of"),
])
def test_read_refuses(tmp_path, mangle, said):
    path = tmp_path / "pair-facts.wikidata.2026-12-07.tsv"
    path.write_bytes(mangle(_good_text()).encode("utf-8"))
    with pytest.raises(PairFactsError) as info:
        list(read(path, eidr_language=eidr_language))
    assert said in str(info.value), str(info.value)


def test_read_names_both_headers():
    # The header is the version: a later version is refused with both named,
    # so the reader's owner sees what moved.
    text = _good_text().replace("directors_refs", "director_refs", 1)
    with pytest.raises(PairFactsError) as info:
        _read_text(text)
    assert "director_refs" in str(info.value) and "directors_refs" in str(info.value)


def _read_text(text: str) -> list[PairFacts]:
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "pair-facts.wikidata.2026-12-07.tsv"
        p.write_bytes(text.encode("utf-8"))
        return list(read(p))


def test_read_refuses_a_row_with_no_facts(tmp_path):
    cells = ([E1, "wikidata", "Q1", "https://www.wikidata.org/wiki/Q1", "2026-11-30", "rule", ""]
             + [""] * 11)
    path = tmp_path / "pair-facts.wikidata.2026-12-07.tsv"
    path.write_text("\t".join(COLUMNS) + "\n" + "\t".join(cells) + "\n", encoding="utf-8",
                    newline="")
    with pytest.raises(PairFactsError, match="no facts"):
        read(path)


def test_read_refuses_non_utf8_and_a_wrong_name(tmp_path):
    path = tmp_path / "pair-facts.wikidata.2026-12-07.tsv"
    path.write_bytes(_good_text().replace("Frank", "Fr\u00e4nk").encode("latin-1"))
    with pytest.raises(PairFactsError, match="not UTF-8"):
        read(path)
    other = tmp_path / "facts.tsv"
    other.write_bytes(_good_text().encode())
    with pytest.raises(PairFactsError, match="file name"):
        read(other)


def test_read_checks_the_whole_file_before_returning_a_row(tmp_path):
    good = _good_text()
    bad_line = good.split("\n")[1].replace("Q172241", "Q9").replace("\trule\t", "\tnobody\t")
    path = tmp_path / "pair-facts.wikidata.2026-12-07.tsv"
    path.write_bytes((good + bad_line + "\n").encode())
    # Refused at the call, not after the first (good) row was handed out.
    with pytest.raises(PairFactsError) as info:
        read(path)
    assert info.value.row == 3


# -- latest, file_name, verify_facts ----------------------------------------

def test_latest_takes_the_newest_date_of_that_source(tmp_path):
    for name in ("pair-facts.wikidata.2026-12-07.tsv", "pair-facts.wikidata.2026-11-30.tsv",
                 "pair-facts.imdb.2026-12-31.tsv", "pair-facts.wikidata.2026-12-32.tsv",
                 "pair-facts.wikidata.2026-12-08.tsv.tmp", "notes.txt"):
        (tmp_path / name).write_text("")
    assert latest(tmp_path, "wikidata") == tmp_path / "pair-facts.wikidata.2026-12-07.tsv"
    assert latest(tmp_path, "imdb") == tmp_path / "pair-facts.imdb.2026-12-31.tsv"
    assert latest(tmp_path / "missing", "imdb") is None
    with pytest.raises(ValueError):
        latest(tmp_path, "tmdb")


def test_file_name():
    assert file_name("imdb", date(2026, 12, 7)) == "pair-facts.imdb.2026-12-07.tsv"
    with pytest.raises(ValueError):
        file_name("tmdb", date(2026, 12, 7))
    with pytest.raises(TypeError):
        file_name("imdb", datetime(2026, 12, 7, 9, 30))


@pytest.mark.parametrize("value, iso, precision", [
    ("1994", "1994-01-01", "year"),
    ("1994-09", "1994-09-01", "month"),
    ("1994-09-10", "1994-09-10", "day"),
])
def test_verify_facts_carries_the_precision(value, iso, precision):
    facts = verify_facts(imdb(release_date=value))
    assert facts == {"release_date": iso, "release_date_precision": precision,
                     "runtime_minutes": [142]}


def test_verify_facts_leaves_empty_fields_out():
    assert verify_facts(imdb(length_minutes=None, release_date="1994")) == {
        "release_date": "1994-01-01", "release_date_precision": "year"}
    assert verify_facts(imdb(length_minutes=None)) == {}


# -- agreement with the modules it must agree with --------------------------

def test_pair_bases_are_the_deciders_plus_external():
    # One vocabulary for the history and the file (proposal 3.2.1). The only
    # value the history lacks is `external`, whose place there waits for the
    # section 10 ruling (choice B1).
    assert set(DECIDERS) <= set(PAIR_BASES)
    assert set(PAIR_BASES) - set(DECIDERS) == {"external"}
    assert SOURCES == ("wikidata", "imdb")


@pytest.mark.parametrize("year_form, reg_date, verdict", [
    # A year-precision source compares years: 1994 against 1994-12-31 is a
    # match. Had the file's year been read as a full date (1994-01-01), the
    # 30-day window would call it a mismatch: the padding is not a fact.
    ("1994", date(1994, 12, 31), "match"),
    ("1994-09", date(1994, 9, 30), "match"),
    ("1994-09-10", date(1994, 12, 31), "mismatch"),
])
def test_verify_facts_and_compare_release_date_agree_on_precision(year_form, reg_date, verdict):
    facts = verify_facts(imdb(release_date=year_form))
    assert compare_release_date(reg_date, reg_date.year, facts, mode="window",
                                tolerance_days=30)[0] == verdict


@pytest.mark.parametrize("code", ["und", "xx", "zz", "und-Latn", "xx-YY"])
def test_the_form_check_refuses_every_code_norm_lang_drops(tmp_path, code):
    # eidr-dq compares languages after norm_lang. A code it drops to '' would
    # never be compared, so the writer must not write it as a fact.
    assert norm_lang(code) == ""
    with pytest.raises(PairFactsError, match="placeholder"):
        write(_path(tmp_path), [wd(original_languages=(code,), original_languages_refs=((),))],
              eidr_language=lambda c: c)


@pytest.mark.parametrize("code, ok", [("US", True), ("SUHH", True), ("150", True),
                                      ("SU", False), ("YU", False), ("Us", False)])
def test_the_country_check_is_normalize_country_code(tmp_path, code, ok):
    row = wd(countries_of_origin=(code,), countries_of_origin_refs=((),))
    if ok:
        assert normalize_country_code(code) == code
        write(_path(tmp_path), [row], eidr_language=eidr_language)
    else:
        assert normalize_country_code(code) != code
        with pytest.raises(PairFactsError):
            write(_path(tmp_path), [row], eidr_language=eidr_language)


def test_module_surface():
    assert set(pf.__all__) == {"COLUMNS", "PAIR_BASES", "SOURCES", "EidrLanguage", "PairFacts",
                               "PairFactsError", "file_name", "latest", "read",
                               "verify_facts", "write"}


# -- pair_reference (0.101.0; design section 10.7) ----------------------------

@pytest.mark.parametrize("basis, ref", [
    ("external", "jira:SUP-12345"),
    ("human", ""), ("rule", ""), ("import", ""),
    ("human", "bmr-review:BMR-Review 2026-12-01.xlsx#12"),
    ("rule", "bmr-review:sheet#1.xlsx#3"),
    # Only the first ':' separates: a reference may contain more.
    ("external", "list:https://example.org/a:b"),
])
def test_pair_reference_accepted(tmp_path, basis, ref):
    path = _path(tmp_path)
    write(path, [wd(pair_basis=basis, pair_reference=ref)], eidr_language=eidr_language)
    assert next(read(path)).pair_reference == ref


REFERENCE_REFUSALS = [
    (wd(pair_basis="external"), "is required on a 'external' row"),
    (wd(pair_basis="import", pair_reference="jira:SUP-1"), "must be empty on an 'import' row"),
    (wd(pair_reference="jira"), "not <authority>:<reference>"),
    (wd(pair_reference=":SUP-1"), "not <authority>:<reference>"),
    (wd(pair_reference="jira:"), "not <authority>:<reference>"),
    (wd(pair_reference="jira: SUP-1"), "not <authority>:<reference>"),
    (wd(pair_reference=" jira:SUP-1"), "not <authority>:<reference>"),
    (wd(pair_reference="jira:SUP-1 "), "not <authority>:<reference>"),
    (wd(pair_basis="external", pair_reference="jira:SUP-1|jira:SUP-2"), "list separator"),
    (wd(pair_reference="jira:SUP\t1"), "control character"),
    (wd(pair_reference="jira:SUP\r1"), "control character"),
    (wd(pair_reference="jira:SUP\n1"), "control character"),
    (wd(pair_reference=None), "must be a str"),
]


@pytest.mark.parametrize("row, said", REFERENCE_REFUSALS,
                         ids=[f"ref-{i}" for i in range(len(REFERENCE_REFUSALS))])
def test_write_refuses_a_bad_pair_reference(tmp_path, row, said):
    path = _path(tmp_path)
    with pytest.raises(PairFactsError) as info:
        write(path, [row], eidr_language=eidr_language)
    assert info.value.column == "pair_reference" and said in str(info.value), str(info.value)
    assert info.value.row == 1 and "row 1" in str(info.value)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("row, said", [
    (r, s) for r, s in REFERENCE_REFUSALS
    # A tab or LF cannot survive in a cell, a CR is refused for the whole
    # file, and None is not text: those three have no file form.
    if isinstance(r.pair_reference, str) and not any(c in r.pair_reference for c in "\t\r\n")])
def test_read_refuses_a_bad_pair_reference(tmp_path, row, said):
    # read refuses what write refuses: the bad row is put in a file by hand.
    good = tmp_path / "good" / "pair-facts.wikidata.2026-12-07.tsv"
    good.parent.mkdir()
    write(good, [wd()], eidr_language=eidr_language)
    header, line = good.read_text(encoding="utf-8").split("\n")[:2]
    cells = line.split("\t")
    cells[COLUMNS.index("pair_basis")] = row.pair_basis
    cells[COLUMNS.index("pair_reference")] = row.pair_reference
    path = tmp_path / "pair-facts.wikidata.2026-12-07.tsv"
    path.write_bytes((header + "\n" + "\t".join(cells) + "\n").encode())
    with pytest.raises(PairFactsError) as info:
        read(path)
    assert info.value.column == "pair_reference" and info.value.row == 2
    assert said in str(info.value), str(info.value)


# -- agreement with language_codes (0.101.0) -----------------------------------

def test_every_eidr_code_in_the_table_is_written(tmp_path):
    # The two paths a language takes, the table's answer and write's own form
    # check, must agree: an EIDR code the writer refused would be a value no
    # producer could ever report. The one exception is a placeholder the form
    # check drops on purpose (und); a new one in a later export is named here.
    codes = sorted(set(language_codes.eidr_code_map().values()))
    dropped = {c for c in codes if not norm_lang(c)}
    assert dropped == {"und"}
    kept = tuple(c for c in codes if c not in dropped)
    assert len(kept) == language_codes.manifest()["files"]["eidr-codes.tsv"]["rows"] - 1
    path = _path(tmp_path)
    write(path, [wd(original_languages=kept, original_languages_refs=((),) * len(kept))],
          eidr_language=language_codes.eidr_code)
    assert next(read(path, eidr_language=language_codes.eidr_code)).original_languages == kept


def test_every_other_code_in_the_table_is_refused_naming_its_eidr_code(tmp_path):
    # A code whose EIDR code differs (cmn, en-us, de_CH) must be refused, and
    # where it has the form of a language code the message names the code to
    # use: that is how a writer learns the mapping it missed.
    path = _path(tmp_path)
    checked = 0
    for code, answer in language_codes.eidr_code_map().items():
        if answer == code:
            continue
        with pytest.raises(PairFactsError) as info:
            write(path, [wd(original_languages=(code,), original_languages_refs=((),))],
                  eidr_language=language_codes.eidr_code)
        said = str(info.value)
        assert f"use {answer!r}" in said or "not a language code" in said, said
        checked += 1
    assert checked > 1000


@pytest.mark.parametrize("code", ["sh", "aay", "qqq"])
def test_codes_without_one_eidr_code_are_refused(tmp_path, code):
    # Split, deprecated without successor, unknown: eidr_code gives None and
    # write refuses, whatever the reason. No shipped string is both ambiguous
    # and without an EIDR code any more ("acm" was, until the 2026-12-13 table
    # refresh resolved it to ar-IQ), so the ambiguous refusal is pinned in
    # tests/test_language_codes.py on a hand-flagged table instead.
    assert language_codes.eidr_code(code) is None
    with pytest.raises(PairFactsError, match="no EIDR language code"):
        write(_path(tmp_path), [wd(original_languages=(code,), original_languages_refs=((),))],
              eidr_language=language_codes.eidr_code)
