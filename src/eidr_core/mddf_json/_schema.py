"""The part of an XML Schema the MDDF JSON practice needs: which child
elements a type allows, how many times, of which type, and in which order.

The practice decides arrays by the schema, not by the instance: "Cardinality is
determined by the element's definition in the schema, not by the number of
instances in the XML." That definition is per PARENT TYPE. python-sdk's codec
harvested one name-based set across every bundled XSD, so a name that repeats
anywhere repeated everywhere (`Parent`, `md:DisplayName`): wrong for the types
where it is single. This model answers per type instead.

Deliberately small. It reads complexType / sequence / choice / all / group /
element / any, complexContent extension and restriction, and simpleContent; it
reads attribute NAMES only (``attribute_names``, 0.97.0, for the API profile's
reverse) and no attribute types (the instance supplies values), facets other than
xs:enumeration (``SchemaSet.enumeration``, 0.94.0), identity constraints
and xs:redefine (the EIDR set ships md-v28-eidr.xsd, in which EIDR's
redefinitions are already applied, so nothing here needs redefine). Stdlib
ElementTree only, so the module stays vendorable.
"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Union

XS = "http://www.w3.org/2001/XMLSchema"
_XS = f"{{{XS}}}"

# A type reference: a named type's QName ("{ns}local"), or an anonymous
# complexType node, or None for a simple/unknown type (no element children).
TypeRef = Union[str, ET.Element, None]  # noqa: UP007 (runtime alias; 3.10 floor)


@dataclass
class Child:
    """One child element a content model allows."""

    qname: str               # "{namespace}local"
    max: float               # effective maxOccurs: own x every enclosing compositor
    type: TypeRef
    position: int            # first position in the content model (JSON->XML order)


@dataclass
class Wildcard:
    """An xs:any: which namespaces it admits, and how often."""

    namespaces: str          # the xs:any/@namespace value ("##other", "##any", a list)
    target: str              # the declaring schema's targetNamespace (for ##other/##local)
    max: float
    position: int

    def admits(self, ns: str) -> bool:
        spec = self.namespaces.split()
        if not spec or "##any" in spec:
            return True
        if spec == ["##other"]:
            return ns not in ("", self.target)
        allowed = {self.target if s == "##targetNamespace" else "" if s == "##local" else s
                   for s in spec}
        return ns in allowed


@dataclass
class ContentModel:
    children: dict[str, Child] = field(default_factory=dict)
    wildcards: list[Wildcard] = field(default_factory=list)
    simple: bool = False     # simpleContent or a simple type: text, no element children

    def by_local(self, local: str) -> list[Child]:
        return [c for c in self.children.values() if c.qname.rsplit("}", 1)[-1] == local]


def _max(node: ET.Element) -> float:
    v = node.get("maxOccurs", "1")
    return math.inf if v == "unbounded" else float(int(v))


@dataclass
class _Doc:
    target: str
    prefixes: dict[str, str]          # prefix -> namespace URI, as declared in the XSD
    qualified: bool                   # elementFormDefault="qualified"


class SchemaSet:
    """Global element and type definitions from a set of XSD files.

    Every file is loaded regardless of include/import (their schemaLocation is
    not followed), so the set is exactly the files given: which schema version
    governs is the caller's choice, made by choosing the files.
    """

    def __init__(self, files: Iterable[str | Path], *, label: str = ""):
        self.label = label
        self.elements: dict[str, tuple[ET.Element, _Doc]] = {}
        self.types: dict[str, tuple[ET.Element, _Doc]] = {}
        self.groups: dict[str, tuple[ET.Element, _Doc]] = {}
        self.attribute_groups: dict[str, tuple[ET.Element, _Doc]] = {}
        self._attr_names: dict[int, frozenset[str]] = {}
        # Conventional prefix per namespace, taken from the XSDs' own
        # declarations: used only when JSON->XML must invent a prefix.
        self.prefixes: dict[str, str] = {}
        self._models: dict[int, ContentModel] = {}
        self._anon_docs: dict[int, _Doc] = {}
        for f in files:
            self._load(Path(f))
        self.namespaces = {q.split("}", 1)[0][1:] for q in self.elements}

    # -- loading -----------------------------------------------------------

    def _load(self, path: Path) -> None:
        prefixes: dict[str, str] = {}
        root = None
        for event, item in ET.iterparse(str(path), events=("start-ns", "start")):
            if event == "start-ns":
                p, uri = item
                prefixes.setdefault(p, uri)
            elif root is None:
                root = item
        # Not an assert: python -O strips asserts, and a non-schema file
        # would then load silently as an empty or wrong schema set (FCR
        # CM-12). ValueError, not MddfJsonError: this module cannot import
        # the package __init__ without a cycle, and MddfJsonError is itself
        # a ValueError.
        if root is None or root.tag != _XS + "schema":
            raise ValueError(f"{path} is not an XML Schema document (root is "
                             f"{getattr(root, 'tag', None)!r})")
        doc = _Doc(root.get("targetNamespace", ""), prefixes,
                   root.get("elementFormDefault") == "qualified")
        for p, uri in prefixes.items():
            if p and uri not in (XS,):
                self.prefixes.setdefault(uri, p)
        for node in root:
            name = node.get("name")
            if not name:
                continue
            q = f"{{{doc.target}}}{name}"
            if node.tag == _XS + "element":
                self.elements.setdefault(q, (node, doc))
            elif node.tag in (_XS + "complexType", _XS + "simpleType"):
                self.types.setdefault(q, (node, doc))
            elif node.tag == _XS + "group":
                self.groups.setdefault(q, (node, doc))
            elif node.tag == _XS + "attributeGroup":
                self.attribute_groups.setdefault(q, (node, doc))

    @staticmethod
    def _resolve(value: str, doc: _Doc) -> str:
        # A QName-valued attribute resolves through the XSD's own prefix
        # declarations; an unprefixed one through its default namespace, and
        # to no namespace when there is none (XML Schema 1.0, 3.15.3).
        prefix, _, local = value.rpartition(":")
        if prefix not in doc.prefixes and prefix:
            raise ValueError(f"undeclared prefix {prefix!r} in schema QName {value!r}")
        return "{{{}}}{}".format(doc.prefixes.get(prefix, ""), local)

    # -- queries -----------------------------------------------------------

    def element_type(self, qname: str) -> TypeRef:
        """The type of a GLOBAL element, or None when it is not declared."""
        hit = self.elements.get(qname)
        if hit is None:
            return None
        node, doc = hit
        return self._decl_type(node, doc)

    def has_element(self, qname: str) -> bool:
        return qname in self.elements

    def has_type(self, qname: str) -> bool:
        return qname in self.types

    def enumeration(self, type_qname: str) -> tuple[str, ...]:
        """The enumeration values of a named type, in schema order.

        ``type_qname`` is a Clark-notation name, as ``types`` keys it
        (``"{http://www.eidr.org/schema}alternateIDTypeType"``). A restriction
        that lists ``xs:enumeration`` facets answers with them; one that lists
        none inherits its base's, so the ``base`` is followed through named
        types of this set (and through an inline anonymous simpleType), as XML
        Schema derives the value space. A simpleContent restriction or
        extension of a complexType is read the same way. A list or union
        type, a built-in base and a type with no facet give ``()``.

        Raises ``KeyError`` for a name that is not a type of this set: a
        mistyped name must not read as "no enumeration".

        Why here (FCR x2jA-02, 0.94.0): XML_to_JSON parsed common.xsd itself,
        through a path built from this package's directory, to get
        ``alternateIDTypeType``'s values, and eidr-core's own bmr_map and
        merge each walked ``types`` for the same facet. The facets are the
        one schema fact this module otherwise ignores; reading them in one
        place keeps the type list out of hand-typed copies (a hand-typed list
        once left out Ad-ID, 2026-11-13).
        """
        if type_qname not in self.types:
            raise KeyError(f"{type_qname!r} is not a type of schema set {self.label!r}")
        return self._named_enumeration(type_qname, set())

    def _named_enumeration(self, qname: str, seen: set[str]) -> tuple[str, ...]:
        # `seen` guards a derivation cycle in a malformed set: a type that
        # restricts itself answers () instead of recursing forever.
        if qname in seen or qname not in self.types:
            return ()
        seen.add(qname)
        node, doc = self.types[qname]
        return self._node_enumeration(node, doc, seen)

    def _node_enumeration(self, node: ET.Element, doc: _Doc, seen: set[str]) -> tuple[str, ...]:
        holder = node.find(_XS + "simpleContent") if node.tag == _XS + "complexType" else node
        if holder is None:
            return ()
        deriv = holder.find(_XS + "restriction")
        if deriv is None:
            deriv = holder.find(_XS + "extension")
        if deriv is None:
            return ()                      # xs:list or xs:union: no single facet
        own = tuple(e.get("value", "") for e in deriv.findall(_XS + "enumeration"))
        if own:
            return own
        base = deriv.get("base")
        if base:
            return self._named_enumeration(self._resolve(base, doc), seen)
        inline = deriv.find(_XS + "simpleType")
        return self._node_enumeration(inline, doc, seen) if inline is not None else ()

    def attribute_names(self, ref: TypeRef) -> frozenset[str]:
        """The unqualified attribute names a type declares (0.97.0), its
        base types' and attribute groups' included; ``frozenset()`` for a
        simple, unknown or ``None`` type.

        Only what the MDDF JSON API profile's reverse needs: whether an
        unprefixed ``"_type"`` is the element's own ``type`` attribute or an
        ``xsi:type`` whose prefix the profile dropped. Attributes declared by
        ``ref`` are global, so namespace-qualified, and are not listed;
        ``xs:anyAttribute`` is not a name and is ignored.
        """
        if ref is None:
            return frozenset()
        if isinstance(ref, str):
            hit = self.types.get(ref)
            if hit is None:
                return frozenset()
            node, doc = hit
        else:
            node, doc = ref, self._anon_docs[id(ref)]
        key = id(node)
        if key not in self._attr_names:
            self._attr_names[key] = frozenset()      # recursion guard
            self._attr_names[key] = frozenset(self._attrs_of(node, doc, set()))
        return self._attr_names[key]

    def _attrs_of(self, node: ET.Element, doc: _Doc, seen: set[int]) -> set[str]:
        if id(node) in seen:
            return set()
        seen.add(id(node))
        out: set[str] = set()
        for child in node:
            tag = child.tag
            if tag == _XS + "attribute":
                name = child.get("name")
                if name and child.get("form") != "qualified":
                    out.add(name)
            elif tag == _XS + "attributeGroup" and child.get("ref"):
                hit = self.attribute_groups.get(self._resolve(child.get("ref", ""), doc))
                if hit is not None:
                    out |= self._attrs_of(hit[0], hit[1], seen)
            elif tag in (_XS + "simpleContent", _XS + "complexContent"):
                for deriv in child:
                    if deriv.tag in (_XS + "extension", _XS + "restriction"):
                        base = deriv.get("base")
                        if base:
                            bq = self._resolve(base, doc)
                            bhit = self.types.get(bq)
                            if bhit is not None:
                                out |= self._attrs_of(bhit[0], bhit[1], seen)
                        out |= self._attrs_of(deriv, doc, seen)
        return out

    def _decl_type(self, node: ET.Element, doc: _Doc) -> TypeRef:
        t = node.get("type")
        if t:
            q = self._resolve(t, doc)
            return None if q.startswith(f"{{{XS}}}") else q
        anon = node.find(_XS + "complexType")
        if anon is not None:
            self._anon_docs[id(anon)] = doc
            return anon
        return None

    def content(self, ref: TypeRef) -> ContentModel:
        """The content model of a type (cached)."""
        if ref is None:
            return ContentModel(simple=True)
        if isinstance(ref, str):
            hit = self.types.get(ref)
            if hit is None:
                return ContentModel(simple=True)
            node, doc = hit
        else:
            node, doc = ref, self._anon_docs[id(ref)]
        key = id(node)
        if key not in self._models:
            self._models[key] = ContentModel()   # recursion guard
            self._models[key] = self._build(node, doc)
        return self._models[key]

    def _build(self, node: ET.Element, doc: _Doc) -> ContentModel:
        if node.tag == _XS + "simpleType":
            return ContentModel(simple=True)
        model = ContentModel()
        counter = [0]
        for child in node:
            tag = child.tag
            if tag == _XS + "simpleContent":
                model.simple = True
            elif tag == _XS + "complexContent":
                ext = child.find(_XS + "extension")
                res = child.find(_XS + "restriction")
                if ext is not None:
                    base = self.content(self._resolve(ext.get("base", ""), doc))
                    # Base particles come first: an extension appends.
                    for c in sorted(base.children.values(), key=lambda c: c.position):
                        model.children[c.qname] = Child(c.qname, c.max, c.type, counter[0])
                        counter[0] += 1
                    for w in base.wildcards:
                        model.wildcards.append(Wildcard(w.namespaces, w.target, w.max, counter[0]))
                        counter[0] += 1
                    self._apply(model, self._particles(ext, doc, 1.0, model, counter))
                elif res is not None:
                    # A restriction restates the whole content model.
                    self._apply(model, self._particles(res, doc, 1.0, model, counter))
            else:
                self._apply(model, self._particles_one(child, doc, 1.0, model, counter))
        return model

    @staticmethod
    def _apply(model: ContentModel, counts: dict[str, float]) -> None:
        # Particles at the top of a content model follow one another (an
        # extension's particles follow its base's), so their counts add.
        for q, n in counts.items():
            model.children[q].max += n

    @staticmethod
    def _combine(parts: list[dict[str, float]], *, choice: bool) -> dict[str, float]:
        """Effective maxOccurs of each element across sibling particles.

        In a sequence (or all) every particle occurs, so an element declared
        twice can occur as often as both declarations together: the counts
        add. In a choice only ONE branch occurs, so the count is the largest
        any branch allows, never the sum. Summing a choice made an element
        that can occur once into an array (XML_to_JSON, 2026-11-29:
        ClipInfo/Duration and ExtraObjectMetadata/CompositeInfo, each
        declared once in each of two branches of a choice).
        """
        out: dict[str, float] = {}
        for part in parts:
            for q, n in part.items():
                out[q] = max(out.get(q, 0.0), n) if choice else out.get(q, 0.0) + n
        return out

    def _particles(self, node: ET.Element, doc: _Doc, mult: float, model: ContentModel,
                   counter: list[int], *, choice: bool = False) -> dict[str, float]:
        return self._combine([self._particles_one(child, doc, mult, model, counter)
                              for child in node], choice=choice)

    def _particles_one(self, child: ET.Element, doc: _Doc, mult: float, model: ContentModel,
                       counter: list[int]) -> dict[str, float]:
        """Register the elements this particle declares (type, first position)
        and return how often each can occur through it, every enclosing
        compositor's maxOccurs included. The caller combines sibling counts by
        its own compositor's rule (_combine)."""
        tag = child.tag
        if tag in (_XS + "sequence", _XS + "choice", _XS + "all"):
            # A repeating compositor repeats everything in it: an element with
            # maxOccurs 1 inside a sequence with maxOccurs > 1 is an array.
            return self._particles(child, doc, mult * _max(child), model, counter,
                                   choice=tag == _XS + "choice")
        if tag == _XS + "group":
            ref = child.get("ref")
            if ref:
                hit = self.groups.get(self._resolve(ref, doc))
                if hit is not None:
                    gnode, gdoc = hit
                    return self._particles(gnode, gdoc, mult * _max(child), model, counter)
            return {}
        if tag == _XS + "element":
            ref = child.get("ref")
            if ref:
                q = self._resolve(ref, doc)
                typ = self.element_type(q)
            else:
                ns = doc.target if (doc.qualified or child.get("form") == "qualified") else ""
                q = "{{{}}}{}".format(ns, child.get("name"))
                typ = self._decl_type(child, doc)
            if q not in model.children:
                # Registered at 0; its count arrives through _apply, after the
                # enclosing compositors have combined it with its siblings.
                model.children[q] = Child(q, 0.0, typ, counter[0])
                counter[0] += 1
            return {q: mult * _max(child)}
        if tag == _XS + "any":
            model.wildcards.append(Wildcard(child.get("namespace", "##any"), doc.target,
                                            mult * _max(child), counter[0]))
            counter[0] += 1
        return {}
