"""bmr_io.fix_shared_strings must keep every cell value exactly (0.51.0).

Until 0.51.0 it decoded each inline string with ``html.unescape``, an HTML5
decoder, which maps numeric references 128-159 to Windows-1252: a C1 control
character such as U+0096 (written by openpyxl as ``&#150;``) came back as an
en dash. python-tools found it on 2026-10-14 exporting the production Service
registry; nothing reported the change. The wrong answer is a plausible value,
which is why this is tested here.
"""
from __future__ import annotations

import pytest

from eidr_core.bmr_io import fix_shared_strings

openpyxl = pytest.importorskip("openpyxl")

VALUES = [
    "SIC \x96 Internacional",          # C1: the case that changed
    "\x80\x85\x9f",                    # the rest of the HTML5-remapped range edges
    "Tom & Jerry <Pilot> \"quoted\" 'apos'",
    "Amélie – 日本",  # real en dash, accents, CJK stay as they are
    "  leading and trailing  ",
    "&amp; literally",                  # an ampersand-entity TEXT, not an entity
]


def _inline_cell(ref: str, value: str) -> str:
    """One inline-string cell as a writer produces it: XML-escaped, and C1
    characters as numeric references (openpyxl writes U+0096 as ``&#150;``)."""
    from xml.sax.saxutils import escape
    text = "".join(f"&#{ord(c)};" if 0x80 <= ord(c) <= 0x9F else c
                   for c in escape(value, {'"': "&quot;", "'": "&apos;"}))
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'


def test_every_value_survives_byte_for_byte(tmp_path):
    import zipfile
    path = tmp_path / "book.xlsx"
    wb = openpyxl.Workbook()
    wb.active["A1"] = "placeholder"
    wb.save(path)
    # Replace the sheet with inline-string cells, the shape write_sheet's
    # output has before this pass.
    rows = "".join(f'<row r="{i}">{_inline_cell(f"A{i}", v)}</row>'
                   for i, v in enumerate(VALUES, start=1))
    sheet = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             f"<sheetData>{rows}</sheetData></worksheet>")
    src = tmp_path / "src.xlsx"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(src, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "xl/worksheets/sheet1.xml":
                data = sheet.encode("utf-8")
            elif info.filename == "xl/sharedStrings.xml":
                continue  # the placeholder's; this sheet no longer uses it
            zout.writestr(info, data)
    fix_shared_strings(str(src))
    back = openpyxl.load_workbook(src).active
    assert [back.cell(i, 1).value for i in range(1, len(VALUES) + 1)] == VALUES


def test_the_xml_decoder_is_xmls_not_htmls():
    from eidr_core.bmr_io import _xml_unescape
    assert _xml_unescape("SIC &#150; x") == "SIC \x96 x"
    assert _xml_unescape("&#x96;&amp;&lt;&gt;&quot;&apos;") == "\x96&<>\"'"
    assert _xml_unescape("&nbsp; &eacute;") == "&nbsp; &eacute;"  # not XML entities


def _inline_book(tmp_path, *, drop_rel=False, corrupt=None):
    """A workbook whose one cell is an inline string; optionally with its
    shared-strings part, relationship and override removed, or the part
    replaced by bytes that do not parse."""
    import re
    import zipfile
    path = tmp_path / "base.xlsx"
    wb = openpyxl.Workbook()
    wb.active["A1"] = "x"
    wb.save(path)
    sheet = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             f'<sheetData><row r="1">{_inline_cell("A1", "hello")}</row></sheetData></worksheet>')
    src = tmp_path / "src.xlsx"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(src, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "xl/worksheets/sheet1.xml":
                data = sheet.encode()
            elif info.filename == "xl/sharedStrings.xml":
                if corrupt is not None:
                    data = corrupt
                elif drop_rel:
                    continue
            elif drop_rel and info.filename == "xl/_rels/workbook.xml.rels":
                data = re.sub(rb'<Relationship [^>]*sharedStrings[^>]*/>', b"", data)
            elif drop_rel and info.filename == "[Content_Types].xml":
                data = re.sub(rb'<Override [^>]*sharedStrings[^>]*/>', b"", data)
            zout.writestr(info, data)
        if corrupt is not None and "xl/sharedStrings.xml" not in zin.namelist():
            zout.writestr("xl/sharedStrings.xml", corrupt)
    return src


def test_an_unreadable_shared_strings_table_is_refused_not_rebuilt(tmp_path):
    # Rebuilding it would point existing t="s" cells at the wrong strings.
    src = _inline_book(tmp_path, corrupt=b"<sst><si><t>broken")
    with pytest.raises(ValueError, match="does not parse"):
        fix_shared_strings(str(src))


def test_a_new_shared_strings_part_is_related_from_the_workbook(tmp_path):
    import zipfile
    src = _inline_book(tmp_path, drop_rel=True)
    fix_shared_strings(str(src))
    with zipfile.ZipFile(src) as z:
        assert "xl/sharedStrings.xml" in z.namelist()
        assert b"sharedStrings.xml" in z.read("xl/_rels/workbook.xml.rels")
        assert b"sharedStrings.xml" in z.read("[Content_Types].xml")
    assert openpyxl.load_workbook(src).active["A1"].value == "hello"


def test_sst_count_is_every_shared_string_reference_not_just_the_converted(tmp_path):
    """FCR BR-14: count is the workbook's TOTAL number of t="s" references
    (ECMA-376). It used to be only the cells this pass converted, so a
    workbook that already had a table plus inline strings was written with
    a count smaller than its references. uniqueCount stays len(si)."""
    import re
    import zipfile
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    path = tmp_path / "base.xlsx"
    wb = openpyxl.Workbook()
    wb.active["A1"] = "x"
    wb.create_sheet("Second")["A1"] = "y"
    wb.save(path)
    # Sheet 1: three cells already shared (one string referenced twice) and
    # two inline strings, one repeating a shared string, one new. Sheet 2:
    # one more shared reference, so the count must cross worksheet parts.
    sheet1 = (f'<worksheet xmlns="{ns}"><sheetData><row r="1">'
              '<c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c>'
              '<c r="C1" t="s"><v>0</v></c>'
              + _inline_cell("D1", "shared one") + _inline_cell("E1", "brand new")
              + '</row></sheetData></worksheet>')
    sheet2 = (f'<worksheet xmlns="{ns}"><sheetData><row r="1">'
              '<c r="A1" t="s"><v>1</v></c></row></sheetData></worksheet>')
    table = (f'<sst xmlns="{ns}" count="4" uniqueCount="2">'
             '<si><t>shared one</t></si><si><t>shared two</t></si></sst>')
    src = tmp_path / "src.xlsx"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(src, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "xl/worksheets/sheet1.xml":
                data = sheet1.encode()
            elif info.filename == "xl/worksheets/sheet2.xml":
                data = sheet2.encode()
            elif info.filename == "xl/sharedStrings.xml":
                continue
            zout.writestr(info, data)
        zout.writestr("xl/sharedStrings.xml", table)
    fix_shared_strings(str(src))
    with zipfile.ZipFile(src) as z:
        refs = sum(len(re.findall(rb'<c\b[^>]*\bt="s"', z.read(n)))
                   for n in z.namelist()
                   if n.startswith("xl/worksheets/") and n.endswith(".xml"))
        sst = z.read("xl/sharedStrings.xml")
    assert refs == 6                     # 4 already shared + 2 converted
    count = re.search(rb' count="(\d+)"', sst)
    unique = re.search(rb' uniqueCount="(\d+)"', sst)
    assert count is not None and unique is not None
    assert int(count.group(1)) == refs   # was 2: only the converted cells
    assert int(unique.group(1)) == len(re.findall(rb"<(?:\w+:)?si>", sst)) == 3
    back = openpyxl.load_workbook(src)
    assert [back.active[c].value for c in ("A1", "B1", "D1", "E1")] == [
        "shared one", "shared two", "shared one", "brand new"]
    assert back["Second"]["A1"].value == "shared two"
