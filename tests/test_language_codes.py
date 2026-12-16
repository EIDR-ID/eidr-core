"""eidr_core.language_codes: the packaged EIDR-code table (0.101.0).

Why these tests. Every answer this module gives is plausible whether it is
right or wrong: ``aa`` for ``aa-DJ`` looks like a language code, and so does
``cmn`` where the registry wants ``zh-cmn``. A wrong answer is SILENT, and it
reaches EIDR records through eidr-dq's Replace values and the pair-facts
writers. So:

* the packaged bytes are checked against the export's own manifest (a
  damaged or half-synced table must fail here, not answer);
* the operator's examples and every string the export marks ambiguous are
  pinned to what the data says, scheme by scheme;
* every invariant the module relies on is asserted over the WHOLE table, so
  a later export that breaks one fails the suite at sync time;
* the single lookup and the bulk map are run against each other (CLAUDE.md:
  where two code paths must agree, test them against each other).

The pins name the export of 2026-12-16 (fingerprint sha256:afc6e89a...): the
operator's Arabic table (D103, applied as A82), the de-CH/gsw separation
(D95), and ar-ES and ar-IT restored as codes (D135, applied as A120). When
a refreshed export lands, the pins below that move are the release note's
list of what changed for consumers.
"""
from __future__ import annotations

import csv
import hashlib
import io
from dataclasses import FrozenInstanceError
from importlib.resources import files
from pathlib import Path
from types import MappingProxyType

import pytest

from eidr_core import language_codes as lc
from eidr_core.language_codes import (
    STATUSES,
    LanguageCodesError,
    Resolution,
    eidr_code,
    eidr_code_map,
    fingerprint,
    generic_code,
    is_eidr_code,
    iso639_3,
    manifest,
    resolve,
)

DATA = files("eidr_core.language_codes") / "data"
TSVS = ("eidr-codes.tsv", "equivalents.tsv", "deprecated.tsv")


def _rows(name: str) -> list[dict[str, str]]:
    text = (DATA / name).read_bytes().decode("utf-8")
    return list(csv.DictReader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE))


LANGS = _rows("eidr-codes.tsv")
EQUIVS = _rows("equivalents.tsv")
DEPS = _rows("deprecated.tsv")
EIDR = {r["eidr_code"] for r in LANGS}


# -- the packaged bytes ----------------------------------------------------

@pytest.mark.parametrize("name", TSVS)
def test_packaged_bytes_match_the_manifest(name):
    # Byte-exact copy of the export: the sha256 and the row count the
    # export's manifest gives, LF only (a CRLF checkout would change both).
    raw = (DATA / name).read_bytes()
    entry = manifest()["files"][name]
    assert hashlib.sha256(raw).hexdigest() == entry["sha256"]
    assert raw.count(b"\n") - 1 == entry["rows"]
    assert b"\r" not in raw


def test_the_packaged_export_is_the_one_released():
    assert fingerprint() == ("sha256:afc6e89ad9d0e0191f8e27c7bc195227bc20cc43c60ed2fffc54e729"
                             "bf31a49a")
    assert manifest()["generated"] == "2026-12-16T08:11:10-08:00"
    assert (len(LANGS), len(EQUIVS), len(DEPS)) == (8912, 1516, 441)


def test_manifest_is_read_only():
    m = manifest()
    assert isinstance(m, MappingProxyType)
    with pytest.raises(TypeError):
        m["registry_fingerprint"] = "sha256:0"  # type: ignore[index]
    with pytest.raises(TypeError):
        m["files"]["eidr-codes.tsv"]["rows"] = 0  # type: ignore[index]
    assert isinstance(m["schemes"], tuple)


def test_gitattributes_keeps_the_bytes():
    # Without -text a Windows checkout under text=auto could rewrite the
    # line ends, and the sha256 check would refuse the whole table there.
    root = Path(__file__).resolve().parent.parent
    lines = (root / ".gitattributes").read_text(encoding="utf-8").splitlines()
    assert "src/eidr_core/language_codes/data/** -text" in lines


# -- damage is refused, never answered -------------------------------------

def _packaged() -> dict[str, bytes]:
    return {n: (DATA / n).read_bytes() for n in (*TSVS, "manifest.json")}


@pytest.mark.parametrize("mangle, said", [
    (lambda d: d.update({"equivalents.tsv": d["equivalents.tsv"] + b"x\n"}), "sha256"),
    (lambda d: d.update({"eidr-codes.tsv": d["eidr-codes.tsv"].replace(b"\n", b"\r\n")}),
     "sha256"),
    (lambda d: d.pop("deprecated.tsv"), "missing"),
    (lambda d: d.update({"manifest.json": b"{"}), "not valid JSON"),
    (lambda d: d.update({"manifest.json": b'{"files": {}, "schemes": []}'}),
     "registry_fingerprint"),
])
def test_validate_refuses_damage(mangle, said):
    data = _packaged()
    mangle(data)
    with pytest.raises(LanguageCodesError, match=said):
        lc._validate(data)


def test_validate_refuses_a_wrong_row_count_even_with_a_matching_sha256():
    # A manifest whose rows disagree with its own file: one of the two is wrong.
    import json
    data = _packaged()
    man = json.loads(data["manifest.json"])
    man["files"]["deprecated.tsv"]["rows"] += 1
    data["manifest.json"] = json.dumps(man).encode()
    with pytest.raises(LanguageCodesError, match="rows"):
        lc._validate(data)


def test_validate_accepts_the_packaged_set():
    man, rows = lc._validate(_packaged())
    assert man["registry_fingerprint"] == fingerprint()
    assert {n: len(r) for n, r in rows.items()} == {n: man["files"][n]["rows"] for n in TSVS}


# -- the examples (operator D70; LanguageCode's README) --------------------

@pytest.mark.parametrize("code, expected, status", [
    ("cmn", "zh-cmn", "equivalent"),
    ("yue", "zh-yue", "equivalent"),
    ("nan", "zh-nan", "equivalent"),   # D89
    ("hak", "zh-hak", "equivalent"),   # D90
    ("zh", "zh", "eidr"),              # undifferentiated Chinese, its own language
    ("zh-cmn", "zh-cmn", "eidr"),
    ("en-US", "en-US", "eidr"),
    # Not trimmed: out=EIDR's answer was aa, a different language.
    ("aa-DJ", "aa-DJ", "eidr"),
    ("zh-Hant-TW", "zh-Hant-TW", "eidr"),
    ("en-US-POSIX", "en-US-POSIX", "eidr"),
    ("chi", "zh", "equivalent"),       # ISO 639-2/B
    ("zho", "zh", "equivalent"),
    ("de_CH", "de-CH", "equivalent"),  # CLDR spelling, its own row
    ("arq", "ar-DZ", "equivalent"),    # equivalent beats its deprecated DOI row
    ("ca-ES-valencia", "ca-ES-valencia", "eidr"),   # D91
])
def test_examples(code, expected, status):
    r = resolve(code)
    assert (r.eidr_code, r.status) == (expected, status)
    assert eidr_code(code) == expected


@pytest.mark.parametrize("code, expected", [
    ("EN-us", "en-US"), ("ZH-CMN", "zh-cmn"), ("Ca-Es-Valencia", "ca-ES-valencia"),
    ("sw-tz", "sw-TZ"),   # LMT publishes this case row itself
])
def test_a_case_only_difference_is_its_own_status(code, expected):
    # eidr-dq does not report these as a different code.
    r = resolve(code)
    assert (r.status, r.eidr_code) == ("case", expected)
    assert not is_eidr_code(code) and is_eidr_code(expected)


def test_case_insensitive_equivalent_is_still_an_equivalent():
    assert resolve("CMN") == Resolution("CMN", "equivalent", "zh-cmn", ("zh-cmn",))


@pytest.mark.parametrize("code", ["qqq", "", "en-", " en", "en ", "zh-Hant-XX", "english"])
def test_unknown(code):
    # No trimming and no guessing: the registry holds the code or it does not.
    assert resolve(code) == Resolution(code, "unknown", None, ())
    assert eidr_code(code) is None


def test_resolve_refuses_what_is_not_text():
    with pytest.raises(TypeError):
        resolve(None)  # type: ignore[arg-type]


# -- deprecated ------------------------------------------------------------

def test_deprecated_with_one_successor():
    assert resolve("mrd") == Resolution("mrd", "deprecated", "mgp", ("mgp",))
    assert eidr_code("mrd") == "mgp"


def test_deprecated_split_is_never_resolved():
    # sh -> bs|hr|sr: no single successor, so no answer (2026-09-24).
    assert resolve("sh") == Resolution("sh", "deprecated", None, ("bs", "hr", "sr"))
    assert eidr_code("sh") is None
    assert resolve("sh-Cyrl").candidates == ("bs-Cyrl", "sr-Cyrl")


def test_deprecated_without_successor_is_never_und():
    r = resolve("aay")
    assert (r.status, r.eidr_code, r.candidates) == ("deprecated", None, ())


# -- ambiguous strings, and the Arabic codes that no longer are --------------

def _flagged(code: str) -> dict[str, str]:
    return {r["scheme"]: r["eidr_code"] for r in EQUIVS
            if r["code"].lower() == code.lower() and r["ambiguous"] == "1"}


def test_exactly_these_strings_are_marked_ambiguous():
    # Eight in the 2026-12-11 export; the operator's Arabic table (D103) and
    # the de-CH/gsw separation (D95) settled seven. A string reappearing here
    # is a new disagreement between schemes and needs a ruling, not a pin.
    assert {r["code"].lower() for r in EQUIVS if r["ambiguous"] == "1"} == {"sr-me"}


@pytest.mark.parametrize("code, status, target", [
    # The operator's Arabic table (D103), as the 2026-12-13 export carries it.
    # In the 2026-12-11 export the first six answered "ambiguous" (five) or
    # themselves (mey), so a consumer that skipped them now gets an answer.
    ("acm", "equivalent", "ar-IQ"),
    ("acq", "equivalent", "ar-acq"),
    ("afb", "equivalent", "ar-afb"),
    ("apc", "equivalent", "ar-apc"),
    ("ars", "equivalent", "ar-ars"),
    ("mey", "equivalent", "ar-MR"),
    # ISO retired ajp into apc.
    ("ajp", "deprecated", "ar-apc"),
    ("ar-acm", "deprecated", "ar-IQ"),
    # Siculo and Andalusian Arabic have their own codes; the country forms
    # are codes again beside them (below), so the ISO codes stay on these.
    ("sqr", "equivalent", "ar-sqr"),
    ("xaa", "equivalent", "ar-xaa"),
])
def test_the_operators_arabic_table(code, status, target):
    # (ar-ES and ar-IT have their own test below.)
    assert _flagged(code) == {}
    assert resolve(code) == Resolution(code, status, target, (target,))
    assert eidr_code(code) == target
    assert target in EIDR and generic_code(target) == "ar"


@pytest.mark.parametrize("code", ["ar-ES", "ar-IT"])
def test_arabic_as_spoken_in_spain_and_italy_are_codes_again(code):
    # Operator D135 (2026-12-15): "ar-IT and ar-ES look to be valid to me";
    # they are Arabic as spoken in Spain and in Italy today, not the
    # historical Andalusian and Siculo Arabic they were deprecated to on
    # 12-13. Restored in the registry by A120, 2026-12-16. A consumer that
    # cached the 12-13 answer would rewrite a valid code to another language.
    assert resolve(code) == Resolution(code, "eidr", code, (code,))
    assert is_eidr_code(code) and generic_code(code) == "ar"
    assert eidr_code(code) == code


def test_an_ambiguous_string_is_never_chosen(monkeypatch):
    # No string in the 2026-12-13 export is both ambiguous and not an EIDR
    # code, so the refusal is exercised on a table with one flagged by hand:
    # a wrong pick here is silent (a plausible code), which is why it stays
    # tested after the data stopped providing the case.
    t = lc._table()
    monkeypatch.setattr(lc, "_table", lambda: lc._Table(**{
        **{f: getattr(t, f) for f in t.__dataclass_fields__},
        "ambiguous": t.ambiguous | {"arz"}}))
    r = resolve("arz")
    assert (r.status, r.eidr_code) == ("ambiguous", None)
    assert eidr_code("arz") is None


@pytest.mark.parametrize("code, scheme, other", [
    # Each is itself an EIDR code; one scheme's row points elsewhere. The
    # README: the record is already correct, the row is that scheme's outlier.
    ("sr-ME", "LMT", "sr-Latn-ME"),
])
def test_ambiguous_strings_that_are_eidr_codes(code, scheme, other):
    assert _flagged(code) == {scheme: other}
    assert code in EIDR
    assert resolve(code) == Resolution(code, "eidr", code, (code,))
    assert eidr_code(code) == code
    assert resolve(code.upper()).status == "case"
    assert resolve(code, scheme=scheme) == Resolution(code, "equivalent", other, (other,))
    # Another scheme has no row, so the EIDR code answers.
    assert resolve(code, scheme="BCP-47").status == "eidr"


def test_de_ch_and_gsw_are_kept_apart():
    # D95: Swiss Standard German and Swiss German are different languages.
    # LMT's de-CH row said gsw until 2026-12-11; no scheme may say so again.
    for scheme in (None, "LMT"):
        assert resolve("de-CH", scheme=scheme) == Resolution("de-CH", "eidr", "de-CH", ("de-CH",))
        assert resolve("gsw", scheme=scheme) == Resolution("gsw", "eidr", "gsw", ("gsw",))
    assert _flagged("de-CH") == {}


# -- scheme ------------------------------------------------------------------

def test_scheme_must_be_known():
    # A misspelt scheme must not fall back silently to the scheme-less answer.
    with pytest.raises(ValueError, match="scheme must be one of"):
        resolve("cmn", scheme="ISO-639-3")
    assert set(manifest()["schemes"]) | {"DOI"} == set(lc._table().schemes)


def test_doi_scheme_holds_canonical_and_deprecated_codes():
    assert resolve("cmn", scheme="DOI").eidr_code == "zh-cmn"
    assert resolve("arq", scheme="DOI") == Resolution("arq", "deprecated", "ar-DZ", ("ar-DZ",))
    assert resolve("arq", scheme="BCP-47").status == "equivalent"


def test_a_code_with_no_row_in_the_scheme_is_unknown_unless_an_eidr_code():
    assert resolve("cmn", scheme="ISO_639-5").status == "unknown"
    assert resolve("en-US", scheme="ISO_639-5").status == "eidr"


# -- generic_code and iso639_3 ------------------------------------------------

@pytest.mark.parametrize("code, generic", [
    ("zh-cmn", "zh"), ("zh-yue", "zh"), ("cmn-Hans", "zh"), ("ar-EG", "ar"), ("en-US", "en"),
    ("aa-DJ", "aa"), ("de-CH", "de"),
    ("zh", None), ("ar", None), ("en", None), ("ar-MR", "ar"), ("sr-ME", None),
])
def test_generic_code(code, generic):
    assert generic_code(code) == generic


@pytest.mark.parametrize("code, iso", [
    ("en-US", "eng"), ("en", "eng"), ("zh", "zho"), ("zh-cmn", "cmn"), ("cmn-Hans", "cmn"),
    ("ar-EG", "arz"), ("ar-IQ", "acm"), ("aa-DJ", "aar"),
    ("ase-blasl", None), ("fjs", None), ("tpn", None), ("xiw", None),
])
def test_iso639_3(code, iso):
    assert iso639_3(code) == iso


def test_exactly_four_languages_have_no_iso639_3():
    assert sorted(r["eidr_code"] for r in LANGS if not r["iso639_3"]) == [
        "ase-blasl", "fjs", "tpn", "xiw"]


def test_generic_and_iso_are_case_insensitive_and_refuse_non_eidr_codes():
    assert generic_code("ZH-CMN") == "zh" and iso639_3("EN-us") == "eng"
    # cmn is an equivalent, not an EIDR code: None would read as "no generic".
    with pytest.raises(ValueError, match="its EIDR code is 'zh-cmn'"):
        generic_code("cmn")
    with pytest.raises(ValueError, match="not an EIDR language code"):
        iso639_3("qqq")


# -- the surface ---------------------------------------------------------------

def test_statuses_and_resolution():
    assert STATUSES == ("eidr", "case", "equivalent", "deprecated", "ambiguous", "unknown")
    r = resolve("cmn")
    with pytest.raises(FrozenInstanceError):
        r.status = "eidr"  # type: ignore[misc]


def test_module_surface():
    assert set(lc.__all__) == {
        "STATUSES", "LanguageCodesError", "Resolution", "eidr_code", "eidr_code_map",
        "fingerprint", "generic_code", "is_eidr_code", "iso639_3", "manifest", "resolve"}


# -- whole-table invariants -----------------------------------------------------

def _all_strings() -> set[str]:
    out = {r["eidr_code"] for r in LANGS} | {r["canonical_code"] for r in LANGS}
    out |= {r["code"] for r in EQUIVS} | {r["code"] for r in DEPS}
    return out - {""}


def test_every_eidr_code_is_its_own_eidr_code():
    for r in LANGS:
        code = r["eidr_code"]
        assert resolve(code) == Resolution(code, "eidr", code, (code,)), code
        assert is_eidr_code(code)


def test_eidr_codes_are_distinct_ignoring_case():
    # Case-insensitive lookup is only sound if no two EIDR codes differ only
    # in case.
    assert len({c.lower() for c in EIDR}) == len(EIDR)


def test_every_target_is_an_eidr_code():
    for r in EQUIVS:
        assert r["eidr_code"] in EIDR, r
    for r in DEPS:
        for s in filter(None, r["preferred"].split("|")):
            assert s in EIDR, r
    for r in LANGS:
        assert not r["generic_eidr_code"] or r["generic_eidr_code"] in EIDR, r


def test_generic_codes_are_heads():
    # One level: a generic code has no generic code of its own.
    for r in LANGS:
        if r["generic_eidr_code"]:
            assert generic_code(r["generic_eidr_code"]) is None, r


def test_canonical_codes_agree_with_the_scheme_rows():
    # The DOI equivalents the module builds from canonical_code must agree with
    # every scheme row for the same string, or the scheme-less answer would
    # depend on which one was read.
    for r in LANGS:
        if r["canonical_code"]:
            assert r["canonical_code"] not in EIDR
            assert resolve(r["canonical_code"]).eidr_code == r["eidr_code"], r


def test_the_ambiguous_flag_is_exactly_disagreement():
    # The README's definition, recomputed: a string (ignoring case) that maps
    # to more than one EIDR code across the schemes, counting the string
    # itself when it is an EIDR code. The module trusts the flag.
    targets: dict[str, set[str]] = {}
    for r in EQUIVS:
        targets.setdefault(r["code"].lower(), set()).add(r["eidr_code"])
    for c in EIDR:
        if c.lower() in targets:
            targets[c.lower()].add(c)
    disagree = {k for k, v in targets.items() if len(v) > 1}
    flagged = {r["code"].lower() for r in EQUIVS if r["ambiguous"] == "1"}
    assert disagree == flagged
    # And every row of a flagged string carries the flag.
    for r in EQUIVS:
        assert (r["ambiguous"] == "1") == (r["code"].lower() in flagged), r


def test_deprecated_and_equivalent_rows_for_one_string_agree():
    # arq is BCP-47's equivalent of ar-DZ and a deprecated DOI code with
    # successor ar-DZ. The scheme-less lookup reads the equivalent first; that
    # is only harmless while the two agree.
    equiv = {r["code"].lower(): r["eidr_code"] for r in EQUIVS if r["ambiguous"] == "0"}
    for r in DEPS:
        key = r["code"].lower()
        assert key not in {c.lower() for c in EIDR}, r
        if key in equiv:
            assert r["preferred"] == equiv[key], r
    dep: dict[str, set[str]] = {}
    for r in DEPS:
        dep.setdefault(r["code"].lower(), set()).add(r["preferred"])
    assert all(len(v) == 1 for v in dep.values())


def test_case_rows_differ_only_in_case():
    for r in EQUIVS:
        same = r["code"].lower() == r["eidr_code"].lower()
        assert (r["kind"] == "case") == same, r
        if same:
            assert resolve(r["code"]) == Resolution(r["code"], "case", r["eidr_code"],
                                                    (r["eidr_code"],)), r


def test_resolution_invariants_over_every_string():
    for code in _all_strings():
        for spelled in (code, code.upper(), code.lower()):
            r = resolve(spelled)
            assert r.status in STATUSES
            assert (r.eidr_code is not None) == (len(r.candidates) == 1), r
            if r.eidr_code is not None:
                assert is_eidr_code(r.eidr_code), r
                assert r.status != "unknown"
            assert r.status != "unknown", r   # every string in a file is known
            assert eidr_code(spelled) == r.eidr_code


def test_bulk_map_agrees_with_the_single_lookup():
    # Two paths that must agree: a registry sweep with eidr_code_map() and a
    # record check with eidr_code() must never give different answers.
    m = eidr_code_map()
    assert isinstance(m, MappingProxyType)
    for key, answer in m.items():
        assert key == key.lower()
        assert eidr_code(key) == answer
    for code in _all_strings() | {"EN-us", "qqq", "acm", "sh", "sr-ME"}:
        assert m.get(code.lower()) == eidr_code(code), code
    assert set(m.values()) == EIDR
    assert m["acm"] == "ar-IQ" and "sh" not in m and m["mrd"] == "mgp" and m["cmn"] == "zh-cmn"
