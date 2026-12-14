"""eidr_core.merge (S3): the surfaces the fixture corpus cannot pin by itself.

Why (2026-11-26). The golden fixtures (test_merge_pairs.py) pin each rule.
What they cannot see:

* Rule 18 and C5 ``altid_audit`` must agree (merge-rules 3.1; the operator's
  relation-aware rulings of 2026-11-24 live in C5). Two code paths that must
  agree are tested against each other (CLAUDE.md): the same record and the
  same supplied Alt IDs through both, and the additions and the withheld
  values compared.
* The caps come from the schema, and bmr_io carries a transcribed
  ``SCHEMA_MAX``; the two are compared, so a schema update that one path
  sees and the other does not is caught.
* The values pin: a knob or rule change without a spec version bump fails.
* The refusal of a current record without its modification base must be an
  error. ``--replace`` raised while its rules were held (1.0.0); since 1.1.0
  it must run them, and add-only must not.
"""
from __future__ import annotations

import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from eidr_core.altid_audit import AltId, AuditRow, audit_rows
from eidr_core.bmr_io import SCHEMA_MAX
from eidr_core.bmr_map import record_from_row, record_to_xml
from eidr_core.merge import (
    FUZZY_THRESHOLD,
    FUZZY_THRESHOLD_ORG,
    HELD_RULES,
    RULES,
    SPEC_VERSION,
    MergeOptions,
    _cap,
    _distance,
    _within,
    merge,
    spec_values_digest,
)

ROOT = Path(__file__).resolve().parents[1]
E1 = "10.5240/7791-8534-2C23-9030-8610-5"
BASE = {"StructuralType": "Abstraction", "Mode": "AudioVisual", "ReferentType": "Movie",
        "ResourceName": [{"Title": "Example Film", "_lang": "en"}],
        "ReleaseDate": "2001", "CountryOfOrigin": ["US"], "ApproximateLength": "PT90M",
        "Administrators": {"Registrant": "10.5237/A1B2-C3D4"}}


def _xml(alt_ids=(), **over):
    bod = dict(BASE, ID=E1, **over)
    if alt_ids:
        bod["AlternateID"] = [_entry(a) for a in alt_ids]
    return record_to_xml({"SelfDefinedMetadata": {"BaseObjectData": bod}})


def _entry(a: AltId) -> dict:
    return {k: v for k, v in (("AltID", a.value), ("Type", a.alt_type),
                              ("Domain", a.domain or None),
                              ("Relation", a.relation or None)) if v}


def _supplied(alt_ids):
    return {"SelfDefinedMetadata": {"BaseObjectData": dict(
        BASE, AlternateID=[_entry(a) for a in alt_ids])}}


class OneRecordMirror:
    """C5's mirror reads over ONE record's Alt IDs: no other record holds
    anything, so only the on-record and on-row rules can fire -- exactly the
    part rule 18 shares with the audit ladder."""

    def __init__(self, held):
        self.held = held

    def resolve_aliases(self, ids):
        from eidr_core.altid_audit import AliasResolution
        return {i: AliasResolution(i, 0, False) for i in ids}

    def lookup_alt_ids(self, kinds):
        return {}

    def existing_alt_ids(self, ids):
        out: dict = {}
        for a in self.held:
            out.setdefault(E1, {}).setdefault((a.alt_type, a.domain, a.value), set()).add(
                a.relation)
        return out


IMDB = AltId("IMDB", "", "tt0133093")
IMDB2 = AltId("IMDB", "", "tt0234215")
TMDB = AltId("Proprietary", "themoviedb.org/movie", "603")
PBS_A = AltId("Proprietary", "pbs.org", "A1")
PBS_B = AltId("Proprietary", "pbs.org", "B2")
MFD = frozenset({"pbs.org"})

SCENARIOS = {
    "new value": ([IMDB], [TMDB]),
    "present same relation": ([IMDB], [IMDB._replace(relation="IsSameAs")]),
    "present other relation": ([IMDB], [IMDB._replace(relation="Deprecated"), TMDB]),
    "same kind on record": ([IMDB], [IMDB2]),
    "same kind on row": ([], [IMDB, IMDB2]),
    "non-identity rival": ([IMDB], [IMDB2._replace(relation="Deprecated")]),
    "multi-form kind": ([PBS_A], [PBS_B]),
    "two relations on row": ([], [TMDB, TMDB._replace(relation="Deprecated")]),
    "exact repeat on row": ([], [TMDB, TMDB]),
    "deprecated on record, identity offered": ([IMDB._replace(relation="Deprecated")], [IMDB]),
    # 1.1.0: altidtool_io.offered_once and emission_problem are now the one
    # implementation both paths call; these pin that they still agree.
    "repeat under blank and IsSameAs": ([], [TMDB, TMDB._replace(relation="IsSameAs")]),
    "two relations beside a clean value": ([], [IMDB, IMDB._replace(relation="Deprecated"),
                                                TMDB]),
    "short doi offered": ([], [AltId("ShortDOI", "", "10/abc12"), TMDB]),
    "relation outside the schema": ([], [IMDB._replace(relation="Q42"), TMDB]),
}


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_rule_18_agrees_with_the_audit_ladder(name):
    held, offered = SCENARIOS[name]
    rep = merge(_xml(held), _supplied(offered), MergeOptions(multi_form_domains=MFD))
    added = {(c.field, c.new) for c in rep.changes if c.rule == "18"}
    withheld = sorted((c.field, c.code) for c in rep.conflicts)

    row = AuditRow(1, "1", E1, E1, False, alt_ids=tuple(
        a._replace(source=f"Alt ID {i}") for i, a in enumerate(offered, 1)))
    [audit] = audit_rows([row], OneRecordMirror(held), quarantine="alt_id",
                         multi_form_domains=MFD)
    c5_added = {(f"alt_id:{a.alt_type.lower()}|{a.domain.lower()}", a.value)
                for a in audit.additions}
    c5_withheld = sorted((f"alt_id:{f.alt_id.alt_type.lower()}|{f.alt_id.domain.lower()}",
                          f.error_class) for f in audit.findings if f.alt_id is not None)
    assert added == c5_added
    assert withheld == c5_withheld


# 2026-11-29 (BMRtoAltID's handoff of 2026-11-28, section 4): one Alt ID
# offered twice with relations that differ only in case. merge validates
# before it collapses repeats, so it always wrote `Deprecated`; C5 collapsed
# first and, with `deprecated` in the earlier column, kept the copy the
# emission check refuses and wrote nothing. The written LINES are compared,
# relation included, in both column orders and both quarantine modes. The
# findings still differ by design: merge reports the miscased copy as
# ALT_ID_INVALID_RELATION, C5 drops it silently as a repeat.

@pytest.mark.parametrize("order", [("Deprecated", "deprecated"), ("deprecated", "Deprecated"),
                                   ("isSameAs", ""), ("", "isSameAs")])
@pytest.mark.parametrize("quarantine", ["alt_id", "row"])
def test_case_variant_repeats_write_the_same_line_in_merge_and_c5(order, quarantine):
    for base in (IMDB, TMDB):
        offered = [base._replace(relation=rel) for rel in order]
        rep = merge(_xml([]), _supplied(offered), MergeOptions(multi_form_domains=MFD))
        row = AuditRow(1, "1", E1, E1, False, alt_ids=tuple(
            a._replace(source=f"Alt ID {i}") for i, a in enumerate(offered, 1)))
        [audit] = audit_rows([row], OneRecordMirror([]), quarantine=quarantine,
                             multi_form_domains=MFD)
        assert len(rep.altid_lines) == 1
        assert list(rep.altid_lines) == list(audit.lines), (order, base)


# "Alternate No." diverged until 0.8x: bmr_io.SCHEMA_MAX said unbounded
# (md-v2.8 SequenceInfo), the bundled md-v28-eidr.xsd, which carries EIDR's
# redefinitions, says 32. The XSD is the authority; bmr_io now says 32, so
# every family is asserted to agree and no divergence is tolerated.
_FAMILY = {"Original Language": ("base", "OriginalLanguage"),
           "Version Language": ("base", "VersionLanguage"),
           "Alternate Title": ("base", "AlternateResourceName"),
           "Country of Origin": ("base", "CountryOfOrigin"),
           "Associated Org": ("base", "AssociatedOrg"),
           "Alt ID": ("base", "AlternateID"),
           "Director": ("credits", "Director"), "Actor": ("credits", "Actor"),
           "Season Class": ("season", "SeasonClass"),
           "Episode Class": ("episode", "EpisodeClass"),
           "Metadata Authority": ("admins", "MetadataAuthority"),
           "Alternate No.": ("sequence", "AlternateNumber")}


@pytest.mark.parametrize("family", sorted(_FAMILY))
def test_caps_from_the_schema_agree_with_bmr_io(family):
    cap = _cap(*_FAMILY[family])
    expected = SCHEMA_MAX[family]
    assert cap == (float("inf") if expected is None else expected)


def test_values_pin_matches_this_spec_version():
    pins = json.loads((ROOT / "tests" / "merge_rules_values_pin.json").read_text(encoding="utf-8"))
    assert SPEC_VERSION in pins, (
        f"merge-rules {SPEC_VERSION} has no values pin: add \"{SPEC_VERSION}\": "
        f"\"{spec_values_digest()}\" in the same commit as the change")
    assert pins[SPEC_VERSION] == spec_values_digest(), (
        "a knob, the rule order, the held list or the field keys changed without a "
        "merge-rules version bump")


def test_knobs_are_the_dotnet_constants():
    # Reviewable knobs carried verbatim (CompareEidrRecord.cs lines 12-14).
    assert (FUZZY_THRESHOLD, FUZZY_THRESHOLD_ORG) == (4, 6)


def test_comparison_form_folds_diacritics_and_the_dotnet_punctuation():
    assert _distance("Amélie & Co.", "Amelie and Co") == 0
    assert _distance("Spider-Man", "Spider Man") == 0
    assert _distance("«Le Film»", "le film") == 0


@pytest.mark.parametrize("a,b", [
    ("Spider-Man", "Spider Man"), ("John Smith", "Jon Smith"),
    ("Amélie Poulain", "Amelie Poulin"), ("Ab", "Abcdef"), ("Ab", "Abcdefg"),
    ("", "abcd"), ("", "abcde"), ("Kurosawa Akira", "Akira Kurosawa"),
    ("The Long Title of a Film Part One", "The Long Title of a Film"),
    ("x" * 54, "x" * 66), ("Studio Ghibli Inc.", "Studio Ghibli"),
])
@pytest.mark.parametrize("k", [FUZZY_THRESHOLD, FUZZY_THRESHOLD_ORG, 0])
def test_within_agrees_with_the_distance_comparison(a, b, k):
    """FCR BP-05: _within short-circuits on the length difference; it must
    give the threshold comparison's answer for every pair, both ways."""
    assert _within(a, b, k) is (_distance(a, b) <= k)
    assert _within(b, a, k) is (_distance(b, a) <= k)


def test_rule_3_offers_a_supplied_title_flagged_not_generated():
    """FCR BR-10: rule 3 reads SystemGenerated through _generated, like
    rules 1a and post.1, so a "false" flag is not "generated" and the new
    title is offered as an alternate."""
    sup = {"SelfDefinedMetadata": {"BaseObjectData": dict(BASE, ResourceName=[
        {"Title": "A Completely Different Name", "_lang": "en",
         "SystemGenerated": "false"}])}}
    rep = merge(_xml(), sup)
    assert [(c.rule, c.field, c.new) for c in rep.changes] == [
        ("3", "title:alternate", "A Completely Different Name")]


def test_replace_runs_the_replace_class_and_add_only_does_not():
    # 1.1.0 (operator, 2026-11-28, "Ship fixed"): replace=True no longer
    # raises. The same pair must differ by exactly the replace-class edit.
    cur = _xml(ReleaseDate="2003")
    sup = {"SelfDefinedMetadata": {"BaseObjectData": dict(BASE, ReleaseDate="2001")}}
    assert merge(cur, sup).changed is False
    rep = merge(cur, sup, MergeOptions(replace=True))
    assert [(c.rule, c.field, c.new) for c in rep.changes] == [("4", "release_date", "2001")]


def test_nothing_is_held_and_every_rule_runs_somewhere():
    # HELD_RULES emptied in 1.1.0; SetStructuralType retired, not held.
    assert HELD_RULES == ()
    assert "SetStructuralType" not in {name for _, name, _ in RULES}
    import eidr_core.merge as m
    assert [r for r, _, _ in RULES] == list(m._PIPELINE)


def test_altids_only_wins_over_replace():
    cur = _xml(ReleaseDate="2003")
    sup = {"SelfDefinedMetadata": {"BaseObjectData": dict(BASE, ReleaseDate="2001",
                                                          AlternateID=[_entry(TMDB)])}}
    rep = merge(cur, sup, MergeOptions(replace=True, altids_only=True))
    assert [c.rule for c in rep.changes] == ["18"]


def test_current_must_carry_the_modification_base():
    full = record_to_xml({"FullMetadata": {"BaseObjectData": dict(BASE, ID=E1)}},
                         view="FullMetadata")
    with pytest.raises(ValueError, match="SelfDefinedMetadata"):
        merge(full, _supplied([]))


def test_supplied_creation_element_is_read_as_a_self_defined_block():
    sup = record_to_xml(_supplied([TMDB])).replace("SelfDefinedMetadata", "Basic")
    rep = merge(_xml(), sup)
    assert [c.new for c in rep.changes] == ["603"]


def test_report_as_dict_is_json_ready():
    rep = merge(_xml([IMDB]), _supplied([IMDB2, TMDB]), MergeOptions(multi_form_domains=MFD))
    data = json.loads(json.dumps(rep.as_dict()))
    assert data["spec_version"] == SPEC_VERSION and data["changed"] is True
    assert data["changes"][0]["field"] == "alt_id:proprietary|themoviedb.org/movie"
    assert data["conflicts"][0]["code"] == "SAME_KIND_CONFLICT"


def test_no_change_means_no_merged_xml():
    rep = merge(_xml(), _supplied([]))
    assert rep.changed is False and rep.merged_xml is None


def test_multi_form_list_is_read_only_when_a_proprietary_identity_needs_it(monkeypatch):
    # A vendored copy cannot read the list; it must not fail on a record whose
    # Alt IDs never need rule 6's Proprietary exemption.
    import eidr_core.merge as m

    def boom():
        raise RuntimeError("vendored copy")
    monkeypatch.setattr(m, "multi_form_domains", boom)
    assert merge(_xml([IMDB]), _supplied([IMDB2])).conflicts[0].code == "SAME_KIND_CONFLICT"
    with pytest.raises(RuntimeError):
        merge(_xml(), _supplied([TMDB]))


def test_pin_file_digests_are_sha256():
    pins = json.loads((ROOT / "tests" / "merge_rules_values_pin.json").read_text(encoding="utf-8"))
    assert all(len(v) == len(hashlib.sha256().hexdigest())
               for k, v in pins.items() if not k.startswith("_"))


# -- merge-rules 1.2.0 (0.97.0): the modification base, and the full view for
# comparison only (OC-22, OC-20). A value the result carries must come from the
# base or the supplied record, never from the full view alone: the .NET tool
# merged into FullMetadata and submitted inherited values as the record's own.

_PARENT = "10.5240/0D7A-3B2C-1E5F-8A90-6C4D-K"
_FULL_ONLY = {"OriginalLanguage": [{"value": "ja", "_mode": "Audio"}],
              "CountryOfOrigin": ["JP"], "Mode": "Audio", "ReleaseDate": "1999-09-09",
              "ApproximateLength": "PT47M",
              "AssociatedOrg": [{"_idType": "EIDRPartyID", "_organizationID": "10.5237/FULL-ONLY",
                                 "_role": "producer", "DisplayName": "Full Only Pictures"}],
              "Credits": {"Director": [{"DisplayName": "Ozu Inherited"}],
                          "Actor": [{"DisplayName": "Hara Inherited"}]}}


def _episode(view, bod_over, *, extra=True):
    bod = {"ID": E1, "StructuralType": "Abstraction", "ReferentType": "TV",
           "ResourceName": [{"Title": "Pilot", "_lang": "en"}],
           "Administrators": {"Registrant": "10.5237/A1B2-C3D4"}, **bod_over}
    block = {"BaseObjectData": bod}
    if extra:
        block["ExtraObjectMetadata"] = {"EpisodeInfo": {"Parent": _PARENT}}
    return record_to_xml({view: block}, view=view)


@pytest.mark.parametrize("supplied", [
    {},                                                   # nothing offered
    {"CountryOfOrigin": ["FR"], "OriginalLanguage": [{"value": "fr", "_mode": "Audio"}],
     "Credits": {"Director": [{"DisplayName": "Agnes Varda"}]}},   # new, lacking inherited
    {"Mode": "AudioVisual", "ReleaseDate": "1998-01-01", "ApproximateLength": "PT43M"},
    {"AssociatedOrg": [{"_role": "distributor", "DisplayName": "Other Films"}]},
])
def test_the_result_never_holds_a_value_only_the_full_view_has(supplied):
    base = _episode("SelfDefinedMetadata", {})
    full = _episode("FullMetadata", _FULL_ONLY)
    sup = _episode("SelfDefinedMetadata", supplied)
    rep = merge(base, sup, MergeOptions(replace=True), full=full)
    out = rep.merged_xml or base
    for needle in ("ja", "JP", "1999-09-09", "PT47M", "FULL-ONLY", "Full Only Pictures",
                   "Ozu Inherited", "Hara Inherited"):
        assert f">{needle}<" not in out and f'"{needle}"' not in out, needle
    assert "<Mode>Audio</Mode>" not in out


def test_a_full_metadata_is_never_accepted_as_the_base():
    with pytest.raises(ValueError, match="modification base"):
        merge(_episode("FullMetadata", _FULL_ONLY), _episode("SelfDefinedMetadata", {}))


@pytest.mark.parametrize("extra", ["RT:Podcast", "RT:Podcast;", " RT:Podcast ; "])
def test_registrant_extra_final_pair_may_lack_its_semicolon(extra):
    """OC-21: read either way; every pair the merge writes ends with ';'."""
    rep = merge(_xml(RegistrantExtra=extra), _xml(RegistrantExtra="XY:Z"))
    assert "<RegistrantExtra>RT:Podcast; XY:Z;</RegistrantExtra>" in (rep.merged_xml or "")
    assert not [s for s in rep.skipped if s.rule == "17"]


# -- merge-rules 1.3.0 (0.100.0): operator D67 "(a)", 2026-12-09. OC-19's guard
# (a row length that is a multiple of 10 minutes is an estimate) protected only
# a length the record holds itself; an Episode inheriting 30 minutes took a
# differing round row length (40) as its own. The fixtures pin each case once;
# this table runs every case in BOTH modes, because the inherited add runs in
# add-only and under --replace alike while the own-length replace does not, and
# a guard placed on one branch only would pass the fixtures of the other.

@pytest.mark.parametrize("replace", [False, True])
@pytest.mark.parametrize("held, row, extra, want", [
    # held: "own" = the record's own length; "inherited" = FullMetadata only;
    # "none" = FullMetadata given without a length (nothing to override).
    ("inherited", "PT40M", None, {False: "skip", True: "skip"}),        # round: D67, new
    ("inherited", "PT45M", None, {False: "add", True: "add"}),          # non-round: as 1.2.0
    ("inherited", "PT45M", "AL:Pro;", {False: "skip", True: "skip"}),   # flagged: as 1.2.0
    ("inherited", "PT30M", None, {False: None, True: None}),            # identical: as 1.2.0
    ("none", "PT40M", None, {False: "add", True: "add"}),               # nothing inherited
    ("own", "PT40M", None, {False: None, True: "skip"}),                # self-held: unchanged
    ("own", "PT45M", None, {False: None, True: "replace"}),             # self-held: unchanged
])
def test_round_row_length_never_overrides_an_inherited_length(held, row, extra, want, replace):
    own = {"ApproximateLength": "PT30M"} if held == "own" else {}
    full_len = {"ApproximateLength": "PT30M"} if held == "inherited" else {}
    base = _episode("SelfDefinedMetadata", own)
    full = _episode("FullMetadata", {**full_len, "ReleaseDate": "2010-01-01"})
    sup = _episode("SelfDefinedMetadata", {"ApproximateLength": row,
                                           **({"RegistrantExtra": extra} if extra else {})})
    rep = merge(base, sup, MergeOptions(replace=replace), full=full)
    actions = [c.action for c in rep.changes if c.field == "approximate_length"]
    skips = [s for s in rep.skipped if s.rule == "15"]
    expect = want[replace]
    if expect == "skip":
        assert not actions and len(skips) == 1
    elif expect is None:
        assert not actions and not skips
    else:
        assert actions == [expect] and not skips


# -- data the record holds and the sheet does not address survives a merge
# (operator, 2026-12-13: "For Merge, keep it if it already exists in the record
# (Merge does not silently delete data)"). merge() writes the WHOLE record back,
# so a value its reader drops is deleted from the registry by any merge that
# changes something else; the output stays a plausible record, so only a test
# sees the loss. Each case below reads registry-shaped XML, merges a sheet row
# that changes something unrelated, and compares the result with the input.

_EIDR_NS = "{http://www.eidr.org/schema}"
_MD_NS = "{http://www.movielabs.com/schema/md/v2.8/md}"


def _registry_self(langs: str, orgs: str = "", mode: str = "AudioVisual") -> str:
    """A SelfDefinedMetadata as the registry writes it (attribute order and
    the md: names of the 2.7.0 schema), with the given language and org
    elements."""
    return ('<SelfDefinedMetadata xmlns="http://www.eidr.org/schema" '
            'xmlns:md="http://www.movielabs.com/schema/md/v2.8/md">'
            f'<BaseObjectData><ID>{E1}</ID><StructuralType>Abstraction</StructuralType>'
            f'<Mode>{mode}</Mode><ReferentType>Movie</ReferentType>'
            '<ResourceName lang="en" titleClass="release">Example Film</ResourceName>'
            f'{langs}{orgs}<ReleaseDate>2001</ReleaseDate><CountryOfOrigin>US</CountryOfOrigin>'
            '<ApproximateLength>PT90M</ApproximateLength>'
            '<Administrators><Registrant>10.5237/A1B2-C3D4</Registrant></Administrators>'
            '</BaseObjectData></SelfDefinedMetadata>')


def _langs(xml: str, name: str) -> list[tuple[str | None, str | None, str | None]]:
    """(code, mode, type) per language element, in document order."""
    bod = ET.fromstring(xml).find(f"{_EIDR_NS}BaseObjectData")
    assert bod is not None
    return [(e.text, e.get("mode"), e.get("type")) for e in bod.findall(f"{_EIDR_NS}{name}")]


def test_a_merge_keeps_each_language_type_on_its_own_entry():
    """A Type stays on the entry with the same code and mode, wherever the sheet
    lists that language; a language the sheet adds gets none."""
    cur = _registry_self('<OriginalLanguage mode="Audio" type="primary">en</OriginalLanguage>'
                         '<OriginalLanguage mode="Audio" type="secondary">de</OriginalLanguage>'
                         '<OriginalLanguage mode="Visual">en</OriginalLanguage>')
    # The sheet lists the record's languages in another order, plus a new one.
    row = {"Structural Type": "Abstraction", "Referent Type": "Movie", "Title": "Example Film",
           "Original Language 1": "fr", "Language Mode 1": "Audio",
           "Original Language 2": "de", "Language Mode 2": "Audio",
           "Original Language 3": "en", "Language Mode 3": "Audio"}
    rep = merge(cur, record_from_row(row, "non_episodic", order="sheet"))
    assert rep.changed and rep.merged_xml is not None
    assert _langs(rep.merged_xml, "OriginalLanguage") == [
        ("en", "Audio", "primary"), ("de", "Audio", "secondary"), ("en", "Visual", None),
        ("fr", "Audio", None)]


def test_a_supplied_language_type_is_never_written():
    """No code path sets or changes a Type: a supplied XML record that states
    one neither adds it to a new entry nor replaces the record's own."""
    cur = _registry_self('<VersionLanguage mode="Audio" type="primary">en</VersionLanguage>')
    sup = _registry_self('<VersionLanguage mode="Audio" type="secondary">en</VersionLanguage>'
                         '<VersionLanguage mode="Audio" type="primary">fr</VersionLanguage>')
    rep = merge(cur, sup)
    assert rep.merged_xml is not None
    assert _langs(rep.merged_xml, "VersionLanguage") == [("en", "Audio", "primary"),
                                                         ("fr", "Audio", None)]


def test_rule_2_visual_keeps_the_type_of_the_entry_it_re_modes():
    """ReplaceMode's Visual pass changes an entry's mode, not its Type, and the
    duplicate it makes goes (the first copy, with its Type, stays)."""
    cur = _registry_self('<OriginalLanguage mode="Audio" type="primary">en</OriginalLanguage>'
                         '<OriginalLanguage mode="Visual">en</OriginalLanguage>')
    sup = _registry_self("", mode="Visual")
    rep = merge(cur, sup, MergeOptions(replace=True))
    assert rep.merged_xml is not None
    assert _langs(rep.merged_xml, "OriginalLanguage") == [("en", "Visual", "primary")]


def test_a_merge_keeps_every_name_part_of_an_associated_org():
    org = ('<AssociatedOrg idType="EIDRPartyID" organizationID="10.5237/2FE2-24F2" '
           'role="producer"><md:DisplayName>20th Century Fox Film Corporation</md:DisplayName>'
           '<md:SortName>Twentieth Century Fox</md:SortName>'
           '<md:AlternateName>Twentieth Century-Fox</md:AlternateName>'
           '<md:AlternateName>Fox</md:AlternateName></AssociatedOrg>')
    cur = _registry_self("", org)
    rep = merge(cur, _xml(CountryOfOrigin=["US", "GB"]))   # an unrelated change
    assert rep.changed and rep.merged_xml is not None
    bod = ET.fromstring(rep.merged_xml).find(f"{_EIDR_NS}BaseObjectData")
    assert bod is not None
    (out,) = bod.findall(f"{_EIDR_NS}AssociatedOrg")
    assert dict(out.attrib) == {"idType": "EIDRPartyID", "organizationID": "10.5237/2FE2-24F2",
                                "role": "producer"}
    assert [(c.tag, c.text) for c in out] == [
        (f"{_MD_NS}DisplayName", "20th Century Fox Film Corporation"),
        (f"{_MD_NS}SortName", "Twentieth Century Fox"),
        (f"{_MD_NS}AlternateName", "Twentieth Century-Fox"),
        (f"{_MD_NS}AlternateName", "Fox")]
