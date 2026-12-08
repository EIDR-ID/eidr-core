# MDDF JSON — how EIDR's Python tools translate XML to JSON and back

**Version:** 1.1.0 — 2026-12-07 (eidr-core 0.97.0, `eidr_core.mddf_json`,
`mddf_json.SPEC_VERSION`). Earlier versions and what changed: section 7.
**Source:** MovieLabs *MDDF JSON / Encoding Best Practice*, v1.0 DRAFT,
"Draft 3", dated November 30, 2026 (`BP_JSON_v1.0-DRAFT_v9.docx`, tracked
changes accepted; quoted here as "v9"), read as written, and where it allows
two readings in EIDR's favour (operator ruling D47, 2026-12-05; eidr-core-ops
`review/d47/01-v9-reading-in-eidrs-favour.md`). Strict output "including all
the specifications in the MovieLabs document" was ruled on 2026-12-05 (D47/D58);
the design is `review/d47/06-strict-mddf-design.md`, with python-sdk's and
XML_to_JSON's comments of 2026-12-06. Up to 1.0.1 the source was Draft 3 with
EIDR's redline (`BP_JSON_v1.0-DRAFT_RWK-v3`, 2026-11-11) and the operator's
answers in `MDDF-JSON-BP-ASSESSMENT-2026-11-11.md`; v9 contains that redline.
**The practice is a draft.** If MovieLabs changes a rule, this spec takes a
new version and the corpus moves with it. A caller that stores the JSON records
`mddf_json.SPEC_VERSION` with it.
**Applies to:** every XML↔JSON translation in the Python tools: XML_to_JSON's
standard output (pretty and compact), python-sdk's codec, python-tools
`-f json`. The EIDR API Proxy follows later, with at least a month's notice
to its users.
**Does not apply to:** XML_to_JSON's star JSONL. It is internal, Tamr and the
API Shim read it, and the operator locked it (2026-11-11);
`XML_to_JSON/tests/test_star_lock.py` enforces that.

## 0. Two forms (v9 section 3)

| Form | `xml_to_json(...)` | What it is |
|---|---|---|
| **Standalone** | `profile="standalone"` (the default) | "When the JSON object is used as a standalone document ..., the top-level object is retained." The output of every release before 0.97.0, unchanged for every EIDR document. |
| **API profile** | `profile="api"` | "When the JSON object will be used as part of an API, and the context is understood ..., the API profile may be used." Rules 1 to 10 and 15 to 17 apply, with the differences of rule 11. |
| pre-v9 "API mode" | `api=True` (deprecated) | Root removed, declarations and prefixes kept, empty elements null. Not a v9 form (a hybrid; v9's list of differences is closed). Kept unchanged for 0.97.0 and 0.98.0, with a `DeprecationWarning`; removed in the release after next (planned 0.99.0). It also keeps the pre-v9 wildcard and mixed-content behaviour (rules 4 and 16 as they stood in 1.0.1), so its output does not move before it goes. `omit_namespaces=True` belongs to it and goes with it. |

**Which schema governs** (v9: "The schema used must be the most recent
published version for the namespace unless the XML identifies a specific
schema version"). For an EIDR document it is EIDR's published schema set,
which carries Common Metadata 2.8 as EIDR publishes it, with EIDR's
redefinitions applied (`md-v28-eidr.xsd`, `version="2.8-eidr"`): the md
namespace names version 2.8, EIDR's set contains version 2.8 of it, and an
EIDR document cannot be validated against MovieLabs' md file alone. The case
that matters is `md:PersonName-type` (`Credits/Director` and `Credits/Actor`):
MovieLabs' md 2.8 allows any number of `md:DisplayName` there, EIDR's
redefinition one, so a Director's or Actor's `DisplayName` is single. (Earlier
notes named `md:OrgName-type`; that type allows one `DisplayName` in both
files.) EIDR's namespace is unversioned, so the EIDR 2.7.0 set governs until a
newer one is published (rule 12).

## 1. Rules (XML → JSON)

| # | Rule | Example (corpus case) |
|---|---|---|
| 1 | An element's key is its **local name**, capitalization kept. | `<md:DisplayName>` → `"DisplayName"` (`registry-edit-full`) |
| 2 | An attribute's key is `_` + its name; an attribute in another namespace keeps its prefix (API profile: rule 11). | `lang` → `"_lang"`, `xsi:type` → `"_xsi:type"` (`values-and-empties`) |
| 3 | Namespace declarations are kept as `_xmlns` / `_xmlns:p` on the element that declares them, first in its object. Nothing is added: EIDR XML (a default namespace plus md) is rendered as received (API profile: rule 11). | `registry-edit-full` |
| 4 | **Wildcard content** (1.1.0) is translated without the schema: an element a schema wildcard (`xs:any`) admits, and everything inside it, keeps its prefix in element and attribute keys at every depth, and an element is an array only when it occurs more than once within its parent. v9: "Content allowed by a wildcard is translated without reference to any schema." In the API profile too ("Prefixed keys for wildcard content are resolved through the API's documentation"). EIDR's two `xs:any` (inside `Digital` and a Terms choice of md) are reached by no EIDR record. | `<ep:Notice>` once → `"ep:Notice": {...}`, twice → array (`wildcard-content`) |
| 5 | All values are **strings**, as written after trimming. | `updateNum="1"` → `"_updateNum": "1"` |
| 6 | Leading/trailing **space, tab, CR and LF** are trimmed from element content and attribute values; nothing else (a no-break space is content). Interior white space is kept. | `values-and-empties` |
| 7 | A value empty after trimming is **null**. An element with no content, or only white space, is null (API profile: left out, rule 11). | `lang=""` → `"_lang": null`; `<ReleaseDate/>` → `null` |
| 8 | An element with attributes and text: the text under `"value"`, then the attributes. With attributes and no text: an object of the attributes only. | `values-and-empties` |
| 9 | `xsi:nil` `"true"` or `"1"` with no other attribute is null; with other attributes, an object of its attributes including `"_xsi:nil"` (`"_nil"` in the API profile). | `nil-and-api` |
| 10 | **Arrays by schema, per parent type**: an element whose effective `maxOccurs` in its parent's content model is > 1 (its own times every enclosing repeating compositor) is always an array, even when it occurs once; otherwise a scalar/object. An element declared more than once in one content model: declarations in a sequence add; across the branches of a choice the largest counts, since only one branch occurs (1.0.1). `xsi:type` selects the governing type. | `CountryOfOrigin` (one) → array; `md:DisplayName` in an org name → single (`registry-edit-full`) |
| 11 | **API profile** (`profile="api"`, 1.1.0), v9's five differences: (a) the root element is removed and its attributes kept in the top-level object; (b) namespace declarations are omitted on every element; (c) an attribute in another namespace is keyed by its local name (`xsi:type` → `"_type"`, `xsi:schemaLocation` → `"_schemaLocation"`), keeping its prefix only when another attribute of the same element has the same local name; (d) an element with no content (no text after trimming, no children) and no attributes is left out, also inside an array, and a key whose every value was left out goes; (e) named embedding, rule 18. **Reading R-1:** a parent whose children were all left out had element content in the XML, so it is not "an element with no content": it is `{}`. **Reading R-2:** `xsi:nil` alone is an attribute, so (d) does not apply and rule 9 gives `null`. An attribute empty after trimming stays `null` (the profile changes elements only). | `api-root-attributes`, `api-empties`, `api-collision`, `*.api-profile.json` |
| 12 | **Schema version:** the newest published for the namespace unless the XML names one; a version named by both a versioned namespace and `xsi:schemaLocation` must agree, or the XML is in error. See section 0 for EIDR's set. | tests |
| 13 | **Signed XML** may be translated only when the signed XML travels with the JSON (embedded per section 3, or as a separate document). The converter refuses unless the caller says so (`allow_signed=True`). | tests |
| 16 | **Mixed content is refused** (1.1.0): an element with child elements and text between them (after trimming) raises `MddfJsonError` naming the element and telling the caller to embed it (`embed_xml`, or `profile="api"` with the element in `embed=`). v9: "XML that contains mixed content should be embedded as described in Section 2 rather than translated." No EIDR type has mixed content. | `mixed-content` |
| 17 | **A DOCTYPE is refused** (1.1.0, eidr-core 0.97.0): a document with a DOCTYPE or an entity declaration raises `MddfJsonError` before it is parsed, in every function that parses XML. ElementTree expands internal entities (an expansion bomb), and no MDDF or EIDR document has one. | tests |
| 18 | **Named embedding** (API profile only; `embed=` with the standalone form raises): each element named in `embed=` (`"{namespace}Local"`) becomes one JSON string keyed by its local name (an array of strings where rule 10 makes it an array): its XML re-serialized from the parse with its text and white space kept, the namespace declarations it uses on its start tag, and no XML declaration. Content-identical, not byte-identical, to the source (attribute quoting and the empty-element form may differ). v9: "The API's documentation may name elements that are embedded as XML strings". | `api-embed` |

Elements the schema does not allow where they occur (and no wildcard admits)
are keyed by local name with their cardinality **observed** and a warning
(`strict=True` raises). An element the schema allows once but that occurs
twice is an error, never a silent array. Two children of one element that
would share a key (same local name, different namespaces) is an error.

## 2. Rules (JSON → XML)

| # | Rule |
|---|---|
| 14 | Children are written in **schema order** (the JSON keeps order only among same-named siblings); wildcard and unknown keys after the known ones. A null element is `<X/>`; a null attribute `x=""` (operator, 2026-11-11). `"value"` is the text. Prefixes come from the `_xmlns` keys; pre-v9 API JSON names its root (`root=`) and, if the declarations were omitted, its namespaces (`namespaces=`). `xsi` is declared when used and undeclared. Numbers and booleans (Draft-2-era JSON) are written as their text. |
| 15 | **API profile** (`json_to_xml(profile="api")`, 1.1.0). v9: "JSON in the API profile cannot be translated back to XML without the API's documentation"; the arguments are that documentation. `root=` is required. `namespaces=` defaults to EIDR's default namespace plus `md` for a root in the EIDR namespace, else the root's namespace as the default; a prefixed (wildcard) key needs its prefix there. An unprefixed attribute key named `type`, `nil`, `schemaLocation` or `noNamespaceSchemaLocation`, on an element the schema knows (not in wildcard content) whose type declares no local attribute of that name, is written in the XML Schema instance namespace (`"_type"` → `xsi:type`): the profile dropped that prefix, and the standard fixes the namespace. A null element is `<X xsi:nil="true"/>`, since an empty element was left out and a null can only be `xsi:nil` alone (R-2). `embedded=` names elements whose string value is parsed (DOCTYPE refused, the element its key names, self-contained) and written in place. |

The reverse reproduces **content, not form**: `<X/>`, `<X> </X>` and
`<X xsi:nil="true"/>` all become `"X": null` (standalone) and come back as
`<X/>` (EIDR redline E5). In the API profile a `{}` (R-1) comes back as `<X/>`,
which the next translation leaves out: such JSON settles after more than one
round trip (`cases-v9.json`, `round_trips`).

## 3. Embedding (Section 2 of the practice)

`embed_xml(xml)` returns `{"<root element name>": "<the XML>"}`:
`CoreMetadata` for a MEC CoreMetadata (operator, 2026-11-11). The text is not
otherwise touched, so a signature over it still verifies; JSON escaping
(quote, backslash, control characters) is the serializer's.

**UTF-8** (1.1.0). v9: "Embedded XML must be encoded in UTF-8 [JSON]; its XML
declaration, if present, must declare UTF-8." Bytes are decoded by the XML's
own rules (a byte-order mark, else the declaration's encoding, else UTF-8; the
mark is not text and is dropped). **Reading R-3:** a declaration naming another
encoding is rewritten to `encoding="UTF-8"`; the alternative, refusing, was not
taken. XML Signature canonicalization does not include the XML declaration, so
a signature still verifies. A `str` was decoded by its caller; only its
declaration is rewritten. Corpus case `embed-utf8`.

## 4. Byte form and the conformance corpus

`dumps(obj, pretty=True)`: `json.dumps(obj, ensure_ascii=False, indent=2)`;
compact: `separators=(",", ":")`. Key order is as built (rules 3, 8, 10).

The corpus ships in the package: `src/eidr_core/specs/mddf_json/`.

* `cases.json` (1.0.0, unchanged since): three cases, each `<id>.xml`,
  `<id>.json` (standalone, pretty, trailing newline) and `<id>.api.json`, the
  deprecated `api=True` mode, which still writes exactly those files.
* `cases-v9.json` (1.1.0): every case of the v9 rules, the three above
  included. Per case `standalone` (`<id>.json`), `api` (`<id>.api-profile.json`,
  `profile="api"` with the case's `embed`), `embed_xml` (`<id>.embed.json`),
  `error` (both profiles raise), `schema` (an XSD in the folder instead of the
  EIDR set: `wildcard-content.xsd`, because no EIDR document reaches a
  wildcard) and `reverse` (the `namespaces=` the API reverse needs). Its
  `_doc` states the fixed-point exceptions.

A consumer's conformance test translates each `.xml` and compares bytes. Every
case is also a round trip XML → JSON → XML → JSON in each form it lists
(eidr-core's own test compares the two directions with each other, and the
two profiles with each other: the API-profile JSON must equal the standalone
JSON with exactly rule 11's differences applied).

## 5. Known limits

* Interleaved siblings: a repeating sequence or choice that contains elements
  with different names gives each name its own JSON array, so their relative
  order in the XML is not preserved (v9 states this), and the reverse writes
  them in schema order. In the EIDR set this happens only inside `Digital`
  (`Container` and `Track`; corpus case `registry-manifestation-digital`).
  (1.0.1 said the schemas are sequenced so this cannot arise; `Digital` shows
  it can.)
* The schema model reads content models and attribute names only (not
  attribute types or facets other than enumerations) and does not follow
  `xs:redefine`; the EIDR set ships EIDR's md 2.8 with the redefinitions
  applied (`md-v28-eidr.xsd`).

## 6. Not adopted

* **"API mode: omit declarations only if no prefixed key"** (the v6 handoff of
  2026-11-26, item 2): withdrawn, never implemented. v9's API profile omits
  declarations on every element and resolves prefixed (wildcard) keys through
  the API's documentation.

## 7. Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-11-12 | First version (eidr-core 0.70.0): Draft 3 with EIDR's redline. |
| 1.0.1 | 2026-11-29 | Rule 10 states how an element declared more than once counts, after the implementation summed the branches of a choice (XML_to_JSON, 2026-11-29). In the EIDR set that made exactly two elements arrays: `ClipInfo/Duration` and `ExtraObjectMetadata/CompositeInfo`. Both are now single values, as the rule always meant. |
| 1.1.0 | 2026-12-07 | Source moved to v9 (eidr-core 0.97.0). Added: the API profile (rules 11, 15, 18, readings R-1 and R-2), the DOCTYPE refusal (17), the mixed-content refusal (16), embedded XML in UTF-8 (section 3, reading R-3), the schema-governance reading (section 0), `SPEC_VERSION`, `cases-v9.json` with ten new cases. Changed: rule 4 (wildcard content without the schema: an element once is no longer an array because the wildcard allows more, and a declared element admitted by a wildcard no longer takes its schema type); the pre-v9 API mode deprecated (section 0); section 5's interleaved-siblings sentence corrected; section 6 records the withdrawn item. No output changes for any EIDR document in either existing form (`cases.json` unchanged; every corpus case and XML_to_JSON's 60 golden source documents render byte for byte as before). A minor version, as a rule addition: rules 4 and 16 change only content no EIDR document has. |
