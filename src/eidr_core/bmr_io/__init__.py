"""BMR workbook-surgery primitives — THE shared implementation.

Extracted 2026-08-03 (register Phase 3 item 1 / OVERLAPS rows 1-2) from
eidr-wikidata ``bmr/writer.py`` (canonical), unifying the audit copy in
BMR-Review that had drifted from it. Six primitives, canonical semantics:

* ``read_headers(ws)`` — header-row map {col_index: header_text}.
* ``count_family(headers, primary)`` — how many numbered copies of a family
  the template carries (returns the MAX index — robust to gaps, unlike the
  old audit-copy count-of-matches).
* ``rightmost_in(headers, members)`` — rightmost column of a family.
* ``expand_family(ws, primary, anchor_members, insert_members, want, headers,
  *, header_row=HEADER_ROW)`` — add family groups. The anchor/insert split
  is the operator's 2026-05-09 direction (anchor = existing group-1 columns
  used to find the insertion point; insert = which columns new groups
  actually add). The pre-split behavior is the special case
  ``anchor_members=members, insert_members=members`` (how the BMR-Review
  audit writer calls it).
* ``transplant(template_xlsx, edited_xlsx)`` — swap edited worksheet XML +
  shared strings into the template, preserving formulas/validations/macros.
  Worksheets are paired by tab name (0.68.0), not part path.
* ``fix_shared_strings(xlsx_path)`` — inlineStr -> shared-string conversion
  and ``xmlns:r`` on the root of a sheet with hyperlinks, both for
  EPPlus-based BMR tooling compatibility.

WRITER COMPOSITION (added 2026-09-11, ``bmr_io/writer.py``, register R13):
"orchestration stays per-consumer" held while there were two writers and
stopped holding at three. ``write_sheet`` is the one copy of the sequence
both consumers ran (expand families → append extra columns → clear → write
by header name → transplant → fix shared strings), over rows already
mapped to ``{column name: value}``. ``TEMPLATES`` / ``families_for`` /
``SCHEMA_MAX`` are the Template-22 facts (python-tools P1) and
``template_for_creation_type`` the routing table (P3). Mapping stays per
consumer — it is policy, and 24% of the source writer was exactly that.

ROW-SUBSET COPY (added 2026-09-11, ``bmr_io/subset.py``, register 2026-09-10
BMRtoAltID ruling): ``subset_rows`` copies header rows plus chosen data rows
of a BMR sheet, positionally, onto a copy of the source workbook -- "copy,
do not construct", because a copy cannot lose a column BMR-Review scores.
Conformance to ``Template.headers`` is checked at emit time; the template
is the tab's; ``blank_columns=`` is the one sanctioned modification.

READER HALF (added 2026-08-06, register R3 tail):

* ``open_sheet(path, sheet_name, ...)`` — STREAMING context manager
  yielding ``(headers, rows)``, where rows is a lazy iterator of
  ``(row_number, {header: value})``. Contributed by BMRtoAltID 2026-08-26
  for sheets too large to materialize (60k rows x 500+ columns). Emits
  absolute sheet row numbers, which cannot be reconstructed downstream
  once ``stop=None`` has skipped blanks and which any consumer reporting
  a defect to a human needs.
* ``read_sheet(path, sheet_name, ...)`` — the materializing form: a thin
  ``list()`` over ``open_sheet``, so both share ONE implementation of the
  header policy and the stop rules. Header-row map + one
  ``{header: value}`` dict per data row. Canonical semantics =
  eidr-wikidata ``scripts/combine_bmr_sheets.py::_read_chunk`` (the only
  reader that was already built on this module's constants). The two other
  portfolio readers stop early instead of reading everything, so the stop
  rule is a parameter — ``stop=None`` (read all, skip blank rows; combine),
  ``stop="blank_first_col"`` (halt when column A is empty; BMRtoAltID and
  the real BMR tool's behavior), ``stop="blank_row"`` (halt at the first
  fully-blank row; XML_to_JSON's BMR codec), and ``stop="skip_blank_first_col"``
  (0.47.0, BMR-Review's loader: NOT a stop -- a row whose column A is empty is
  skipped and reading continues).
* ``family_layout(header_names, members)`` — SPARSE, index-preserving map
  ``{group_index: {member: actual_header}}`` for a repeating column family.
  Sparse-by-design: XML_to_JSON's ``_collect_numbered`` densifies groups
  before pairing ``Alt Title Class N``, which mis-aligns class/language
  when group 1 is blank — the shared layout keeps original indices so
  consumers can't repeat that bug. A bare member name (no number) counts
  as group 1, matching ``count_family``; a numbered ``"X 1"`` wins over a
  bare ``"X"`` if both somehow coexist.
* ``RepeatPlan`` — union-max repeat-group counts across records, with
  per-family minimums (folded in from eidr-dq ``flatten.py``, which
  hardcoded Director>=2 / Actor>=4 inside ``finalize``). The same
  union-max model backs combine's chunk merging. (The writer's
  ``max_counts`` computes its own counts; it does not use ``RepeatPlan``.)
* ``pad_groups(items, count, width)`` — flatten one family's per-record
  values to exactly ``count`` groups of ``width`` cells, padding with
  ``fill``. Replaces the ~18 hand-written pad loops in flatten.py.

Consumer POLICY stays out of the reader by design: sheet auto-detection
strategies (XML_to_JSON's exact-tab allowlist vs BMRtoAltID's reserved-name
exclusion), value trimming/blank sentinels, the "." -> Proprietary domain
split, ShortDOI filtering, and IMDb/ISAN/V-ISAN singleton promotion all
differ per consumer and belong above this layer.
"""
from __future__ import annotations

import contextlib
import datetime
import logging
import os
import posixpath
import re
import tempfile

# Stdlib ElementTree on purpose, not defusedxml (Full Code Review 2026-12-02,
# bandit B314/B405). The trust boundary: the XML parsed here is the parts of
# a workbook the operator opened on purpose (its workbook, relationships and
# shared-strings parts).
# ElementTree resolves no external entities, and expat 2.4.1 and later bound
# entity expansion. Revisit with defusedxml at bmr_map's record readers if
# third-party XML ever comes in.
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

log = logging.getLogger(__name__)

# Row 3 carries the column headers in every EIDR BMR template
# (identical in both pre-extraction writers).
HEADER_ROW = 3

# First data row in every EIDR BMR template (row 1-2 = banner, 3 = headers).
DATA_START = 4

__all__ = ["HEADER_ROW", "DATA_START", "read_headers", "count_family",
           "rightmost_in", "expand_family", "transplant",
           "fix_shared_strings",
           "open_sheet", "read_sheet", "family_layout", "RepeatPlan",
           "pad_groups",
           "ROW_ID_COLUMN", "PARENT_COLUMN", "ASSIGNED_ID_COLUMN",
           "ParentRef", "index_rows", "resolve_parent", "parent_chain",
           # writer composition (bmr_io/writer.py)
           "Family", "Template", "TEMPLATES", "SHEET_TO_TEMPLATE", "SCHEMA_MAX",
           "CREATION_TYPES", "families_for", "template_for_creation_type",
           "max_counts", "WriteReport", "write_sheet",
           # row-subset copy (bmr_io/subset.py)
           "TemplateMismatch", "SubsetReport", "SheetCheck", "FillReport", "subset_rows",
           "check_sheet", "fill_column", "fill_cells", "required_headers",
           "read_column",
           # the header-row policy over a plain row of values (BMR-Review
           # discovers the header row itself and then needs THE same policy)
           "header_map"]


def _header_map(values: Iterable[Any]) -> dict[int, str]:
    """THE header-row policy, in one place: ``{1-based column: header}``.

    **CONTRACT — the key is an INTEGER column index, never a column
    letter.** Consumers order the inventory with
    ``[m[c] for c in sorted(m)]`` to recover sheet order; that identity
    holds only for integer keys. Letter keys would sort ``'AA'`` before
    ``'B'``, silently scrambling every column past Z — and stock BMR
    templates run to 602 columns, so this is not a hypothetical edge.
    Raised by XML_to_JSON 2026-08-25 (both its call sites depend on it);
    pinned by ``test_header_order_is_sheet_order_past_column_z``. Do not
    "modernize" this to openpyxl's own cell addressing.

    Blank and whitespace-only cells are skipped but do NOT stop the scan,
    and surviving columns keep their TRUE indices — a spacer must never
    hide, or renumber, the columns to its right. That single rule is the
    whole reason the shared reader exists (register R3: XML_to_JSON's two
    hand-rolled scans each broke at the first blank cell).

    Takes raw values rather than a worksheet because its callers reach the
    row differently — ``read_headers`` takes a worksheet the caller opened
    (normal or read-only), ``open_sheet`` streams one it opened itself, and
    ``header_map`` is handed a plain row. Only the ACCESS differs; the
    policy is identical, so it lives here rather than in each.
    """
    out: dict[int, str] = {}
    for col_idx, v in enumerate(values, 1):
        if v is None:
            continue
        s = str(v).strip()
        if s:
            out[col_idx] = s
    return out


def header_map(values: Iterable[Any]) -> dict[int, str]:
    """Public name for the header-row policy (2026-09-11): BMR-Review finds
    the header row by content, because review round-trips move it off row 3,
    and then built its own ``{name: index}`` inline -- keeping whitespace-only
    headers the shared policy drops. One policy, one function."""
    return _header_map(values)


def read_headers(ws: Any, header_row: int = HEADER_ROW) -> dict[int, str]:
    """Header map ``{1-based INTEGER column: header text}`` from a live
    worksheet. The integer key is a CONTRACT consumers sort on to recover
    sheet order — see ``_header_map``.

    ``header_row`` defaults to the template's row 3. It is a parameter
    because a consumer may DISCOVER the header row instead of assuming it
    — BMR-Review reads workbooks that have been round-tripped through
    review and locates row 3 by searching for ``Unique Row ID``. Without
    this argument that consumer could not adopt the shared reader at all,
    which is how it came to keep its own copy (register R3, 2026-08-25).

    Works on a READ-ONLY worksheet too. The row is read with ``iter_rows``
    rather than ``ws.cell`` over ``range(1, ws.max_column + 1)``: in
    read-only mode ``max_column`` is the sheet's declared ``<dimension>``,
    which is None when the element is absent (the range raised TypeError)
    and is believed when it is stale. ``iter_rows`` with no column bound
    reads the row's real width when the dimension is unknown, so a caller
    that opened read-only should call ``ws.reset_dimensions()`` first to
    read past a stale one, as ``open_sheet`` (so ``read_sheet``) and
    ``check_sheet`` both do (dictionary audit 2026-10-02, 0.68.0; FCR
    BR-01 for ``open_sheet``). In normal mode the result is unchanged.

    For a path rather than an open worksheet, use ``read_sheet``, which
    also returns the data rows and streams instead of random-accessing.
    """
    for row_vals in ws.iter_rows(min_row=header_row, max_row=header_row,
                                 values_only=True):
        return _header_map(row_vals)
    return {}    # the sheet has no such row

def count_family(headers: dict[int, str], primary: str) -> int:
    best = 0
    for h in headers.values():
        if h == primary:
            best = max(best, 1)
        elif h.startswith(primary + " "):
            # Non-numeric suffix means "not a numbered copy of this family",
            # not an error — skip it.
            with contextlib.suppress(ValueError):
                best = max(best, int(h[len(primary) + 1:]))
    return best

def rightmost_in(headers: dict[int, str], members: list[str]) -> int | None:
    right: int | None = None
    for col, h in headers.items():
        for m in members:
            if h == m or h.startswith(m + " "):
                right = max(right, col) if right is not None else col
    return right

def expand_family(ws: Any, primary: str,
                   anchor_members: list[str], insert_members: list[str],
                   want: int, headers: dict[int, str], *,
                   header_row: int = HEADER_ROW) -> None:
    """Add ``want - have`` new groups for the given family.

    ``anchor_members`` drives where new groups land (rightmost match
    in template). ``insert_members`` drives what columns are added
    per group; on each iteration the anchor advances by
    ``len(insert_members)`` to keep new groups packed together.

    ``header_row`` is the row the new headers are written to, and should be
    the row ``headers`` was read from. It defaults to the template's row 3;
    it is a parameter for the same reason as on ``read_headers``: a
    consumer that discovered the header row elsewhere read its headers from
    that row, and new headers written to row 3 would land in the wrong row
    while ``headers`` claimed they were there (dictionary audit 2026-10-02;
    0.68.0).
    """
    have = count_family(headers, primary)
    if want <= have:
        return
    anchor_col = rightmost_in(headers, anchor_members)
    if anchor_col is None:
        log.warning("No anchor column for family '%s' — skipping", primary)
        return
    for n in range(have + 1, want + 1):
        insert_at = anchor_col + 1
        ws.insert_cols(insert_at, len(insert_members))
        new_hdrs = [f"{m} {n}" for m in insert_members]
        for i, h in enumerate(new_hdrs):
            ws.cell(header_row, insert_at + i).value = h
        # Shift headers dict right for moved columns
        shifted = {}
        for col, h in headers.items():
            shifted[col + len(insert_members) if col >= insert_at else col] = h
        for i, h in enumerate(new_hdrs):
            shifted[insert_at + i] = h
        headers.clear()
        headers.update(shifted)
        anchor_col += len(insert_members)   # keep anchor pointing at last inserted

def _worksheet_parts(z: zipfile.ZipFile) -> dict[str, str]:
    """``{tab name: worksheet part path}`` from a workbook's own index.

    The tab name is the only identity a worksheet keeps across a save:
    openpyxl renumbers the parts ``sheet1.xml``, ``sheet2.xml``, ... in TAB
    order, while a workbook written by another tool (or edited by hand) may
    number them in any order. So the part path is not a key, and the tab
    name has to be followed through ``xl/workbook.xml`` (name -> r:id) and
    ``xl/_rels/workbook.xml.rels`` (r:id -> target).

    Tags and attributes are matched by LOCAL name, so a Strict OOXML file
    (whose namespaces differ from the transitional ones) reads the same.
    Only targets under ``xl/worksheets/`` are returned; chartsheets and
    dialog sheets have no cells for a transplant to carry.
    """
    def _local(tag: str) -> str:
        return tag.rsplit("}", 1)[-1]

    rid_to_target: dict[str, str] = {}
    for el in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")).iter():
        if _local(el.tag) == "Relationship":
            target = el.get("Target", "")
            # A target is relative to the workbook part (xl/), or absolute
            # within the package when it starts with "/".
            path = (target.lstrip("/") if target.startswith("/")
                    else posixpath.normpath(posixpath.join("xl", target)))
            rid_to_target[el.get("Id", "")] = path

    out: dict[str, str] = {}
    for el in ET.fromstring(z.read("xl/workbook.xml")).iter():
        if _local(el.tag) != "sheet":
            continue
        rid = next((v for k, v in el.attrib.items() if _local(k) == "id"), None)
        part = rid_to_target.get(rid or "")
        if part and part.startswith("xl/worksheets/"):
            out[el.get("name", "")] = part
    return out


def transplant(template_xlsx: str, edited_xlsx: str) -> None:
    """Replace the worksheets and shared strings of ``template_xlsx`` (in
    place) with those of ``edited_xlsx``, keeping every other part of the
    template: formulas' defined names, validations, macros, styles.

    Worksheets are paired by TAB NAME, read from each workbook's own index,
    not by part path. Pairing by path gave tab A the content of tab B
    whenever the template numbered its parts out of tab order, because the
    edited copy openpyxl saved numbers them in tab order (reproduced with a
    swapped two-tab workbook; dictionary audit 2026-10-02; 0.68.0).

    ``edited_xlsx`` is expected to be a copy of the template that was
    loaded, changed and saved, so it has every tab. A template tab with no
    namesake there keeps its own XML, but its text cells then index the
    EDITED shared-string table, which replaces the template's.
    """
    out_dir = os.path.dirname(os.path.abspath(template_xlsx)) or "."
    fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=out_dir)
    os.close(fd)
    try:
        with (zipfile.ZipFile(template_xlsx, "r") as zt,
              zipfile.ZipFile(edited_xlsx, "r") as ze):
            e_names = {i.filename for i in ze.infolist()}
            t_parts = _worksheet_parts(zt)
            e_parts = _worksheet_parts(ze)
            # {template part path: edited part path} for each shared tab.
            replace_ws = {t_parts[name]: e_parts[name]
                          for name in t_parts if name in e_parts}
            replace_ss = "xl/sharedStrings.xml" in e_names
            with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as zn:
                for info in zt.infolist():
                    nm = info.filename
                    if nm in replace_ws:
                        continue
                    if replace_ss and nm == "xl/sharedStrings.xml":
                        continue
                    zn.writestr(info, zt.read(nm))
                for t_nm, e_nm in replace_ws.items():
                    zn.writestr(t_nm, ze.read(e_nm))
                if replace_ss:
                    zn.writestr("xl/sharedStrings.xml", ze.read("xl/sharedStrings.xml"))
        os.replace(tmp, template_xlsx)
    finally:
        # Cleanup must never mask the in-flight error; OSError (missing file,
        # or a Windows lock) is all os.remove raises (FCR BM-06).
        with contextlib.suppress(OSError):
            os.remove(tmp)

_XML_REF = re.compile(r"&(#[0-9]+|#x[0-9A-Fa-f]+|amp|lt|gt|quot|apos);")
_XML_NAMED = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}


def _xml_unescape(text: str) -> str:
    """Decode the references XML text can hold: the five named entities and
    numeric character references, with XML's meaning.

    Not ``html.unescape``: HTML5 maps numeric references 128-159 to
    Windows-1252, so ``&#150;`` (U+0096, which openpyxl writes for a C1
    control character) came back as an en dash. ``fix_shared_strings`` used
    it until 0.51.0 and silently changed every such value on the way through
    ``write_sheet`` (python-tools, 2026-10-14: three Service names in the
    production registry). Anything that is not one of those references is
    left as written.
    """
    def _one(m: re.Match[str]) -> str:
        ref = m.group(1)
        if ref.startswith("#x"):
            return chr(int(ref[2:], 16))
        if ref.startswith("#"):
            return chr(int(ref[1:]))
        return _XML_NAMED[ref]
    return _XML_REF.sub(_one, text)


_R_NS = b"http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_WORKSHEET_ROOT = re.compile(rb"<worksheet\b[^>]*>")


def _declare_r_prefix(xml: bytes) -> bytes:
    """Declare ``xmlns:r`` on the root of a worksheet part that has hyperlinks.

    openpyxl declares the prefix on each ``<hyperlink>``, not on the root.
    The C# BMR tool's EPPlus 3.1.2 rewrites those elements as
    ``<hyperlink ref=".." r:id=".."/>`` and adds no declaration, so the sheet
    part of its ``.modified.xlsx`` is not well-formed, Excel's repair opens
    it empty, and the tool reports no error (BMR-Intake, 2026-12-24: both
    Delta match workbooks). A file Excel saved declares the prefix on the
    root, which survives the rewrite. Only a part with a hyperlink is
    touched: every other sheet keeps the bytes it had.
    """
    if b"<hyperlink" not in xml:
        return xml
    m = _WORKSHEET_ROOT.search(xml)
    if m is None or b"xmlns:r=" in m.group(0):
        return xml
    at = m.start() + len(b"<worksheet")
    return xml[:at] + b' xmlns:r="' + _R_NS + b'"' + xml[at:]


def fix_shared_strings(xlsx_path: str) -> None:
    """Make a written workbook safe for the EPPlus-based C# BMR tool:
    inlineStr cells become shared-string references, and a worksheet with
    hyperlinks declares ``xmlns:r`` on its root (see ``_declare_r_prefix``)."""
    out_dir = os.path.dirname(os.path.abspath(xlsx_path)) or "."
    fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=out_dir)
    os.close(fd)
    try:
        with zipfile.ZipFile(xlsx_path, "r") as z_in:
            names = set(z_in.namelist())
            sl: list[str] = []
            si: dict[str, int] = {}

            if "xl/sharedStrings.xml" in names:
                # An unreadable table is an ERROR, never "start afresh": cells
                # already marked t="s" index into it, so rebuilding it from the
                # inline strings alone would point them at the wrong strings, a
                # silent corruption (dictionary audit, 2026-10-02; 0.67.0).
                try:
                    root = ET.fromstring(z_in.read("xl/sharedStrings.xml"))
                except ET.ParseError as exc:
                    raise ValueError(f"{xlsx_path}: xl/sharedStrings.xml does not parse "
                                     f"({exc}); refusing to rebuild it") from exc
                ns = root.tag.split("}")[0].strip("{")
                for ssi in root.findall(f"{{{ns}}}si"):
                    s = "".join(t.text or "" for t in ssi.findall(f".//{{{ns}}}t"))
                    si[s] = len(sl); sl.append(s)

            def _add(s: str) -> int:
                if s in si:
                    return si[s]
                idx = len(sl); si[s] = idx; sl.append(s); return idx

            cell_re = re.compile(
                rb'(<c\b[^>]*\bt="inlineStr"[^>]*>)(\s*<is>.*?</is>\s*)(</c>)', re.DOTALL)
            t_re    = re.compile(rb'<t(?:\s+[^>]*)?>(.*?)</t>', re.DOTALL)
            changed: dict[str, bytes] = {}
            # Whether any inline string was converted. The shared-strings
            # table, its content type and its relationship are rebuilt only
            # then: a workbook that needs the prefix alone keeps them as
            # they are (0.120.0).
            converted = False

            for part in names:
                if not (part.startswith("xl/worksheets/") and part.endswith(".xml")):
                    continue
                original = z_in.read(part)
                xml = _declare_r_prefix(original)
                if b't="inlineStr"' not in xml:
                    if xml != original:
                        changed[part] = xml
                    continue
                converted = True

                def _sub(m: re.Match[bytes]) -> bytes:
                    texts = []
                    for tm in t_re.finditer(m.group(2)):
                        try:
                            raw = tm.group(1).decode("utf-8")
                        except UnicodeDecodeError:
                            raw = tm.group(1).decode("utf-8", "replace")
                        texts.append(_xml_unescape(raw))
                    idx = _add("".join(texts))
                    # count MUST be a keyword: positional `count` is deprecated
                    # since CPython 3.13 and slated to become a TypeError. On
                    # 3.14 the positional form emitted a DeprecationWarning per
                    # rewritten cell — 6,923 per eidr-wikidata test run (T1,
                    # HANDOFF 2026-08-09).
                    return re.sub(rb't="inlineStr"', b't="s"', m.group(1), count=1) + \
                           f"<v>{idx}</v>".encode() + m.group(3)

                changed[part] = cell_re.sub(_sub, xml)

            if not changed:
                return
            if not converted:
                # Only the prefix was added: copy every other part as it is.
                with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as z_out:
                    for info in z_in.infolist():
                        z_out.writestr(info, changed.get(info.filename)
                                       or z_in.read(info.filename))
                os.replace(tmp, xlsx_path)
                return

            # count is the TOTAL number of shared-string references in the
            # workbook (ECMA-376), not the cells this pass converted: cells
            # already stored as t="s" count too. Excel, openpyxl and EPPlus
            # ignore it today; a stricter reader could size or validate the
            # table by it (FCR BR-14). Untouched parts are read once more,
            # which is cheap for template-sized tabs.
            s_ref = re.compile(rb'<c\b[^>]*\bt="s"')
            total = sum(
                len(s_ref.findall(changed[part] if part in changed else z_in.read(part)))
                for part in names
                if part.startswith("xl/worksheets/") and part.endswith(".xml"))

            ss_ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
            root2 = ET.Element(f"{{{ss_ns}}}sst")
            root2.set("count", str(total)); root2.set("uniqueCount", str(len(sl)))
            for s in sl:
                ssi2 = ET.SubElement(root2, f"{{{ss_ns}}}si")
                t2 = ET.SubElement(ssi2, f"{{{ss_ns}}}t")
                if s.startswith(" ") or s.endswith(" ") or "\n" in s or "\t" in s:
                    t2.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                t2.text = s
            new_ss = ET.tostring(root2, encoding="utf-8", xml_declaration=False)

            ct = z_in.read("[Content_Types].xml")
            if b"sharedStrings.xml" not in ct:
                ct = ct.replace(b"</Types>",
                    b'<Override PartName="/xl/sharedStrings.xml" '
                    b'ContentType="application/vnd.openxmlformats-officedocument'
                    b'.spreadsheetml.sharedStrings+xml"/></Types>')
            # The workbook must also RELATE the part (0.67.0). It used to get
            # only the content-type override: openpyxl reads such a file, but
            # the package is incomplete for a strict reader (18 of 462
            # workbooks under D:\BMR lacked the part on 2026-10-02, mostly
            # BMR-Review outputs that fill_column round-trips).
            rels_name = "xl/_rels/workbook.xml.rels"
            rels = z_in.read(rels_name) if rels_name in names else None
            if rels is not None and b"sharedStrings.xml" not in rels:
                ids = {int(m) for m in re.findall(rb'Id="rId(\d+)"', rels)}
                rid = f"rId{max(ids, default=0) + 1}".encode()
                rels = rels.replace(
                    b"</Relationships>",
                    b'<Relationship Id="' + rid + b'" Type="http://schemas.openxmlformats.org/'
                    b'officeDocument/2006/relationships/sharedStrings" '
                    b'Target="sharedStrings.xml"/></Relationships>')

            with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as z_out:
                for info in z_in.infolist():
                    nm = info.filename
                    if nm in changed:
                        z_out.writestr(info, changed[nm])
                    elif nm == "xl/sharedStrings.xml":
                        z_out.writestr(info, new_ss)
                    elif nm == "[Content_Types].xml":
                        z_out.writestr(info, ct)
                    elif nm == rels_name and rels is not None:
                        z_out.writestr(info, rels)
                    else:
                        z_out.writestr(info, z_in.read(nm))
                if "xl/sharedStrings.xml" not in names:
                    z_out.writestr("xl/sharedStrings.xml", new_ss)

        os.replace(tmp, xlsx_path)
    finally:
        # Cleanup must never mask the in-flight error; OSError (missing file,
        # or a Windows lock) is all os.remove raises (FCR BM-06).
        with contextlib.suppress(OSError):
            os.remove(tmp)


# ---------------------------------------------------------------------------
# Reader half (2026-08-06)
# ---------------------------------------------------------------------------

@contextlib.contextmanager
def open_sheet(path: str, sheet_name: str, *,
               header_row: int = HEADER_ROW,
               data_start: int = DATA_START,
               stop: str | None = None,
               ) -> Iterator[tuple[dict[int, str],
                                   Iterator[tuple[int, dict[str, object]]]]]:
    """Open one BMR sheet for STREAMING reads: ``(headers, rows)``.

    Contributed by BMRtoAltID 2026-08-26 (`HANDOFF-bmr-io-streaming.md`),
    whose production sheets reach 60k rows by 500+ columns — roughly 39M
    dict entries if fully materialized, which is multi-GB before the
    values themselves. ``read_sheet``'s materializing shape is right for
    the chunked path it was seeded from and unusable for that one.

    A context manager, because the workbook handle has to outlive the
    header map: ``read_only`` mode holds an open file (and, for a zip64
    sheet, a temp file) that must be released deterministically. On
    Windows an unclosed handle keeps the .xlsx locked against the
    operator's own Excel, so the ``with`` block is not a formality — a
    bare generator would leave closing to garbage collection.

    ``headers`` is ``{1-based INTEGER column: header text}`` (trimmed,
    blanks skipped, NO truncation at header gaps) and is fully
    materialized before the block body runs, so a consumer can plan its
    column layout up front. The integer key is a CONTRACT — see
    ``_header_map``.

    ``rows`` yields ``(row_number, {header: value})`` LAZILY and is valid
    ONLY inside the ``with`` block. ``row_number`` is the sheet's own
    1-based absolute row, so it JUMPS over rows ``stop=None`` skipped:
    it cannot be reconstructed downstream, and a consumer reporting a
    defect to a human must be able to name the row they see in Excel.
    Blank cells are absent from the dict, so the blank sentinel is the
    consumer's choice (``row.get(h)`` vs ``row.get(h, "")``).

    **Duplicate headers: the last NON-EMPTY cell wins** (eidr-core ruling,
    2026-11-28, audit finding #23). When two columns carry the same header
    (after trimming), a row's value is the rightmost of those cells that
    holds a value; an empty cell (None or ``""``) never overwrites one to
    its left, and a row empty in all of them has no key. A reader that
    takes the last cell even when it is empty answers differently on the
    same sheet (BMR-Review's own loader did), so a consumer must not mix
    the two on one sheet. This is the behaviour every consumer of
    ``open_sheet`` / ``read_sheet`` has had since the reader was shared;
    changing it would move all of them, so it is pinned
    (``test_duplicate_headers_last_non_empty_cell_wins``). ``headers``
    keeps every column, duplicates included, under its own index.

    ``stop`` selects the end-of-data rule (see module docstring) and is
    validated BEFORE the workbook is opened, so a typo fails without
    leaving a handle behind.
    """
    if stop not in (None, "blank_row", "blank_first_col", "skip_blank_first_col"):
        raise ValueError(f"unknown stop rule: {stop!r}")
    # Lazy import keeps bmr_io importable without openpyxl for
    # consumers that only use the zip-surgery / layout / plan helpers.
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet_name not in wb.sheetnames:
            raise ValueError(
                f"{path}: expected sheet {sheet_name!r}, found "
                f"{wb.sheetnames!r}"
            )
        ws = wb[sheet_name]
        # Read at the sheet's REAL width and length, not its declared
        # <dimension>: read-only iter_rows truncates every row to the
        # declared width and stops at the declared last row, so a stale,
        # under-reporting dimension silently dropped headers and rows (see
        # read_headers' docstring; check_sheet has done this since 0.68.0,
        # open_sheet since FCR BR-01). A correct or over-reporting
        # dimension reads the same either way.
        ws.reset_dimensions()

        headers: dict[int, str] = {}
        for row_vals in ws.iter_rows(min_row=header_row, max_row=header_row,
                                     values_only=True):
            # Same policy as read_headers, shared via _header_map — only
            # the row ACCESS differs (streaming here, random-access there).
            headers = _header_map(row_vals)
            break
        if not headers:
            # Every consumer reads by header name, so an empty map makes the
            # whole sheet unreachable and the rows below come back as zero
            # rows: a plausible "empty sheet" nobody questions. Warn rather
            # than raise: python-tools' multi-tab readers open unused tabs
            # that legitimately have no header row (FCR BR-15).
            log.warning("%s [%s]: no headers on row %d, so no rows will be "
                        "read; pass header_row= if the headers are elsewhere",
                        path, sheet_name, header_row)

        n_cols = max(headers, default=0)
        headers_by_pos = [headers.get(i + 1) for i in range(n_cols)]

        def _rows() -> Iterator[tuple[int, dict[str, object]]]:
            for offset, row_vals in enumerate(
                    ws.iter_rows(min_row=data_start, values_only=True)):
                row_no = data_start + offset
                if stop in ("blank_first_col", "skip_blank_first_col"):
                    first = row_vals[0] if row_vals else None
                    if first is None or (isinstance(first, str)
                                         and not first.strip()):
                        if stop == "blank_first_col":
                            break
                        continue    # skip_blank_first_col: skip it, keep reading
                row_dict: dict[str, object] = {}
                for i, val in enumerate(row_vals[:n_cols]):
                    if val is None or val == "":
                        continue
                    hdr = headers_by_pos[i]
                    if hdr:
                        row_dict[hdr] = val
                if not row_dict:
                    if stop == "blank_row":
                        break
                    continue    # stop=None: blank row is skippable padding
                yield row_no, row_dict

        yield headers, _rows()
    finally:
        wb.close()


def read_sheet(path: str, sheet_name: str, *,
               header_row: int = HEADER_ROW,
               data_start: int = DATA_START,
               stop: str | None = None,
               ) -> tuple[dict[int, str], list[dict[str, object]]]:
    """Read one BMR sheet: ``(headers, rows)``, rows fully materialized.

    Identical semantics to :func:`open_sheet` — a thin ``list()`` over
    it, so the header policy and every stop rule keep exactly ONE
    implementation and the two entry points cannot drift — minus the row
    numbers, which predate that call and no existing caller asked for
    (adding them here would be a breaking change).

    ``headers`` is ``{1-based INTEGER column: header text}``; the integer
    key is a CONTRACT consumers sort on to recover sheet order (see
    ``_header_map``). ``rows`` is one ``{header: value}`` dict per data
    row, blank cells absent; for a header that appears twice, the last
    non-empty cell wins (see ``open_sheet``).

    Prefer ``open_sheet`` when the sheet may be large enough that holding
    every row costs more than the convenience is worth — a 60k-row,
    500-column BMR sheet is multi-GB here.
    """
    with open_sheet(path, sheet_name, header_row=header_row,
                    data_start=data_start, stop=stop) as (headers, rows):
        return headers, [row for _row_no, row in rows]


def _cell_kind(value: object, formula: object, data_type: str | None) -> str:
    """What the cell holds, as Excel stores it, for read_column."""
    if isinstance(formula, str) and formula.startswith("="):
        return "formula"
    if formula is not None and not isinstance(formula, (str, int, float, bool,
                                                        datetime.datetime, datetime.date,
                                                        datetime.time, datetime.timedelta)):
        return "formula"          # openpyxl's ArrayFormula / DataTableFormula objects
    if data_type == "e":
        return "error"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, datetime.time):
        return "time"
    if isinstance(value, (datetime.datetime, datetime.date)):
        return "date"
    if isinstance(value, datetime.timedelta):
        return "time"
    if isinstance(value, (int, float)):
        return "number"
    return "text"


def read_column(path: str, sheet_name: str, column: str, *,
                header_row: int = HEADER_ROW, data_start: int = DATA_START,
                stop: str | None = None) -> list[tuple[int, object, str]]:
    """One column of a BMR sheet with each cell's KIND: ``[(row, value,
    kind)]`` (0.97.0, python-tools' P2 for the Python BMR tool).

    ``value`` is what ``open_sheet`` gives for the cell (Excel's stored
    value; a formula's cached result). ``kind`` is how the cell holds it:
    ``"text"``, ``"number"``, ``"date"``, ``"time"``, ``"bool"``,
    ``"formula"`` (whatever its result) or ``"error"``. Why: R-RESOLVE-3
    must tell a 19-digit token typed as text from one Excel stored as a
    number (which has lost its last digits), and a value alone does not say
    which a string came from. Recognising a token stays with the caller.

    Blank cells are left out; ``row`` is the sheet's absolute row number.
    ``stop`` is ``None`` (every row) or one of open_sheet's column-A rules,
    ``"blank_first_col"`` (R-SHEET-6: the data ends at the first row whose
    column A is empty) or ``"skip_blank_first_col"``. A ``column`` not on the
    header row, or on it twice, raises ``ValueError``.

    A list, not a lazy iterator as proposed: the workbook is opened twice
    (values, then formulas, since read-only openpyxl gives one or the
    other) and both handles are closed before this returns, so no ``with``
    block is needed and Windows keeps no lock on the file. One column of a
    60,000-row sheet is small.
    """
    if stop not in (None, "blank_first_col", "skip_blank_first_col"):
        raise ValueError(f"unknown stop rule for read_column: {stop!r}")
    import openpyxl

    values_wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    formulas_wb = openpyxl.load_workbook(path, read_only=True, data_only=False)
    try:
        if sheet_name not in values_wb.sheetnames:
            raise ValueError(f"{path}: expected sheet {sheet_name!r}, found "
                             f"{values_wb.sheetnames!r}")
        ws, fs = values_wb[sheet_name], formulas_wb[sheet_name]
        ws.reset_dimensions()
        fs.reset_dimensions()
        headers: dict[int, str] = {}
        for row_vals in ws.iter_rows(min_row=header_row, max_row=header_row, values_only=True):
            headers = _header_map(row_vals)
        cols = [c for c, h in headers.items() if h == column]
        if len(cols) != 1:
            raise ValueError(f"column {column!r} is on sheet {sheet_name!r} "
                             f"{len(cols)} times; read_column needs exactly one")
        col = cols[0]
        out: list[tuple[int, object, str]] = []
        # Both handles read the same sheet part, so the row streams line up;
        # strict=False because a read-only stream may end its trailing empty
        # rows at different points.
        rows = zip(ws.iter_rows(min_row=data_start, max_col=col),
                   fs.iter_rows(min_row=data_start, max_col=col, values_only=True),
                   strict=False)
        for offset, (cells, formulas) in enumerate(rows):
            row_no = data_start + offset
            if stop is not None:
                first = cells[0].value if cells else None
                if first is None or (isinstance(first, str) and not first.strip()):
                    if stop == "blank_first_col":
                        break
                    continue
            if len(cells) < col:
                continue
            cell = cells[col - 1]
            value = cell.value
            formula = formulas[col - 1] if len(formulas) >= col else None
            if (value is None or value == "") and formula is None:
                continue
            out.append((row_no, value,
                        _cell_kind(value, formula, getattr(cell, "data_type", None))))
        return out
    finally:
        values_wb.close()
        formulas_wb.close()


def family_layout(header_names: Iterable[str], members: Sequence[str],
                  ) -> dict[int, dict[str, str]]:
    """Map a repeating family's headers to ``{group_index: {member: header}}``.

    Group indices are the sheet's OWN numbering, gaps preserved (sparse) —
    callers densify only after pairing companion columns, never before.
    A bare member name is group 1; ``"Member N"`` (one-or-more spaces,
    digits) is group N, and beats the bare form for group 1.
    """
    pats = {m: re.compile(re.escape(m) + r"\s+(\d+)$") for m in members}
    out: dict[int, dict[str, str]] = {}
    for h in header_names:
        for m in members:
            if h == m:
                out.setdefault(1, {}).setdefault(m, h)
            else:
                mt = pats[m].fullmatch(h)
                if mt:
                    out.setdefault(int(mt.group(1)), {})[m] = h
    return out


class RepeatPlan:
    """Union-max repeat-group counts across a record set.

    ``bump`` records the widest instance seen per family; ``finalize``
    applies the construction-time minimums and floors every recorded
    family at 1 (a family that appeared at all gets at least one column
    group). ``get`` never returns less than 1 — header layouts always
    carry one group even for families empty across the whole set.
    """

    def __init__(self, minimums: Mapping[str, int] | None = None):
        self.counts: dict[str, int] = {}
        self.minimums: dict[str, int] = dict(minimums or {})

    def bump(self, family: str, n: int | None) -> None:
        if n is None:
            return
        self.counts[family] = max(self.counts.get(family, 0), int(n))

    def finalize(self) -> None:
        for fam, minv in self.minimums.items():
            self.counts[fam] = max(self.counts.get(fam, 0), minv)
        for fam in list(self.counts.keys()):
            self.counts[fam] = max(self.counts[fam], 1)

    def get(self, family: str, default: int = 1) -> int:
        v = self.counts.get(family)
        return max(v if v is not None else default, 1)


def pad_groups(items: Sequence[Any], count: int, width: int,
               fill: str = "") -> list[Any]:
    """Flatten one family's values to exactly ``count`` groups of
    ``width`` cells, padding missing groups with ``fill``.

    Each item is a tuple/list of ``width`` cells, or a scalar when
    ``width == 1`` (e.g. a plain country-code list).
    """
    out: list[Any] = []
    for idx in range(count):
        if idx < len(items):
            item = items[idx]
            if isinstance(item, (tuple, list)):
                if len(item) != width:
                    raise ValueError(
                        f"group {idx + 1} has {len(item)} cells, expected {width}"
                    )
                out.extend(item)
            elif width == 1:
                out.append(item)
            else:
                raise ValueError(
                    f"scalar group value with width={width}; pass tuples"
                )
        else:
            out.extend([fill] * width)
    return out

# ---------------------------------------------------------------------------
# Parent references: "Parent EIDR/Row ID" holds EITHER an EIDR ID or a Row ID
# ---------------------------------------------------------------------------
#
# The BMR column is named `Parent EIDR/Row ID` and its own sheet description
# says so: "Usually, the Row ID of the work's Parent record, or the Parent's
# EIDR ID if the Parent is not included as a row in the spreadsheet."
#
# A consumer that treats the cell as an EIDR ID gets a child with no
# resolvable parent, and the damage is not limited to a missing parent link:
#
#   * no parent means no inheritance and no generated title, so a Season with
#     a Season No. comes out UNTITLED -- dropping the field the de-dup engine
#     weights most heavily;
#   * the family gate then reports "different Family ID (not the same series)"
#     and rejects candidates that ARE the same series.
#
# Observed 2026-09-03 on row N0008 of PV_EIDR_Episodic_SAMPLE_1000-2: parent
# cell "S0007", a row whose Assigned EIDR ID is
# 10.5240/1FB4-801D-C016-5F48-86E6-9 -- the same parent the candidate carries.
# The pair was same-series and was rejected as a different family.
#
# Lives here rather than in either consumer because BMR-sheet semantics are
# this module's job and BOTH record builders need it (BMR-Review and
# XML_to_JSON), which is the portfolio's second-consumer rule.

ROW_ID_COLUMN = "Unique Row ID"
PARENT_COLUMN = "Parent EIDR/Row ID"
ASSIGNED_ID_COLUMN = "Assigned EIDR ID"


@dataclass(frozen=True)
class ParentRef:
    """What a child row's parent cell resolved to.

    ``eidr_id``   the parent's EIDR ID, if one is known.
    ``row``       the parent's row in THIS sheet, if the reference named one.
    ``raw``       the cell as written, for diagnostics.
    ``unresolved`` the cell named a row that is not in the sheet.

    THE RULING (operator, 2026-09-03) that this class encodes:

        A non-EIDR Parent ID must be resolved to that row's Assigned EIDR ID.
        If there is none -- the field holds anything other than a valid EIDR
        ID, including nothing at all -- then the row CANNOT be converted into
        a full metadata record. The original Parent ID is left intact, so a
        future pass can resolve it once the parent is assigned an ID. A Parent
        ID is either converted to a valid EIDR ID or left as is; it is never
        dropped. The Unique Row ID is always preserved exactly.

    So there are three outcomes, and only the first licenses building a full
    record:

    ===============  ==========================================  ============
    outcome          state                                       ``bool()``
    ===============  ==========================================  ============
    resolved         ``eidr_id`` set                             True
    deferred         ``row`` set, no ``eidr_id`` (see below)     False
    unresolved       nothing found; ``unresolved`` True          False
    ===============  ==========================================  ============

    **Deferred is not an error, and it is not buildable either.** A Series
    registered alongside its Seasons has no ID until the registry assigns one.
    Inheriting from that in-sheet row would produce a record whose provenance
    is a spreadsheet cell while LOOKING exactly like one whose provenance is
    the registry -- a consumer cannot tell them apart. The ruling refuses to
    construct that and defers instead, which is safe precisely because the
    Parent reference is preserved for a later pass.

    ``row`` is still exposed for a deferred ref: it is what a caller uses to
    report the deferral, or to re-check on a second pass. It is not an
    invitation to build from it.

    .. warning::
       eidr-core 0.23.0 shipped the opposite guidance -- that a deferred ref
       was "usable, build the parent's record FROM THAT ROW" -- and made it
       truthy, encoding the superseded policy in the API's shape. XML_to_JSON
       implemented it, measured it (402 of 523 parent references on the
       1000-row sample are unregistered in-sheet rows), and then caught the
       contradiction against the ruling. Truthiness now means "resolved", so
       a consumer reading `if ref:` gets the ruling rather than the mistake.
    """

    raw: str = ""
    eidr_id: str | None = None
    row: Mapping[str, Any] | None = None
    unresolved: bool = False

    def __bool__(self) -> bool:
        """True ONLY when the parent resolved to an EIDR ID.

        That is the single condition under which a full record may be built,
        so `if ref:` reads as "may I build?" rather than "did I find
        anything?". Use :attr:`deferred` to tell a later-pass deferral from a
        broken reference.
        """
        return bool(self.eidr_id)

    @property
    def deferred(self) -> bool:
        """Names an in-sheet row that has no ``Assigned EIDR ID`` *yet*.

        The row cannot be converted now; preserve its Parent ID verbatim and
        retry once the parent is registered.
        """
        return self.row is not None and not self.eidr_id


def index_rows(rows: Iterable[Mapping[str, Any]],
               row_id_column: str = ROW_ID_COLUMN) -> dict[str, Mapping[str, Any]]:
    """Index sheet rows by Row ID, so parent references can be looked up.

    Row IDs are compared case-insensitively after stripping: sheets are
    hand-edited and "s0007" must find "S0007". A duplicate Row ID keeps the
    FIRST occurrence -- a later row cannot silently capture children that
    already point at the earlier one.
    """
    out: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        rid = row.get(row_id_column)
        key = str(rid).strip().casefold() if rid is not None else ""
        if key and key not in out:
            out[key] = row
    return out


def resolve_parent(row: Mapping[str, Any],
                   index: Mapping[str, Mapping[str, Any]],
                   *,
                   parent_column: str = PARENT_COLUMN,
                   assigned_id_column: str = ASSIGNED_ID_COLUMN) -> ParentRef:
    """Resolve one child row's parent cell into a :class:`ParentRef`.

    An EIDR ID is used as-is. Anything else is treated as a Row ID and looked
    up in *index* (build it with :func:`index_rows`). The discrimination is
    :func:`ids.is_valid_eidr_id`, not a prefix test, so a mistyped
    ID with a bad check character is reported as an unresolved reference
    rather than silently passed downstream as a parent that cannot exist.
    """
    from ..ids import is_valid_eidr_id

    raw_value = row.get(parent_column)
    raw = str(raw_value).strip() if raw_value is not None else ""
    if not raw:
        return ParentRef()

    if is_valid_eidr_id(raw):
        return ParentRef(raw=raw, eidr_id=raw)

    parent_row = index.get(raw.casefold())
    if parent_row is None:
        return ParentRef(raw=raw, unresolved=True)

    assigned = parent_row.get(assigned_id_column)
    assigned = str(assigned).strip() if assigned is not None else ""
    return ParentRef(raw=raw,
                     eidr_id=assigned if is_valid_eidr_id(assigned) else None,
                     row=parent_row)


def parent_chain(row: Mapping[str, Any],
                 index: Mapping[str, Mapping[str, Any]],
                 *,
                 parent_column: str = PARENT_COLUMN,
                 assigned_id_column: str = ASSIGNED_ID_COLUMN,
                 row_id_column: str = ROW_ID_COLUMN,
                 max_depth: int = 16) -> list[ParentRef]:
    """Walk a row's ancestry within the sheet, nearest parent first.

    An Episode may point at a Season row which points at a Series row, and
    none of them need have an EIDR ID yet, so a consumer building a child's
    full record may have to build the whole chain. The walk continues
    through every parent that is a row of this sheet -- also one whose row
    already carries an Assigned EIDR ID -- and stops at the first ref that
    has no row here (``ref.row is None``: an EIDR ID outside the sheet, or
    an unresolved reference). That last ref is included, since it is where
    the caller picks up. On a cycle, the ref that closes it is included
    before the walk stops.

    A sheet is hand-edited, so a cycle is a real possibility rather than a
    theoretical one; it terminates the walk instead of hanging. *max_depth*
    is a second belt against a pathological sheet.
    """
    chain: list[ParentRef] = []
    seen: set[str] = set()
    rid = row.get(row_id_column)
    if rid is not None and str(rid).strip():
        seen.add(str(rid).strip().casefold())

    current = row
    for _ in range(max_depth):
        ref = resolve_parent(current, index,
                             parent_column=parent_column,
                             assigned_id_column=assigned_id_column)
        if not ref.raw:
            break
        chain.append(ref)
        if ref.row is None:              # left the sheet: EIDR ID or dangling
            break
        key = ref.raw.casefold()
        if key in seen:                  # cycle
            break
        seen.add(key)
        current = ref.row
    return chain


# The writer composes the primitives defined above, so it imports from this
# module; importing it here, after they exist, is what lets a consumer write
# ``bmr_io.write_sheet`` from the package itself, without a second import path
# to remember. Bottom-of-file by necessity, not by accident (E402).
from eidr_core.bmr_io.subset import (  # noqa: E402
    FillReport,
    SheetCheck,
    SubsetReport,
    TemplateMismatch,
    check_sheet,
    fill_cells,
    fill_column,
    required_headers,
    subset_rows,
)
from eidr_core.bmr_io.writer import (  # noqa: E402
    CREATION_TYPES,
    SCHEMA_MAX,
    SHEET_TO_TEMPLATE,
    TEMPLATES,
    Family,
    Template,
    WriteReport,
    families_for,
    max_counts,
    template_for_creation_type,
    write_sheet,
)
