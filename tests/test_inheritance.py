"""Full-record construction — the specification, and the defects it closes.

Every implementation that existed before this module was wrong in some way
(see the module docstring), so these tests are written against the SCHEMA
and the operator's rules, not against either prior implementation. Where a
test pins a defect, it names it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pytest

from eidr_core.inheritance import (
    BUILT_RECORD_ATTRS,
    INHERITABLE_FIELDS,
    NEVER_INHERITED,
    TitleConstructionError,
    build_full_base,
    build_full_record,
    has_user_supplied_title,
    is_absent,
    provenance,
    system_generated_title,
)

# --- the field policy -------------------------------------------------------

def test_administrators_is_never_inheritable():
    """XML_to_JSON's defect 1, pinned.

    The schema comments the exclusion on the field itself: "Administrators
    isn't inherited because it contains the registrant". A child that
    inherits it asserts it was registered by whoever registered its parent
    — and BMR-Review's match-audit reads Registrant to decide which member
    to notify about a mis-assigned ID.
    """
    assert "Administrators" in NEVER_INHERITED
    assert "Administrators" not in INHERITABLE_FIELDS


@pytest.mark.parametrize("f", ["ID", "AlternateID", "Description",
                               "RegistrantExtra", "AlternateResourceName"])
def test_the_rest_of_the_never_inherited_set(f):
    assert f in NEVER_INHERITED and f not in INHERITABLE_FIELDS


@pytest.mark.parametrize("f", [
    "StructuralType", "Mode", "ReferentType", "ResourceName",
    "OriginalLanguage", "VersionLanguage",
    "AssociatedOrg", "ReleaseDate", "CountryOfOrigin", "Status",
    "ApproximateLength", "Credits",
])
def test_the_inheritable_set_is_complete(f):
    # Asserted in full rather than spot-checked: XML_to_JSON carried only 6
    # of these, and the ones it lacked were the defect.
    assert f in INHERITABLE_FIELDS


def test_the_inheritable_set_has_exactly_twelve_fields():
    # A count, so ADDING one is as loud as removing one. It was 13 until
    # 2026-08-30, when the operator corrected AlternateResourceName out.
    assert len(INHERITABLE_FIELDS) == 12


def test_only_the_primary_title_inherits():
    """Operator, 2026-08-30, correcting the schema summary this was seeded from.

    A child does not acquire its parent's ALTERNATE titles -- only the
    primary one.
    """
    assert "ResourceName" in INHERITABLE_FIELDS
    assert "AlternateResourceName" not in INHERITABLE_FIELDS
    full, _ = build_full_base(
        {}, {"ResourceName": [{"Title": "P"}],
             "AlternateResourceName": [{"Title": "P Alt"}]}, "Edit")
    assert "AlternateResourceName" not in full


def test_the_two_sets_do_not_overlap():
    assert not (INHERITABLE_FIELDS & NEVER_INHERITED)


# --- system-generated titles ------------------------------------------------

# The classes are the registry's (0.75.0): series numeric for the numbered
# forms, series date for the bracket forms, over every generated title in
# the mirror (2026-11-15, 0 exceptions). "season numeric", which this module
# wrote for every Episode until then, is not in the schema's enumeration.
@pytest.mark.parametrize("ctype,kw,expected,klass", [
    ("Season", {"sequence_number": "6"}, "30 Something: Season 6", "series numeric"),
    ("Season", {"release_date": "2006"}, "30 Something [2006]", "series date"),
    ("Episode", {"distribution_number": "1"}, "30 Something: Episode 1", "series numeric"),
    ("Episode", {"release_date": "2023-04-07"}, "30 Something [2023-04-07]", "series date"),
])
def test_all_four_registry_patterns(ctype, kw, expected, klass):
    assert system_generated_title("30 Something", ctype, **kw) == (expected, klass)


def test_the_number_wins_over_the_date():
    # The date form is the FALLBACK, not an alternative.
    assert system_generated_title(
        "S", "Season", sequence_number="2", release_date="1999",
    ) == ("S: Season 2", "series numeric")


def test_the_date_fallback_is_the_defect_that_left_children_untitled():
    """XML_to_JSON's defect 2, pinned.

    Its `_construct_child_title` implemented only the numbered rows and
    returned None otherwise, so a Season with no Sequence Number got NO
    title. An untitled child drops the field the de-dup engine weights most
    heavily (70 Basic / 40 Episode), so a genuine duplicate loses its
    strongest signal.
    """
    assert system_generated_title("S", "Season", release_date="2006") is not None
    assert system_generated_title("S", "Episode", release_date="2006") is not None


def test_no_number_and_no_date_yields_nothing():
    assert system_generated_title("S", "Season") is None
    assert system_generated_title("", "Season", sequence_number="1") is None


def test_types_that_get_no_constructed_title():
    for ctype in ("Edit", "Clip", "Manifestation", "Basic", "Series"):
        assert system_generated_title("S", ctype, sequence_number="1") is None


# --- shape 1: registry JSON -------------------------------------------------

PARENT = {
    "ResourceName": [{"Title": "The Series", "TitleClass": "resource name"}],
    "Mode": "AudioVisual",
    "ReferentType": "Series",
    "CountryOfOrigin": ["US"],
    "ReleaseDate": "2001",
    "Administrators": {"Registrant": "10.5237/PARENT-PARTY"},
    "AlternateID": [{"AltID": "tt0000001"}],
    "Description": "parent description",
}


def test_json_child_inherits_the_allowed_fields():
    full, prov = build_full_base({"StructuralType": "Abstraction"}, PARENT, "Edit")
    assert full["Mode"] == "AudioVisual"
    assert full["CountryOfOrigin"] == ["US"]
    assert prov["Mode"] == "inherited"
    assert prov["StructuralType"] == "self"


def test_json_child_does_not_inherit_administrators_altid_or_description():
    full, _ = build_full_base({}, PARENT, "Edit")
    for forbidden in ("Administrators", "AlternateID", "Description"):
        assert forbidden not in full, f"{forbidden} must not be inherited"


def test_json_self_defined_values_are_never_overwritten():
    full, prov = build_full_base({"Mode": "Audio"}, PARENT, "Edit")
    assert full["Mode"] == "Audio"
    assert prov["Mode"] == "self"


def test_json_edit_inherits_the_parent_title_verbatim():
    full, prov = build_full_base({}, PARENT, "Edit")
    assert full["ResourceName"][0]["Title"] == "The Series"
    assert prov["ResourceName"] == "inherited"


def test_json_season_gets_a_constructed_title_not_the_parents():
    full, prov = build_full_base({}, PARENT, "Season",
                                 extra={"SequenceNumber": "6"})
    assert full["ResourceName"] == [{
        "Title": "The Series: Season 6",
        "TitleClass": "series numeric",
        "SystemGenerated": "true",
    }]
    assert prov["ResourceName"] == "system"


def test_json_season_without_a_number_falls_back_to_the_date():
    full, _ = build_full_base({}, PARENT, "Season",
                              extra={"ReleaseDate": "2006"})
    assert full["ResourceName"][0]["Title"] == "The Series [2006]"


def test_a_child_with_no_number_and_no_date_of_its_own_raises_not_borrows():
    """The date fallback may NOT be reached through an INHERITED date.

    Operator ruling 2026-08-30: titles are generated BEFORE inheritance, from
    data guaranteed present in the child. This test asserted the opposite
    until that ruling, and the old behaviour was wrong on its own terms --
    the date pattern exists to tell SIBLINGS apart, so sourcing the date from
    the shared parent makes every sibling collide on one string: a false
    de-dup signal produced by the module meant to make children comparable.

    PARENT carries ReleaseDate 2001; this child gives neither number nor date.
    """
    with pytest.raises(TitleConstructionError) as caught:
        build_full_base({}, PARENT, "Season")
    exc = caught.value

    # RULE 2 fails loudly rather than leaving a child untitled -- and the
    # partial is complete in every field EXCEPT the title, which is why it is
    # a `partial`. Inheritance still ran before the raise, so a caller that
    # proceeds need not re-derive it through a second path. XML_to_JSON's
    # fallback handler depends on exactly this.
    assert exc.partial["ReleaseDate"] == PARENT["ReleaseDate"]
    assert exc.partial["Mode"] == PARENT["Mode"]
    assert exc.provenance["ReleaseDate"] == "inherited"

    # The title is ABSENT, never the parent's. Copying the parent's title in
    # would give the child a Full title byte-identical to its own parent's --
    # a false parent-child duplicate for the de-dup engine -- carrying the
    # parent's SystemGenerated="false" and so asserting a human-supplied
    # title nobody supplied. XML_to_JSON pinned this leak; eidr-core
    # reintroduced it for one commit on 2026-08-30 and its test caught it.
    assert "ResourceName" not in exc.partial
    assert "ResourceName" not in exc.provenance


def test_both_shapes_agree_that_an_inherited_date_cannot_title_a_child():
    """The ordering must hold in BOTH adapters.

    This is the probe the previous cycle lacked. Both adapters generated
    AFTER inheriting, so they agreed with each other: every cross-shape
    determinism test passed while both were wrong, which is how the defect
    survived to be reported by a consumer instead of caught here. Reverting
    either adapter alone now reddens this.
    """
    with pytest.raises(TitleConstructionError):
        build_full_base({}, PARENT, "Season")
    with pytest.raises(TitleConstructionError):
        build_full_record(_Rec(creation_type="Season"), _parent_rec(),
                          creation_type="Season")


def test_a_childs_own_date_still_titles_it():
    """The date pattern is untouched when the date is the child's OWN."""
    full, _ = build_full_base({"ReleaseDate": "2006"}, PARENT, "Season")
    assert full["ResourceName"][0]["Title"] == "The Series [2006]"

    rec = build_full_record(_Rec(creation_type="Season", release_date="2006"),
                            _parent_rec(), creation_type="Season")
    assert rec.titles[0].text == "The Series [2006]"


def test_a_generated_title_blocks_inheriting_the_parents_title():
    """Ordering consequence: the generated title is data, so it blocks.

    Season 2 keeps "The Series: Season 2" -- the field loop, reaching
    ResourceName afterwards, must not overwrite it with the parent's title.
    """
    full, prov = build_full_base({}, PARENT, "Season",
                                 extra={"SequenceNumber": "2"})
    assert full["ResourceName"][0]["Title"] == "The Series: Season 2"
    assert prov["ResourceName"] == "system"


def test_siblings_with_numbers_do_not_collide():
    """The point of the ruling, stated as a test."""
    made = {
        n: build_full_base(
            {}, PARENT, "Season", extra={"SequenceNumber": n},
        )[0]["ResourceName"][0]["Title"]
        for n in ("1", "2", "3")
    }
    assert len(set(made.values())) == 3


def test_an_explicit_extra_date_outranks_an_inherited_one():
    """Precedence, pinned after trying it the other way round.

    XML_to_JSON flagged that the two adapters resolve this in opposite
    orders and offered consistency as optional. Aligning to record-first
    was tried and is wrong: by the time the title is built, the record's
    ReleaseDate may itself have been INHERITED from the parent, so
    record-first lets an inherited value outrank an argument the caller
    passed specifically to build this title. PARENT carries 2001; the
    caller says 2006; the caller wins.
    """
    full, _ = build_full_base({}, PARENT, "Season",
                              extra={"ReleaseDate": "2006"})
    assert full["ResourceName"][0]["Title"] == "The Series [2006]"


def test_json_no_parent_returns_self_unchanged():
    self_base = {"Mode": "Audio"}
    full, prov = build_full_base(self_base, None, "Season")
    assert full == self_base
    assert prov == {"Mode": "self"}


def test_json_build_does_not_mutate_its_inputs():
    self_base = {"Mode": "Audio"}
    parent = dict(PARENT)
    build_full_base(self_base, parent, "Edit")
    assert self_base == {"Mode": "Audio"}
    assert parent == PARENT


def test_json_inherited_containers_are_copied_not_aliased():
    full, _ = build_full_base({}, PARENT, "Edit")
    full["CountryOfOrigin"].append("FR")
    assert PARENT["CountryOfOrigin"] == ["US"], "parent was mutated through an alias"


def test_json_zero_is_not_treated_as_absent():
    # A real ApproximateLength of 0 must not be overwritten by the parent's.
    full, prov = build_full_base({"ApproximateLength": 0},
                                 {"ApproximateLength": 120}, "Edit")
    assert full["ApproximateLength"] == 0
    assert prov["ApproximateLength"] == "self"


# --- shape 2: record objects ------------------------------------------------

@dataclass
class _Title:
    text: str
    lang: str | None = None
    title_class: str | None = None
    system_generated: bool = False
    self_defined: bool = True
    is_resource: bool = False


@dataclass
class _Rec:
    creation_type: str = "Basic"
    structural_type: str | None = None
    mode: str | None = None
    referent_type: str | None = None
    release_date: str | None = None
    length_minutes: float | None = None
    sequence_number: str | None = None
    distribution_number: str | None = None
    time_slot: str | None = None
    end_date: str | None = None
    titles: list = field(default_factory=list)
    countries: list = field(default_factory=list)
    original_languages: list = field(default_factory=list)
    version_languages: list = field(default_factory=list)
    assoc_orgs: list = field(default_factory=list)
    directors: list = field(default_factory=list)
    actors: list = field(default_factory=list)
    alt_ids: list = field(default_factory=list)


def _parent_rec():
    return _Rec(creation_type="Series", mode="AudioVisual",
                referent_type="Series", release_date="2001",
                length_minutes=45.0, countries=["US"],
                directors=[_Title(text="A Director")],
                titles=[_Title(text="The Series", is_resource=True)])


def test_built_record_attrs_names_every_attribute_the_builder_assigns():
    """A caller copying the build back in place must miss nothing.

    Compared, not listed: an empty child under a parent populated in every
    inheritable attribute, plus a Season so the title logic writes
    ``titles``; every attribute whose value object changed must be in the
    export. Also the converse: every exported name is one the builder can
    assign on the default mapping (FCR bmr-AA-19).
    """
    parent = _Rec(creation_type="Series", structural_type="Abstraction",
                  mode="AudioVisual", referent_type="Series",
                  release_date="2001", length_minutes=45.0,
                  titles=[_Title(text="The Series", is_resource=True)],
                  countries=["US"], original_languages=["en"],
                  version_languages=["en"], assoc_orgs=["Org"],
                  directors=[_Title(text="A Director")],
                  actors=[_Title(text="An Actor")], alt_ids=["x"])
    parent.status = "valid"
    child = _Rec(creation_type="Season", sequence_number="6")
    child.status = None
    full = build_full_record(child, parent, "Season")
    changed = {a for a in vars(child) if getattr(full, a) != getattr(child, a)}
    assert changed <= set(BUILT_RECORD_ATTRS), changed - set(BUILT_RECORD_ATTRS)
    assert changed == set(BUILT_RECORD_ATTRS)
    assert tuple(sorted(BUILT_RECORD_ATTRS)) == BUILT_RECORD_ATTRS
    assert "alt_ids" not in BUILT_RECORD_ATTRS


def test_record_inherits_scalars_the_old_paths_disagreed_about():
    """BMR-Review had TWO paths that disagreed: reconstruct_full inherited
    mode/referent_type but not release_date; inherit.materialize the
    reverse. One record scored differently depending on which built it.
    All three are inherited here."""
    full = build_full_record(_Rec(creation_type="Edit"), _parent_rec(), "Edit")
    assert full.mode == "AudioVisual"
    assert full.referent_type == "Series"
    assert full.release_date == "2001"
    prov = provenance(full)
    assert prov["Mode"] == prov["ReferentType"] == prov["ReleaseDate"] == "inherited"


def test_record_provenance_covers_scalars_the_model_cannot_flag():
    # The whole point of the map: CanonicalRecord has no self_defined flag on
    # release_date or length_minutes.
    prov = provenance(build_full_record(_Rec(creation_type="Edit"),
                                        _parent_rec(), "Edit"))
    assert prov["ReleaseDate"] == "inherited"
    assert prov["ApproximateLength"] == "inherited"


def test_record_self_defined_wins_and_is_reported_as_self():
    child = _Rec(creation_type="Edit", mode="Audio")
    prov = provenance(build_full_record(child, _parent_rec(), "Edit"))
    assert prov["Mode"] == "self"


def test_record_inherited_elements_are_marked_not_self_defined():
    full = build_full_record(_Rec(creation_type="Edit"), _parent_rec(), "Edit")
    assert full.directors[0].self_defined is False


def test_record_season_gets_a_constructed_system_generated_title():
    child = _Rec(creation_type="Season", sequence_number="6")
    full = build_full_record(child, _parent_rec(), "Season")
    assert [t.text for t in full.titles] == ["The Series: Season 6"]
    assert full.titles[0].system_generated is True
    assert full.titles[0].self_defined is False
    assert provenance(full)["ResourceName"] == "system"


def test_record_episode_falls_back_to_the_date():
    child = _Rec(creation_type="Episode", release_date="2023-04-07")
    full = build_full_record(child, _parent_rec(), "Episode")
    assert full.titles[0].text == "The Series [2023-04-07]"


def test_record_a_child_that_supplied_its_own_title_keeps_it():
    child = _Rec(creation_type="Season", sequence_number="6",
                 titles=[_Title(text="Given Title", is_resource=True)])
    full = build_full_record(child, _parent_rec(), "Season")
    assert full.titles[0].text == "Given Title"
    assert provenance(full)["ResourceName"] == "self"


def test_record_edit_inherits_the_parent_title():
    full = build_full_record(_Rec(creation_type="Edit"), _parent_rec(), "Edit")
    assert full.titles[0].text == "The Series"
    assert full.titles[0].self_defined is False
    assert provenance(full)["ResourceName"] == "inherited"


def test_record_build_does_not_mutate_the_input():
    child = _Rec(creation_type="Edit")
    build_full_record(child, _parent_rec(), "Edit")
    assert child.mode is None and child.titles == []


def test_record_no_parent_is_safe():
    full = build_full_record(_Rec(creation_type="Season"), None, "Season")
    assert full.mode is None
    assert provenance(full) == {}


def test_provenance_of_a_record_we_did_not_build_is_empty_not_wrong():
    # Absence must read as "unknown", never as "self-defined".
    assert provenance(_Rec()) == {}


def test_creation_type_defaults_to_the_records_own():
    child = _Rec(creation_type="Season", sequence_number="2")
    full = build_full_record(child, _parent_rec())     # no explicit ctype
    assert full.titles[0].text == "The Series: Season 2"


# ---------------------------------------------------------------------------
# The one rule, applied to the thirteenth field too (raised by XML_to_JSON,
# operator ruling 2026-08-30).
#
# "If the self-defined record does not provide a title, then it is
# system-generated ... If a record has a user-supplied title, then it must
# never be replaced with a system-generated title. (Just as user-supplied data
# must never be replaced with inherited data.)"
#
# The JSON adapter honoured that for twelve fields and broke it on the
# thirteenth: `build_full_base` overwrote a submitted ResourceName
# unconditionally, while `build_full_record` guarded it. Two adapters in ONE
# file disagreeing is the exact failure the module docstring cites as its
# reason to exist. It went unnoticed because only the object shape had a test
# -- so both shapes are pinned here now.
# ---------------------------------------------------------------------------

def test_json_a_child_that_supplied_its_own_title_keeps_it():
    full, prov = build_full_base(
        {"ResourceName": [{"Title": "My Hand-Written Season Title"}]},
        PARENT, "Season", extra={"SequenceNumber": "6"})
    assert full["ResourceName"][0]["Title"] == "My Hand-Written Season Title"
    assert prov["ResourceName"] == "self"


def test_json_an_empty_title_list_still_counts_as_absent():
    # The emptiness rule, not truthiness: [] means "not provided".
    full, prov = build_full_base({"ResourceName": []}, PARENT, "Season",
                                 extra={"SequenceNumber": "6"})
    assert full["ResourceName"][0]["Title"] == "The Series: Season 6"
    assert prov["ResourceName"] == "system"


def test_both_adapters_agree_on_a_supplied_title():
    """The divergence itself, asserted across shapes.

    Neither adapter's own test can catch this -- only comparing them can.
    """
    json_full, json_prov = build_full_base(
        {"ResourceName": [{"Title": "Mine"}]}, PARENT, "Season",
        extra={"SequenceNumber": "6"})
    rec = _Rec(creation_type="Season", sequence_number="6",
               titles=[_Title(text="Mine", is_resource=True)])
    rec_full = build_full_record(rec, _parent_rec(), "Season")

    assert json_full["ResourceName"][0]["Title"] == rec_full.titles[0].text == "Mine"
    assert json_prov["ResourceName"] == provenance(rec_full)["ResourceName"] == "self"


def test_both_adapters_agree_on_generating_when_none_supplied():
    json_full, json_prov = build_full_base({}, PARENT, "Season",
                                           extra={"SequenceNumber": "6"})
    rec_full = build_full_record(_Rec(creation_type="Season",
                                      sequence_number="6"),
                                 _parent_rec(), "Season")
    assert json_full["ResourceName"][0]["Title"] == rec_full.titles[0].text
    assert json_prov["ResourceName"] == provenance(rec_full)["ResourceName"] == "system"


# --- is_absent is public policy, not a helper ------------------------------

@pytest.mark.parametrize("value", [None, "", "   ", [], {}, ()])
def test_absent_values(value):
    assert is_absent(value) is True


@pytest.mark.parametrize("value", [0, False, 0.0, "x", [0], {"a": 1}])
def test_present_values_including_falsy_ones(value):
    # The reason this is exported: a plain truthiness test breaks the rule in
    # BOTH directions on 0 -- replacing a self-defined 0, and refusing to
    # inherit a legitimate one. XML_to_JSON had to copy the logic because it
    # was private.
    assert is_absent(value) is False


# ---------------------------------------------------------------------------
# Rule 2 is a GUARANTEE, so violating it is an error, not a quiet no-op.
#
# "The parent record will always have a title and the current record will
# always have the data necessary to generate a title" (operator, 2026-08-30).
# Returning None there would leave the child untitled, which drops the
# heaviest-weighted comparison field -- the exact silent failure XML_to_JSON
# shipped. Both adapters raise the SAME exception so they cannot differ even
# when the data is bad.
# ---------------------------------------------------------------------------

def test_json_untitleable_season_raises_rather_than_silently_untitled():
    with pytest.raises(TitleConstructionError, match="no user-supplied"):
        build_full_base({}, {"Mode": "AudioVisual"}, "Season")   # parent has no title


def test_record_untitleable_season_raises_the_same_way():
    parent = _Rec(creation_type="Series")                        # no titles
    with pytest.raises(TitleConstructionError):
        build_full_record(_Rec(creation_type="Season"), parent, "Season")


def test_both_adapters_raise_on_the_same_bad_input():
    """Determinism extends to the error path."""
    with pytest.raises(TitleConstructionError):
        build_full_base({}, {"Mode": "A"}, "Episode")
    with pytest.raises(TitleConstructionError):
        build_full_record(_Rec(creation_type="Episode"),
                          _Rec(creation_type="Season"), "Episode")


def test_a_supplied_title_means_no_construction_and_no_raise():
    # The guarantee only applies when a title must be GENERATED.
    full, prov = build_full_base({"ResourceName": [{"Title": "Mine"}]},
                                 {"Mode": "A"}, "Season")
    assert full["ResourceName"][0]["Title"] == "Mine"
    assert prov["ResourceName"] == "self"


def test_non_child_types_never_raise():
    # Edit/Clip/Manifestation inherit rather than generate; a parent with no
    # title simply means no title to inherit.
    full, _ = build_full_base({}, {"Mode": "A"}, "Edit")
    assert "ResourceName" not in full


# ---------------------------------------------------------------------------
# What BLOCKS is a USER-SUPPLIED value (operator, 2026-08-30): "only Resource
# Name can be inherited (if it is not provided or system-generated)".
#
# A system-generated title is not the submitter's, so it must not block --
# otherwise a stale derived string outlives a corrected parent title.
# ---------------------------------------------------------------------------

_GEN = [{"Title": "Old Generated", "SystemGenerated": "true"}]
_REAL = [{"Title": "Real Title"}]


def test_json_a_system_generated_title_does_not_block_inheritance():
    full, prov = build_full_base({"ResourceName": _GEN}, PARENT, "Edit")
    assert full["ResourceName"][0]["Title"] == "The Series"
    assert prov["ResourceName"] == "inherited"


def test_json_a_system_generated_title_is_regenerated_for_a_season():
    full, prov = build_full_base({"ResourceName": _GEN}, PARENT, "Season",
                                 extra={"SequenceNumber": "6"})
    assert full["ResourceName"][0]["Title"] == "The Series: Season 6"
    assert prov["ResourceName"] == "system"


def test_json_a_user_supplied_title_still_blocks_both():
    for ctype, extra in (("Edit", {}), ("Season", {"SequenceNumber": "6"})):
        full, prov = build_full_base({"ResourceName": _REAL}, PARENT, ctype,
                                     extra=extra)
        assert full["ResourceName"][0]["Title"] == "Real Title"
        assert prov["ResourceName"] == "self"


def test_record_a_system_generated_title_does_not_block():
    child = _Rec(creation_type="Edit",
                 titles=[_Title(text="Old Generated", is_resource=True,
                                system_generated=True)])
    full = build_full_record(child, _parent_rec(), "Edit")
    assert full.titles[0].text == "The Series"
    assert provenance(full)["ResourceName"] == "inherited"


def test_both_adapters_agree_on_the_system_generated_case():
    json_full, json_prov = build_full_base({"ResourceName": _GEN}, PARENT, "Edit")
    rec_full = build_full_record(
        _Rec(creation_type="Edit",
             titles=[_Title(text="Old Generated", is_resource=True,
                            system_generated=True)]),
        _parent_rec(), "Edit")
    assert json_full["ResourceName"][0]["Title"] == rec_full.titles[0].text
    assert json_prov["ResourceName"] == provenance(rec_full)["ResourceName"]


@pytest.mark.parametrize("titles,expected", [
    (None, False), ([], False),
    ([{"Title": "x"}], True),
    ([{"Title": "x", "SystemGenerated": "true"}], False),
    ([{"Title": "x", "SystemGenerated": "false"}], True),
    # Only the MAIN title (entry 0) counts; an alternate never blocks
    # (operator, 2026-11-15; 0.75.0). Until then this pair was True.
    ([{"Title": "g", "SystemGenerated": "true"}, {"Title": "r"}], False),
    ([{"TitleClass": "release"}, {"Title": "r"}], False),
    ([{"Title": "r"}, {"Title": "g", "SystemGenerated": "true"}], True),
])
def test_has_user_supplied_title(titles, expected):
    assert has_user_supplied_title(titles) is expected


# ---------------------------------------------------------------------------
# 2026-08-30 audit findings, pinned.
# ---------------------------------------------------------------------------

def test_compilation_is_not_a_child_and_a_supplied_parent_is_ignored():
    """Operator, 2026-08-30, correcting the previous version of this test.

    An earlier audit used Compilation as an example of an "unanticipated
    child type" and asserted it INHERITS. Wrong premise: Compilation sits at
    the registration tree root -- it has entries, but no Parent ID -- so it
    is not a child record at all. The child records are exactly CHILD_TYPES.
    Rule 1 is enforced in the module: a parent supplied for a non-child type
    is IGNORED, identically in both shapes, so a caller mistake cannot
    produce inheritance the registry would never perform.
    """
    json_full, json_prov = build_full_base(
        {"Mode": "Audio"},
        {"ResourceName": [{"Title": "The Parent"}], "Mode": "AudioVisual"},
        "Compilation")
    assert json_full == {"Mode": "Audio"}
    assert "inherited" not in json_prov.values()

    rec_full = build_full_record(_Rec(creation_type="Compilation", mode="Audio"),
                                 _parent_rec(), "Compilation")
    assert rec_full.mode == "Audio"
    assert rec_full.titles == []
    assert "inherited" not in provenance(rec_full).values()


def test_child_types_is_the_closed_world():
    from eidr_core.inheritance import CHILD_TYPES, TITLE_INHERITING_TYPES
    assert {"Season", "Episode", "Edit", "Clip", "Manifestation"} == CHILD_TYPES
    assert "Compilation" not in CHILD_TYPES
    # The three verbatim-inheriting types are exactly the non-exempt children.
    assert CHILD_TYPES - {"Season", "Episode"} == TITLE_INHERITING_TYPES


def test_title_failure_carries_the_partial_result_in_both_shapes():
    """A caller that proceeds past TitleConstructionError must not re-derive
    inheritance through a second code path -- that second path is the exact
    hazard this module removes. So the exception hands over the work done:
    every inheritable field applied, no title."""
    with pytest.raises(TitleConstructionError) as ei:
        build_full_base({}, {"Mode": "AudioVisual"}, "Season")
    assert ei.value.partial["Mode"] == "AudioVisual"
    assert "ResourceName" not in ei.value.partial
    assert ei.value.provenance["Mode"] == "inherited"

    with pytest.raises(TitleConstructionError) as ei2:
        build_full_record(_Rec(creation_type="Season"),
                          _Rec(creation_type="Series", mode="AudioVisual"),
                          "Season")
    assert ei2.value.partial.mode == "AudioVisual"
    assert ei2.value.partial.titles == []
    assert provenance(ei2.value.partial)["Mode"] == "inherited"


def test_a_kept_system_generated_title_is_not_stamped_self_defined():
    """Contradictory flags, pinned.

    On the no-parent path a system-generated input title survives -- and the
    blanket "submitter supplied it" stamp used to mark it self_defined=True
    while system_generated stayed True. Both flags are read downstream
    (BMR-Review's inherited-discount rule), so they must not contradict.
    """
    child = _Rec(creation_type="Season",
                 titles=[_Title(text="Old Gen", is_resource=True,
                                system_generated=True)])
    full = build_full_record(child, None, "Season")
    assert full.titles[0].system_generated is True
    assert full.titles[0].self_defined is False


# --- Credits: one schema field, two lists (BMR-Review S-21) ----------------
# The schema has Director and Actor as children of Credits, so they are ONE
# inheritable field with one provenance value. They inherit independently,
# which means the two lists can disagree, and a single name can only be
# truthful about a disagreement by reporting the weaker of the two.

def _credit_parent():
    return _Rec(creation_type="Series", release_date="2001",
                directors=[_Title(text="Parent Director")],
                actors=[_Title(text="Parent Actor")],
                titles=[_Title(text="The Series", is_resource=True)])


def test_credits_reports_self_only_when_the_child_supplied_both():
    child = _Rec(creation_type="Edit", directors=[_Title(text="Kid Director")],
                 actors=[_Title(text="Kid Actor")])
    full = build_full_record(child, _credit_parent(), "Edit")
    assert provenance(full)["Credits"] == "self"


def test_credits_reports_inherited_when_the_child_supplied_neither():
    full = build_full_record(_Rec(creation_type="Edit"), _credit_parent(), "Edit")
    assert provenance(full)["Credits"] == "inherited"


@pytest.mark.parametrize("supplied,inherited_attr", [
    ("directors", "actors"),
    ("actors", "directors"),
])
def test_credits_takes_the_weaker_reading_when_the_lists_disagree(
        supplied, inherited_attr):
    """A child that supplied one role and inherited the other is NOT self.

    Reported as "self" before this fix, because the self-loop sets "self" as
    soon as EITHER list is populated and the inheritance loop then used
    setdefault. A consumer rendering Credits across both roles would have put
    a self-defined glyph on values the child never asserted -- worse than the
    silence it replaces, because absent means unknown while self is a claim.
    """
    child = _Rec(creation_type="Edit")
    setattr(child, supplied, [_Title(text="Supplied By The Child")])
    full = build_full_record(child, _credit_parent(), "Edit")

    # the one it supplied survives; the other really was taken from the parent
    assert getattr(full, supplied)[0].text == "Supplied By The Child"
    assert getattr(full, inherited_attr)[0].text.startswith("Parent ")
    assert provenance(full)["Credits"] == "inherited"


def test_credits_is_self_when_there_is_no_parent_to_inherit_from():
    child = _Rec(creation_type="Basic", directors=[_Title(text="Kid Director")])
    full = build_full_record(child, None, "Basic")
    assert provenance(full)["Credits"] == "self"


# --- re-entry: building over an ALREADY-built record ------------------------
# Callers materialize IN PLACE over a cached record (BMR-Review's
# report.evaluate_case, over mirror.MirrorSource.load), so any record that
# appears on two rows reaches this builder twice. Presence alone cannot tell
# "the submitter supplied it" from "an earlier pass inherited it", so the
# second pass used to promote inherited values to self-defined -- which
# silently disabled the consumer's inherited-value discount and rewrote
# provenance from `inherited` to `self`. A record's score must not depend on
# how many times it has been built.

def test_building_twice_is_idempotent_for_values_flags_and_provenance():
    parent = _credit_parent()
    child = _Rec(creation_type="Edit")

    once = build_full_record(child, parent, "Edit")
    twice = build_full_record(once, parent, "Edit")
    thrice = build_full_record(twice, parent, "Edit")

    for got in (twice, thrice):
        assert [n.text for n in got.directors] == [n.text for n in once.directors]
        assert [n.self_defined for n in got.directors] == [False]
        assert provenance(got) == provenance(once)


def test_a_second_pass_does_not_promote_inherited_values_to_self():
    """The defect, stated as its consequence."""
    built = build_full_record(_Rec(creation_type="Edit"), _credit_parent(), "Edit")
    assert provenance(built)["Credits"] == "inherited"
    assert all(n.self_defined is False for n in built.directors)

    again = build_full_record(built, _credit_parent(), "Edit")
    assert provenance(again)["Credits"] == "inherited"
    assert all(n.self_defined is False for n in again.directors)


def test_a_second_pass_does_not_promote_inherited_SCALARS_either():
    """Scalars carry no per-element flag, so only the carried-forward map can
    keep them honest -- release_date is the field a child most often
    inherits."""
    built = build_full_record(_Rec(creation_type="Edit"), _credit_parent(), "Edit")
    assert provenance(built)["ReleaseDate"] == "inherited"
    again = build_full_record(built, _credit_parent(), "Edit")
    assert provenance(again)["ReleaseDate"] == "inherited"


def test_a_genuinely_self_defined_value_still_reads_self_on_re_entry():
    """The carry-forward must not flip the other way: only non-self states are
    carried, so a child that really did supply a value keeps saying so."""
    child = _Rec(creation_type="Edit", directors=[_Title(text="Kid Director")],
                 actors=[_Title(text="Kid Actor")])
    built = build_full_record(child, _credit_parent(), "Edit")
    assert provenance(built)["Credits"] == "self"
    assert provenance(build_full_record(built, _credit_parent(), "Edit"))["Credits"] == "self"


def test_full_base_key_order_does_not_depend_on_string_hashing():
    """build_full_base appended inherited fields in a frozenset's iteration
    order, which follows string hashing, so the same input produced Full JSON
    with differently ordered keys in every process (found 2026-10-13 comparing
    two XML_to_JSON runs byte for byte). Two interpreters with different
    PYTHONHASHSEEDs must now agree, and the order follows the parent's."""
    import json
    import os
    import subprocess
    import sys
    code = (
        "import json\n"
        "from eidr_core.inheritance import build_full_base\n"
        "parent = {'StructuralType': 'Abstraction', 'Mode': 'AudioVisual',\n"
        "          'ReferentType': 'TV', 'OriginalLanguage': ['en'],\n"
        "          'CountryOfOrigin': ['US'], 'ReleaseDate': '2001', 'Status': 'valid',\n"
        "          'AssociatedOrg': [{'DisplayName': 'Org'}], 'ApproximateLength': 'PT1H'}\n"
        "child = {'ResourceName': [{'Title': 'Pilot', 'SystemGenerated': 'false'}]}\n"
        "out, _src = build_full_base(child, parent, 'Episode', {'SequenceNumber': '1'})\n"
        "print(json.dumps(list(out)))\n")
    orders = []
    for seed in ("1", "2", "3"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
        assert r.returncode == 0, r.stderr
        orders.append(json.loads(r.stdout))
    assert orders[0] == orders[1] == orders[2]
    inherited = [k for k in orders[0] if k != "ResourceName"]
    parent_order = ["StructuralType", "Mode", "ReferentType", "OriginalLanguage",
                    "CountryOfOrigin", "ReleaseDate", "Status", "AssociatedOrg",
                    "ApproximateLength"]
    assert inherited == [k for k in parent_order if k in inherited]


# --- dictionary audit 2026-10-02; 0.68.0 -------------------------------------
# A custom `attrs` that maps ResourceName must not route the title through
# the presence-driven attrs loops, and a model whose `titles` is None is
# untitled, not title-less-by-design. Both were silent: a plausible title or
# provenance came back, never an error.

_ATTRS_WITH_TITLE = {"ResourceName": "titles", "Mode": "mode"}

# attrs= is deprecated (FCR AA-12): these tests keep exercising it until it
# is removed, each under pytest.warns so the warning is pinned too.


def test_attrs_is_deprecated_and_the_default_mapping_does_not_warn():
    import warnings
    with pytest.warns(DeprecationWarning, match=r"attrs=\) is deprecated"):
        build_full_record(_Rec(creation_type="Basic"), None, "Basic", attrs={"Mode": "mode"})
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        build_full_record(_Rec(creation_type="Basic"), None, "Basic")


def test_custom_attrs_do_not_report_a_system_generated_title_as_self():
    """The attrs self loop read ResourceName by presence, so a kept
    system-generated title (no-parent path) came back 'self'."""
    child = _Rec(creation_type="Season",
                 titles=[_Title(text="Old Gen", is_resource=True,
                                system_generated=True)])
    with pytest.warns(DeprecationWarning):
        full = build_full_record(child, None, "Season", attrs=_ATTRS_WITH_TITLE)
    assert provenance(full).get("ResourceName") != "self"
    # And a user-supplied one is still 'self' -- via the title logic.
    child2 = _Rec(creation_type="Season",
                  titles=[_Title(text="Given", is_resource=True)])
    with pytest.warns(DeprecationWarning):
        full2 = build_full_record(child2, None, "Season", attrs=_ATTRS_WITH_TITLE)
    assert provenance(full2)["ResourceName"] == "self"


def test_custom_attrs_do_not_hand_a_failed_season_its_parents_title():
    """The attrs inheritance loop copied the parent's title into the
    TitleConstructionError partial, marked 'inherited'. Compared against the
    JSON adapter on the same input: neither partial may carry a title."""
    with pytest.raises(TitleConstructionError) as ei, pytest.warns(DeprecationWarning):
        build_full_record(_Rec(creation_type="Season"), _parent_rec(),
                          "Season", attrs=_ATTRS_WITH_TITLE)
    partial = ei.value.partial
    assert partial.titles == []
    assert "ResourceName" not in provenance(partial)
    # ...while every other mapped field still inherited (it IS a partial).
    assert partial.mode == "AudioVisual"
    assert provenance(partial)["Mode"] == "inherited"

    with pytest.raises(TitleConstructionError) as ej:
        build_full_base({}, PARENT, "Season")
    assert "ResourceName" not in ej.value.partial
    assert "ResourceName" not in ej.value.provenance


def test_custom_attrs_still_let_an_edit_inherit_its_parents_title():
    # Skipping ResourceName in the attrs loops must not stop _apply_title.
    with pytest.warns(DeprecationWarning):
        full = build_full_record(_Rec(creation_type="Edit"), _parent_rec(),
                                 "Edit", attrs=_ATTRS_WITH_TITLE)
    assert full.titles[0].text == "The Series"
    assert provenance(full)["ResourceName"] == "inherited"


def test_titles_none_is_untitled_and_gets_a_generated_title():
    """`titles=None` used to skip title handling entirely, leaving a Season
    untitled where build_full_base builds one."""
    child = _Rec(creation_type="Season", sequence_number="6", titles=None)  # type: ignore[arg-type]
    full = build_full_record(child, _parent_rec(), "Season")
    json_full, json_prov = build_full_base({}, PARENT, "Season",
                                           extra={"SequenceNumber": "6"})
    assert [t.text for t in full.titles] == ["The Series: Season 6"]
    assert full.titles[0].text == json_full["ResourceName"][0]["Title"]
    assert provenance(full)["ResourceName"] == json_prov["ResourceName"] == "system"


def test_titles_none_raises_like_build_full_base_when_untitleable():
    with pytest.raises(TitleConstructionError):
        build_full_record(_Rec(creation_type="Season", titles=None),  # type: ignore[arg-type]
                          _parent_rec(), "Season")
    with pytest.raises(TitleConstructionError):
        build_full_base({}, PARENT, "Season")


def test_titles_none_on_an_edit_inherits_the_parents_title():
    full = build_full_record(_Rec(creation_type="Edit", titles=None),  # type: ignore[arg-type]
                             _parent_rec(), "Edit")
    assert full.titles[0].text == "The Series"
    assert provenance(full)["ResourceName"] == "inherited"


def test_a_model_without_a_titles_attribute_skips_title_handling():
    # No attribute at all: the model cannot carry a title, so nothing is
    # built and nothing is raised.
    @dataclass
    class _NoTitles:
        creation_type: str = "Season"
        mode: str | None = None

    full = build_full_record(_NoTitles(), _parent_rec(), "Season")
    assert full.mode == "AudioVisual"
    assert "ResourceName" not in provenance(full)


# ---------------------------------------------------------------------------
# A stale system-generated title is dropped from the TitleConstructionError
# partial (operator ruling 2026-10-19; 0.69.0). The docstring always said the
# partial has NO title; both adapters left the self record's old generated
# title in it, with no provenance entry, and XML_to_JSON exports exc.partial.
# The two adapters are compared on the same input, per the repo convention.
# ---------------------------------------------------------------------------

def _stale_failures():
    """The same untitleable Season (no number, no date of its own) carrying a
    stale generated title, in both shapes; returns the two exceptions."""
    with pytest.raises(TitleConstructionError) as ej:
        build_full_base({"ResourceName": _GEN}, PARENT, "Season")
    with pytest.raises(TitleConstructionError) as er:
        build_full_record(
            _Rec(creation_type="Season",
                 titles=[_Title(text="Old Generated", is_resource=True,
                                system_generated=True)]),
            _parent_rec(), "Season")
    return ej.value, er.value


def test_both_adapters_drop_a_stale_generated_title_from_the_partial():
    json_exc, rec_exc = _stale_failures()
    assert "ResourceName" not in json_exc.partial
    assert rec_exc.partial.titles == []
    assert "ResourceName" not in json_exc.provenance
    assert "ResourceName" not in rec_exc.provenance
    assert "ResourceName" not in provenance(rec_exc.partial)
    # Agreement, not just two separate passes: every field the JSON parent
    # carries reads the same in both (the record parent also has a length
    # and credits, which the JSON fixture lacks).
    assert json_exc.provenance == {
        k: rec_exc.provenance[k] for k in json_exc.provenance}
    # ...and it is still a partial: the other fields inherited.
    assert json_exc.partial["Mode"] == rec_exc.partial.mode == "AudioVisual"


def test_both_adapters_agree_on_the_whole_partial_of_a_failed_title():
    """FCR AM-06: the TitleConstructionError path is shared by both adapters
    (_raise_partial). Compared on one input with self, inherited and stale
    generated values: the same provenance for every field both shapes
    model, the same values, no title, and the record's attached map equal
    to the exception's."""
    json_base = {"ResourceName": _GEN, "Mode": "Audio",
                 "CountryOfOrigin": ["FR"]}
    with pytest.raises(TitleConstructionError) as ej:
        build_full_base(json_base, PARENT, "Season")
    rec = _Rec(creation_type="Season", mode="Audio", countries=["FR"],
               titles=[_Title(text="Old Generated", is_resource=True,
                              system_generated=True)])
    with pytest.raises(TitleConstructionError) as er:
        build_full_record(rec, _parent_rec(), "Season")
    jp, rp = ej.value.provenance, er.value.provenance
    shared = {"Mode", "CountryOfOrigin", "ReferentType", "ReleaseDate"}
    assert {k: jp[k] for k in shared} == {k: rp[k] for k in shared} == {
        "Mode": "self", "CountryOfOrigin": "self",
        "ReferentType": "inherited", "ReleaseDate": "inherited"}
    assert "ResourceName" not in jp and "ResourceName" not in rp
    j, r = ej.value.partial, er.value.partial
    assert (j["Mode"], j["CountryOfOrigin"], j["ReleaseDate"]) == (
        r.mode, r.countries, r.release_date) == ("Audio", ["FR"], "2001")
    assert "ResourceName" not in j and r.titles == []
    assert provenance(r) == rp


def test_a_re_entered_record_does_not_keep_a_stale_system_provenance():
    """Re-entry carries prior provenance forward. A record a previous pass
    titled ('system') whose parent has since lost its title must not report
    'system' for a title the partial no longer holds."""
    child = _Rec(creation_type="Season",
                 titles=[_Title(text="The Series [2001]", is_resource=True,
                                system_generated=True, self_defined=False)])
    child.eidr_provenance = {"ResourceName": "system"}
    with pytest.raises(TitleConstructionError) as ei:
        build_full_record(child, _Rec(creation_type="Series"), "Season")
    assert ei.value.partial.titles == []
    assert "ResourceName" not in ei.value.provenance
    assert "ResourceName" not in provenance(ei.value.partial)


def test_dropping_leaves_the_input_untouched_and_success_unchanged():
    base = {"ResourceName": [dict(t) for t in _GEN]}
    with pytest.raises(TitleConstructionError):
        build_full_base(base, PARENT, "Season")
    assert base == {"ResourceName": _GEN}          # deep copy, not mutated
    # When generation succeeds the stale title is still REPLACED, not dropped.
    full, prov = build_full_base(base, PARENT, "Season",
                                 extra={"SequenceNumber": "2"})
    assert full["ResourceName"][0]["Title"] == "The Series: Season 2"
    assert prov["ResourceName"] == "system"


# --- the Episode TimeSlot (0.74.0) ------------------------------------------
# Measured on the mirror 2026-11-13: all 158 Episodes with a TimeSlot carry a
# generated title "<Season> [<date> <HH:MM>]"; none matched before. A wrong
# title here is silent: it is plausible text that simply fails to match the
# registry's own record.

def test_an_episode_time_slot_goes_inside_the_brackets():
    assert system_generated_title(
        "BBC London News", "Episode", release_date="2012-05-19", time_slot="16:50:00",
    ) == ("BBC London News [2012-05-19 16:50]", "series date")


@pytest.mark.parametrize("kw", [
    {"distribution_number": "4"},                    # numbered form: no slot
    {"time_slot": "16:50:00"},                       # no date: no title, as before
    {"release_date": "2012-05-19", "time_slot": "evening"},   # unreadable: ignored
])
def test_the_time_slot_is_used_only_on_the_dated_episode_form(kw):
    got = system_generated_title("S", "Episode", **kw)
    assert got is None or "16:50" not in got[0]
    if kw.get("time_slot") == "evening":
        assert got == ("S [2012-05-19]", "series date")


def test_a_season_never_takes_a_time_slot():
    assert system_generated_title("S", "Season", release_date="2012",
                                  time_slot="16:50:00") == ("S [2012]", "series date")


def test_both_adapters_agree_on_a_time_slot_title():
    json_full, _ = build_full_base({"ReleaseDate": "2012-05-19"}, PARENT, "Episode",
                                   extra={"TimeSlot": "21:25:00"})
    rec_full = build_full_record(_Rec(creation_type="Episode", release_date="2012-05-19",
                                      time_slot="21:25:00"), _parent_rec(), "Episode")
    assert json_full["ResourceName"][0]["Title"] == rec_full.titles[0].text \
        == "The Series [2012-05-19 21:25]"


# --- titles: main and alternates (operator, 2026-11-15; 0.75.0) -------------
# "For child records, you can have only an Alternate Title, which must remain
# an Alternate Title. The main title will be inherited or system generated,
# as normal." Each wrong answer below is a plausible title, so only a test
# sees it: an alternate standing in as the main title, a parent's alternate
# copied into the child, or the child's own alternate dropped.

LANG_PARENT = {
    "ResourceName": [{"Title": "Die Serie", "TitleClass": "release", "_lang": "de"},
                     {"Title": "The Series", "TitleClass": "translated", "_lang": "en"}],
    "Mode": "AudioVisual",
}
CHILD_ALT = {"Title": "Le Pilote", "TitleClass": "translated", "_lang": "fr"}


def _lang_parent_rec():
    return _Rec(creation_type="Series", mode="AudioVisual",
                titles=[_Title(text="Die Serie", lang="de", title_class="release",
                               is_resource=True),
                        _Title(text="The Series", lang="en", title_class="translated")])


def test_an_alt_only_edit_inherits_the_parent_main_title_and_keeps_its_alternate():
    full, prov = build_full_base({"AlternateResourceName": [CHILD_ALT]}, LANG_PARENT, "Edit")
    assert full["ResourceName"] == [LANG_PARENT["ResourceName"][0]]
    assert full["AlternateResourceName"] == [CHILD_ALT]      # the parent's is not copied
    assert prov["ResourceName"] == "inherited"


def test_a_one_list_child_comes_back_split():
    # The older shape: main first, alternates after, in one list.
    own = {"Title": "Mine", "_lang": "en"}
    full, _ = build_full_base({"ResourceName": [own, CHILD_ALT]}, LANG_PARENT, "Edit")
    assert full["ResourceName"] == [own]
    assert full["AlternateResourceName"] == [CHILD_ALT]


def test_an_alternate_does_not_block_regeneration_and_survives_it():
    stale = {"Title": "Old: Episode 1", "TitleClass": "season numeric",
             "SystemGenerated": "true"}
    full, prov = build_full_base({"ResourceName": [stale, CHILD_ALT]}, LANG_PARENT, "Episode",
                                 extra={"DistributionNumber": "2"})
    assert full["ResourceName"] == [{"Title": "Die Serie: Episode 2",
                                     "TitleClass": "series numeric", "_lang": "de",
                                     "SystemGenerated": "true"}]
    assert full["AlternateResourceName"] == [CHILD_ALT]
    assert prov["ResourceName"] == "system"


def test_a_generated_title_takes_the_parent_main_title_language_only():
    full, _ = build_full_base({"AlternateResourceName": [CHILD_ALT]}, LANG_PARENT, "Season",
                              extra={"SequenceNumber": "1"})
    assert full["ResourceName"][0]["_lang"] == "de"           # never the alternate's "en"
    full, _ = build_full_base({}, PARENT, "Season", extra={"SequenceNumber": "1"})
    assert "_lang" not in full["ResourceName"][0]             # absent, never invented


def test_a_parent_with_no_main_title_lends_no_alternate():
    parent = {"ResourceName": [{"TitleClass": "release"}, {"Title": "Alt", "_lang": "en"}]}
    full, _ = build_full_base({}, parent, "Edit")
    assert "ResourceName" not in full
    with pytest.raises(TitleConstructionError):
        build_full_base({}, parent, "Season", extra={"SequenceNumber": "1"})


@pytest.mark.parametrize("ctype,json_extra,rec_kw", [
    ("Edit", {}, {}),
    ("Season", {"SequenceNumber": "3"}, {"sequence_number": "3"}),
    ("Episode", {"DistributionNumber": "4"}, {"distribution_number": "4"}),
    ("Episode", {"ReleaseDate": "2020-01-02"}, {"release_date": "2020-01-02"}),
])
def test_both_adapters_agree_on_an_alt_only_child(ctype, json_extra, rec_kw):
    """The two shapes must give the same main title (text, class, language)
    and keep the same alternate. A per-adapter test cannot see them diverge."""
    json_full, json_prov = build_full_base({"AlternateResourceName": [CHILD_ALT]},
                                           LANG_PARENT, ctype, extra=json_extra)
    rec_full = build_full_record(
        _Rec(creation_type=ctype, titles=[_Title(text="Le Pilote", lang="fr",
                                                 title_class="translated")], **rec_kw),
        _lang_parent_rec(), ctype)
    main = json_full["ResourceName"][0]
    rec_main = [t for t in rec_full.titles if t.is_resource]
    assert len(rec_main) == 1
    assert (rec_main[0].text, rec_main[0].title_class, rec_main[0].lang) == \
        (main["Title"], main["TitleClass"], main.get("_lang"))
    assert [t.text for t in rec_full.titles if not t.is_resource] == \
        [t["Title"] for t in json_full["AlternateResourceName"]]
    assert provenance(rec_full)["ResourceName"] == json_prov["ResourceName"]


# The record adapter on its own (review of 0.75.0, 2026-11-15): the
# cross-adapter test above uses only alt-only children under a main-first
# parent, so these shapes are pinned separately.

def test_record_regeneration_drops_the_stale_main_and_keeps_the_alternate():
    child = _Rec(creation_type="Episode", distribution_number="2", titles=[
        _Title(text="Old: Episode 1", system_generated=True, is_resource=True),
        _Title(text="Le Pilote", lang="fr")])
    full = build_full_record(child, _lang_parent_rec(), "Episode")
    assert [(t.text, t.lang, t.is_resource) for t in full.titles] == [
        ("Die Serie: Episode 2", "de", True), ("Le Pilote", "fr", False)]


def test_record_main_title_is_the_marked_one_not_the_first():
    parent = _Rec(creation_type="Series", titles=[
        _Title(text="Alt First", lang="en"),
        _Title(text="Main Second", lang="de", is_resource=True)])
    full = build_full_record(_Rec(creation_type="Season", sequence_number="1"), parent, "Season")
    assert [(t.text, t.lang) for t in full.titles] == [("Main Second: Season 1", "de")]
    edit = build_full_record(_Rec(creation_type="Edit"), parent, "Edit")
    assert [t.text for t in edit.titles] == ["Main Second"]     # no parent alternate


def test_an_empty_main_title_is_dropped_in_both_adapters():
    full, prov = build_full_base({"ResourceName": [{"Title": "", "_lang": "en"},
                                                   {"Title": "Alt"}]}, None, "Basic")
    assert "ResourceName" not in full and "ResourceName" not in prov
    assert full["AlternateResourceName"] == [{"Title": "Alt"}]
    rec = build_full_record(_Rec(creation_type="Basic", titles=[
        _Title(text="", is_resource=True), _Title(text="Alt")]), None, "Basic")
    assert [(t.text, t.is_resource) for t in rec.titles] == [("Alt", False)]


@pytest.mark.parametrize("adapter", ["base", "record"])
def test_the_generated_language_is_never_an_alternates(adapter):
    """The parent's main title has no language and its alternate has one: the
    generated title gets none (absent, never borrowed)."""
    if adapter == "base":
        parent = {"ResourceName": [{"Title": "S", "TitleClass": "release"},
                                   {"Title": "Alt", "_lang": "en"}]}
        full, _ = build_full_base({}, parent, "Season", extra={"SequenceNumber": "1"})
        assert "_lang" not in full["ResourceName"][0]
    else:
        parent = _Rec(creation_type="Series", titles=[
            _Title(text="S", is_resource=True), _Title(text="Alt", lang="en")])
        full = build_full_record(_Rec(creation_type="Season", sequence_number="1"),
                                 parent, "Season")
        assert full.titles[0].lang is None


def test_a_title_given_as_value_is_read_like_title():
    assert has_user_supplied_title([{"value": "x"}])
    full, _ = build_full_base({}, {"ResourceName": [{"value": "P", "_lang": "en"}]}, "Season",
                              extra={"SequenceNumber": "4"})
    assert full["ResourceName"][0]["Title"] == "P: Season 4"


def test_one_list_alternates_come_ahead_of_keyed_ones_and_none_is_skipped():
    full, _ = build_full_base({"ResourceName": [{"Title": "Mine"}, None, {"Title": "A1"}],
                               "AlternateResourceName": [{"Title": "A2"}]},
                              {"ResourceName": [{"Title": "P"}]}, "Edit")
    assert full["ResourceName"] == [{"Title": "Mine"}]
    assert full["AlternateResourceName"] == [{"Title": "A1"}, {"Title": "A2"}]


# --- a dated Season's brackets hold the year (operator, 2026-11-16; 0.76.0) ---
# "5Vor12 [2017]" on 10.5240/88A3-8C1A-DE86-1D38-EDF6-U, whose release date
# is 2017-09-18. The mirror's 1,461 bracket Seasons hold a year or a year
# range, never a full date. A full date here is plausible text that simply
# fails to match the registry's own record, so only a test sees it.

@pytest.mark.parametrize("kw,expected", [
    ({"release_date": "2017-09-18"}, "5Vor12 [2017]"),
    ({"release_date": "2017"}, "5Vor12 [2017]"),
    ({"release_date": "2021-03-01", "end_date": "2022-02-27"}, "5Vor12 [2021-2022]"),
    ({"release_date": "2021-03-01", "end_date": "2022"}, "5Vor12 [2021-2022]"),
    ({"release_date": "2021-03-01", "end_date": "2021-11-30"}, "5Vor12 [2021]"),
    ({"release_date": "2021", "end_date": ""}, "5Vor12 [2021]"),
    ({"release_date": "2021", "end_date": "soon"}, "5Vor12 [2021]"),
    # Bad data the registry has no example of: kept as given, not repaired.
    ({"release_date": "2022-05-01", "end_date": "2021-12-31"}, "5Vor12 [2022-2021]"),
    ({"release_date": "Spring 2021"}, "5Vor12 [Spring 2021]"),
    ({"release_date": "Spring 2021", "end_date": "2022"}, "5Vor12 [Spring 2021]"),
    ({"release_date": "20210301"}, "5Vor12 [20210301]"),
    ({"end_date": "2022"}, None),
])
def test_a_dated_season_title_holds_the_year_or_a_year_range(kw, expected):
    got = system_generated_title("5Vor12", "Season", **kw)
    assert got == (None if expected is None else (expected, "series date"))


def test_a_date_object_reads_as_its_year():
    assert system_generated_title(
        "5Vor12", "Season", release_date=date(2017, 9, 18), end_date=date(2019, 1, 1),
    ) == ("5Vor12 [2017-2019]", "series date")


def test_the_end_date_never_touches_a_numbered_season_or_an_episode():
    assert system_generated_title("S", "Season", sequence_number="3", release_date="2021",
                                  end_date="2022") == ("S: Season 3", "series numeric")
    assert system_generated_title("S", "Episode", release_date="2021-03-01",
                                  end_date="2022") == ("S [2021-03-01]", "series date")


@pytest.mark.parametrize("end", [None, "2022-06-30"])
def test_both_adapters_agree_on_a_dated_season_title(end):
    extra = {"EndDate": end} if end else {}
    json_full, _ = build_full_base({"ReleaseDate": "2021-03-01"}, PARENT, "Season",
                                   extra=extra)
    rec_full = build_full_record(_Rec(creation_type="Season", release_date="2021-03-01",
                                      end_date=end), _parent_rec(), "Season")
    want = "The Series [2021-2022]" if end else "The Series [2021]"
    assert json_full["ResourceName"][0]["Title"] == rec_full.titles[0].text == want


# --- an Episode under a user-titled Season (operator, 2026-11-24; 0.78.0) ----
# The registry titles it from the Series too: "America Reports: 2024: Episode
# 110" under the Season titled "2024"; "Parallels [2015-03-01]" under the
# Season "One Night Movie Version". Mirror, 2026-11-24: 37,202 such Episodes
# match the builder; the 1,653 others are registry titles left stale by a
# Series retitle. Without the Series a plausible "2024: Episode 110" comes out,
# which only a test sees.

USER_SEASON = {"ResourceName": [{"Title": "2024", "_lang": "en"}]}
GEN_SEASON = {"ResourceName": [{"Title": "America Reports: Season 3", "_lang": "en",
                                "SystemGenerated": "true"}]}


@pytest.mark.parametrize("kw,expected", [
    ({"distribution_number": "110"}, ("America Reports: 2024: Episode 110", "series numeric")),
    ({"release_date": "2015-03-01"}, ("America Reports [2015-03-01]", "series date")),
    ({"release_date": "2012-05-19", "time_slot": "16:50:00"},
     ("America Reports [2012-05-19 16:50]", "series date")),
])
def test_the_generator_prefixes_the_series_when_told(kw, expected):
    assert system_generated_title("2024", "Episode", series_title="America Reports",
                                  **kw) == expected


def test_the_series_title_never_touches_a_season():
    assert system_generated_title("America Reports", "Season", sequence_number="3",
                                  series_title="X") == ("America Reports: Season 3",
                                                        "series numeric")


@pytest.mark.parametrize("parent,series,want", [
    (USER_SEASON, "America Reports", "America Reports: 2024: Episode 110"),
    (USER_SEASON, None, "2024: Episode 110"),            # caller passed no Series
    (USER_SEASON, "  ", "2024: Episode 110"),
    (GEN_SEASON, "America Reports", "America Reports: Season 3: Episode 110"),
])
def test_build_full_base_uses_the_series_only_under_a_user_titled_season(parent, series, want):
    full, prov = build_full_base({}, parent, "Episode", extra={"DistributionNumber": "110"},
                                 series_title=series)
    assert full["ResourceName"] == [{"Title": want, "TitleClass": "series numeric",
                                     "_lang": "en", "SystemGenerated": "true"}]
    assert prov["ResourceName"] == "system"


def test_the_language_stays_the_seasons_when_the_text_comes_from_the_series():
    # Measured: all 6,987 such Episodes whose Season and Series languages
    # differ take the SEASON's (the parent's) language.
    parent = {"ResourceName": [{"Title": "Saison 1", "_lang": "fr"}]}
    full, _ = build_full_base({"ReleaseDate": "2015-03-01"}, parent, "Episode",
                              series_title="Parallels")
    assert full["ResourceName"][0]["Title"] == "Parallels [2015-03-01]"
    assert full["ResourceName"][0]["_lang"] == "fr"


@pytest.mark.parametrize("season_generated", [False, True])
@pytest.mark.parametrize("extra,kw", [
    ({"DistributionNumber": "110"}, {"distribution_number": "110"}),
    ({}, {"release_date": "2015-03-01"}),
])
def test_both_adapters_agree_under_a_user_or_generated_season(season_generated, extra, kw):
    title = {"Title": "2024", "_lang": "en"}
    if season_generated:
        title["SystemGenerated"] = "true"
    self_base = {"ReleaseDate": kw["release_date"]} if "release_date" in kw else {}
    json_full, _ = build_full_base(self_base, {"ResourceName": [title]}, "Episode",
                                   extra=extra, series_title="America Reports")
    parent = _Rec(creation_type="Season",
                  titles=[_Title(text="2024", lang="en", is_resource=True,
                                 system_generated=season_generated)])
    rec_full = build_full_record(_Rec(creation_type="Episode", **kw), parent, "Episode",
                                 series_title="America Reports")
    assert json_full["ResourceName"][0]["Title"] == rec_full.titles[0].text
    assert ("America Reports" in rec_full.titles[0].text) is not season_generated
