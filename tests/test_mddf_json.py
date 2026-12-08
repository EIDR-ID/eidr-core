"""eidr_core.mddf_json: the MDDF JSON practice, and its two directions agreeing.

Local tests cover the surfaces whose wrong answer is silent: an array that
should be a scalar (or the reverse) is still valid JSON, and a lost
attribute or a mis-ordered child is still well-formed XML. Consumers'
conformance tests compare byte for byte against the same corpus
(`src/eidr_core/specs/mddf_json/`).
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import pytest

from eidr_core import mddf_json as m

CORPUS = Path(m.__file__).resolve().parent.parent / "specs" / "mddf_json"
CASES = [c["id"] for c in json.loads((CORPUS / "cases.json").read_text(encoding="utf-8"))["cases"]]


@pytest.mark.parametrize("case", CASES)
def test_corpus_standalone_and_api(case):
    xml = (CORPUS / f"{case}.xml").read_bytes()
    want = (CORPUS / f"{case}.json").read_text(encoding="utf-8")
    assert m.dumps(m.xml_to_json(xml, strict=True)) + "\n" == want
    # api=True is deprecated (0.97.0) but writes exactly what it always did.
    with pytest.warns(DeprecationWarning, match='profile="api"'):
        got = m.xml_to_json(xml, api=True, strict=True)
    assert m.dumps(got) + "\n" == (CORPUS / f"{case}.api.json").read_text(encoding="utf-8")


@pytest.mark.parametrize("case", CASES)
def test_the_two_directions_agree(case):
    """XML -> JSON -> XML -> JSON is a fixed point, key order included. A
    per-direction test cannot see the two directions disagree on a name, a
    namespace or the schema order; only the comparison can."""
    first = m.xml_to_json((CORPUS / f"{case}.xml").read_bytes(), strict=True)
    again = m.xml_to_json(m.json_to_xml(first), strict=True)
    assert m.dumps(again) == m.dumps(first)


@pytest.mark.parametrize("case", CASES)
def test_api_json_translates_back_with_root_given(case):
    xml = (CORPUS / f"{case}.xml").read_bytes()
    std = m.xml_to_json(xml, strict=True)
    (local, _), = std.items()
    ns = std[local].get("_xmlns", "")
    with pytest.warns(DeprecationWarning):
        api = m.xml_to_json(xml, api=True, strict=True)
    back = m.json_to_xml(api, root=f"{{{ns}}}{local}")
    assert m.dumps(m.xml_to_json(back, strict=True)) == m.dumps(std)


def test_cardinality_is_per_parent_type_not_per_name():
    """`md:DisplayName` is single in an org name and inside Director; `Parent`
    is single in EditInfo. python-sdk's name list made both arrays."""
    j = json.loads((CORPUS / "registry-edit-full.json").read_text(encoding="utf-8"))
    bod = j["FullMetadata"]["BaseObjectData"]
    assert isinstance(bod["AssociatedOrg"][0]["DisplayName"], str)
    assert isinstance(bod["Credits"]["Director"][0]["DisplayName"], str)
    assert isinstance(j["FullMetadata"]["ExtraObjectMetadata"]["EditInfo"]["Parent"], str)
    assert isinstance(bod["CountryOfOrigin"], list)


def test_only_four_characters_are_trimmed():
    nbsp = " "
    xml = ('<SelfDefinedMetadata xmlns="http://www.eidr.org/schema"><BaseObjectData>'
           f'<ResourceName lang="en">{nbsp}Title{nbsp}</ResourceName></BaseObjectData>'
           '</SelfDefinedMetadata>')
    rn = m.xml_to_json(xml)["SelfDefinedMetadata"]["BaseObjectData"]["ResourceName"]
    assert rn["value"] == f"{nbsp}Title{nbsp}"


def test_reverse_writes_null_element_empty_and_null_attribute_empty_string():
    j = {"SelfDefinedMetadata": {"_xmlns": "http://www.eidr.org/schema", "BaseObjectData": {
        "ResourceName": {"value": "Paperman", "_lang": None}, "ReleaseDate": None}}}
    xml = m.json_to_xml(j, xml_declaration=False)
    assert '<ResourceName lang="">Paperman</ResourceName>' in xml
    assert "<ReleaseDate/>" in xml


def test_reverse_uses_schema_order():
    j = {"SelfDefinedMetadata": {"_xmlns": "http://www.eidr.org/schema", "BaseObjectData": {
        "Status": "valid", "ID": "10.5240/0000-0000-0000-0000-0002-X"}}}
    xml = m.json_to_xml(j, xml_declaration=False)
    assert xml.index("<ID>") < xml.index("<Status>")


SIGNED = ('<FullMetadata xmlns="http://www.eidr.org/schema" '
          'xmlns:ds="http://www.w3.org/2000/09/xmldsig#"><BaseObjectData><ID>x</ID></BaseObjectData>'
          '<ds:Signature><ds:SignatureValue>abc</ds:SignatureValue></ds:Signature></FullMetadata>')


def test_signed_xml_needs_the_callers_word_that_it_travels_along():
    assert m.is_signed(SIGNED)
    with pytest.raises(m.SignedXmlError):
        m.xml_to_json(SIGNED)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", m.MddfJsonWarning)
        assert "FullMetadata" in m.xml_to_json(SIGNED, allow_signed=True)


def test_embed_keeps_the_xml_exactly_and_json_escapes_it():
    xml = '<CoreMetadata a="x">\n\tline "q" \\ end</CoreMetadata>'
    e = m.embed_xml(xml)
    assert e == {"CoreMetadata": xml}
    assert json.loads(m.dumps(e, pretty=False)) == e
    assert '\\n\\tline \\"q\\" \\\\ end' in m.dumps(e, pretty=False)


def test_schema_location_disagreeing_with_a_versioned_namespace_is_an_error():
    xml = ('<md:X xmlns:md="http://www.movielabs.com/schema/md/v2.26/md" '
           'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
           'xsi:schemaLocation="http://www.movielabs.com/schema/md/v2.26/md md-v2.8.xsd"/>')
    with pytest.raises(m.MddfJsonError, match="must agree"):
        m.xml_to_json(xml)


# A small schema for the rules the EIDR set has no live instance of.
XSD = """<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:t="urn:t"
  targetNamespace="urn:t" elementFormDefault="qualified">
  <xs:element name="Root">
    <xs:complexType><xs:sequence>
      <xs:sequence maxOccurs="unbounded">
        <xs:element name="A" type="xs:string"/>
        <xs:element name="B" type="xs:string" minOccurs="0"/>
      </xs:sequence>
      <xs:element name="Single" type="xs:string" minOccurs="0"/>
      <xs:element name="Ext" minOccurs="0"><xs:complexType><xs:sequence>
        <xs:any namespace="##other" minOccurs="0" maxOccurs="unbounded"/>
      </xs:sequence></xs:complexType></xs:element>
    </xs:sequence></xs:complexType>
  </xs:element>
</xs:schema>"""


@pytest.fixture
def tschema(tmp_path):
    p = tmp_path / "t.xsd"
    p.write_text(XSD, encoding="utf-8")
    return m.SchemaSet([p], label="test")


def test_an_element_in_a_repeating_sequence_is_an_array(tschema):
    j = m.xml_to_json('<Root xmlns="urn:t"><A>1</A></Root>', schema=tschema, strict=True)
    assert j["Root"]["A"] == ["1"]


def test_a_wildcard_element_keeps_its_prefix(tschema):
    # v9 (0.97.0): wildcard content is translated without the schema, so one
    # occurrence is not an array, though the xs:any allows many. The
    # deprecated api=True mode keeps the pre-v9 array.
    xml = ('<Root xmlns="urn:t" xmlns:ep="urn:other"><A>1</A>'
           '<Ext><ep:Notice>n</ep:Notice></Ext></Root>')
    j = m.xml_to_json(xml, schema=tschema, strict=True)
    assert j["Root"]["Ext"] == {"ep:Notice": "n"}
    with pytest.warns(DeprecationWarning):
        assert m.xml_to_json(xml, schema=tschema, api=True)["Ext"] == {"ep:Notice": ["n"]}
    back = m.json_to_xml(j, schema=tschema, xml_declaration=False)
    assert "<ep:Notice>n</ep:Notice>" in back


def test_an_undeclared_element_warns_and_strict_raises(tschema):
    xml = '<Root xmlns="urn:t"><A>1</A><Z>z</Z></Root>'
    with pytest.warns(m.MddfJsonWarning):
        assert m.xml_to_json(xml, schema=tschema)["Root"]["Z"] == "z"
    with pytest.raises(m.MddfJsonError):
        m.xml_to_json(xml, schema=tschema, strict=True)


def test_a_single_element_repeated_is_an_error_not_a_silent_array(tschema):
    with pytest.raises(m.MddfJsonError, match="allows one"):
        m.xml_to_json('<Root xmlns="urn:t"><A>1</A><Single>x</Single><Single>y</Single></Root>',
                      schema=tschema)


def test_api_mode_may_omit_declarations_and_reverse_takes_them_back(tschema):
    with pytest.warns(DeprecationWarning):
        j = m.xml_to_json('<Root xmlns="urn:t" id=" 7 "><A>1</A></Root>', schema=tschema,
                          api=True, omit_namespaces=True)
    assert j == {"_id": "7", "A": ["1"]}
    back = m.json_to_xml(j, schema=tschema, root="{urn:t}Root", namespaces={"": "urn:t"},
                         xml_declaration=False)
    assert back == '<Root xmlns="urn:t" id="7"><A>1</A></Root>'


# Cardinality across compositors (XML_to_JSON, 2026-11-29). An element
# declared in two branches of a choice can occur once, because only one branch
# occurs; summing the declarations made it an array. In a sequence both
# declarations occur, so the counts still add.
XSD_COMPOSITORS = """<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:t="urn:t"
  targetNamespace="urn:t" elementFormDefault="qualified">
  <xs:element name="Root">
    <xs:complexType><xs:sequence>
      <xs:choice minOccurs="0">
        <xs:sequence>
          <xs:element name="Start" type="xs:string"/>
          <xs:element name="Dur" type="xs:string"/>
        </xs:sequence>
        <xs:element name="Dur" type="xs:string"/>
      </xs:choice>
      <xs:element name="Twice" type="xs:string"/>
      <xs:element name="Other" type="xs:string" minOccurs="0"/>
      <xs:element name="Twice" type="xs:string" minOccurs="0"/>
      <xs:choice maxOccurs="2">
        <xs:element name="Rep" type="xs:string"/>
        <xs:element name="Alt" type="xs:string"/>
      </xs:choice>
    </xs:sequence></xs:complexType>
  </xs:element>
</xs:schema>"""


@pytest.fixture
def cschema(tmp_path):
    p = tmp_path / "c.xsd"
    p.write_text(XSD_COMPOSITORS, encoding="utf-8")
    return m.SchemaSet([p], label="compositors")


def _max_of(sch, local):
    (c,) = sch.content(sch.element_type("{urn:t}Root")).by_local(local)
    return c.max


def test_an_element_in_two_branches_of_a_choice_occurs_once(cschema):
    assert _max_of(cschema, "Dur") == 1.0
    j = m.xml_to_json('<Root xmlns="urn:t"><Dur>PT1M</Dur><Twice>a</Twice><Rep>r</Rep></Root>',
                      schema=cschema, strict=True)
    assert j["Root"]["Dur"] == "PT1M"


def test_an_element_declared_twice_in_a_sequence_still_adds(cschema):
    assert _max_of(cschema, "Twice") == 2.0


def test_a_repeating_choice_still_multiplies_its_branches(cschema):
    assert _max_of(cschema, "Rep") == 2.0 and _max_of(cschema, "Alt") == 2.0


# common.xsd: clipInfoType is a choice of (Start, Duration) | (Duration);
# extraObjectMetadataType a choice of (EpisodeInfo, CompositeInfo?) | (CompositeInfo).
# An enumeration of all 924 content-model children of the bundled schemas
# found exactly these two changed by the fix.
@pytest.mark.parametrize("owner,local", [
    ("clipInfoType", "Duration"),
    ("extraObjectMetadataType", "CompositeInfo"),
])
def test_the_eidr_choice_cases_are_single_values(owner, local):
    sch = m.eidr_schema()
    (c,) = sch.content("{http://www.eidr.org/schema}" + owner).by_local(local)
    assert c.max == 1.0


# ── FCR CM-12: a non-schema file is a named error, also under python -O ───

def test_schema_set_refuses_a_file_that_is_not_an_xml_schema(tmp_path):
    p = tmp_path / "not_a_schema.xml"
    p.write_text('<Root xmlns="urn:t"><A>1</A></Root>', encoding="utf-8")
    with pytest.raises(ValueError, match="is not an XML Schema document"):
        m.SchemaSet([p])


# ── FCR CR-05: a str's declared encoding is not honoured ──────────────────
# A str has no bytes left to decode; the declaration describes bytes the
# caller already decoded. Kept here, not in the specs/mddf_json corpus, so
# no spec version moves.

def test_a_str_declaring_latin_1_keeps_its_characters(tschema):
    xml = '<?xml version="1.0" encoding="ISO-8859-1"?><Root xmlns="urn:t"><A>é</A></Root>'
    assert m.xml_to_json(xml, schema=tschema, strict=True)["Root"]["A"] == ["é"]
    # Bytes keep the declaration's meaning: Latin-1 bytes read as Latin-1.
    assert m.xml_to_json(xml.encode("latin-1"), schema=tschema,
                         strict=True)["Root"]["A"] == ["é"]


def test_a_str_declaring_utf_16_now_parses(tschema):
    xml = '<?xml version="1.0" encoding="UTF-16"?><Root xmlns="urn:t"><A>é</A></Root>'
    assert m.xml_to_json(xml, schema=tschema, strict=True)["Root"]["A"] == ["é"]
    # v9 (reading R-3, 0.97.0): embedded XML declares UTF-8.
    assert m.embed_xml(xml) == {"Root": xml.replace("UTF-16", "UTF-8")}


# ── FCR CA-18: the bundled XSDs follow python-sdk's bundle ────────────────

SDK_MANIFEST = (Path(__file__).resolve().parents[2] / "python-sdk" / "src" / "eidr"
                / "schemas" / "bundled" / "MANIFEST.json")


@pytest.mark.skipif(not SDK_MANIFEST.is_file(),
                    reason="needs the sibling python-sdk checkout (release-time check)")
def test_bundled_xsds_match_the_python_sdk_manifest():
    """python-sdk's bundle is the source; eidr-core's eidr-2.7.0 set follows
    it. The two agree by discipline only, and a silent divergence would make
    the SDK's codec and this converter disagree about cardinality. Every
    file eidr-core carries must hash to the SDK manifest's sha256 (and to
    eidr-core's own manifest)."""
    import hashlib
    here = Path(m.__file__).resolve().parent / "schemas" / "eidr-2.7.0"
    ours = json.loads((here / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    sdk = json.loads(SDK_MANIFEST.read_text(encoding="utf-8"))["files"]
    xsds = sorted(p.name for p in here.glob("*.xsd"))
    assert xsds == sorted(ours), "eidr-core's MANIFEST lists exactly the files it carries"
    for name in xsds:
        digest = hashlib.sha256((here / name).read_bytes()).hexdigest()
        assert name in sdk, f"{name} is not in python-sdk's bundle"
        assert digest == sdk[name]["sha256"], f"{name} differs from python-sdk's copy"
        assert digest == ours[name]["sha256"], f"{name} differs from eidr-core's MANIFEST"


# -- SchemaSet.enumeration (0.94.0, FCR x2jA-02) ------------------------------
# A wrong answer is quiet: a missing value reads as "not a type" (the
# hand-typed list that left out Ad-ID, 2026-11-13), so the bundled set and
# each derivation rule are pinned.

_EIDR = "{http://www.eidr.org/schema}"


def test_enumeration_reads_the_bundled_alt_id_types_in_schema_order():
    got = m.eidr_schema().enumeration(_EIDR + "alternateIDTypeType")
    assert got[0] == "Ad-ID" and got[-1] == "Proprietary"
    assert {"IMDB", "ISAN", "ShortDOI", "DOI"} <= set(got) and len(got) == 27


def test_enumeration_of_a_type_without_one_is_empty_and_an_unknown_name_raises():
    s = m.eidr_schema()
    assert s.enumeration(_EIDR + "string1024Type") == ()
    with pytest.raises(KeyError):
        s.enumeration(_EIDR + "noSuchType")
    with pytest.raises(KeyError):                 # a local name is not a key
        s.enumeration("alternateIDTypeType")


_ENUM_XSD = """<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:t="urn:t" targetNamespace="urn:t">
  <xs:simpleType name="Base">
    <xs:restriction base="xs:string">
      <xs:enumeration value="b"/><xs:enumeration value="a"/><xs:enumeration value="c"/>
    </xs:restriction>
  </xs:simpleType>
  <xs:simpleType name="Narrowed">
    <xs:restriction base="t:Base"><xs:enumeration value="a"/></xs:restriction>
  </xs:simpleType>
  <xs:simpleType name="Inherits">
    <xs:restriction base="t:Base"><xs:maxLength value="1"/></xs:restriction>
  </xs:simpleType>
  <xs:simpleType name="Twice"><xs:restriction base="t:Inherits"/></xs:simpleType>
  <xs:simpleType name="Inline">
    <xs:restriction>
      <xs:simpleType><xs:restriction base="xs:string">
        <xs:enumeration value="x"/></xs:restriction></xs:simpleType>
    </xs:restriction>
  </xs:simpleType>
  <xs:simpleType name="Union"><xs:union memberTypes="t:Base t:Narrowed"/></xs:simpleType>
  <xs:simpleType name="Loop"><xs:restriction base="t:Loop"/></xs:simpleType>
  <xs:complexType name="WithAttr">
    <xs:simpleContent><xs:extension base="t:Base">
      <xs:attribute name="k"><xs:simpleType><xs:restriction base="xs:string">
        <xs:enumeration value="attr-only"/></xs:restriction></xs:simpleType></xs:attribute>
    </xs:extension></xs:simpleContent>
  </xs:complexType>
  <xs:complexType name="Elements">
    <xs:sequence><xs:element name="E" type="t:Base"/></xs:sequence>
  </xs:complexType>
</xs:schema>
"""


def test_enumeration_follows_the_derivation_as_xml_schema_does(tmp_path):
    p = tmp_path / "e.xsd"
    p.write_text(_ENUM_XSD, encoding="utf-8")
    s = m.SchemaSet([p], label="enum")
    assert s.enumeration("{urn:t}Base") == ("b", "a", "c")      # schema order, not sorted
    assert s.enumeration("{urn:t}Narrowed") == ("a",)           # own facets win
    assert s.enumeration("{urn:t}Inherits") == ("b", "a", "c")  # no facet: the base's
    assert s.enumeration("{urn:t}Twice") == ("b", "a", "c")     # through two named bases
    assert s.enumeration("{urn:t}Inline") == ("x",)             # inline anonymous base
    assert s.enumeration("{urn:t}Union") == ()                  # no single facet
    assert s.enumeration("{urn:t}Loop") == ()                   # a cycle ends, not recurses
    # A simpleContent extension takes its base's values; an attribute's own
    # enumeration is not the type's.
    assert s.enumeration("{urn:t}WithAttr") == ("b", "a", "c")
    assert s.enumeration("{urn:t}Elements") == ()               # element content has none


# -- 0.97.0: a DOCTYPE is refused (python-sdk's finding) ----------------------
# ElementTree accepts a DOCTYPE and expands the internal entities it declares,
# so caller XML could carry an expansion bomb or an external entity. No MDDF or
# EIDR document has one, so the engine refuses it before parsing. The output
# for every document without a DOCTYPE is unchanged (the corpus tests above).

_LAUGHS = ('<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol">'
           '<!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">'
           '<!ENTITY lol3 "&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;">]>'
           '<SelfDefinedMetadata xmlns="http://www.eidr.org/schema"><BaseObjectData>'
           '<ResourceName lang="en">&lol3;</ResourceName></BaseObjectData>'
           '</SelfDefinedMetadata>')
_EXTERNAL = ('<?xml version="1.0"?><!DOCTYPE r [<!ENTITY ext SYSTEM "file:///etc/hostname">]>'
             '<SelfDefinedMetadata xmlns="http://www.eidr.org/schema"><BaseObjectData>'
             '<ResourceName lang="en">&ext;</ResourceName></BaseObjectData>'
             '</SelfDefinedMetadata>')


@pytest.mark.parametrize("doc", [_LAUGHS, _EXTERNAL, '<!DOCTYPE r><r/>'],
                         ids=["billion-laughs", "external-entity", "bare-doctype"])
def test_a_doctype_is_refused_by_every_parse(doc):
    for given in (doc, doc.encode("utf-8"), doc.encode("utf-16")):
        if isinstance(given, bytes) and given.startswith(b"\xff\xfe"):
            # UTF-16 bytes need a declaration naming it, or expat reads the BOM.
            given = doc.replace('<?xml version="1.0"?>', "").encode("utf-16")
        with pytest.raises(m.MddfJsonError, match="DOCTYPE"):
            m.xml_to_json(given)
        with pytest.raises(m.MddfJsonError, match="DOCTYPE"):
            m.is_signed(given)
    for given in (doc, doc.encode("utf-8")):
        with pytest.raises(m.MddfJsonError, match="DOCTYPE"):
            m.embed_xml(given)


def test_malformed_xml_still_raises_the_parse_error_it_always_did():
    import xml.etree.ElementTree as ET
    with pytest.raises(ET.ParseError):
        m.xml_to_json("<SelfDefinedMetadata")
    with pytest.raises(ET.ParseError):
        m.xml_to_json('<?xml version="1.0"?><SelfDefinedMetadata><x></SelfDefinedMetadata>')


# -- 0.97.0: MovieLabs v9 (specs/mddf-json.md 1.1.0) ---------------------------
# The v9 manifest is cases-v9.json; cases.json and its files did not change.

V9 = json.loads((CORPUS / "cases-v9.json").read_text(encoding="utf-8"))
V9_CASES = {c["id"]: c for c in V9["cases"]}
E = "{http://www.eidr.org/schema}"


def _v9_schema(case):
    c = V9_CASES[case]
    return m.SchemaSet([CORPUS / c["schema"]], label=c["schema"]) if "schema" in c else None


def _root_q(xml, sch):
    (local, body), = m.xml_to_json(xml, schema=sch).items()
    ns = body.get("_xmlns", "") if isinstance(body, dict) else ""
    return f"{{{ns}}}{local}"


def test_spec_version_is_the_documents_and_the_manifests():
    spec = (Path(__file__).resolve().parents[1] / "specs" / "mddf-json.md").read_text(
        encoding="utf-8")
    assert f"**Version:** {m.SPEC_VERSION} " in spec
    assert V9["version"] == m.SPEC_VERSION


@pytest.mark.parametrize("case", sorted(V9_CASES))
def test_v9_corpus(case):
    c = V9_CASES[case]
    xml = (CORPUS / f"{case}.xml").read_bytes()
    sch = _v9_schema(case)
    if "error" in c:
        for prof in ("standalone", "api"):
            with pytest.raises(getattr(m, c["error"]), match="mixed content"):
                m.xml_to_json(xml, schema=sch, profile=prof)
    if "standalone" in c:
        got = m.dumps(m.xml_to_json(xml, schema=sch, strict=True)) + "\n"
        assert got == (CORPUS / c["standalone"]).read_text(encoding="utf-8")
    if "api" in c:
        got = m.dumps(m.xml_to_json(xml, schema=sch, strict=True, profile="api",
                                    embed=c.get("embed", ()))) + "\n"
        assert got == (CORPUS / c["api"]).read_text(encoding="utf-8")
    if "embed_xml" in c:
        assert (m.dumps(m.embed_xml(xml)) + "\n"
                == (CORPUS / c["embed_xml"]).read_text(encoding="utf-8"))


def _round_trips(fwd, rev, first):
    """How many round trips until the JSON stops changing, and whether the
    first one already returned it unchanged."""
    seen, j = [m.dumps(first)], first
    for n in range(1, 8):
        j = fwd(rev(j))
        seen.append(m.dumps(j))
        if seen[-1] == seen[-2]:
            return n, seen[1] == seen[0]
    raise AssertionError("did not settle in 7 round trips")


@pytest.mark.parametrize("case", sorted(k for k, c in V9_CASES.items() if "standalone" in c))
def test_v9_standalone_two_directions_agree(case):
    c, sch = V9_CASES[case], _v9_schema(case)
    xml = (CORPUS / f"{case}.xml").read_bytes()
    first = m.xml_to_json(xml, schema=sch, strict=True)
    n, fixed = _round_trips(lambda x: m.xml_to_json(x, schema=sch, strict=True),
                            lambda j: m.json_to_xml(j, schema=sch), first)
    assert fixed == c.get("standalone_fixed_point", True)


@pytest.mark.parametrize("case", sorted(k for k, c in V9_CASES.items() if "api" in c))
def test_v9_api_profile_two_directions_agree(case):
    """The API profile's reverse needs root= (and namespaces= outside EIDR
    roots), and must restore xsi:type from "_type" by the schema. Reading R-1
    makes a {} that the next translation leaves out, so those cases settle
    after the manifest's round_trips instead of the first."""
    c, sch = V9_CASES[case], _v9_schema(case)
    xml = (CORPUS / f"{case}.xml").read_bytes()
    emb = c.get("embed", ())
    rq = _root_q(xml, sch)
    ns = c.get("reverse", {}).get("namespaces")
    first = m.xml_to_json(xml, schema=sch, strict=True, profile="api", embed=emb)
    n, fixed = _round_trips(
        lambda x: m.xml_to_json(x, schema=sch, strict=True, profile="api", embed=emb),
        lambda j: m.json_to_xml(j, schema=sch, profile="api", root=rq, namespaces=ns,
                                embedded=emb), first)
    assert fixed == c.get("api_fixed_point", True)
    assert n == c.get("round_trips", 1)


def _api_from_standalone(obj, nil_paths, path=(), wild=False):
    """The API profile derived from the standalone form by v9's list of
    differences: declarations dropped, a foreign attribute keyed by its local
    name unless that collides (wildcard content keeps prefixes), an element
    with no content and no attributes (null, unless it is xsi:nil alone) left
    out. A dict whose children all went stays {} (reading R-1)."""
    if not isinstance(obj, dict):
        return obj
    locals_ = [k[1:].split(":")[-1] for k in obj if k.startswith("_")
               and not k.startswith("_xmlns")]
    out = {}
    for k, v in obj.items():
        if k.startswith("_xmlns"):
            continue
        if k.startswith("_"):
            name = k[1:]
            if ":" in name and not wild and locals_.count(name.split(":")[-1]) == 1:
                name = name.split(":")[-1]
            out["_" + name] = v
            continue
        if k == "value":
            out[k] = v
            continue
        cwild = wild or ":" in k
        here = (*path, k.split(":")[-1])
        items = v if isinstance(v, list) else [v]
        kept = [_api_from_standalone(i, nil_paths, here, cwild) for i in items
                if i is not None or here in nil_paths]
        if not kept:
            continue
        out[k] = kept if isinstance(v, list) else kept[0]
    return out


def _nil_paths(xml):
    import xml.etree.ElementTree as ET
    xsi_nil = "{http://www.w3.org/2001/XMLSchema-instance}nil"
    found = set()

    def walk(el, path):
        for c in el:
            here = (*path, c.tag.rsplit("}", 1)[-1])
            if c.get(xsi_nil) in ("true", "1") and len(c.attrib) == 1:
                found.add(here)
            walk(c, here)
    walk(ET.fromstring(xml), ())
    return found


@pytest.mark.parametrize("case", sorted(k for k, c in V9_CASES.items()
                                        if "api" in c and "standalone" in c))
def test_the_two_profiles_agree(case):
    """Cross-path (CLAUDE.md): the API profile must equal the standalone form
    with only v9's listed differences applied. A per-profile test cannot see
    the two disagree on anything else."""
    sch = _v9_schema(case)
    xml = (CORPUS / f"{case}.xml").read_bytes()
    (_, body), = m.xml_to_json(xml, schema=sch, strict=True).items()
    want = _api_from_standalone(body, _nil_paths(xml))
    assert m.xml_to_json(xml, schema=sch, strict=True, profile="api") == want


def test_profile_arguments_are_checked():
    xml = (CORPUS / "registry-edit-full.xml").read_bytes()
    with pytest.raises(m.MddfJsonError, match="profile must be"):
        m.xml_to_json(xml, profile="API")
    with pytest.raises(m.MddfJsonError, match="not both"):
        m.xml_to_json(xml, profile="api", api=True)
    with pytest.raises(m.MddfJsonError, match="collection"):
        m.xml_to_json(xml, profile="api", embed=E + "Digital")
    with pytest.raises(m.MddfJsonError, match="API profile|profile=.api."):
        m.xml_to_json(xml, embed=[E + "Digital"])
    with pytest.raises(m.MddfJsonError, match="root="):
        m.json_to_xml(m.xml_to_json(xml, profile="api"), profile="api")


def test_mixed_content_named_in_embed_travels_as_xml():
    xml = (CORPUS / "mixed-content.xml").read_bytes()
    j = m.xml_to_json(xml, profile="api", embed=[E + "BaseObjectData"])
    s = j["BaseObjectData"]
    assert s.startswith('<BaseObjectData xmlns="http://www.eidr.org/schema">stray text')
    back = m.json_to_xml(j, profile="api", root=E + "SelfDefinedMetadata",
                         embedded=[E + "BaseObjectData"], xml_declaration=False)
    assert s in back


def test_embedded_xml_must_be_the_element_its_key_names():
    j = {"BaseObjectData": '<ID xmlns="http://www.eidr.org/schema">x</ID>'}
    with pytest.raises(m.MddfJsonError, match="is a"):
        m.json_to_xml(j, profile="api", root=E + "SelfDefinedMetadata",
                      embedded=[E + "BaseObjectData"])


def test_embed_xml_decodes_by_the_xml_rules_and_declares_utf8():
    body = "<CoreMetadata>é</CoreMetadata>"
    assert m.embed_xml(body.encode("utf-8-sig")) == {"CoreMetadata": body}   # mark dropped
    decl = '<?xml version="1.0" encoding="UTF-16"?>'
    got = m.embed_xml((decl + body).encode("utf-16"))
    assert got == {"CoreMetadata": decl.replace("UTF-16", "UTF-8") + body}
    same = "<?xml version='1.0' encoding='utf-8'?>" + body
    assert m.embed_xml(same) == {"CoreMetadata": same}      # UTF-8 already: untouched
    with pytest.raises(m.MddfJsonError, match="cannot decode"):
        m.embed_xml(b'<?xml version="1.0" encoding="no-such-codec"?><a/>')


def test_api_reverse_restores_xsi_type_only_where_the_schema_has_no_local_type():
    xml = (CORPUS / "registry-linked-altids.xml").read_bytes()
    j = m.xml_to_json(xml, profile="api")
    back = m.json_to_xml(j, profile="api", root=E + "LinkedAlternateIDs",
                         xml_declaration=False)
    assert 'xsi:type="IMDB"' in back and '<URL type="web">' in back
