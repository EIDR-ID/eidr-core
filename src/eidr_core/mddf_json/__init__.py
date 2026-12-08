"""XML <-> JSON under the MovieLabs MDDF JSON Encoding Best Practice.

One converter for the portfolio (eidr-core 0.70.0). XML_to_JSON's standard
output, python-sdk's codec and python-tools' ``-f json`` each had their own
XML-to-JSON rules, and all three disagreed with the practice and with each
other (eidr-core-ops ``MDDF-JSON-BP-ASSESSMENT-2026-11-11.md``). This module
is the practice, MovieLabs' v1.0 DRAFT 3 of 2026-11-30 ("v9"; 0.97.0, spec
1.1.0, ``SPEC_VERSION``; up to 0.96 Draft 3 with EIDR's redline), in both of
its forms: the standalone document (the default) and the API profile
(``profile="api"``). ``specs/mddf-json.md`` states every rule with its worked
example. Built from python-sdk's ``eidr.codecs`` (its key and
attribute conventions), with cardinality taken per parent type from the
schema instead of from a name list.

* ``xml_to_json`` -- XML text/bytes to a JSON-ready ``dict``.
* ``json_to_xml`` -- the reverse, in schema order.
* ``embed_xml`` -- Section 2: the XML itself as a JSON string value, keyed by
  its root element's name (e.g. ``CoreMetadata``). Signed XML travels this
  way, beside its translation or alone.
* ``eidr_schema`` -- the EIDR 2.7.0 schema set (with EIDR's md 2.8), the
  newest EIDR has published; the registry reports 2.7.1, which is not
  published.
* ``dumps`` -- the canonical byte form (pretty or compact) the conformance
  corpus compares.

Not here: XML_to_JSON's internal records (it renders those to the practice's
shape itself) and the star JSONL, which the operator locked (2026-11-11).
"""
from __future__ import annotations

import codecs
import io
import json
import re
import warnings
import xml.etree.ElementTree as ET
import xml.parsers.expat
from collections.abc import Collection, Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal
from xml.sax.saxutils import escape, quoteattr

from ._schema import ContentModel, SchemaSet, TypeRef

__all__ = [
    "SPEC_VERSION",
    "MddfJsonError",
    "MddfJsonWarning",
    "SchemaSet",
    "SignedXmlError",
    "dumps",
    "eidr_schema",
    "embed_xml",
    "is_signed",
    "json_to_xml",
    "xml_to_json",
]

# The specs/mddf-json.md version this engine implements: 1.1.0 implements
# MovieLabs' MDDF JSON Encoding Best Practice v1.0 DRAFT, Draft 3 ("v9",
# 2026-11-30), standalone form and API profile. A caller that stores the JSON
# records this with it (python-sdk's ask, 2026-12-06): the practice is a
# draft, and when the spec's version moves the output may move with it.
SPEC_VERSION = "1.1.0"

XSI = "http://www.w3.org/2001/XMLSchema-instance"
XML_NS = "http://www.w3.org/XML/1998/namespace"
DSIG = "http://www.w3.org/2000/09/xmldsig#"
VALUE = "value"
_EIDR_NS = "http://www.eidr.org/schema"
_MD_NS = "http://www.movielabs.com/schema/md/v2.8/md"
_PROFILES = ("standalone", "api")
# The XML Schema instance attributes: the one foreign namespace whose
# attribute names the API profile's reverse can restore without being told
# (its URI is fixed by the standard), when the schema says the element has no
# local attribute of that name.
_XSI_ATTRS = frozenset({"type", "nil", "schemaLocation", "noNamespaceSchemaLocation"})
# The practice trims exactly these four (space, tab, CR, LF), not all Unicode
# white space: a no-break space at the edge of a title is content.
_TRIM = " \t\r\n"

_SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"
_EIDR_FILES = ("common.xsd", "api-common.xsd", "api.xsd", "service.xsd", "md-v28-eidr.xsd",
               "doi.xsd", "doiavs.xsd", "iso3166a2.xsd")


class MddfJsonError(ValueError):
    """The input cannot be translated under the practice."""


class SignedXmlError(MddfJsonError):
    """The XML is signed and the caller did not say the signed XML travels with it."""


class MddfJsonWarning(UserWarning):
    """An element the schema does not declare: its cardinality was observed, not known."""


@lru_cache(maxsize=1)
def eidr_schema() -> SchemaSet:
    """EIDR schema 2.7.0 with EIDR's md 2.8 (redefinitions applied), cached.

    The same files python-sdk bundles (``MANIFEST.json`` beside them carries
    their sha256), restricted to the set the registry's API and record XML
    import. The practice: "the most recent published version for the
    namespace" -- EIDR's namespace is unversioned, so this file set IS the
    version, and replacing it changes the output for every caller at once.

    Direction: python-sdk's bundle (``src/eidr/schemas/bundled``) is the
    SOURCE and this set follows it. A schema update lands there first and
    is copied here; ``test_bundled_xsds_match_the_python_sdk_manifest``
    compares the two on a machine with the sibling checkout (CI skips it),
    because the copies otherwise agree by discipline only (FCR CA-18).
    """
    return SchemaSet([_SCHEMA_DIR / "eidr-2.7.0" / f for f in _EIDR_FILES], label="EIDR 2.7.0")


# ---------------------------------------------------------------------------
# Instance tree with prefixes (ElementTree drops them; the practice needs them)
# ---------------------------------------------------------------------------

@dataclass
class _Node:
    qname: str
    attrs: dict[str, str]
    decls: list[tuple[str, str]]          # (prefix, uri) declared ON this element
    scope: dict[str, str]                 # prefix -> uri in scope here
    text: str = ""
    children: list[_Node] = field(default_factory=list)
    # The parsed element, kept for named embedding: re-serializing it needs
    # the exact text and tails, which ``text`` above concatenates.
    el: ET.Element | None = None


class _ScanDone(Exception):
    """The root element started: the prologue held no DOCTYPE."""


def _refuse_doctype(data: bytes, encoding: str | None) -> None:
    """Raise MddfJsonError when the document has a DOCTYPE (python-sdk's
    finding, eidr-core 0.97.0).

    ElementTree's parser accepts a DOCTYPE and expands the internal entities
    it declares, so caller XML could carry an entity-expansion bomb ("billion
    laughs") or, through an external entity, content the caller never saw.
    No MDDF or EIDR document needs a DOCTYPE (both are schema-validated), so
    one is refused outright, as python-sdk's ``parse_untrusted`` refuses it.

    A separate expat pass over the prologue only, stdlib on purpose so the
    module stays vendorable: the C ElementTree parser exposes no expat
    handlers, and a DOCTYPE can only come before the root element, so the
    scan stops as soon as the root starts. A malformed prologue is left to
    the real parse, which raises the same ``ET.ParseError`` it always has.
    """
    p = xml.parsers.expat.ParserCreate(encoding=encoding)

    def _doctype(name: str, *_: Any) -> None:
        raise MddfJsonError(f"the XML has a DOCTYPE ({name!r}); a DOCTYPE or entity "
                            "declaration is refused (no MDDF or EIDR document uses one)")

    def _entity(name: str, *_: Any) -> None:
        raise MddfJsonError(f"the XML declares an entity ({name!r}); a DOCTYPE or entity "
                            "declaration is refused (no MDDF or EIDR document uses one)")

    def _root(*_: Any) -> None:
        raise _ScanDone

    p.StartDoctypeDeclHandler = _doctype
    p.EntityDeclHandler = _entity
    p.StartElementHandler = _root
    try:
        p.Parse(data, True)
    except (_ScanDone, xml.parsers.expat.ExpatError):
        return


def _iterparse(xml: str | bytes) -> Iterator[tuple[str, Any]]:
    """``ET.iterparse`` (start-ns, start and end events) over a document
    given as text or bytes: THE one place a document is decoded. _parse
    reads through it, and embed_xml's root-name parse goes through _parse,
    so the two cannot read a document differently.

    A str was already decoded by the caller, so its XML declaration no
    longer describes anything: its UTF-8 encoding is parsed as UTF-8 whatever
    the declaration says. Honouring a declared ISO-8859-1 turned "é" into
    "Ã©" with no error, and a declared UTF-16 was refused (FCR CR-05). Bytes
    keep the declaration's meaning, as XML defines.

    A DOCTYPE is refused here, before ElementTree sees the bytes
    (_refuse_doctype), so every parse in the module is covered: xml_to_json,
    is_signed and embed_xml all read through this function.
    """
    if isinstance(xml, str):
        data = xml.encode("utf-8")
        _refuse_doctype(data, "utf-8")
        return ET.iterparse(io.BytesIO(data),
                            events=("start-ns", "start", "end"),
                            parser=ET.XMLParser(encoding="utf-8"))
    _refuse_doctype(xml, None)
    return ET.iterparse(io.BytesIO(xml), events=("start-ns", "start", "end"))


def _parse(xml: str | bytes) -> _Node:
    stack: list[_Node] = []
    pending: list[tuple[str, str]] = []
    root: _Node | None = None
    elems: list[ET.Element] = []
    for event, item in _iterparse(xml):
        if event == "start-ns":
            pending.append(item)
        elif event == "start":
            el: ET.Element = item
            scope = dict(stack[-1].scope) if stack else {"xml": XML_NS}
            for p, uri in pending:
                scope[p] = uri
            node = _Node(el.tag, dict(el.attrib), pending, scope, el=el)
            pending = []
            if stack:
                stack[-1].children.append(node)
            else:
                root = node
            stack.append(node)
            elems.append(el)
        else:
            el = elems.pop()
            node = stack.pop()
            # Text is the element's own text plus every child's tail: mixed
            # content keeps its characters even though the practice has no
            # place for their positions.
            node.text = (el.text or "") + "".join(c.tail or "" for c in el)
            # No el.clear(): it would reset the children's tails, which the
            # parent's text still needs. Registry documents are small.
    assert root is not None
    return root


def _split(qname: str) -> tuple[str, str]:
    if qname.startswith("{"):
        ns, local = qname[1:].split("}", 1)
        return ns, local
    return "", qname


def _prefix_for(node: _Node, ns: str) -> str | None:
    # The nearest declaration wins; with two prefixes bound to one namespace
    # the later one is the one in scope here.
    found = None
    for p, uri in node.scope.items():
        if uri == ns:
            found = p
    return found


def _prefixed(node: _Node, qname: str) -> str:
    ns, local = _split(qname)
    if not ns:
        return local
    p = _prefix_for(node, ns)
    if p is None:
        raise MddfJsonError(f"no prefix in scope for namespace {ns!r}")
    return f"{p}:{local}" if p else local


def _trim(s: str | None) -> str | None:
    if s is None:
        return None
    t = s.strip(_TRIM)
    return t if t else None


def is_signed(xml: str | bytes) -> bool:
    """True when the XML carries an XML Signature (``ds:Signature``) anywhere."""
    return any(n == f"{{{DSIG}}}Signature" for n in _iter_qnames(_parse(xml)))


def _iter_qnames(node: _Node) -> Iterator[str]:
    yield node.qname
    for c in node.children:
        yield from _iter_qnames(c)


_VERSION_IN_NS = re.compile(r"/v(\d+(?:\.\d+)+)(?:/|$)")
_VERSION_IN_LOC = re.compile(r"v?(\d+(?:[._]\d+)+)\.xsd$")


def _check_schema_location(root: _Node) -> None:
    """Practice 3.1 (EIDR redline E6): a version may be named by a versioned
    namespace or by xsi:schemaLocation; if both name one and they disagree, the
    XML is in error."""
    loc = root.attrs.get(f"{{{XSI}}}schemaLocation")
    if not loc:
        return
    parts = loc.split()
    for ns, where in zip(parts[0::2], parts[1::2], strict=False):
        a, b = _VERSION_IN_NS.search(ns), _VERSION_IN_LOC.search(where)
        if a and b and a.group(1) != b.group(1).replace("_", "."):
            raise MddfJsonError(
                f"xsi:schemaLocation names {where!r} (version {b.group(1)}) for namespace {ns!r} "
                f"(version {a.group(1)}); the two must agree")


# ---------------------------------------------------------------------------
# XML -> JSON
# ---------------------------------------------------------------------------

def xml_to_json(xml: str | bytes, *, schema: SchemaSet | None = None,
                profile: Literal["standalone", "api"] = "standalone", embed: Collection[str] = (),
                api: bool = False, omit_namespaces: bool = False, allow_signed: bool = False,
                strict: bool = False) -> dict[str, Any]:
    """Translate one XML document to the practice's JSON (a ``dict``).

    ``profile="standalone"`` (the default, and the output of every release
    before 0.97.0): the root element is kept as the one top-level key and the
    namespace declarations stay where the XML has them. ``profile="api"``:
    v9's API profile -- the root is removed and its attributes kept in the
    top-level object, no namespace declaration anywhere, an attribute in
    another namespace keyed by its local name (``"_type"``,
    ``"_schemaLocation"``; the prefix stays only where two attributes of one
    element would share a key), and an element with no content and no
    attributes left out. ``embed`` (API profile only) names elements, in
    ``"{namespace}Local"`` form, that are written as XML strings instead of
    translated; v9 grants named embedding to the API profile alone.

    Both profiles translate content a schema wildcard admits without the
    schema (prefixed keys at every depth, an array only where an element
    repeats in its parent) and refuse mixed content with an
    :class:`MddfJsonError` that says to embed it.

    ``api=True`` is the pre-v9 "API mode" (root removed, declarations and
    prefixes kept, empty elements null; ``omit_namespaces=True`` drops the
    root's declarations). It still writes exactly what it wrote before
    0.97.0, wildcard and mixed content included, and warns
    ``DeprecationWarning``: use ``profile="api"``. It goes in the release
    after next (planned 0.99.0). It is not redefined as the v9 profile
    because a public parameter whose output silently changes is a change a
    consumer cannot see coming.

    Signed XML raises :class:`SignedXmlError` unless ``allow_signed=True``:
    the translation does not carry the signature, so the caller must deliver
    the signed XML with it (``embed_xml`` or a separate document) and says so
    by passing the flag.

    An element the schema does not allow where it occurs is keyed by its local
    name with its cardinality observed (repeated siblings -> array) and an
    :class:`MddfJsonWarning`; ``strict=True`` raises instead. Lenient is the
    default because the registry can serve a schema version newer than the
    newest one published.
    """
    names = _profile_args(profile, embed, api=api)
    if names and profile != "api":
        # v9 grants named embedding only to the API profile ("The API's
        # documentation may name elements that are embedded as XML strings").
        raise MddfJsonError("embed= is the API profile's named embedding: pass "
                            "profile=\"api\", or embed the whole document with embed_xml")
    if api or omit_namespaces:
        warnings.warn("xml_to_json(api=True / omit_namespaces=True) is the pre-v9 API mode, "
                      "deprecated in eidr-core 0.97.0 and removed in the release after next "
                      "(planned 0.99.0); use profile=\"api\", MovieLabs v9's API profile",
                      DeprecationWarning, stacklevel=2)
    sch = schema or eidr_schema()
    root = _parse(xml)
    if not allow_signed and any(q == f"{{{DSIG}}}Signature" for q in _iter_qnames(root)):
        raise SignedXmlError("signed XML: translate with allow_signed=True and deliver the "
                             "signed XML with the JSON (embed_xml, or a separate document)")
    _check_schema_location(root)
    if root.qname in names:
        raise MddfJsonError("the root element cannot be named in embed=; embed the whole "
                            "document with embed_xml")
    if sch.has_element(root.qname):
        rtype = sch.element_type(root.qname)
    else:
        where = sch.label or "the schema"
        _unknown(f"root element {root.qname} is not declared in {where}", strict=strict)
        rtype = None
    known = sch.has_element(root.qname)
    v9_api = profile == "api"
    fwd = _Forward(sch, strict=strict, v9=not api, api_profile=v9_api, embed=names)
    body = fwd.element(root, rtype, known=known, omit_decls=v9_api or (api and omit_namespaces))
    if api or v9_api:
        if body is None or body is _LEFT_OUT:
            return {}
        if not isinstance(body, dict):
            return {VALUE: body}
        return body
    return {_split(root.qname)[1]: body}


def _profile_args(profile: str, names: Collection[str], *, api: bool) -> frozenset[str]:
    """Validate ``profile`` and the embed/embedded names; return the names.

    A single string is refused rather than read as a collection of its
    characters, which would silently embed nothing."""
    if profile not in _PROFILES:
        raise MddfJsonError(f"profile must be one of {_PROFILES}, not {profile!r}")
    if api and profile == "api":
        raise MddfJsonError("pass profile=\"api\" or the deprecated api=True, not both: they "
                            "are different forms")
    if isinstance(names, str):
        raise MddfJsonError("embed/embedded take a collection of \"{namespace}Local\" names, "
                            "not one string")
    out = frozenset(names)
    for n in out:
        if not (isinstance(n, str) and n.startswith("{") and "}" in n):
            raise MddfJsonError(f"{n!r} is not a \"{{namespace}}Local\" element name")
    return out


def _unknown(msg: str, *, strict: bool) -> None:
    if strict:
        raise MddfJsonError(msg)
    warnings.warn(msg, MddfJsonWarning, stacklevel=3)


def _is_nil(node: _Node) -> bool:
    v = node.attrs.get(f"{{{XSI}}}nil")
    return v is not None and v.strip(_TRIM) in ("true", "1")


class _LeftOut:
    """The API profile's "left out": distinct from None, which is null."""


_LEFT_OUT = _LeftOut()


class _Forward:
    """One XML -> JSON translation's settings, so the recursion carries them
    by name. ``v9`` False is the deprecated ``api=True`` mode, which keeps the
    pre-v9 wildcard and mixed-content behaviour so its output does not move;
    ``api_profile`` is v9's API profile."""

    def __init__(self, sch: SchemaSet, *, strict: bool, v9: bool, api_profile: bool,
                 embed: frozenset[str]):
        self.sch = sch
        self.strict = strict
        self.v9 = v9
        self.api = api_profile
        self.embed = embed

    def attributes(self, node: _Node, *, omit_decls: bool, wild: bool
                   ) -> tuple[dict[str, Any], dict[str, str]]:
        """The element's attribute keys and values, and qname -> key.

        API profile, outside wildcard content: an attribute in another
        namespace is keyed by its local name, unless another attribute of
        the element has the same local name (v9: "If that would give two
        keys on the same object the same name, the prefix is kept"). Inside
        wildcard content every prefix stays (v9: prefixed keys for wildcard
        content are resolved through the API's documentation)."""
        out: dict[str, Any] = {}
        keys: dict[str, str] = {}
        if not omit_decls:
            for p, uri in node.decls:
                out["_xmlns:" + p if p else "_xmlns"] = uri
        shared: set[str] = set()
        if self.api and not wild:
            seen: set[str] = set()
            for q in node.attrs:
                local = _split(q)[1]
                (shared if local in seen else seen).add(local)
        for q, v in node.attrs.items():
            ns, local = _split(q)
            if ns and not (self.api and not wild and local not in shared):
                key = "_" + _prefixed(node, q)
            else:
                key = "_" + local
            keys[q] = key
            out[key] = _trim(v)
        return out, keys

    def element(self, node: _Node, typ: TypeRef, *, known: bool, wild: bool = False,
                omit_decls: bool = False) -> Any:
        # known and wild travel together through every recursion; keyword-only
        # so a positional swap cannot silently change which elements warn and
        # which raise (FCR CM-17).
        # xsi:type names the type that governs this element's content (EIDR's
        # AlternateID); it is also kept as an attribute ("_xsi:type").
        sch = self.sch
        xt = node.attrs.get(f"{{{XSI}}}type")
        if xt:
            p, _, local = xt.strip(_TRIM).rpartition(":")
            q = "{{{}}}{}".format(node.scope.get(p, ""), local)
            if sch.has_type(q):
                typ = q
        attrs, keys = self.attributes(node, omit_decls=omit_decls, wild=wild)
        if _is_nil(node) and set(attrs) == {keys[f"{{{XSI}}}nil"]}:
            # Reading R-2: in the API profile xsi:nil is still an attribute,
            # so "no content and no attributes" does not apply: null.
            return None
        model = sch.content(typ) if known else ContentModel()
        text = _trim(node.text)
        if not node.children:
            if not attrs:
                if text is None and self.api:
                    return _LEFT_OUT
                return text
            # Simple content with attributes: the text under "value", then the
            # attributes (the practice's example order). Content that is empty
            # after trimming is no content: the object carries only attributes.
            return {VALUE: text, **attrs} if text is not None else attrs
        if text is not None and self.v9:
            # v9: "XML that contains mixed content should be embedded ...
            # rather than translated." Keeping the text under "value" lost
            # its position among the children (spec 1.0.1, Known limits).
            how = ("name it in embed= (profile=\"api\")" if self.api
                   else "embed the document with embed_xml, or use profile=\"api\" with embed=")
            raise MddfJsonError(f"{_split(node.qname)[1]!r} has mixed content (text between "
                                f"its child elements), which the practice does not translate: "
                                f"{how}")
        out: dict[str, Any] = dict(attrs)
        if text is not None:
            out[VALUE] = text
        groups: dict[str, list[_Node]] = {}
        for c in node.children:
            groups.setdefault(c.qname, []).append(c)
        used_keys: dict[str, str] = {}
        for q, nodes in groups.items():
            ns, local = _split(q)
            child = None if wild else model.children.get(q)
            cwild = wild
            if q in self.embed:
                key = local
                multi = child.max > 1 if child is not None else len(nodes) > 1
                self._claim(used_keys, key, q, node)
                vals: list[Any] = [_serialize_embedded(n) for n in nodes]
                out[key] = vals if multi or len(vals) > 1 else vals[0]
                continue
            if wild and self.v9:
                # Practice 3.1: wildcard content is translated without the
                # schema: prefixes kept, an array only where it repeats.
                key, multi, ctype, cknown = _prefixed(nodes[0], q), len(nodes) > 1, None, False
            elif child is not None:
                key, multi, ctype, cknown = local, child.max > 1, child.type, True
            else:
                wc = next((w for w in model.wildcards if w.admits(ns)), None)
                if wc is not None and self.v9:
                    key, multi, ctype, cknown = (_prefixed(nodes[0], q), len(nodes) > 1,
                                                 None, False)
                    cwild = True
                elif wc is not None:
                    # Pre-v9 (api=True only): the wildcard's maxOccurs and, for
                    # a globally declared element, its schema type.
                    key = _prefixed(nodes[0], q)
                    multi = wc.max > 1
                    cknown = sch.has_element(q)
                    ctype = sch.element_type(q) if cknown else None
                else:
                    if known and not model.simple:
                        _unknown(f"{local!r} is not allowed in {_split(node.qname)[1]!r} "
                                 f"by {sch.label or 'the schema'}; cardinality observed",
                                 strict=self.strict)
                    key, multi, ctype, cknown = local, len(nodes) > 1, None, False
            self._claim(used_keys, key, q, node)
            if not multi and len(nodes) > 1 and (self.strict or cknown):
                raise MddfJsonError(f"{local!r} occurs {len(nodes)} times in "
                                    f"{_split(node.qname)[1]!r}; the schema allows one")
            # The pre-v9 mode drops only the ROOT's declarations
            # (omit_namespaces); the API profile drops every one.
            vals = [self.element(n, ctype, known=cknown, wild=cwild, omit_decls=self.api)
                    for n in nodes]
            if self.api:
                vals = [v for v in vals if v is not _LEFT_OUT]
                if not vals:
                    continue
            out[key] = vals if multi or len(vals) > 1 else vals[0]
        # Reading R-1: a parent whose children were all left out had element
        # content in the XML, so it is not "an element with no content": {}.
        return out

    @staticmethod
    def _claim(used: dict[str, str], key: str, q: str, parent: _Node) -> None:
        if key in used:
            raise MddfJsonError(f"two child elements of {_split(parent.qname)[1]!r} share the "
                                f"key {key!r} ({used[key]} and {q})")
        used[key] = q


def _serialize_embedded(node: _Node) -> str:
    """A named element as one XML string (v9 named embedding).

    Re-serialized from the parse, text and white space kept, with the
    namespace declarations it uses on its start tag and no XML declaration.
    Not byte-identical to the source (attribute quoting and the empty-element
    form may differ); content-identical, and a fixed point of this function.
    """
    used: list[tuple[str, str]] = []

    def collect(n: _Node) -> None:
        for q in (n.qname, *n.attrs):
            ns = _split(q)[0]
            if ns and ns != XML_NS:
                p = _prefix_for(n, ns)
                if p is not None and (p, ns) not in used:
                    used.append((p, ns))
        for c in n.children:
            collect(c)

    collect(node)
    top: list[tuple[str, str]] = list(node.decls)
    for p, ns in sorted(used):
        if node.scope.get(p) == ns and (p, ns) not in top:
            top.append((p, ns))
    out: list[str] = []
    _write_node(out, node, top, {"xml": XML_NS})
    return "".join(out)


def _write_node(out: list[str], node: _Node, decls: list[tuple[str, str]],
                in_effect: dict[str, str]) -> None:
    el = node.el
    if el is None:      # every parsed node has its element; a guard for mypy
        raise MddfJsonError("internal: node without its element")
    scope = dict(in_effect)
    parts = [f"<{_prefixed(node, node.qname)}"]
    for p, uri in decls:
        if scope.get(p) == uri:
            continue
        scope[p] = uri
        parts.append(f" xmlns:{p}={quoteattr(uri)}" if p else f" xmlns={quoteattr(uri)}")
    for q, v in el.attrib.items():
        parts.append(f" {_prefixed(node, q) if _split(q)[0] else q}={quoteattr(v)}")
    if not node.children and not el.text:
        out.append("".join(parts) + "/>")
        return
    out.append("".join(parts) + ">")
    out.append(escape(el.text or ""))
    for child, cel in zip(node.children, el, strict=True):
        _write_node(out, child, list(child.decls), scope)
        out.append(escape(cel.tail or ""))
    out.append(f"</{_prefixed(node, node.qname)}>")


# ---------------------------------------------------------------------------
# JSON -> XML
# ---------------------------------------------------------------------------

def json_to_xml(obj: dict[str, Any], *, schema: SchemaSet | None = None,
                profile: Literal["standalone", "api"] = "standalone", root: str | None = None,
                namespaces: dict[str, str] | None = None, embedded: Collection[str] = (),
                xml_declaration: bool = True) -> str:
    """Translate the practice's JSON back to XML.

    Children are written in schema order (the JSON keeps sibling order only
    within one name). A null element becomes ``<X/>`` and a null attribute
    ``x=""`` (operator, 2026-11-11): the reverse reproduces content, not form.

    ``profile="standalone"`` (the default): one top-level key, the root's
    local name; declarations come from the ``_xmlns`` keys. Pre-v9 API JSON
    (``xml_to_json(api=True)``) has no root key: pass ``root``
    (``"{namespace}Local"``) and, if its declarations were omitted,
    ``namespaces`` (prefix -> URI).

    ``profile="api"`` reads what ``xml_to_json(profile="api")`` wrote, which
    v9 says cannot be translated back without the API's documentation; these
    parameters are that documentation. ``root`` is required. ``namespaces``
    defaults to EIDR's default namespace plus ``md`` for a root in the EIDR
    namespace, else the root's own namespace as the default; a prefixed
    (wildcard) key needs its prefix there. An unprefixed attribute key named
    ``type``, ``nil``, ``schemaLocation`` or ``noNamespaceSchemaLocation``,
    on an element the schema knows (not in wildcard content, whose keys keep
    their prefixes) whose type does not declare it, is written in the
    XML Schema instance namespace (``"_type"`` -> ``xsi:type``), the one
    namespace whose attribute names the profile drops and the standard fixes.

    ``embedded`` names (``"{namespace}Local"``) elements whose JSON value is
    an XML string (v9 named embedding): the string is checked to parse, with
    the same DOCTYPE refusal as every parse here, to be that element, and is
    written in place, its XML declaration (if any) dropped.

    A null element is ``<X/>`` in standalone JSON and ``<X xsi:nil="true"/>``
    in the API profile, where an empty element was left out and a null can
    only have been ``xsi:nil`` (reading R-2). A ``{}`` (reading R-1) comes
    back as ``<X/>``, which the next translation leaves out: such JSON is a
    fixed point from the second round trip, not the first.
    """
    names = _profile_args(profile, embedded, api=False)
    sch = schema or eidr_schema()
    v9_api = profile == "api"
    if v9_api and root is None:
        raise MddfJsonError("profile=\"api\" JSON has no root key: pass root=\"{namespace}Local\"")
    if root is None:
        if len(obj) != 1:
            raise MddfJsonError("standalone JSON has exactly one top-level key; "
                                "pass root= for API JSON")
        (local, body), = obj.items()
        decls = body if isinstance(body, dict) else {}
        ns = _root_namespace(sch, local, decls, namespaces)
        rq = f"{{{ns}}}{local}"
    else:
        rq, body = root, obj
    if v9_api and namespaces is None:
        rns = _split(rq)[0]
        namespaces = ({"": rns, "md": _MD_NS} if rns == _EIDR_NS
                      else ({"": rns} if rns else {}))
    scope = {"xml": XML_NS}
    extra = dict(namespaces or {})
    out: list[str] = ['<?xml version="1.0" encoding="UTF-8"?>'] if xml_declaration else []
    rev = _Reverse(sch, api_profile=v9_api, embedded=names)
    rev.write(out, rq, body, sch.element_type(rq) if sch.has_element(rq) else None, scope,
              extra, known=sch.has_element(rq), top=True)
    return "".join(out)


def _root_namespace(sch: SchemaSet, local: str, body: dict[str, Any],
                    given: dict[str, str] | None) -> str:
    candidates = [q for q in sch.elements if _split(q)[1] == local]
    default = body.get("_xmlns") or (given or {}).get("")
    if default and f"{{{default}}}{local}" in sch.elements:
        return default
    if len(candidates) == 1:
        return _split(candidates[0])[0]
    if default:
        return default
    raise MddfJsonError(f"cannot tell which namespace root {local!r} is in; pass root=")


class _Reverse:
    """One JSON -> XML translation's settings (see _Forward)."""

    def __init__(self, sch: SchemaSet, *, api_profile: bool, embedded: frozenset[str]):
        self.sch = sch
        self.api = api_profile
        self.embedded = embedded

    def write(self, out: list[str], qname: str, value: Any, typ: TypeRef,
              scope: dict[str, str], extra: dict[str, str], *, known: bool,
              wild: bool = False, top: bool = False) -> None:
        sch = self.sch
        scope = dict(scope)
        decls: list[tuple[str, str]] = []
        attrs: list[tuple[str, str]] = []
        children: list[tuple[str, Any]] = []
        text: str | None = None
        local_attrs = sch.attribute_names(typ) if (self.api and known) else frozenset()
        if isinstance(value, dict):
            for k, v in value.items():
                if k == "_xmlns" or k.startswith("_xmlns:"):
                    p = k[7:] if k.startswith("_xmlns:") else ""
                    scope[p] = "" if v is None else str(v)
                    decls.append((p, scope[p]))
                elif k.startswith("_"):
                    name = k[1:]
                    if (self.api and known and not wild and ":" not in name
                            and name in _XSI_ATTRS and name not in local_attrs):
                        # The API profile dropped the xsi prefix (v9: "keyed
                        # without its prefix"); the schema says it is not a
                        # local attribute, so the standard's namespace it is.
                        name = "xsi:" + name
                    attrs.append((name, "" if v is None else _scalar(v)))
                elif k == VALUE:
                    text = None if v is None else _scalar(v)
                else:
                    children.append((k, v))
        elif value is not None:
            text = _scalar(value)
        elif self.api and not top:
            # In the API profile an empty element was left out, so a null can
            # only be xsi:nil alone (reading R-2); writing <X/> would make the
            # next translation leave it out instead of returning the null.
            attrs.append(("xsi:nil", "true"))
        # A namespace the JSON needs but never declared (API JSON with its
        # declarations omitted): declare it on the root from namespaces=, else
        # from the schema's conventional prefix.
        ns, local = _split(qname)
        if top:
            for p, uri in extra.items():
                if scope.get(p) != uri:
                    scope[p] = uri
                    decls.append((p, uri))
        tag = _qname_text(ns, local, scope, decls, sch)
        for q in [a for a, _ in attrs if ":" in a]:
            p = q.split(":", 1)[0]
            if p not in scope:
                # Only xsi can be supplied unasked: its URI is fixed by the
                # standard, and Draft-2-era JSON often lacked the declaration.
                if p != "xsi":
                    raise MddfJsonError(f"attribute prefix {p!r} is not declared")
                scope[p] = XSI
                decls.append((p, XSI))
        model = sch.content(_xsi_type(attrs, scope, sch) or typ) if known else ContentModel()
        parts = [f"<{tag}"]
        for p, uri in decls:
            parts.append(f" xmlns:{p}={quoteattr(uri)}" if p else f" xmlns={quoteattr(uri)}")
        for name, v in attrs:
            parts.append(f" {name}={quoteattr(v)}")
        ordered = _schema_order(children, model, ns, scope, wild=wild)
        if text is None and not ordered:
            parts.append("/>")
            out.append("".join(parts))
            return
        parts.append(">")
        out.append("".join(parts))
        if text is not None:
            out.append(escape(text))
        for cq, cval, ctype, cknown, cwild in ordered:
            for item in (cval if isinstance(cval, list) else [cval]):
                if cq in self.embedded and isinstance(item, str):
                    out.append(_embedded_text(item, cq))
                else:
                    self.write(out, cq, item, ctype, scope, {}, known=cknown, wild=cwild)
        out.append(f"</{tag}>")


_XML_DECL = re.compile(r"^\ufeff?<\?xml\b[^>]*\?>")


def _embedded_text(xml: str, qname: str) -> str:
    """An embedded element's XML string, checked and ready to write in place.

    Parsed first (the module's one reader, so a DOCTYPE is refused here too)
    to be sure it is well formed, self-contained (its prefixes declared in
    it) and the element its key names; its XML declaration is dropped, since
    one cannot appear inside a document."""
    got = _parse(xml).qname
    if got != qname:
        raise MddfJsonError(f"the embedded XML for {qname} is a {got} element")
    return _XML_DECL.sub("", xml, count=1)


def _scalar(v: Any) -> str:
    # Draft-2-era JSON carried numbers and booleans; XML wants their text.
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def _xsi_type(attrs: list[tuple[str, str]], scope: dict[str, str], sch: SchemaSet) -> str | None:
    for name, v in attrs:
        if name.endswith(":type") and scope.get(name.split(":", 1)[0]) == XSI:
            p, _, local = v.rpartition(":")
            q = "{{{}}}{}".format(scope.get(p, ""), local)
            if sch.has_type(q):
                return q
    return None


def _qname_text(ns: str, local: str, scope: dict[str, str], decls: list[tuple[str, str]],
                sch: SchemaSet) -> str:
    if not ns:
        return local
    for p, uri in reversed(list(scope.items())):
        if uri == ns:
            return f"{p}:{local}" if p else local
    p = sch.prefixes.get(ns) or "ns"
    while p in scope:
        p += "x"
    scope[p] = ns
    decls.append((p, ns))
    return f"{p}:{local}"


def _schema_order(children: list[tuple[str, Any]], model: ContentModel, parent_ns: str,
                  scope: dict[str, str], *, wild: bool = False
                  ) -> list[tuple[str, Any, TypeRef, bool, bool]]:
    """Children in schema order, each with its type, whether the schema knows
    it, and whether it is wildcard content (a prefixed key the content model
    does not declare, and everything below one), which the API profile
    leaves prefixed."""
    placed: list[tuple[float, int, str, Any, TypeRef, bool, bool]] = []
    for i, (key, val) in enumerate(children):
        if ":" in key:
            p, local = key.split(":", 1)
            if p not in scope:
                raise MddfJsonError(f"key {key!r}: prefix {p!r} is not declared")
            q = f"{{{scope[p]}}}{local}"
            hit = None if wild else model.children.get(q)
            pos = hit.position if hit else min((w.position for w in model.wildcards), default=10**6)
            placed.append((pos, i, q, val, hit.type if hit else None, hit is not None,
                           hit is None))
            continue
        hits = [] if wild else model.by_local(key)
        if len(hits) > 1:
            raise MddfJsonError(f"key {key!r} matches {len(hits)} elements in the schema")
        if hits:
            placed.append((hits[0].position, i, hits[0].qname, val, hits[0].type, True, False))
        else:
            # Unknown to the schema: the parent's namespace (an unprefixed key
            # is an element the schema would have declared), after the known.
            placed.append((10**6, i, f"{{{parent_ns}}}{key}", val, None, False, wild))
    placed.sort(key=lambda t: (t[0], t[1]))
    return [(q, v, t, k, w) for _, _, q, v, t, k, w in placed]


# ---------------------------------------------------------------------------
# Embedding (Section 2) and the canonical byte form
# ---------------------------------------------------------------------------

def embed_xml(xml: str | bytes, name: str | None = None) -> dict[str, str]:
    """Section 2: ``{"<RootElement>": "<the XML as text>"}``.

    The practice recommends the element's own name as the key (EIDR chose it,
    2026-11-11: ``CoreMetadata`` for a MEC CoreMetadata). The text is kept
    exactly, white space included: that is what keeps a signature verifiable.
    JSON escaping (quotes, backslashes, control characters) is the
    serializer's job, as ``json.dumps`` does it.

    v9: "Embedded XML must be encoded in UTF-8 [JSON]; its XML declaration,
    if present, must declare UTF-8." Bytes are decoded by the XML's own rules
    (a byte-order mark, else the declaration's encoding, else UTF-8; the mark
    itself is not text and is dropped), and a declaration naming another
    encoding is rewritten to ``encoding="UTF-8"`` (reading R-3, 0.97.0).
    Nothing else changes, and XML Signature canonicalization does not cover
    the declaration, so a signature still verifies. A ``str`` was decoded by
    the caller; only its declaration is rewritten.
    """
    text = _decode_xml(xml) if isinstance(xml, bytes) else xml
    text = _declare_utf8(text)
    if name is None:
        name = _split(_parse(text).qname)[1]
    return {name: text}


_BOMS = ((codecs.BOM_UTF8, "utf-8-sig"), (codecs.BOM_UTF32_LE, "utf-32"),
         (codecs.BOM_UTF32_BE, "utf-32"), (codecs.BOM_UTF16_LE, "utf-16"),
         (codecs.BOM_UTF16_BE, "utf-16"))
_DECL_ENCODING = re.compile(r"^(\ufeff?<\?xml\b[^>]*?\bencoding\s*=\s*)([\"'])([^\"']*)\2")


def _decode_xml(data: bytes) -> str:
    # UTF-32 marks are tested before UTF-16's, whose LE mark is their prefix.
    for bom, codec in _BOMS:
        if data.startswith(bom):
            enc = codec
            break
    else:
        m = _DECL_ENCODING.match(data[:256].decode("latin-1"))
        enc = m.group(3) if m else "utf-8"
    try:
        return data.decode(enc)
    except (LookupError, UnicodeDecodeError) as exc:
        raise MddfJsonError(f"cannot decode the XML as {enc!r}: {exc}") from exc


def _declare_utf8(text: str) -> str:
    m = _DECL_ENCODING.match(text)
    if m is None or m.group(3).strip().lower().replace("_", "-") in ("utf-8", "utf8"):
        return text
    return text[:m.start(3)] + "UTF-8" + text[m.end(3):]


def dumps(obj: Any, *, pretty: bool = True) -> str:
    """The byte form the conformance corpus compares: UTF-8 characters kept
    (``ensure_ascii=False``), two-space indent when pretty, no spaces when
    compact, key order as built."""
    if pretty:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
