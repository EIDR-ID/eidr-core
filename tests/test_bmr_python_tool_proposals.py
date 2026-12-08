"""eidr-core 0.97.0: python-tools' proposals for the Python BMR tool (its
stage-2 note of 2026-12-06): P1 ``bmr_io.fill_cells``, P2
``bmr_io.read_column``, P3 ``bmr_map.record_from_row(order="sheet")`` and P4
the verdict texts. Each wrong answer here is silent: a cell written with the
wrong kind, another cell's bytes changed, a token read as a number, or a
family reordered still gives a plausible sheet.
"""
from __future__ import annotations

import datetime
import zipfile
from pathlib import Path

import pytest

from eidr_core import bmr_map as M
from eidr_core import verdicts as V
from eidr_core.bmr_io import (
    DATA_START,
    HEADER_ROW,
    fill_cells,
    fill_column,
    fix_shared_strings,
    read_column,
)
from eidr_core.bmr_io.subset import TemplateMismatch
from tests.test_bmr_subset import SHEET, _col, source  # noqa: F401  (shared fixtures)

openpyxl = pytest.importorskip("openpyxl")

ASSIGNED, NOTES = "Assigned EIDR ID", "Registration Errors & Notes"


def _parts(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist()}


# -- P1: fill_cells ------------------------------------------------------------

def test_fill_cells_writes_two_columns_in_one_copy_and_nothing_else(source, tmp_path):  # noqa: F811
    # Excel and EPPlus keep text in a shared-string table; openpyxl writes it
    # inline. Give the fixture the table a real sheet has.
    fix_shared_strings(source)
    src_before = Path(source).read_bytes()
    dst = tmp_path / "out.xlsx"
    reps = fill_cells(source, str(dst), {SHEET: {
        ASSIGNED: {DATA_START: "10.5240/AAAA-0000-0000-0000-0000-X", DATA_START + 1: None},
        NOTES: {DATA_START: "Success: 2 changes", 99: "beyond"}}})
    assert Path(source).read_bytes() == src_before, "input modified"
    rep = reps[SHEET]
    assert rep.rows_filled == 2 and rep.rows_absent == [99]
    ws = openpyxl.load_workbook(dst)[SHEET]
    src_ws = openpyxl.load_workbook(source)[SHEET]
    assert ws.cell(DATA_START, _col(ASSIGNED)).value == "10.5240/AAAA-0000-0000-0000-0000-X"
    assert ws.cell(DATA_START + 1, _col(ASSIGNED)).value is None
    assert ws.cell(DATA_START, _col(NOTES)).value == "Success: 2 changes"
    changed = {(r, c) for r in range(1, src_ws.max_row + 1)
               for c in range(1, src_ws.max_column + 1)
               if ws.cell(r, c).value != src_ws.cell(r, c).value}
    assert changed == {(DATA_START, _col(ASSIGNED)), (DATA_START + 1, _col(ASSIGNED)),
                       (DATA_START, _col(NOTES))}
    # Every other package part is the source's, byte for byte (the point of
    # patching the XML rather than re-saving with openpyxl).
    before, after = _parts(source), _parts(dst)
    same = {n for n in before if n in after and before[n] == after[n]}
    assert set(before) - same == {"xl/worksheets/sheet1.xml", "xl/sharedStrings.xml"}
    assert set(after) == set(before)


def test_fill_cells_keeps_a_formula_results_and_styles_elsewhere(source, tmp_path):  # noqa: F811
    wb = openpyxl.load_workbook(source)
    ws = wb[SHEET]
    ws.cell(DATA_START, _col("Title")).value = '="T"&"x"'
    ws.cell(DATA_START, _col(ASSIGNED)).font = openpyxl.styles.Font(bold=True)
    wb.save(source)
    dst = tmp_path / "out.xlsx"
    fill_cells(source, str(dst), {SHEET: {ASSIGNED: {DATA_START: "1733400000000123456"}}})
    out = openpyxl.load_workbook(dst)[SHEET]
    assert out.cell(DATA_START, _col("Title")).value == '="T"&"x"'      # formula kept
    cell = out.cell(DATA_START, _col(ASSIGNED))
    assert cell.value == "1733400000000123456" and cell.data_type == "s"   # a token stays text
    assert cell.font.bold, "the target cell keeps its style"


def test_fill_cells_writes_numbers_and_booleans_as_values(source, tmp_path):  # noqa: F811
    dst = tmp_path / "out.xlsx"
    fill_cells(source, str(dst), {SHEET: {NOTES: {DATA_START: 7, DATA_START + 1: True}}})
    ws = openpyxl.load_workbook(dst)[SHEET]
    assert ws.cell(DATA_START, _col(NOTES)).value == 7
    assert ws.cell(DATA_START + 1, _col(NOTES)).value is True


def test_fill_cells_refuses_without_writing(source, tmp_path):  # noqa: F811
    dst = tmp_path / "out.xlsx"
    with pytest.raises(ValueError, match="not on sheet"):
        fill_cells(source, str(dst), {SHEET: {"No Such Column": {DATA_START: "x"}}})
    with pytest.raises(TypeError):
        fill_cells(source, str(dst), {SHEET: {NOTES: {DATA_START: datetime.date(2026, 1, 1)}}})
    with pytest.raises(ValueError, match="32767"):
        fill_cells(source, str(dst), {SHEET: {NOTES: {DATA_START: "x" * 32768}}})
    with pytest.raises(TemplateMismatch):
        fill_cells(source, str(dst), {"Instructions": {NOTES: {DATA_START: "x"}}})
    assert not dst.exists()


def test_fill_cells_and_fill_column_agree_on_the_values(source, tmp_path):  # noqa: F811
    """Cross-path: the two writers must leave the same cell values."""
    vals = {DATA_START: "10.5240/AAAA-0000-0000-0000-0000-X", DATA_START + 2: "NO MATCH"}
    fill_column(source, str(tmp_path / "a.xlsx"), SHEET, ASSIGNED, vals)
    fill_cells(source, str(tmp_path / "b.xlsx"), {SHEET: {ASSIGNED: vals}})
    a = openpyxl.load_workbook(tmp_path / "a.xlsx")[SHEET]
    b = openpyxl.load_workbook(tmp_path / "b.xlsx")[SHEET]
    assert [[c.value for c in r] for r in a.iter_rows()] == \
        [[c.value for c in r] for r in b.iter_rows()]


# -- P2: read_column -----------------------------------------------------------

def test_read_column_gives_each_cells_kind(source, tmp_path):  # noqa: F811
    wb = openpyxl.load_workbook(source)
    ws = wb[SHEET]
    c = _col(ASSIGNED)
    ws.cell(DATA_START, c).value = "1733400000000123456"           # typed as text
    ws.cell(DATA_START + 1, c).value = 1733400000000123456         # stored as a number
    ws.cell(DATA_START + 2, c).value = datetime.datetime(1998, 7, 4)
    ws.cell(DATA_START + 3, c).value = datetime.time(1, 32)
    ws.cell(DATA_START + 4, c).value = True
    ws.cell(DATA_START + 5, c).value = '="10.5240/"&"X"'
    wb.save(source)
    got = {r: (v, k) for r, v, k in read_column(source, SHEET, ASSIGNED)}
    assert got[DATA_START] == ("1733400000000123456", "text")
    assert got[DATA_START + 1][1] == "number"
    assert got[DATA_START + 2][1] == "date"
    assert got[DATA_START + 3][1] == "time"
    assert got[DATA_START + 4] == (True, "bool")
    assert got[DATA_START + 5][1] == "formula"


def test_read_column_stop_rule_and_errors(source, tmp_path):  # noqa: F811
    wb = openpyxl.load_workbook(source)
    wb[SHEET].cell(DATA_START + 2, 1).value = None      # column A empty on the third row
    wb.save(source)
    rows = [r for r, _, _ in read_column(source, SHEET, "Registration Errors & Notes",
                                         stop="blank_first_col")]
    assert rows == [DATA_START, DATA_START + 1]
    with pytest.raises(ValueError, match="1 times|0 times"):
        read_column(source, SHEET, "No Such Column")
    with pytest.raises(ValueError, match="stop rule"):
        read_column(source, SHEET, ASSIGNED, stop="blank_row")


# -- P3: record_from_row(order="sheet") ----------------------------------------

ROW = {"Title": "T", "Country of Origin 1": "us", "Country of Origin 2": "FR",
       "Country of Origin 3": "us", "Original Language 1": "fr", "Language Mode 1": "Audio",
       "Original Language 2": "en", "Language Mode 2": "Audio",
       "Original Language 3": "fr", "Language Mode 3": "Audio",
       "Director 1": "B Person", "Director 2": "A Person", "Director 3": "B Person",
       "Alt ID 1": "x1", "Domain 1": "example.com", "Alt ID 2": "x1", "Domain 2": "example.com"}


def test_sheet_order_keeps_the_sheets_order_and_drops_exact_repeats():
    b = M.record_from_row(ROW, "non_episodic", order="sheet")["SelfDefinedMetadata"][
        "BaseObjectData"]
    assert b["CountryOfOrigin"] == ["us", "FR"]
    assert b["OriginalLanguage"] == [{"value": "fr", "_mode": "Audio"},
                                     {"value": "en", "_mode": "Audio"}]
    assert [d["DisplayName"] for d in b["Credits"]["Director"]] == ["B Person", "A Person"]
    assert len(b["AlternateID"]) == 1


def test_the_default_order_is_unchanged_and_the_two_orders_hold_the_same_values():
    """Cross-path: canonical is the sheet order sorted (case-insensitively) for
    countries and languages, and the default is canonical."""
    default = M.record_from_row(ROW, "non_episodic")
    assert default == M.record_from_row(ROW, "non_episodic", order="canonical")
    c = default["SelfDefinedMetadata"]["BaseObjectData"]
    s = M.record_from_row(ROW, "non_episodic", order="sheet")["SelfDefinedMetadata"][
        "BaseObjectData"]
    assert c["CountryOfOrigin"] == ["FR", "us"]
    assert sorted(s["CountryOfOrigin"], key=str.casefold) == c["CountryOfOrigin"]
    assert sorted(s["OriginalLanguage"], key=lambda e: e["value"]) == c["OriginalLanguage"]
    with pytest.raises(ValueError, match="order"):
        M.record_from_row(ROW, "non_episodic", order="sorted")  # type: ignore[arg-type]


# -- P4: the verdict texts -----------------------------------------------------

def test_the_bmr_texts_are_the_c_sharp_spellings():
    assert (V.NO_MATCH, V.CANDIDATES_FOUND, V.ERROR) == ("NO MATCH", "Candidates Found", "ERROR")
    assert V.NEW_REGISTRATION_NOTE == ("This record has been identified as a potential new "
                                       "registration")
    assert V.DUPLICATE_NOTE == "Matched to an existing Eidr content record"
    # The reader's sentinels and the writer's texts are the same words.
    assert {V.NO_MATCH.casefold(), V.CANDIDATES_FOUND.casefold()} == set(V.NO_ID_SENTINELS)
    assert HEADER_ROW == 3
