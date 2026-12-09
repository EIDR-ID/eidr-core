"""eidr_core.verdicts: the shared verdict resolver (C4, 2026-10-15).

Extracted from BMRtoAltID's ``bmr_altid/verdicts.py``; before release its own
60 verdict tests were run against this module (aliased in place of theirs)
and passed, and every assessed sheet on this machine resolved identically
through both. These tests pin, here, the rules whose wrong answer is silent
(a row resolved to the record a human rejected looks like a good fill), and
the two parameters the extraction added.
"""
from __future__ import annotations

import pytest

from eidr_core import verdicts as V
from eidr_core.bmr_io import ROW_ID_COLUMN

E1 = "10.5240/7791-8534-2C23-9030-8610-5"
E2 = "10.5240/FB57-D43B-1EED-CAD7-929C-N"


def test_the_ids_used_here_are_valid():
    assert V.read_asserted_id(E1).value == E1 and V.read_asserted_id(E2).value == E2


def test_match_not_listed_with_a_blank_match_never_falls_back_to_the_proposal():
    """THE TRAP: the blank means 'not among those shown'."""
    got = V.resolve_row({"EIDR Assessment": "Accept: sole match", "EIDR Proposed Match": E1,
                         "Human Review": "MATCH_NOT_LISTED"}, 4)
    assert got.status == "UNRESOLVED" and got.resolved_id == ""


def test_a_named_record_under_match_not_listed_is_used_unless_it_is_the_proposal():
    row = {"EIDR Assessment": "Review", "EIDR Proposed Match": E1,
           "Human Review": "MATCH_NOT_LISTED", "Human Reviewed Match": E2}
    assert V.resolve_row(row, 4).resolved_id == E2
    row["Human Reviewed Match"] = E1  # contradiction guard: mechanism (item 2)
    assert V.resolve_row(row, 4).status == "UNRESOLVED"


@pytest.mark.parametrize("assessment,clears", [
    ("Agree", True), ("Agree: no match", True), ("Disagree: all candidates rejected", True),
    ("Accept: sole match", True), ("Accept: anything new", True), ("Skip: out of scope", True),
    ("Review", False), ("Disagree: tamr picked another", False), ("", False)])
def test_the_no_review_test_is_a_rule_not_a_list(assessment, clears):
    assert V.clears_without_a_human(assessment) is clears


def test_no_human_and_a_clearing_verdict_uses_the_proposal_unless_a_human_is_required():
    row = {"EIDR Assessment": "Accept: sole match", "EIDR Proposed Match": E1}
    assert V.resolve_row(row, 4).resolved_id == E1
    assert V.resolve_row(row, 4, require_human=True).status == "NOT_CLEARED"


def test_member_role_never_overwrites_an_assigned_id_and_proposal_role_answers_it():
    row = {"EIDR Assessment": "Review", "EIDR Proposed Match": E1, "Assigned EIDR ID": E1,
           "Human Review": "CORRECT_PICK", "Human Reviewed Match": E2}
    held = V.resolve_row(row, 4)
    assert held.status == "UNRESOLVED" and "Not overwriting" in held.detail
    answered = V.resolve_row(row, 4, assigned_id_role="proposal")
    assert (answered.status, answered.resolved_id) == ("CONFIRMED", E2)
    with pytest.raises(ValueError):
        V.resolve_row(row, 4, assigned_id_role="claimant")


def test_sentinels_mean_no_id_and_can_be_widened():
    row = {"EIDR Assessment": "Review", "Human Review": "CORRECT_PICK",
           "Human Reviewed Match": E2, "Assigned EIDR ID": "pending"}
    # "pending" is neither a sentinel nor an ID: the member check ignores an
    # unreadable assertion, so the reviewer's answer stands either way...
    assert V.resolve_row(row, 4).resolved_id == E2
    # ...and a widened set reads it as "no ID" explicitly.
    assert V.read_asserted_id("pending", V.NO_ID_SENTINELS | {"pending"}).absent
    assert V.read_asserted_id("Candidates Found").absent
    assert V.read_asserted_id("10.5240/7791-8534-2C23-9030-8610-X").invalid


def test_a_widened_sentinel_matches_whatever_its_case_or_padding():
    """FCR core-AR-01: the cell was lowered but the caller's set was not, so
    'Pending' (the natural spelling of a sheet value) never matched and the
    cell read as an invalid ID -- a wrong answer that looks like a finding."""
    widened = V.NO_ID_SENTINELS | {"Pending", " On Hold "}
    for cell in ("pending", "Pending", "PENDING", "on hold", "On Hold"):
        got = V.read_asserted_id(cell, widened)
        assert got.absent and not got.invalid, cell


def test_asserted_id_is_a_frozen_value_with_the_old_field_order():
    """FCR core-AM-22: a frozen slotted dataclass. Positional construction
    keeps raw/value/invalid/reason; equality and hashing are by value now."""
    import dataclasses

    a = V.AssertedId("x", "X", False, "")
    assert (a.raw, a.value, a.invalid, a.reason) == ("x", "X", False, "")
    assert a == V.AssertedId("x", "X") and hash(a) == hash(V.AssertedId("x", "X"))
    assert V.read_asserted_id(E1) == V.read_asserted_id(E1)
    assert repr(V.AssertedId("r")) == "AssertedId(raw='r', value='', invalid=False, reason='')"
    with pytest.raises(dataclasses.FrozenInstanceError):
        a.value = "Y"  # type: ignore[misc]
    assert not hasattr(a, "__dict__")      # slots=True
    assert V.AssertedId("").absent and not V.AssertedId("x", invalid=True).absent


def test_the_reviewers_relation_line_travels_and_a_contradicting_one_is_held():
    row = {"EIDR Assessment": "Review", "Human Review": "CORRECT_PICK",
           "Human Reviewed Match": E2, "Human Review Notes": f"RELATION: {E2} IsPackagingOf\nok"}
    assert V.resolve_row(row, 4).relation == "IsPackagingOf"
    row["Human Review Notes"] = f"RELATION: {E1} IsPackagingOf"
    assert V.resolve_row(row, 4).status == "UNRESOLVED"
    assert V.reviewer_relation("see RELATION: x y on line 1") is None


def test_an_unknown_review_code_is_reported_not_interpreted():
    got = V.resolve_row({"EIDR Assessment": "Review", "Human Review": "ACCEPT_SOMETHING",
                         "Human Reviewed Match": E1}, 4)
    assert got.status == "UNRESOLVED" and "not one of" in got.detail


# --- copied from BMRtoAltID tests/test_verdicts.py (FCR core-AR-13 (a)) -------
# verdicts has one consumer, and that consumer's CI does not gate a push
# here, so these four branches -- each a silent wrong answer if it breaks --
# now fail here first. Kept as close to the originals as the local helpers
# allow; the BMRtoAltID suite still holds the full set.

E3 = "10.5240/43A3-BBBA-125C-CD42-C155-7"


def _resolve(require_human=False, **cells):
    row = {ROW_ID_COLUMN: "R1"}
    row.update(cells)
    return V.resolve_row(row, sheet_row=4, require_human=require_human)


def test_duplicates_merge_resolves_to_the_survivor_and_keeps_the_merged_ids():
    # The reviewer asserts the CANDIDATES are duplicates of one another, so
    # the row resolves to the survivor AND the merged ids are reportable.
    got = _resolve(**{V.ASSESSMENT_COLUMN: "Review",
                      V.HUMAN_REVIEW_COLUMN: "DUPLICATES_MERGE",
                      "Human Reviewed Match": E1, "Duplicate EIDR IDs": f"{E2},{E3}"})
    assert got.status == "CONFIRMED" and got.resolved_id == E1
    assert set(got.merged_ids) == {E2, E3}


@pytest.mark.parametrize("code", ["ACCEPT_NOMATCH", "CORRECT_NOMATCH", "SET_NOMATCH"])
def test_the_no_match_codes_resolve_to_no_match_not_to_an_id(code):
    got = _resolve(**{V.ASSESSMENT_COLUMN: "Review", V.HUMAN_REVIEW_COLUMN: code,
                      "Human Reviewed Match": V.NO_MATCH, "EIDR Proposed Match": E2})
    assert got.status == "NO_MATCH"
    assert got.resolved_id == ""


def test_an_uncleared_verdict_needs_review_under_either_policy():
    for require_human in (True, False):
        got = _resolve(require_human=require_human,
                       **{V.ASSESSMENT_COLUMN: "Review", "EIDR Proposed Match": E1})
        assert got.status == "NEEDS_REVIEW"
        assert V.fill_map([got]) == {}


def test_a_sheet_that_was_never_assessed_is_refused_at_the_header(tmp_path):
    # Systemic: it fails identically on every row, so it stops the run
    # before any row is read.
    openpyxl = pytest.importorskip("openpyxl")  # the [bmr] extra: open_sheet reads it
    from eidr_core.bmr_io import ASSIGNED_ID_COLUMN, DATA_START, HEADER_ROW
    from eidr_core.bmr_io.subset import required_headers

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Stand-Alone Works"
    ws.cell(1, 1).value = "Version:"
    ws.cell(1, 2).value = "22"
    headers = list(required_headers("non_episodic")) + ["Alt ID 1", "Domain 1"]
    for c, h in enumerate(headers, 1):
        ws.cell(HEADER_ROW, c).value = h
    col = {h: c for c, h in enumerate(headers, 1)}
    ws.cell(DATA_START, col[ROW_ID_COLUMN]).value = "R0"
    ws.cell(DATA_START, col[ASSIGNED_ID_COLUMN]).value = E1
    path = tmp_path / "a.xlsx"
    wb.save(path)
    with pytest.raises(ValueError, match="EIDR Assessment"):
        V.resolve_sheet(str(path), "Stand-Alone Works")


# --- format_candidates: the C# Candidates Found line (0.98.0) --------------
# Pinned to the C# Bulk Match Register's text (BMRLib/Data.cs, the
# Candidates Found branch):
#   note += "ID: " + id + " Score:" + score + " LowThreshold:" + low
#           + " HighThreshold:" + high + ", ";
# BMR-Review and De-Dupe UI parse this line, so a drifted space or a dropped
# trailing ", " would make the Python BMR tool's cells differ from the C#'s
# silently.

def test_format_candidates_is_the_csharp_text_character_for_character():
    got = V.format_candidates([
        ("10.5240/1111-2222-3333-4444-5555-6", "88", "70", "90"),
        ("10.5240/7777-8888-9999-AAAA-BBBB-C", "74", "70", "90"),
    ])
    # python-bmr requirements R-MATCH-6, its two-candidate example verbatim.
    assert got == (
        "ID: 10.5240/1111-2222-3333-4444-5555-6 Score:88 LowThreshold:70 HighThreshold:90, "
        "ID: 10.5240/7777-8888-9999-AAAA-BBBB-C Score:74 LowThreshold:70 HighThreshold:90, ")


def test_format_candidates_one_candidate_keeps_the_trailing_comma_and_space():
    assert V.format_candidates(iter([("10.5240/A", "91", "60", "90")])) == (
        "ID: 10.5240/A Score:91 LowThreshold:60 HighThreshold:90, ")


def test_format_candidates_of_none_is_empty():
    assert V.format_candidates([]) == ""


def test_format_candidates_writes_each_value_as_given():
    # The registry's attribute text is written as is: no trimming, no number
    # formatting, the registry's order kept.
    got = V.format_candidates([("B", "091", "60", "90"), ("A", "7", "6", "9")])
    assert got == ("ID: B Score:091 LowThreshold:60 HighThreshold:90, "
                   "ID: A Score:7 LowThreshold:6 HighThreshold:9, ")
