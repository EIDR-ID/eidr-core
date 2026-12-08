"""Row-subset COPY of a BMR sheet — the "copy, do not construct" ruling.

Why this exists (register 2026-09-10, BMRtoAltID)
--------------------------------------------------
BMRtoAltID's input IS a BMR sheet, and the rows it wants to send on to
BMR-Review are rows of that sheet. Constructing them from parsed records
would lose every column BMRtoAltID never parses — and BMR-Review scores
some of those. A COPY cannot lose a column; a construction can. So the
reusable piece is not a writer but a subsetter, and it lives here rather
than in the consumer because the second consumer of a BMR sheet subset is
a matter of time, not of design.

Two answers BMRtoAltID asked for before this signature shipped (2026-09-11,
their P0), both baked in rather than documented:

* **There is no ``template=`` parameter.** Template family ("Non-Episodic"),
  file name and data-tab name ("Stand-Alone Works") are three strings for
  one thing, and the tab name is the one the caller already passes. The
  template is resolved from ``sheet_name`` through ``SHEET_TO_TEMPLATE``;
  a tab that is not a Template-22 data sheet is refused with the list.
* **``blank_columns=`` exists**, because the alternative is the consumer
  editing rows after the copy — the exact modification copying exists to
  prevent. Their sheets carry ``Candidates Found`` in ``Assigned EIDR ID``
  on 6,364 of 6,545 rows, written there by BMR-Review's own set-match. Is
  that a pre-fill? Read from BMR-Review's classifier (``classify_tamr``,
  2026-09-11): an ID is an assertion, ``NO MATCH`` is an assertion, and
  ANYTHING else — a sentinel or an empty cell alike — means "candidates:
  read them from ``Registration Errors & Notes``". So the sentinel alone is
  benign, but the notes beside it are not: a re-assessment that leaves the
  old notes in place evaluates the OLD candidate list instead of asking the
  fresh question, and a row that says ``NO MATCH`` asserts one. For a fresh
  assessment, blank BOTH ``Assigned EIDR ID`` and ``Registration Errors &
  Notes``. The blanking is explicit, by header name, refused for a name the
  sheet lacks (a typo must not be a silent no-op), and counted in the
  report.

Conformance is checked HERE, at emit time, against the shipped header row
(``Template.headers``), in two tiers. The operator's ruling (2026-09-11):
**a column that is optional in the registry, or that a child record can
inherit, may be empty or entirely missing from a BMR sheet without that
being an error** — Title Class and Alt ID Relation included. So:

* **Required**: the sheet mechanics every template carries (``Unique Row
  ID``, ``Operator's Notes``, ``Assigned EIDR ID``, ``Registration Errors &
  Notes``) plus, per template, the columns the registry REQUIRES and a
  record on that sheet can NEVER inherit. On a roots-only sheet
  (Stand-Alone Works, Compilations) that is the base structure — Structural
  Type, Mode, Referent Type, Title + language, Original Language 1, Release
  Date, Country of Origin 1, Publication Status, Approx Length. On a sheet
  that carries children it shrinks to the parent reference plus the
  creation-type block the schema makes mandatory: ``Edit Use`` / ``Color
  Type`` / ``In 3D`` and the Description, length and date an Edit must
  provide rather than inherit; ``Component Mode`` / ``Start Time`` /
  ``Content Duration`` for a Clip; ``Manif Class 1`` for a Manifestation;
  nothing but the parent for Episodics, since a Season or Episode inherits
  every base field (``inheritance.INHERITABLE_FIELDS``). Missing
  one of these is a ``TemplateMismatch``: the emit is refused and no output
  file is left behind.
* **Optional**: everything else the template ships — alternate titles,
  associated orgs, alt IDs and their relations, credits, classes, the
  IMDb / ISAN pair, every group-2+ member. Reported in
  ``SubsetReport.missing_optional``, never refused.

Measured before the ruling, with a stricter rule: of 294 Template-22 data
sheets under ``D:\\BMR``, "every shipped column present" would have refused
104 that the BMR tool accepted; the two-tier rule refuses exactly one,
which has no header row at all. The ruling only widens the optional tier,
so that result stands.

Extra columns and expanded families conform. "Is my input conforming
enough" is therefore answered per sheet, every time, rather than assumed
once — and answered against what the BMR tool actually accepts rather than
against the template's fullest form.

The copy is POSITIONAL and values-only: header rows 1..``DATA_START``-1 and
every kept row are written cell-for-cell into the same columns, in source
row order, onto a copy of the SOURCE workbook (so its other sheets,
validations and macros come along via the same transplant the writers
use). Nothing is renamed, reordered or re-mapped.

**Formula cells, stated plainly (2026-09-13, BMRtoAltID's measurement):**
the data sheet is what openpyxl writes, not the source XML with a few
cells patched. A formula's TEXT survives; its CACHED VALUE does not, and a
shared formula is expanded per cell. So a reader that opens the output
with ``data_only=True`` (BMR-Review's ``read_bmr_sheet`` does) sees
``None`` where the source showed a computed number, until the file is
opened and saved in Excel. Measured across 66 real Template-22 sheets:
every formula cell sat in an operator's scratch column past the template
(``OK``, ``Filter``, ``Matched ID``), never in a template column, so no
round trip is affected today. If a member sheet ever carries a formula in
a scored column, the fix is to patch the source sheet XML in place for
the changed cells only; that is a different transplant and is not built.
``tests/test_bmr_subset.py`` pins the behaviour as it is so the day it
changes is a deliberate one.
"""
from __future__ import annotations

import contextlib
import logging
import os
import re
import shutil
import tempfile
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from eidr_core.bmr_io import (
    DATA_START,
    _worksheet_parts,
    fix_shared_strings,
    read_headers,
    transplant,
)
from eidr_core.bmr_io.writer import SHEET_TO_TEMPLATE, TEMPLATES

log = logging.getLogger(__name__)

__all__ = ["TemplateMismatch", "SubsetReport", "SheetCheck", "FillReport", "subset_rows",
           "check_sheet", "fill_column", "required_headers"]

# Sheet mechanics: present on every template, written or read by the BMR
# tool itself, so a sheet without them is not a BMR sheet.
_MECHANICS = ("Unique Row ID", "Operator's Notes", "Assigned EIDR ID",
              "Registration Errors & Notes")

# Registry-required base structure of a ROOT record (common.xsd baseObjectData
# for a creation: StructuralType, Mode, ReferentType, ResourceName + lang,
# OriginalLanguage, ReleaseDate, CountryOfOrigin, Status, ApproximateLength
# all carry no minOccurs="0"). Every one of these is INHERITABLE by a child
# (inheritance.INHERITABLE_FIELDS), so they are required only on
# the two sheets that hold roots alone.
_ROOT_BASE = ("Structural Type", "Mode", "Referent Type", "Title", "Title Language",
              "Original Language 1", "Release Date", "Country of Origin 1",
              "Publication Status", "Approx Length")

# Per template: what the registry requires that a record on THAT sheet can
# never inherit. Registrant is required by the registry but supplied by the
# BMR tool's Configuration tab, so its column is not required here.
_REQUIRED: dict[str, tuple[str, ...]] = {
    "non_episodic": _MECHANICS + _ROOT_BASE,
    "compilation":  _MECHANICS + _ROOT_BASE,
    # Series rows are roots, but Season and Episode rows inherit every base
    # field, and the sheet-level check cannot tell the rows apart.
    "episodic":      _MECHANICS + ("Parent EIDR/Row ID",),
    # editInfoType: Parent, EditUse, ColorType, ThreeD have no minOccurs="0";
    # the schema annotation says an Edit must PROVIDE Description,
    # ApproximateLength and ReleaseDate rather than inherit them.
    "edit":          _MECHANICS + ("Parent EIDR/Row ID", "Edit Use", "Color Type", "In 3D",
                                   "Description", "Approx Length", "Release Date"),
    # clipInfoType: Parent, ComponentsMode, Start, Duration.
    "clip":          _MECHANICS + ("Parent EIDR/Row ID", "Component Mode", "Start Time",
                                   "Content Duration"),
    # manifestationInfoType: ManifestationClass maxOccurs=8, no minOccurs.
    "manifestation": _MECHANICS + ("Parent EIDR/Row ID", "Manif Class 1"),
}


def required_headers(template: str) -> tuple[str, ...]:
    """The shipped headers of ``template`` (a ``TEMPLATES`` key) whose
    absence makes a sheet NOT that template's data sheet: sheet mechanics
    plus the registry-required, never-inherited columns (see the module
    docstring for the ruling and the schema facts)."""
    shipped = TEMPLATES[template].headers          # KeyError on a non-key, by design
    req = _REQUIRED[template]
    missing = [h for h in req if h not in shipped]
    assert not missing, f"{template}: required columns not on the shipped template: {missing}"
    return tuple(h for h in shipped if h in req)


def _optional(header: str, template: str) -> bool:
    return header not in _REQUIRED[template]


class TemplateMismatch(ValueError):
    """The sheet is not (or is no longer) a conforming Template-22 data sheet."""


@dataclass
class SubsetReport:
    path: str
    template: str                 # TEMPLATES key resolved from the sheet name
    sheet: str
    rows_kept: int
    # Requested row numbers that do not exist on the source sheet. Not an
    # error: a caller subsetting from a stale finding list should see the
    # gap, not crash after writing nothing.
    rows_missing: list[int] = field(default_factory=list)
    # {column: non-empty values blanked} for each name in blank_columns.
    blanked: dict[str, int] = field(default_factory=dict)
    # Source headers that are not on the shipped template — preserved
    # verbatim (that is the point), listed so the caller knows they exist.
    extra_columns: list[str] = field(default_factory=list)
    # Shipped OPTIONAL columns the source lacks (companions, group 2+).
    # Reported, not refused — see the module docstring for the evidence.
    missing_optional: list[str] = field(default_factory=list)


@dataclass
class SheetCheck:
    """What ``check_sheet`` learned about a source sheet, without writing."""
    template: str                 # TEMPLATES key resolved from the sheet name
    sheet: str
    headers: dict[int, str]       # 1-based column -> header (header_map policy)
    extra_columns: list[str] = field(default_factory=list)
    missing_optional: list[str] = field(default_factory=list)


def _template_key(sheet_name: str) -> str:
    key = SHEET_TO_TEMPLATE.get(sheet_name)
    if key is None:
        raise TemplateMismatch(
            f"{sheet_name!r} is not a Template-22 data sheet; one of "
            f"{sorted(SHEET_TO_TEMPLATE)}")
    return key


def _inspect(wb: Any, key: str, src_xlsx: str, sheet_name: str) -> SheetCheck:
    """The conformance rules, in ONE place: ``check_sheet`` runs them before
    a consumer starts an expensive run, and ``subset_rows`` runs the same
    function before it writes, so a sheet that passes the pre-flight cannot
    be refused at emit time for a reason the pre-flight did not know."""
    if sheet_name not in wb.sheetnames:
        raise TemplateMismatch(f"{src_xlsx} has no sheet {sheet_name!r} "
                               f"(sheets: {wb.sheetnames})")
    ws = wb[sheet_name]
    headers = read_headers(ws)
    present = set(headers.values())
    shipped = TEMPLATES[key].headers
    missing = [h for h in required_headers(key) if h not in present]
    if missing:
        raise TemplateMismatch(
            f"sheet {sheet_name!r} of {src_xlsx} is missing "
            f"{len(missing)} required Template-22 column(s): {missing}")
    return SheetCheck(
        template=key, sheet=sheet_name, headers=headers,
        extra_columns=[h for c, h in sorted(headers.items()) if h not in shipped],
        missing_optional=[h for h in shipped if h not in present and _optional(h, key)])


def check_sheet(src_xlsx: str, sheet_name: str) -> SheetCheck:
    """Pre-flight: would ``subset_rows`` accept ``sheet_name`` of ``src_xlsx``?

    Raises the same ``TemplateMismatch`` for the same reasons, and returns
    what the subsetter would have reported about the columns, without
    copying or writing anything. Added 0.33.0 for BMRtoAltID: its audit is a
    long mirror-bound run and the subset copy comes AFTER it, so a
    non-conforming source was refused an hour late. Asking first turns that
    into a two-second refusal. (A ``dry_run=`` flag on ``subset_rows`` was
    the other shape proposed; rejected because a dry run still needs a
    destination path and row list that mean nothing before the run.)

    The sheet's declared ``<dimension>`` is ignored (0.68.0): a sheet with
    none, or a stale one, is judged on the header row as it really is,
    the same as ``subset_rows`` judges it.
    """
    import openpyxl  # the `bmr` extra

    key = _template_key(sheet_name)
    if not os.path.exists(src_xlsx):
        raise FileNotFoundError(f"BMR sheet not found: {src_xlsx}")
    wb = openpyxl.load_workbook(src_xlsx, read_only=True, data_only=True)
    try:
        # Read-only mode believes the sheet's declared <dimension>: absent, it
        # made read_headers raise TypeError; stale, it hid the headers past
        # it, so this pre-flight refused sheets subset_rows and fill_column
        # (normal mode, which measures the sheet) accept. Discarding it makes
        # read_headers read the header row's real width (dictionary audit
        # 2026-10-02; 0.68.0).
        if sheet_name in wb.sheetnames:
            wb[sheet_name].reset_dimensions()
        return _inspect(wb, key, src_xlsx, sheet_name)
    finally:
        wb.close()


@dataclass
class FillReport:
    path: str
    template: str
    sheet: str
    rows_filled: int
    # Keys of ``values`` that are not data rows on the sheet (below
    # DATA_START or beyond the last row). Reported, never dropped silently:
    # a caller's row numbers come from open_sheet on the same file, so a
    # miss here means something is wrong that they want to see.
    rows_absent: list[int] = field(default_factory=list)
    extra_columns: list[str] = field(default_factory=list)
    missing_optional: list[str] = field(default_factory=list)


def fill_column(src_xlsx: str, dst_xlsx: str, sheet_name: str, column: str,
                values: Mapping[int, object]) -> FillReport:
    """Copy ``src_xlsx`` to ``dst_xlsx`` and write ``values`` into ONE column
    of ``sheet_name``, keyed by absolute sheet row number.

    The sibling of ``subset_rows`` for the other half of a round trip
    (BMRtoAltID T5, 2026-09-12): a reviewed sheet comes back and the
    confirmed IDs go into ``Assigned EIDR ID`` so the existing modes can run
    on it. Same conformance rules as ``check_sheet`` (one ``_inspect``), same
    transplant so formatting and every other cell survive, same refusal to
    leave a half-written file. Not byte-for-byte: the workbook is re-saved
    by openpyxl, so formula cells lose their cached values on every
    worksheet (the module docstring explains). Keys may be ints or numeric
    strings. Every data row is kept: this
    is not a subset. A ``column`` that is not on the header row is a
    ``ValueError`` (the caller named a column the sheet does not have -- a
    programming error, not a template mismatch).
    """
    import openpyxl  # the `bmr` extra

    key = _template_key(sheet_name)
    if not os.path.exists(src_xlsx):
        raise FileNotFoundError(f"BMR sheet not found: {src_xlsx}")

    shutil.copyfile(src_xlsx, dst_xlsx)
    try:
        wb = openpyxl.load_workbook(dst_xlsx, data_only=False)
        checked = _inspect(wb, key, src_xlsx, sheet_name)
        ws = wb[sheet_name]
        name_to_col = {h: c for c, h in checked.headers.items()}
        if column not in name_to_col:
            raise ValueError(f"column {column!r} is not on sheet {sheet_name!r}; "
                             f"headers: {sorted(name_to_col)}")
        col = name_to_col[column]
        report = FillReport(path=dst_xlsx, template=key, sheet=sheet_name, rows_filled=0,
                            extra_columns=checked.extra_columns,
                            missing_optional=checked.missing_optional)
        max_row = ws.max_row
        # Keys converted ONCE: sorting on int(k) but reading values[r] raised
        # KeyError for a key such as "5" after the copy (audit, 2026-10-02).
        by_row = {int(k): v for k, v in values.items()}
        for r in sorted(by_row):
            if r < DATA_START or r > max_row:
                report.rows_absent.append(r)
                continue
            ws.cell(r, col).value = by_row[r]
            report.rows_filled += 1

        out_dir = os.path.dirname(os.path.abspath(dst_xlsx)) or "."
        fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=out_dir)
        os.close(fd)
        try:
            wb.save(tmp)
            transplant(template_xlsx=dst_xlsx, edited_xlsx=tmp)
            fix_shared_strings(dst_xlsx)
        finally:
            with contextlib.suppress(OSError):
                os.remove(tmp)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(dst_xlsx)
        raise

    log.info("fill_column: %d row(s) of %r -> %s [%s]%s", report.rows_filled, column,
             dst_xlsx, sheet_name, f" absent={report.rows_absent}" if report.rows_absent else "")
    return report


def subset_rows(src_xlsx: str, dst_xlsx: str, sheet_name: str,
                keep_rows: Iterable[int], *,
                blank_columns: Sequence[str] = ()) -> SubsetReport:
    """Copy header rows and the ``keep_rows`` of ``sheet_name`` from
    ``src_xlsx`` into ``dst_xlsx``.

    ``keep_rows`` are ABSOLUTE sheet row numbers — what ``open_sheet`` /
    ``read_sheet`` emit and what a consumer's findings already carry. Rows
    below ``DATA_START`` are refused: the header rows are always kept and
    are not the caller's to choose.
    """
    import openpyxl  # the `bmr` extra

    key = _template_key(sheet_name)
    keep = sorted({int(r) for r in keep_rows})
    low = [r for r in keep if r < DATA_START]
    if low:
        raise ValueError(f"keep_rows must be data rows (>= {DATA_START}); header "
                         f"rows are always kept. Got {low}")
    if not os.path.exists(src_xlsx):
        raise FileNotFoundError(f"BMR sheet not found: {src_xlsx}")

    shutil.copyfile(src_xlsx, dst_xlsx)
    try:
        wb = openpyxl.load_workbook(dst_xlsx, data_only=False)
        checked = _inspect(wb, key, src_xlsx, sheet_name)
        ws = wb[sheet_name]
        headers = checked.headers
        name_to_col = {h: c for c, h in headers.items()}
        unknown = [b for b in blank_columns if b not in name_to_col]
        if unknown:
            raise ValueError(f"blank_columns not on sheet {sheet_name!r}: {unknown}")
        blank_cols = [name_to_col[b] for b in blank_columns]

        report = SubsetReport(
            path=dst_xlsx, template=key, sheet=sheet_name, rows_kept=0,
            blanked=dict.fromkeys(blank_columns, 0),
            extra_columns=checked.extra_columns,
            missing_optional=checked.missing_optional)

        max_row, max_col = ws.max_row, ws.max_column
        kept: list[list[object]] = []
        for r in keep:
            if r > max_row:
                report.rows_missing.append(r)
                continue
            values = [ws.cell(r, c).value for c in range(1, max_col + 1)]
            for name, c in zip(blank_columns, blank_cols, strict=True):
                v = values[c - 1]
                if v is not None and v != "":
                    report.blanked[name] += 1
                    values[c - 1] = None
            kept.append(values)

        # Lay the kept rows down contiguously from DATA_START in source
        # order — positional, values only — writing EVERY column, None
        # included, so each destination row is cleared and filled in one
        # pass. Rows past the kept range are dropped by delete_rows below.
        # Why not clear the whole data area first (the earlier shape): ws.cell
        # allocates a Cell per coordinate, so the clear cost max_row x
        # max_col allocations (0.9M transient cells for a 2,000 x 461
        # source) to empty rows delete_rows then removes anyway (FCR
        # BP-01). Why not delete_rows(DATA_START, ...) and write fresh:
        # the kept rows would land in default-styled cells, and a date read
        # back as datetime would be rewritten with openpyxl's default
        # number format instead of the sheet's own. Writing over the
        # existing cells keeps each cell's style, so the output is the
        # same bytes the clear-then-write shape produced
        # (test_large_subset_is_byte_identical_to_the_clear_then_write_shape).
        for i, values in enumerate(kept, DATA_START):
            for c, v in enumerate(values, 1):
                ws.cell(i, c).value = v
        report.rows_kept = len(kept)
        # Clearing cells leaves the source's <row> elements behind, empty,
        # and the <dimension> still names the source's last row: a 5,000-row
        # source subset to 856 rows still declared A1:QY5003 and a read-only
        # reader saw max_row 5,003 (BMRtoAltID, 2026-09-13, measured). Drop
        # the rows past the kept range so the sheet's shape is the subset's.
        last_kept = DATA_START + len(kept) - 1
        if max_row > last_kept:
            ws.delete_rows(last_kept + 1, max_row - last_kept)

        out_dir = os.path.dirname(os.path.abspath(dst_xlsx)) or "."
        fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=out_dir)
        os.close(fd)
        try:
            wb.save(tmp)
            transplant(template_xlsx=dst_xlsx, edited_xlsx=tmp)
            fix_shared_strings(dst_xlsx)
        finally:
            with contextlib.suppress(OSError):
                os.remove(tmp)
    except BaseException:
        # A refused or failed emit leaves no half-written sheet for a
        # downstream tool to pick up as if it were complete.
        with contextlib.suppress(OSError):
            os.remove(dst_xlsx)
        raise

    log.info("subset_rows: %d of %d requested row(s) -> %s [%s]%s",
             report.rows_kept, len(keep), dst_xlsx, sheet_name,
             f" blanked={report.blanked}" if any(report.blanked.values()) else "")
    return report


# ---------------------------------------------------------------------------
# fill_cells (0.97.0, python-tools P1 for the Python BMR tool)
# ---------------------------------------------------------------------------

_SHEET_DATA = re.compile(r"<sheetData\b[^>]*?(?:/>|>(.*?)</sheetData>)", re.DOTALL)
_ROW = re.compile(r"<row\b([^>]*?)(?:/>|>(.*?)</row>)", re.DOTALL)
_CELL = re.compile(r"<c\b([^>]*?)(?:/>|>(.*?)</c>)", re.DOTALL)
_ATTR = re.compile(r'\b([\w:]+)="([^"]*)"')
_CELL_REF = re.compile(r"([A-Z]+)(\d+)$")
# XML 1.0 forbids these characters outright; a cell holding one makes Excel
# refuse the whole file, so it is refused here instead.
_XML_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")
_EXCEL_CELL_MAX = 32767


def _column_letter(col: int) -> str:
    out = ""
    while col:
        col, rem = divmod(col - 1, 26)
        out = chr(65 + rem) + out
    return out


def _column_number(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


def _attrs(text: str) -> dict[str, str]:
    return dict(_ATTR.findall(text))


class _NewStrings:
    """Strings fill_cells appends to the workbook's shared-string table:
    the table's existing entries keep their indexes, so no other cell moves."""

    def __init__(self, existing: int):
        self.base = existing
        self.items: list[str] = []
        self.uses = 0
        self._index: dict[str, int] = {}

    def add(self, text: str) -> int:
        self.uses += 1
        if text not in self._index:
            self._index[text] = self.base + len(self.items)
            self.items.append(text)
        return self._index[text]


def _cell_xml(ref: str, style: str | None, value: object,
              strings: _NewStrings | None = None) -> str:
    """One ``<c>`` element for ``value``: text as a shared string (appended
    to the table, or written inline and converted by fix_shared_strings when
    the workbook has no table; EPPlus needs shared strings), a number as a
    number, a bool as a boolean, None or "" as an empty
    cell that keeps its style. Anything else is refused: a date written as
    text would read back as text, and the caller should say which it means."""
    s = f' s="{style}"' if style is not None else ""
    if value is None or value == "":
        return f'<c r="{ref}"{s}/>'
    if isinstance(value, bool):
        return f'<c r="{ref}"{s} t="b"><v>{int(value)}</v></c>'
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (value != value or value in (float("inf"),
                                                                     float("-inf"))):
            raise ValueError(f"cell {ref}: {value!r} is not a number Excel can hold")
        return f'<c r="{ref}"{s}><v>{value!r}</v></c>'
    if isinstance(value, str):
        if len(value) > _EXCEL_CELL_MAX:
            raise ValueError(f"cell {ref}: {len(value)} characters; Excel holds at most "
                             f"{_EXCEL_CELL_MAX} in a cell")
        if _XML_ILLEGAL.search(value):
            raise ValueError(f"cell {ref}: the text holds a control character XML cannot carry")
        if strings is not None:
            return f'<c r="{ref}"{s} t="s"><v>{strings.add(value)}</v></c>'
        return (f'<c r="{ref}"{s} t="inlineStr"><is><t xml:space="preserve">'
                f"{_xml_escape(value)}</t></is></c>")
    raise TypeError(f"cell {ref}: {type(value).__name__} is not str, int, float, bool or None")


def _xml_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _patch_row(row_attrs: str, body: str, row_no: int, cells: dict[int, object],
               strings: _NewStrings | None) -> tuple[str, bool]:
    """The ``<row>`` with ``cells`` (column -> value) written in column order.
    Returns the new row text and whether a formula was overwritten (the
    workbook's calculation chain then names a cell that has none)."""
    existing: list[tuple[int, str, str, str | None]] = []   # col, ref, xml, inner
    for m in _CELL.finditer(body or ""):
        a = _attrs(m.group(1))
        ref = a.get("r", "")
        hit = _CELL_REF.match(ref)
        if not hit:
            raise ValueError(f"row {row_no}: a cell without a cell reference; this writer "
                             f"needs one on every cell, as Excel and openpyxl write them")
        existing.append((_column_number(hit.group(1)), ref, m.group(0), m.group(2)))
    by_col = {c: (ref, xml, inner) for c, ref, xml, inner in existing}
    formula_lost = False
    for col, value in cells.items():
        ref = f"{_column_letter(col)}{row_no}"
        style = None
        if col in by_col:
            _, xml, inner = by_col[col]
            style = _attrs(xml[:xml.index(">")]).get("s")
            if inner and "<f" in inner:
                f = re.search(r"<f\b([^>]*)", inner)
                fa = _attrs(f.group(1)) if f else {}
                if fa.get("t") in ("shared", "array") and "ref" in fa:
                    raise ValueError(f"cell {ref} holds the master of a shared or array "
                                     f"formula; overwriting it would break the cells that "
                                     f"use it")
                formula_lost = True
        by_col[col] = (ref, _cell_xml(ref, style, value, strings), None)
    attrs = re.sub(r'\s+spans="[^"]*"', "", row_attrs)   # a hint; may no longer hold
    cells_xml = "".join(by_col[c][1] for c in sorted(by_col))
    return f"<row{attrs}>{cells_xml}</row>", formula_lost


def _patch_sheet(xml: str, cells: dict[int, dict[int, object]], sheet: str,
                 strings: _NewStrings | None) -> tuple[str, bool]:
    m = _SHEET_DATA.search(xml)
    if m is None:
        raise ValueError(f"sheet {sheet!r}: no <sheetData> element (a prefixed or Strict "
                         f"OOXML worksheet is not supported by this writer)")
    body = m.group(1) or ""
    rows: list[tuple[int, str]] = []
    for rm in _ROW.finditer(body):
        a = _attrs(rm.group(1))
        if "r" not in a:
            raise ValueError(f"sheet {sheet!r}: a row without its row number")
        rows.append((int(a["r"]), rm.group(0)))
    by_row = dict(rows)
    formula_lost = False
    for r, row_cells in cells.items():
        if r in by_row:
            hit = _ROW.match(by_row[r])
            if hit is None:       # it matched the same pattern above
                raise ValueError(f"sheet {sheet!r}: row {r} could not be re-read")
            by_row[r], lost = _patch_row(hit.group(1), hit.group(2) or "", r, row_cells,
                                         strings)
        else:
            by_row[r], lost = _patch_row(f' r="{r}"', "", r, row_cells, strings)
        formula_lost |= lost
    new_body = "".join(by_row[r] for r in sorted(by_row))
    return xml[:m.start()] + f"<sheetData>{new_body}</sheetData>" + xml[m.end():], formula_lost


def _sst_prefix(sst: str) -> str:
    m = re.search(r"<(\w+:)?sst\b", sst)
    if m is None:
        raise ValueError("xl/sharedStrings.xml has no <sst> element")
    return m.group(1) or ""


def _append_strings(sst: str, strings: _NewStrings) -> str:
    """The shared-string table with ``strings`` appended and its counts
    raised (uniqueCount: entries; count: references, ECMA-376)."""
    # The table's own prefix for the SpreadsheetML namespace (fix_shared_strings
    # writes one, Excel none), so the appended entries are in its namespace.
    p = _sst_prefix(sst)
    items = "".join(f'<{p}si><{p}t xml:space="preserve">{_xml_escape(t)}</{p}t></{p}si>'
                    for t in strings.items)
    end = sst.rindex(f"</{p}sst>")
    out = sst[:end] + items + sst[end:]

    def bump(m: re.Match[str]) -> str:
        n = int(m.group(2)) + (len(strings.items) if m.group(1) == "uniqueCount"
                               else strings.uses)
        return f'{m.group(1)}="{n}"'

    head_end = out.index(">")
    head = re.sub(r'\b(uniqueCount|count)="(\d+)"', bump, out[:head_end])
    return head + out[head_end:]


def _last_row(xml: str) -> int:
    m = _SHEET_DATA.search(xml)
    return max((int(_attrs(r.group(1)).get("r", "0")) for r in _ROW.finditer(m.group(1) or "")),
               default=0) if m else 0


def fill_cells(src_xlsx: str, dst_xlsx: str,
               values: Mapping[str, Mapping[str, Mapping[int, object]]],
               ) -> dict[str, FillReport]:
    """Copy ``src_xlsx`` to ``dst_xlsx`` with ``values`` written in place:
    ``{sheet: {column header: {absolute row: value}}}``, every tab and column
    in one pass, one copy (0.97.0, python-tools' P1 for the Python BMR tool,
    which writes ``Assigned EIDR ID`` and ``Registration Errors & Notes`` on
    every data tab of a workbook, R-OUT-1 / R-SHEET-5).

    **Only the target cells change.** The copy is made by patching those
    cells in the worksheet XML parts, not by an openpyxl load and save, so
    every other byte of the package is the source's: styles, validations,
    column widths, frozen panes, other tabs, and formula cells' stored
    results, which an openpyxl round trip (``fill_column``) loses (R-SHEET-32,
    R-ACC-8). A target cell keeps its style. Text goes in as a shared string
    (``fix_shared_strings``, as EPPlus-based tools need), ``None`` or ``""``
    empties the cell, ``bool`` / ``int`` / ``float`` are written as Excel
    values; other types raise ``TypeError`` (say whether a date is text or a
    date). Overwriting a formula drops the workbook's calculation chain,
    which Excel rebuilds; overwriting the master cell of a shared or array
    formula, text over 32,767 characters, or a character XML cannot carry
    raise ``ValueError``.

    Each sheet passes the same conformance check as ``check_sheet`` (a
    Template-22 data tab with its required columns); a column not on the
    header row raises ``ValueError``; ``dst_xlsx`` is written only when
    everything succeeded (a temporary file is renamed onto it). Returns one
    ``FillReport`` per sheet: ``rows_filled`` counts rows written,
    ``rows_absent`` the keys outside the data area (before ``DATA_START``
    or past the sheet's last row), never written.

    ``fill_column`` is unchanged (it still round-trips through openpyxl);
    moving it onto this writer would change its output for its callers, so
    that waits for a ruling.
    """
    plan: dict[str, tuple[SheetCheck, dict[int, dict[int, object]]]] = {}
    for sheet, columns in values.items():
        _template_key(sheet)
        checked = check_sheet(src_xlsx, sheet)
        name_to_col = {h: c for c, h in checked.headers.items()}
        cells: dict[int, dict[int, object]] = {}
        for column, rows in columns.items():
            if column not in name_to_col:
                raise ValueError(f"column {column!r} is not on sheet {sheet!r}; "
                                 f"headers: {sorted(name_to_col)}")
            for r, v in rows.items():
                cells.setdefault(int(r), {})[name_to_col[column]] = v
        plan[sheet] = (checked, cells)

    reports: dict[str, FillReport] = {}
    out_dir = os.path.dirname(os.path.abspath(dst_xlsx)) or "."
    fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=out_dir)
    os.close(fd)
    try:
        with zipfile.ZipFile(src_xlsx) as z_in:
            parts = _worksheet_parts(z_in)
            changed: dict[str, bytes] = {}
            sst_name = "xl/sharedStrings.xml"
            sst = (z_in.read(sst_name).decode("utf-8") if sst_name in z_in.namelist()
                   else None)
            strings = (_NewStrings(len(re.findall(rf"<{_sst_prefix(sst)}si\b", sst)))
                       if sst is not None else None)
            drop_calc_chain = False
            for sheet, (checked, cells) in plan.items():
                part = parts.get(sheet)
                if part is None:
                    raise ValueError(f"sheet {sheet!r} has no worksheet part")
                xml = z_in.read(part).decode("utf-8")
                last = _last_row(xml)
                report = FillReport(path=dst_xlsx, template=checked.template, sheet=sheet,
                                    rows_filled=0, extra_columns=checked.extra_columns,
                                    missing_optional=checked.missing_optional)
                keep = {}
                for r in sorted(cells):
                    if r < DATA_START or r > last:
                        report.rows_absent.append(r)
                    else:
                        keep[r] = cells[r]
                report.rows_filled = len(keep)
                new_xml, lost = _patch_sheet(xml, keep, sheet, strings)
                drop_calc_chain |= lost
                changed[part] = new_xml.encode("utf-8")
                reports[sheet] = report
            if sst is not None and strings is not None and strings.items:
                changed[sst_name] = _append_strings(sst, strings).encode("utf-8")
            names = z_in.namelist()
            calc = "xl/calcChain.xml"
            with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as z_out:
                for info in z_in.infolist():
                    nm = info.filename
                    if drop_calc_chain and nm == calc:
                        continue
                    data = changed.get(nm) or z_in.read(nm)
                    if drop_calc_chain and calc in names:
                        if nm == "[Content_Types].xml":
                            data = re.sub(rb'<Override[^>]*PartName="/xl/calcChain\.xml"[^>]*/>',
                                          b"", data)
                        elif nm == "xl/_rels/workbook.xml.rels":
                            data = re.sub(rb'<Relationship[^>]*Target="[^"]*calcChain\.xml"'
                                          rb'[^>]*/>', b"", data)
                    z_out.writestr(info, data)
        if strings is None:
            # No shared-string table to append to: the text went in inline,
            # and the fixer builds the table (converting inline strings on
            # every tab, the one case where another tab's bytes change).
            fix_shared_strings(tmp)
        os.replace(tmp, dst_xlsx)
    except BaseException:
        # dst_xlsx is only ever replaced whole, at the end, so a failure
        # leaves it as it was (absent, or the caller's earlier file).
        with contextlib.suppress(OSError):
            os.remove(tmp)
        raise
    log.info("fill_cells: %s -> %s [%s]", src_xlsx, dst_xlsx,
             ", ".join(f"{s}: {r.rows_filled} row(s)" for s, r in reports.items()))
    return reports
