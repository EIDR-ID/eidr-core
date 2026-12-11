"""The actions dialect (altidtool-format v1.7; CLEAR_RELATION v1.8): parse_actions,
format_action, write_actions, action_problem.

A wrong reading is silent and lands on the registry: a column read under the
wrong name moves an Alt ID to the wrong domain, a refusal missed removes more
than its author meant. So the header mapping, every action's requirements and
the refusals are pinned, and the writer is checked against the reader.
"""
from __future__ import annotations

import pytest

from eidr_core.altidtool_io import (
    ACTION_COLUMNS,
    AltIdAction,
    action_problem,
    format_action,
    parse_actions,
    write_actions,
)

ID = "10.5240/2492-B8CF-BD6E-FEC8-D65C-J"
HEADER = "\t".join(ACTION_COLUMNS)


def _one(*rows: str, header: str = HEADER) -> list[AltIdAction]:
    return list(parse_actions([header, *rows]))


def test_the_canonical_header_is_the_ruled_one():
    assert ACTION_COLUMNS == ("Action", "Content_ID", "Id_Type", "Value", "Current_Domain",
                              "New_Domain", "New_Value", "New_Relation", "Note")


def test_eidr_wikidatas_exact_header_and_rows_read_unconverted():
    # Its applier's column order (no New_Value; scripts/apply_registry_domain_
    # remediation.py) and a row of its generator, with CRLF as its files have.
    header = ("Action\tContent_ID\tId_Type\tValue\tCurrent_Domain\tNew_Domain"
              "\tNew_Relation\tNote\r\n")
    got = list(parse_actions([
        header,
        f"CASE_FIX\t{ID}\tProprietary\t17972\twebedia-group.com\tallocine.fr/film\t\t"
        "AlloCiné (P1265)\r\n",
        f"REMOVE_EXCLUDED\t{ID}\tProprietary\tx1\tbad.example\t\t\t"
        "domain dispositioned Exclude\r\n",
        f"SET_RELATION_DEPRECATED\t{ID}\tProprietary\t9\told.example\t\tDeprecated\twas ''\r\n",
        f"RETYPE\t{ID}\tProprietary\t55\tvudu.com/MTID\tathome.fandango.com\t\t\r\n",
    ]))
    assert got[0] == AltIdAction("RETYPE", ID, "Proprietary", "17972", "webedia-group.com",
                                 new_domain="allocine.fr/film",
                                 note="AlloCiné (P1265) [CASE_FIX]")
    assert got[1].action == "REMOVE" and got[1].note.endswith(" [REMOVE_EXCLUDED]")
    assert got[2].action == "SET_RELATION" and got[2].new_relation == "Deprecated"
    assert got[2].note == "was '' [SET_RELATION_DEPRECATED]"
    assert got[3].action == "RETYPE" and got[3].note == ""      # canonical name: no tag


def test_the_ten_eidr_wikidata_names():
    names = {"REMOVE_EXCLUDED": "REMOVE", "REMOVE_BAD_VALUE": "REMOVE",
             "REMOVE_BARE_DUP": "REMOVE", "REMOVE_QUALIFIED_DUP": "REMOVE",
             "RETYPE": "RETYPE", "CASE_FIX": "RETYPE", "RETYPE_VALUE": "RETYPE",
             "SET_RELATION": "SET_RELATION", "SET_RELATION_DEPRECATED": "SET_RELATION",
             "ADD_ALTID": "ADD"}
    rows = {"REMOVE": "\tProprietary\tv\td.example\t\t\t",
            "RETYPE": "\tProprietary\tv\td.example\tn.example\t\t",
            "SET_RELATION": "\tProprietary\tv\td.example\t\t\tDeprecated",
            "ADD": "\tProprietary\t\t\tn.example\tv2\t"}
    header = "\t".join(ACTION_COLUMNS[:-1])
    for name, canonical in names.items():
        (a,) = _one(f"{name}\t{ID}{rows[canonical]}", header=header)
        assert a.action == canonical
        assert a.note == ("" if name == canonical else f"[{name}]")


def test_add_altid_moves_new_value_and_new_domain_into_value_and_domain():
    (a,) = _one(f"ADD_ALTID\t{ID}\tProprietary\t\t\tfdb.cz\t147687\t\tfrom Wikidata")
    assert a == AltIdAction("ADD", ID, "Proprietary", "147687", "fdb.cz",
                            note="from Wikidata [ADD_ALTID]")
    with pytest.raises(ValueError, match="two different Values"):
        _one(f"ADD_ALTID\t{ID}\tProprietary\t1\t\tfdb.cz\t2\t\t")


def test_set_relation_deprecated_says_what_it_sets():
    (a,) = _one(f"SET_RELATION_DEPRECATED\t{ID}\tIMDB\ttt1\t\t\t\t\t")
    assert a.new_relation == "Deprecated"
    with pytest.raises(ValueError, match="SET_RELATION_DEPRECATED with New_Relation"):
        _one(f"SET_RELATION_DEPRECATED\t{ID}\tIMDB\ttt1\t\t\t\tIsSourceOf\t")


def test_header_aliases_and_any_order():
    header = "Reason\tType\tEIDR_ID\tAction\tValue\tDomain"
    (a,) = _one(f"why\tProprietary\t{ID}\tREMOVE\tv\td.example", header=header)
    assert a == AltIdAction("REMOVE", ID, "Proprietary", "v", "d.example", note="why")


def test_header_refusals():
    with pytest.raises(ValueError, match="no Action column"):
        list(parse_actions([f"{ID}\tIMDB\ttt1"]))          # a v1.6 line is not a header
    with pytest.raises(ValueError, match="unknown column 'New_Doman'"):
        _one(header="Action\tContent_ID\tNew_Doman")
    with pytest.raises(ValueError, match="appears twice"):
        _one(header="Action\tContent_ID\tDomain\tCurrent_Domain")
    with pytest.raises(ValueError, match="no Content_ID"):
        _one(header="Action\tId_Type")
    with pytest.raises(ValueError, match="no Action column"):
        _one(header="action\tContent_ID")                    # names are exact


def test_blank_lines_bom_short_and_long_rows():
    got = list(parse_actions(["", "﻿" + HEADER + "\n", "\n",
                              f"REMOVE_TYPE\t{ID}\tIMDB\n", "   \n"]))
    assert got == [AltIdAction("REMOVE_TYPE", ID, "IMDB")]   # short row: rest empty
    with pytest.raises(ValueError, match="10 cells under a header of 9"):
        _one(f"REMOVE\t{ID}\tIMDB\ttt1\t\t\t\t\t\textra")
    assert list(parse_actions([])) == []


def test_cells_are_trimmed():
    (a,) = _one(f" REMOVE \t {ID} \t IMDB \t tt1 ")
    assert a == AltIdAction("REMOVE", ID, "IMDB", "tt1")


@pytest.mark.parametrize("row,match", [
    (f"FROB\t{ID}\tIMDB\ttt1", "unknown action 'FROB'"),
    ("REMOVE\t\tIMDB\ttt1", "needs the record's EIDR ID"),
    # v1.6's refusals
    (f"REMOVE_TYPE\t{ID}", "would remove every Alt ID"),
    (f"REMOVE_TYPE\t{ID}\tProprietary", "remove one Proprietary domain with REMOVE_DOMAIN"),
    (f"REMOVE_TYPE\t{ID}\tIMDB\ttt1", "REMOVE_TYPE takes no Value"),
    (f"REMOVE_DOMAIN\t{ID}\tProprietary", "would remove every Proprietary Alt ID"),
    (f"REMOVE_DOMAIN\t{ID}\tIMDB\t\td.example", "Id_Type must be Proprietary"),
    (f"REMOVE_DOMAIN\t{ID}\tProprietary\tv\td.example", "REMOVE_DOMAIN takes no Value"),
    # targets
    (f"REMOVE\t{ID}\tIMDB", "REMOVE needs the Alt ID's value"),
    (f"REMOVE\t{ID}\t\ttt1", "REMOVE needs the Alt ID's type"),
    (f"REMOVE\t{ID}\tProprietary\tv", "a Proprietary REMOVE needs its domain"),
    (f"REMOVE\t{ID}\tIMDB\ttt1\t\tx", "REMOVE takes no New_Domain"),
    (f"RETYPE\t{ID}\tProprietary\tv\td.example", "RETYPE needs New_Domain or New_Value"),
    (f"RETYPE\t{ID}\tIMDB\ttt1\t\tn.example", "only Proprietary has one"),
    (f"RETYPE\t{ID}\tProprietary\tv\td.example\tn.example\t\tIsSourceOf",
     "RETYPE takes no New_Relation"),
    (f"SET_RELATION\t{ID}\tIMDB\ttt1", "SET_RELATION needs the relation to set"),
    (f"SET_RELATION\t{ID}\tIMDB\ttt1\t\t\tx\tDeprecated", "SET_RELATION takes no New_Value"),
    # ADD
    (f"ADD\t{ID}\tIMDB", "ADD needs the Alt ID's value"),
    (f"ADD\t{ID}\tProprietary\tv", "a Proprietary ADD needs its domain"),
    (f"ADD\t{ID}\tIMDB\ttt1\timdb.com", "a domain belongs to Proprietary only"),
    (f"ADD\t{ID}\tProprietary\tv\td.example\tn.example", "ADD takes no New_Domain"),
])
def test_row_refusals(row, match):
    with pytest.raises(ValueError, match=match):
        _one(row)


def test_a_needed_column_missing_from_the_header_is_named():
    with pytest.raises(ValueError, match=r"the header has no Value column"):
        _one(f"REMOVE\t{ID}\tIMDB", header="Action\tContent_ID\tId_Type")
    with pytest.raises(ValueError, match="the header has neither column"):
        _one(f"RETYPE\t{ID}\tIMDB\ttt1", header="Action\tContent_ID\tId_Type\tValue")


def test_relation_is_optional_and_narrows_the_target():
    header = HEADER.replace("Current_Domain", "Current_Domain\tRelation")
    (a,) = _one(f"REMOVE\t{ID}\tIMDB\ttt1\t\tIsSourceOf\t\t\t\t", header=header)
    assert a.relation == "IsSourceOf"
    with pytest.raises(ValueError, match="ADD takes no Relation"):
        _one(f"ADD\t{ID}\tIMDB\ttt1\t\tIsSourceOf\t\t\t\t", header=header)


# -- the writer and the reader agree ------------------------------------------

ALL = [
    AltIdAction("ADD", ID, "Proprietary", "147687", "fdb.cz", note="from Wikidata [ADD_ALTID]"),
    AltIdAction("ADD", ID, "IMDB", "tt0133093", new_relation="IsSourceOf"),
    AltIdAction("REMOVE", ID, "IMDB", "tt1"),
    AltIdAction("REMOVE", ID, "Proprietary", "v", "d.example", relation="Deprecated"),
    AltIdAction("REMOVE_TYPE", ID, "ISAN"),
    AltIdAction("REMOVE_DOMAIN", ID, "Proprietary", domain="d.example"),
    AltIdAction("RETYPE", ID, "Proprietary", "shows/x", "trakt.tv/movies",
                new_domain="trakt.tv/shows", new_value="x", note="P8013 [RETYPE_VALUE]"),
    AltIdAction("SET_RELATION", ID, "Proprietary", "9", "old.example",
                new_relation="Deprecated", note="AlloCiné"),
    # v1.8: a named type narrowed to its Deprecated relation (D104's case),
    # and a Proprietary target with its domain.
    AltIdAction("CLEAR_RELATION", ID, "IMDB", "tt0133093", relation="Deprecated",
                note="resolves (D104)"),
    AltIdAction("CLEAR_RELATION", ID, "Proprietary", "603", "themoviedb.org/movie"),
]


def test_round_trip_through_a_file(tmp_path):
    p = tmp_path / "actions.tsv"
    assert write_actions(p, ALL) == len(ALL)
    text = p.read_text(encoding="utf-8")
    # A target relation is present, so the Relation column joins the header.
    assert text.splitlines()[0] == HEADER.replace("Current_Domain", "Current_Domain\tRelation")
    assert "\r" not in text
    with p.open(encoding="utf-8") as fh:
        assert list(parse_actions(fh)) == ALL


def test_without_a_target_relation_the_header_is_canonical(tmp_path):
    p = tmp_path / "a.tsv"
    write_actions(p, [a for a in ALL if not a.relation])
    assert p.read_text(encoding="utf-8").splitlines()[0] == HEADER


def test_format_action_round_trips_each_row():
    for a in ALL:
        cols = ACTION_COLUMNS if not a.relation else (
            *ACTION_COLUMNS[:5], "Relation", *ACTION_COLUMNS[5:])
        line = format_action(a, cols)
        assert list(parse_actions(["\t".join(cols), line])) == [a]


@pytest.mark.parametrize("action,match", [
    (AltIdAction("CASE_FIX", ID, "Proprietary", "v", "d", new_domain="n"), "unknown action"),
    (AltIdAction("REMOVE_TYPE", ID), "would remove every Alt ID"),
    (AltIdAction("REMOVE", ID, "IMDB", "tt1", relation="Deprecated"), "no column"),
    (AltIdAction("REMOVE", ID, "IMDB", "tt\t1"), "tab or line break"),
    (AltIdAction("REMOVE", ID, "IMDB", "tt1", note=" padded"), "surrounding whitespace"),
    (AltIdAction("ADD", ID, "ShortDOI", "10/abc"), "ALT_ID_SYSTEM_ASSIGNED"),
    (AltIdAction("ADD", ID, "Proprietary", "a b", "d.example"), "ALT_ID_INVALID_VALUE"),
])
def test_format_action_refuses_what_the_reader_would_not_return(action, match):
    with pytest.raises(ValueError, match=match):
        format_action(action)


def test_format_action_refuses_non_canonical_columns():
    with pytest.raises(ValueError, match="not canonical"):
        format_action(ALL[2], ("Action", "Content_ID", "Type", "Value"))


def test_write_actions_writes_nothing_when_any_row_is_refused(tmp_path):
    p = tmp_path / "a.tsv"
    with pytest.raises(ValueError):
        write_actions(p, [ALL[2], AltIdAction("REMOVE_TYPE", ID)])
    assert not p.exists()


# -- action_problem -----------------------------------------------------------

def test_action_problem_checks_what_the_action_writes():
    assert action_problem(AltIdAction("REMOVE", ID, "ShortDOI", "10/x")) is None
    assert action_problem(AltIdAction("ADD", ID, "IMDB", "tt1", new_relation="Bogus"))[0] \
        == "ALT_ID_INVALID_RELATION"
    assert action_problem(AltIdAction("RETYPE", ID, "Proprietary", "v", "d.example",
                                      new_domain="dé.example"))[0] == "NON_ASCII_VALUE"
    assert action_problem(AltIdAction("RETYPE", ID, "Proprietary", "v", "d.example",
                                      new_value="x{y}"))[0] == "ALT_ID_INVALID_VALUE"
    assert action_problem(AltIdAction("SET_RELATION", ID, "IMDB", "tt1",
                                      new_relation="IsSourceOf")) is None
    # A named type's value is held to its schema pattern elsewhere, not to the
    # URI-safety check (merge-rules 3.3): a SICI-style DOI may hold < and >.
    assert action_problem(AltIdAction("ADD", ID, "DOI", "10.1000/<x>")) is None


# -- CLEAR_RELATION (v1.8, 2026-12-11; operator D104) -------------------------
# The one way to say "no relation" on an existing Alt ID. Each test below
# fails on 0.101.0, where CLEAR_RELATION was an unknown action.

def test_clear_relation_reads_a_named_type_and_a_proprietary_target():
    named, prop = _one(f"CLEAR_RELATION\t{ID}\tIMDB\ttt0133093\t\t\t\t\tresolves",
                       f"CLEAR_RELATION\t{ID}\tProprietary\t603\tthemoviedb.org/movie")
    assert named == AltIdAction("CLEAR_RELATION", ID, "IMDB", "tt0133093", note="resolves")
    assert prop == AltIdAction("CLEAR_RELATION", ID, "Proprietary", "603",
                               "themoviedb.org/movie")


def test_clear_relation_round_trips_through_a_file(tmp_path):
    rows = [AltIdAction("CLEAR_RELATION", ID, "IMDB", "tt0133093"),
            AltIdAction("CLEAR_RELATION", ID, "Proprietary", "603", "themoviedb.org/movie")]
    p = tmp_path / "clear.tsv"
    assert write_actions(p, rows) == 2
    # No target relation, so the header stays canonical.
    assert p.read_text(encoding="utf-8").splitlines()[0] == HEADER
    with p.open(encoding="utf-8") as fh:
        assert list(parse_actions(fh)) == rows


def test_clear_relation_narrowed_by_relation_round_trips(tmp_path):
    header = HEADER.replace("Current_Domain", "Current_Domain\tRelation")
    (a,) = _one(f"CLEAR_RELATION\t{ID}\tIMDB\ttt1\t\tDeprecated\t\t\t\t", header=header)
    assert a == AltIdAction("CLEAR_RELATION", ID, "IMDB", "tt1", relation="Deprecated")
    p = tmp_path / "narrowed.tsv"
    write_actions(p, [a])
    assert p.read_text(encoding="utf-8").splitlines()[0] == header
    with p.open(encoding="utf-8") as fh:
        assert list(parse_actions(fh)) == [a]


@pytest.mark.parametrize("row,match", [
    (f"CLEAR_RELATION\t{ID}\tIMDB\ttt1\t\t\t\tIsSameAs", "CLEAR_RELATION takes no New_Relation"),
    (f"CLEAR_RELATION\t{ID}\tIMDB\ttt1\t\t\t\tDeprecated", "CLEAR_RELATION takes no New_Relation"),
    (f"CLEAR_RELATION\t{ID}\tProprietary\tv\td.example\tn.example",
     "CLEAR_RELATION takes no New_Domain"),
    (f"CLEAR_RELATION\t{ID}\tIMDB\ttt1\t\t\ttt2", "CLEAR_RELATION takes no New_Value"),
    (f"CLEAR_RELATION\t{ID}\tIMDB", "CLEAR_RELATION needs the Alt ID's value"),
    (f"CLEAR_RELATION\t{ID}\t\ttt1", "CLEAR_RELATION needs the Alt ID's type"),
    (f"CLEAR_RELATION\t{ID}\tProprietary\tv", "a Proprietary CLEAR_RELATION needs its domain"),
    ("CLEAR_RELATION\t\tIMDB\ttt1", "needs the record's EIDR ID"),
])
def test_clear_relation_refusals(row, match):
    with pytest.raises(ValueError, match=match):
        _one(row)


@pytest.mark.parametrize("action,match", [
    (AltIdAction("CLEAR_RELATION", ID, "IMDB", "tt1", new_relation="IsSameAs"),
     "CLEAR_RELATION takes no New_Relation"),
    (AltIdAction("CLEAR_RELATION", ID, "Proprietary", "v"), "needs its domain"),
    (AltIdAction("CLEAR_RELATION", ID, "ShortDOI", "10/abc"), "ALT_ID_SYSTEM_ASSIGNED"),
])
def test_the_writer_refuses_what_the_reader_refuses_for_clear_relation(action, match):
    with pytest.raises(ValueError, match=match):
        format_action(action)


def test_action_problem_checks_the_cleared_alt_id():
    # What CLEAR_RELATION writes is the target with no relation, judged as
    # SET_RELATION's result is: a system-assigned type is still refused.
    assert action_problem(AltIdAction("CLEAR_RELATION", ID, "ShortDOI", "10/x"))[0] \
        == "ALT_ID_SYSTEM_ASSIGNED"
    assert action_problem(AltIdAction("CLEAR_RELATION", ID, "IMDB", "tté1"))[0] \
        == "NON_ASCII_VALUE"
    assert action_problem(AltIdAction("CLEAR_RELATION", ID, "IMDB", "tt1",
                                      relation="Deprecated")) is None
    # The relation judged is the empty one, whatever New_Relation holds; the
    # refusal of a New_Relation is the reader's and the writer's.
    assert action_problem(AltIdAction("CLEAR_RELATION", ID, "IMDB", "tt1",
                                      new_relation="Bogus")) is None


def test_set_relation_with_a_blank_relation_is_still_refused_and_points_at_clear():
    with pytest.raises(ValueError, match=r"SET_RELATION needs the relation to set "
                                         r"\(New_Relation is empty\); to leave the Alt ID "
                                         r"with no relation, use CLEAR_RELATION"):
        _one(f"SET_RELATION\t{ID}\tIMDB\ttt1\t\t\t\t\t")
    with pytest.raises(ValueError, match="use CLEAR_RELATION"):
        format_action(AltIdAction("SET_RELATION", ID, "IMDB", "tt1"))


def test_set_relation_deprecated_is_unchanged_beside_clear_relation():
    # The alias still SETS Deprecated on a blank New_Relation, in a file that
    # also clears one: a blank cell never turns one action into the other.
    dep, clr = _one(f"SET_RELATION_DEPRECATED\t{ID}\tIMDB\ttt1\t\t\t\t\t",
                    f"CLEAR_RELATION\t{ID}\tIMDB\ttt1\t\t\t\t\t")
    assert dep == AltIdAction("SET_RELATION", ID, "IMDB", "tt1", new_relation="Deprecated",
                              note="[SET_RELATION_DEPRECATED]")
    assert clr == AltIdAction("CLEAR_RELATION", ID, "IMDB", "tt1")


def test_an_unknown_action_lists_the_seven_canonical_ones():
    with pytest.raises(ValueError, match=r"canonical: ADD, REMOVE, REMOVE_TYPE, REMOVE_DOMAIN, "
                                         r"RETYPE, SET_RELATION, CLEAR_RELATION;"):
        _one(f"FROB\t{ID}\tIMDB\ttt1")
    # No alias reaches it: CLEAR is not a name for CLEAR_RELATION.
    with pytest.raises(ValueError, match="unknown action 'CLEAR'"):
        _one(f"CLEAR\t{ID}\tIMDB\ttt1")
