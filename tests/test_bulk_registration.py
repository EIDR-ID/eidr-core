"""One registration process for the bulk ingests (specs/bulk-registration.md).

A wrong route is silent: forced accept switches the registry's own duplicate
check off, so a row that should have been held becomes a second record of one
work and nothing reports it. The vectors pin every rule of the specification;
the tests below pin what a vector cannot show: that the fast grouping finds
what comparing every pair finds, and what the written workbooks carry.
"""
from __future__ import annotations

import itertools
import json
import random
import zipfile
from importlib.resources import files
from types import SimpleNamespace

import pytest

from eidr_core import bulk_registration as br
from eidr_core.bmr_io import TEMPLATES
from eidr_core.ids import check_character
from eidr_core.registry import Child, RegistryUnreadable, read_children

VECTORS = json.loads((files("eidr_core") / "specs" / "bulk_registration" / "vectors.json")
                     .read_text(encoding="utf-8"))


def eidr(n: int) -> str:
    body = "-".join(f"{(n * 7919 + i * 104729) % 65536:04X}" for i in range(5))
    return f"10.5240/{body}-{check_character(body.replace('-', ''))}"


SERIES, OURS, FOREIGN = eidr(1), eidr(2), eidr(3)


class Fake:
    """A registry that answers from a vector's ``registry`` block."""

    def __init__(self, block=None):
        self.block = block or {}
        self.read: list[str] = []

    def children(self, eidr_id):
        self.read.append(eidr_id)
        if eidr_id in self.block.get("unreadable", ()):
            raise RegistryUnreadable("timed out")
        return [Child(**c) for c in self.block.get("children", {}).get(eidr_id, ())]

    def record_row(self, eidr_id):
        return self.block["records"][eidr_id]

    def with_alt_id(self, domain, value):
        return [i for a in self.block.get("alt_ids", ())
                if (a["domain"], a["value"]) == (domain, value) for i in a["on"]]


def run(case):
    registry = Fake(case.get("registry"))
    judgements = {k: br.Judgement(j["verdict"], j.get("eidr_id", ""),
                                  frozenset(j.get("rejected", ())))
                  for k, j in case.get("judgements", {}).items()}
    plan = br.route(case["sheets"], registry, judgements=judgements,
                    last_match=case.get("last_match"), created=case.get("created", ()),
                    fresh_parents=case.get("fresh_parents", ()),
                    same_work=case.get("same_work"),
                    distinct=[tuple(p) for p in case.get("distinct", ())],
                    parent_rows=case.get("parent_rows"))
    return plan, registry


def test_the_vectors_are_for_this_version_of_the_specification():
    assert VECTORS["spec_version"] == br.SPEC_VERSION


@pytest.mark.parametrize("case", VECTORS["cases"], ids=lambda c: c["name"])
def test_vector(case):
    plan, registry = run(case)
    got = {i: {"route": r.route, "rule": r.rule} for i, r in plan.rows.items()}
    assert got == case["expect"], {i: r.reason for i, r in plan.rows.items()}
    assert [list(g.row_ids) for g in plan.groups] == case["groups"]
    assert all(r.reason for r in plan.rows.values())
    if "children_read" in case:
        assert registry.read == case["children_read"]


@pytest.mark.parametrize("case", VECTORS["known_episodes"], ids=lambda c: c["name"])
def test_known_episodes(case):
    got = br.known_episodes(case["rows"], case["records"], own_domains={"tvmaze.com/episodes"})
    assert {i: j.eidr_id for i, j in got.items()} == case["expect"]
    assert all(j.verdict == br.MATCHED for j in got.values())


def test_a_parent_whose_date_nobody_gave_is_named():
    """Otherwise a check that was never asked looks like one that passed."""
    rows = [{"Unique Row ID": "s1", "Parent EIDR/Row ID": SERIES, "Referent Type": "Season",
             "Season No.": 1, "Release Date": "2001"}]
    plan = br.route({"episodic": rows}, Fake())
    assert plan.rows["s1"].route == br.FORCED and plan.unchecked_parents == {SERIES}
    plan = br.route({"episodic": rows}, Fake(),
                    parent_rows={SERIES.lower(): {"Release Date": "2000"}})
    assert plan.rows["s1"].route == br.FORCED and not plan.unchecked_parents


def test_the_fast_grouping_finds_what_comparing_every_pair_finds():
    """Two paths to one answer: the buckets, and ``resemblance`` on each pair."""
    rng = random.Random(20261231)
    for _ in range(60):
        rows = []
        for n in range(14):
            row = {"Unique Row ID": f"e{n}", "Parent EIDR/Row ID": SERIES,
                   "Referent Type": rng.choice(["TV", "Season"])}
            number = rng.choice([None, 1, "01", 2, 3.0, "1/2"])
            row["Season No." if row["Referent Type"] == "Season" else "Distribution No."] = number
            row["Title"] = rng.choice([None, None, "Pilot", "The Pilot", "Finale"])
            row["Alternate Title 1"] = rng.choice([None, None, "Finale"])
            row["Release Date"] = rng.choice([None, "2001", "2001-05", "2001-05-03", "2002"])
            row["Alt ID 1"], row["Domain 1"] = rng.choice([(None, None), ("7", "a.com"),
                                                           ("7", "b.com")])
            row["Dist. No. Domain"] = rng.choice([None, None, "x.org"])
            rows.append(row)
        linked = {frozenset((a["Unique Row ID"], b["Unique Row ID"]))
                  for a, b in itertools.combinations(rows, 2)
                  if br.resemblance(a, b, template_a="episodic", child=True)}
        merged = [set(p) for p in linked]
        for name in (r["Unique Row ID"] for r in rows):
            touching = [g for g in merged if name in g]
            merged = [g for g in merged if name not in g]
            if touching:
                merged.append(set().union(*touching))
        groups = br.internal_duplicates({"episodic": rows})
        assert {frozenset(g.row_ids) for g in groups} == {frozenset(g) for g in merged}
        assert sum(len(g.reasons) for g in groups) == len(linked)


@pytest.mark.parametrize("sheets, kwargs", [
    ({"episodic": [{"Unique Row ID": "a"}, {"Unique Row ID": "A "}]}, {}),
    ({"episodic": [{"Title": "no id"}]}, {}),
    ({"compilation": [{"Unique Row ID": "a"}]}, {}),
    ({"non_episodic": [{"Unique Row ID": "a"}]}, {"judgements": {"b": br.Judgement(br.MISSING)}}),
    ({"non_episodic": [{"Unique Row ID": "a", "Assigned EIDR ID": OURS}]},
     {"judgements": {"a": br.Judgement(br.MATCHED, FOREIGN)}}),
    ({"non_episodic": [{"Unique Row ID": "a"}]}, {"same_work": {"a": "b"}}),
    ({"non_episodic": [{"Unique Row ID": "a"}, {"Unique Row ID": "b"}]},
     {"same_work": {"a": "b", "b": "a"}}),
])
def test_a_set_that_contradicts_itself_is_refused(sheets, kwargs):
    with pytest.raises(ValueError):
        br.route(sheets, Fake(), **kwargs)


def test_rows_that_name_each_other_are_held_and_do_not_hang():
    rows = [{"Unique Row ID": a, "Parent EIDR/Row ID": b, "Referent Type": "TV"}
            for a, b in (("a", "b"), ("b", "a"), ("c", "a"))]
    plan = br.route({"episodic": rows}, Fake())
    assert {r.route for r in plan.rows.values()} == {br.DEFERRED}


def test_rows_that_ended_with_one_record_are_reported():
    rows = [{"Unique Row ID": i, "Title": i, "Assigned EIDR ID": OURS} for i in "ab"]
    assert br.route({"non_episodic": rows}, Fake()).same_record == {OURS: ("a", "b")}


def test_a_row_the_last_match_did_not_answer_is_left_out():
    """Left in with an empty list, an errored row would be sent forced."""
    line = f"ID: {OURS} Score:60 LowThreshold:45 HighThreshold:80, ID: {FOREIGN}, "
    answered = {"none": ("NO MATCH", "This record has been identified as a potential new "
                                     "registration"),
                "one": (OURS, None), "two": ("Candidates Found", line),
                "error": ("ERROR", "systemerror: busy"), "left": (None, None),
                "odd": ("Candidates Found", None)}
    rows = [{"Unique Row ID": i, "Assigned EIDR ID": a, "Registration Errors & Notes": n}
            for i, (a, n) in answered.items()]
    assert br.last_match_of(rows) == {"none": [], "one": [OURS], "two": [OURS, FOREIGN]}


# -- section 4a --------------------------------------------------------------

def _ids(*groups, **more):
    row = dict(more)
    for n, (value, domain, relation) in enumerate(groups, 1):
        row |= {f"Alt ID {n}": value, f"Domain {n}": domain, f"Relation {n}": relation}
    return row


def test_one_id_is_the_master_and_the_others_are_duplicates():
    got = br.combine_ids([_ids(("D1", "src.example", ""), ("P1", "src.example/parent",
                                                        "IsEntirelyContainedBy")),
                          _ids(("D2", "Src.example", "IsSameAs"),
                               ("x", "other.com", "IsDerivedFrom")),
                          _ids(("D2", "src.example", "IsSameAs"), IMDb="tt1")], {"src.example"})
    assert got.masters == (("D1", "src.example", "IsSameAs"),)
    assert [(a.value, a.relation) for a in got.add] == [
        ("D1", "IsSameAs"), ("P1", "IsEntirelyContainedBy"), ("D2", "Duplicate"),
        ("x", "IsDerivedFrom"), ("tt1", "")]
    assert got.questions == ()


def test_the_id_already_on_the_record_stays_the_master():
    got = br.combine_ids([_ids(("D1", "src.example", "IsSameAs")), _ids(("D0", "src.example", ""))],
                         {"src.example"}, on_record=[br.SourceId("D0", "src.example", "")])
    assert [m.value for m in got.masters] == ["D0"]
    assert [(a.value, a.relation) for a in got.add] == [("D1", "Duplicate")]


OWN = {"src.example", "src.example/title"}


def _file_and_title(n):
    return _ids((f"T{n}", "src.example/title", "IsSameAs"), (f"F{n}", "src.example", ""))


def test_a_source_with_two_domains_has_one_master_in_each():
    """Operator, 2026-12-22: only IDs from OTHER records become Duplicate, so
    the surviving row keeps both of its own."""
    got = br.combine_ids([_file_and_title(1), _file_and_title(2)], OWN)
    assert [m.value for m in got.masters] == ["T1", "F1"]
    assert [(a.value, a.relation) for a in got.add] == [
        ("T1", "IsSameAs"), ("F1", "IsSameAs"), ("T2", "Duplicate"), ("F2", "Duplicate")]
    assert got.questions == ()


def test_the_masters_come_from_the_row_the_record_was_made_from():
    got = br.combine_ids([_file_and_title(1), _file_and_title(2)], OWN,
                         on_record=[br.SourceId("T2", "src.example/title", "IsSameAs")])
    assert [(a.value, a.relation) for a in got.add] == [
        ("T1", "Duplicate"), ("F1", "Duplicate"), ("F2", "IsSameAs")]


def test_an_id_only_another_row_has_is_still_a_duplicate():
    got = br.combine_ids([_ids(("T1", "src.example/title", "")), _file_and_title(2)], OWN)
    assert [(a.value, a.relation) for a in got.add] == [
        ("T1", "IsSameAs"), ("T2", "Duplicate"), ("F2", "Duplicate")]


def test_rows_that_all_came_later_than_the_record_give_only_duplicates():
    got = br.combine_ids([_file_and_title(1)], OWN,
                         on_record=[br.SourceId("T0", "src.example/title", "")])
    assert [a.relation for a in got.add] == ["Duplicate", "Duplicate"]


def test_a_master_the_record_holds_as_duplicate_is_a_question():
    """Adding an ID cannot change its relation, so without the question the
    record would be left with no master and nobody told."""
    got = br.combine_ids([_file_and_title(1), _file_and_title(2)], OWN,
                         on_record=[br.SourceId("F1", "src.example", "Duplicate")])
    assert [m.value for m in got.masters] == ["T1"]
    assert [(a.value, a.relation) for a in got.add] == [
        ("T1", "IsSameAs"), ("T2", "Duplicate"), ("F2", "Duplicate")]
    assert len(got.questions) == 1 and "F1" in got.questions[0]


def test_two_identities_of_one_own_domain_on_the_record_are_a_question():
    have = [br.SourceId("T0", "src.example/title", ""), br.SourceId("F0", "src.example", "")]
    assert br.combine_ids([], OWN, on_record=have).questions == ()
    have.append(br.SourceId("F9", "src.example", "IsSameAs"))
    assert len(br.combine_ids([], OWN, on_record=have).questions) == 1


def test_a_second_id_from_another_source_is_a_question_and_is_not_added():
    got = br.combine_ids([_ids(IMDb="tt1"), _ids(IMDb="tt2")], {"src.example"})
    assert [a.value for a in got.add] == ["tt1"]
    assert len(got.questions) == 1 and "tt2" in got.questions[0]


# -- the workbooks -----------------------------------------------------------

openpyxl = pytest.importorskip("openpyxl")


@pytest.fixture(params=[False, True], ids=["plain", "has-custom-properties"])
def templates(tmp_path, request):
    from openpyxl.packaging.custom import StringProperty
    out = {}
    for key in ("episodic", "non_episodic"):
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = TEMPLATES[key].sheet
        for n, name in enumerate(TEMPLATES[key].headers, 1):
            sheet.cell(3, n).value = name
        if request.param:
            book.custom_doc_props.append(StringProperty(name="ContentTypeId", value="0x01"))
        out[key] = str(tmp_path / f"{key}.xlsx")
        book.save(out[key])
    return out


def _sheet(path):
    from eidr_core.bmr_io import read_sheet
    key = "episodic" if "_episodic_" in path and "non_episodic" not in path else "non_episodic"
    return read_sheet(path, TEMPLATES[key].sheet)[1]


def _mark(path):
    return {p.name: p.value for p in openpyxl.load_workbook(path).custom_doc_props}


def test_only_a_forced_workbook_is_marked(tmp_path, templates):
    rows = [{"Unique Row ID": f"m{n}", "Title": f"Film {n}", "Release Date": "2001",
             "Assigned EIDR ID": "NO MATCH" if n else None,
             "Registration Errors & Notes": "a note" if n else None} for n in range(3)]
    plan = br.route({"non_episodic": rows}, Fake(),
                    judgements={"m1": br.Judgement(br.MISSING), "m2": br.Judgement(br.MISSING)},
                    last_match={"m2": []})
    books = br.write_workbooks(plan, str(tmp_path / "out"), templates)
    assert {b.route: b.row_ids for b in books} == {"MATCH": ("m0",), "CHECK": ("m1",),
                                                   "FORCED": ("m2",)}
    for book in books:
        assert _mark(book.path).get(br.ROUTE_PROPERTY) == ("FORCED" if book.route == "FORCED"
                                                          else None)
        # BMRTool takes only rows whose Assigned and Notes are open.
        assert not any(r.get("Assigned EIDR ID") or r.get("Registration Errors & Notes")
                       for r in _sheet(book.path))
    forced = next(b.path for b in books if b.route == "FORCED")
    with zipfile.ZipFile(forced) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        assert z.testzip() is None
    if "ContentTypeId" in _mark(templates["non_episodic"]):
        assert _mark(forced)["ContentTypeId"] == "0x01"


def test_a_forced_workbook_names_the_children_the_plan_has_seen(tmp_path, templates):
    """BMRTool stops a group when the registry lists a child whose ID is not
    in the workbook, so a part-filled parent could never be finished."""
    rows = [{"Unique Row ID": "s1", "Parent EIDR/Row ID": SERIES, "Referent Type": "Season",
             "Season No.": 1, "Assigned EIDR ID": OURS},
            {"Unique Row ID": "s2", "Parent EIDR/Row ID": SERIES, "Referent Type": "Season",
             "Season No.": 2, "Release Date": "2002"}]
    registry = Fake({"children": {SERIES: [{"eidr_id": OURS, "referent_type": "Season"},
                                           {"eidr_id": FOREIGN, "referent_type": "Season"}]},
                     "records": {FOREIGN: {"Referent Type": "Season", "Season No.": 9}}})
    plan = br.route({"episodic": rows}, registry, created=[OURS],
                    judgements={"s2": br.Judgement(br.MISSING, rejected=frozenset({FOREIGN}))},
                    last_match={"s2": []})
    [book] = br.write_workbooks(plan, str(tmp_path / "out"), templates)
    assert book.row_ids == ("s2",)
    assert [(r["Unique Row ID"], r.get("Assigned EIDR ID")) for r in _sheet(book.path)] == [
        ("s1", OURS), (br.KNOWN_CHILD_PREFIX + FOREIGN, FOREIGN), ("s2", None)]


def test_the_children_of_one_parent_stay_in_one_workbook(tmp_path, templates):
    rows = [{"Unique Row ID": f"p{p}s{n}", "Parent EIDR/Row ID": eidr(10 + p),
             "Referent Type": "Season", "Season No.": n, "Release Date": "2001"}
            for n in range(1, 4) for p in range(3)]
    plan = br.route({"episodic": rows}, Fake())
    books = br.write_workbooks(plan, str(tmp_path / "out"), templates, limit=4)
    assert [b.row_ids for b in books] == [tuple(f"p{p}s{n}" for n in (1, 2, 3)) for p in range(3)]


def test_a_child_is_written_with_its_parents_eidr_id(tmp_path, templates):
    rows = [{"Unique Row ID": "show", "Title": "Show", "Referent Type": "Series",
             "Assigned EIDR ID": SERIES},
            {"Unique Row ID": "s1", "Parent EIDR/Row ID": "show", "Referent Type": "Season",
             "Season No.": 1, "Release Date": "2001"}]
    plan = br.route({"episodic": rows}, Fake(), created=[SERIES], fresh_parents=[SERIES])
    [book] = br.write_workbooks(plan, str(tmp_path / "out"), templates)
    assert (book.level, _sheet(book.path)[0]["Parent EIDR/Row ID"]) == (1, SERIES)


def test_a_folder_with_files_in_it_is_refused(tmp_path, templates):
    plan = br.route({"non_episodic": [{"Unique Row ID": "a", "Title": "A"}]}, Fake())
    br.write_workbooks(plan, str(tmp_path / "out"), templates)
    with pytest.raises(FileExistsError):
        br.write_workbooks(plan, str(tmp_path / "out"), templates)


def test_a_template_that_carries_the_mark_is_refused(tmp_path, templates):
    plan = br.route({"non_episodic": [{"Unique Row ID": "a", "Title": "A"}]}, Fake())
    br._mark_forced(templates["non_episodic"])
    with pytest.raises(ValueError, match="marked"):
        br.write_workbooks(plan, str(tmp_path / "out"), templates)


# -- the live read -----------------------------------------------------------

def _answer(*children):
    return ('<Response xmlns="http://www.eidr.org/schema"><Status><Code>0</Code></Status>'
            + "".join(children) + "</Response>").encode()


def test_an_alt_id_check_without_an_answer_holds_the_row():
    """5.2: a reader whose mirror is too far behind raises, and the row that
    was ready for forced accept is held."""
    class Behind(Fake):
        def with_alt_id(self, domain, value):
            raise RegistryUnreadable("the mirror is 30 hours behind")

    sheets = {"non_episodic": [{"Unique Row ID": "m1", "Referent Type": "Movie", "Title": "One",
                                "Alt ID 1": "7", "Domain 1": "a.com"}]}
    given = {"judgements": {"m1": br.Judgement(br.MISSING)}, "last_match": {"m1": []}}
    assert br.route(sheets, Fake(), **given).rows["m1"].route == br.FORCED
    held = br.route(sheets, Behind(), **given).rows["m1"]
    assert held.route == br.DEFERRED and "30 hours behind" in held.reason


def test_read_children_never_turns_a_failure_into_none():
    sdk = pytest.importorskip("eidr")

    def client(answer):
        def call(_operation, _eidr_id):
            if isinstance(answer, Exception):
                raise answer
            return answer
        return SimpleNamespace(graph_traversal_xml=call)

    listed = (f"<SimpleMetadata><ID>{OURS}</ID><ReferentType>Season</ReferentType>"
              "<ResourceName>S</ResourceName><Status>valid</Status></SimpleMetadata>")
    assert read_children(client(_answer(listed, listed.replace(OURS, FOREIGN))), SERIES) == [
        Child(OURS, "Season", "S", "", "valid"), Child(FOREIGN, "Season", "S", "", "valid")]
    assert read_children(client(sdk.EIDRError("19 no children")), SERIES) == []
    for bad in (sdk.EIDRError("system busy"), _answer(), b"<html>", b"not xml",
                _answer("<SimpleMetadata><Status>valid</Status></SimpleMetadata>")):
        with pytest.raises(RegistryUnreadable):
            read_children(client(bad), SERIES)
