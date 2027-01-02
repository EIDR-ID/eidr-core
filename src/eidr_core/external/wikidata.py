"""A Wikidata entity read into BMR template fields (reconciliation C8, part 2).

Operator, 2026-10-18: the mapped fields are the BMR templates' own columns
(Episodic and Non-Episodic), so ``bmr_facts`` keys its answer by Template-22
header (``Title``, ``Release Date``, ``Director``, ...). And: "When populating
data for BMR, cut off after the first 4 actors (or 2 directors). When
evaluating for a match (or when voting among sites on the most correct
answer), fetch all available data, since a full cast list dramatically
increases the accuracy of a match using 4 or fewer actors in an eidr record."
So ``bmr_facts`` returns EVERY director and actor; ``bmr_rows.cap_credits``
cuts them for a sheet (the EIDR API takes at most 4 actors), and a matcher
against the mirror uses the full lists.

Extracted from eidr-wikidata ``wikidata/api.py`` (``_pick_date_with_source``,
``_release_date_is_estimate``, ``_duration_minutes``, ``_title_and_lang``,
``_alt_titles``, the claim readers), with the rules eidr-metadata-sources'
integration package (2026-10-17) sets for the shared client:

* deprecated-rank statements are never used, from any property, and
  preferred rank comes before normal (eidr-wikidata read most properties
  regardless of rank);
* Release Date by the tiers: P577 general, then territory-specific (P291)
  only as an estimate, P580, P571 inception (an estimate), with the P580
  exception: on a Series or Season it is the first broadcast, not an
  estimate (``RD:Pro;`` goes on estimates). Of several territory-specific
  dates the earliest (operator, 2027-01-01, D198 question 5), because EIDR
  wants the first release anywhere;
* a value Wikidata itself marks as uncertain is provisional whatever its
  property (operator, 2027-01-01: "In rare cases, a source itself may mark a
  value as estimated/provisional, in which case so will we"):
  ``is_uncertain`` reads the mark, or a range wider than one unit;
* P2441 (literal translation) is never an Alternate Title. Labels and
  aliases are, as eidr-wikidata uses them, until the operator rules on
  their examples (OD-47);
* each statement's references (P248 stated in, P143 imported from) are
  readable (``references``), so a caller can tell a value Wikidata took from
  IMDb from an independent one (OD-31);
* a deprecated-rank external identifier is published as
  ``Relation=Deprecated`` only when its P2241 reason says the identifier was
  RETIRED (operator OD-43, 2026-10-18: "Deprecated identifiers (that no
  longer resolve or that re-direct to a different ID) are published with
  the Relation = Deprecated"); one deprecated as wrong for the work, or with
  no reason, is dropped (``external_ids``, from eidr-wikidata 0.65.0's
  source).

Pure: no network. Fetch entities with ``external.wikimedia.action_api_json``
(``wbgetentities``), then the related items (people, companies, language and
country items) the same way, and pass them in as ``related``.
"""
from __future__ import annotations

import logging
import re
from collections.abc import Iterable, Mapping
from typing import Any, NamedTuple

from eidr_core.codes import normalize_country_code
from eidr_core.external import wikimedia as _wm
from eidr_core.external.failover import RequestPacer

log = logging.getLogger(__name__)

__all__ = [
    "P_CAST_MEMBER",
    "P_COUNTRY_OF_ORIGIN",
    "P_DEPRECATION_REASON",
    "P_DIRECTOR",
    "P_DURATION",
    "P_IMPORTED_FROM",
    "P_INCEPTION",
    "P_LANGUAGE_OF_WORK",
    "P_ORIGINAL_LANGUAGE",
    "P_ORIGINAL_TITLE",
    "P_PLACE_OF_PUB",
    "P_PRODUCTION_COMPANY",
    "P_PUBLICATION_DATE",
    "P_STATED_IN",
    "P_START_TIME",
    "RETIRED_ID_REASONS",
    "UNCERTAIN",
    "ReleaseDate",
    "alternate_titles",
    "bmr_facts",
    "claims",
    "duration_is_uncertain",
    "duration_minutes",
    "duration_seconds",
    "external_ids",
    "imdb_qids",
    "is_uncertain",
    "item_ids",
    "label",
    "references",
    "release_date",
    "title",
]

P_ORIGINAL_TITLE = "P1476"
P_PUBLICATION_DATE = "P577"
P_START_TIME = "P580"
P_INCEPTION = "P571"
P_PLACE_OF_PUB = "P291"
P_DURATION = "P2047"
P_ORIGINAL_LANGUAGE = "P364"
P_LANGUAGE_OF_WORK = "P407"
P_COUNTRY_OF_ORIGIN = "P495"
P_DIRECTOR = "P57"
P_CAST_MEMBER = "P161"
P_PRODUCTION_COMPANY = "P272"
P_STATED_IN = "P248"
P_IMPORTED_FROM = "P143"
P_DEPRECATION_REASON = "P2241"

# P2241 ("reason for deprecated rank") values that mean the IDENTIFIER was
# retired: the operator's definition of a deprecated Alt ID (OD-43). Chosen
# by eidr-wikidata from P2241's one-of constraint and a survey of the 26,561
# deprecated external-ID statements on EIDR-linked items (2026-10-18), of
# which this set keeps 92%. Every other reason marks a statement wrong for
# this work (incorrect identifier value, refers to a different subject,
# reassigned, ...) or not a retirement (belongs to another region); those are
# dropped. Duplicates (Q1263068) go to the exception reports, not here.
RETIRED_ID_REASONS: dict[str, str] = {
    "Q21441764": "withdrawn identifier value",
    "Q45403344": "redirect",
    "Q1236807": "URL redirection",
    "Q123562959": "redirected to GRE portal",
    "Q67125514": "deprecated identifier value (retained by its source)",
    "Q54976355": "unrecognized identifier value (does not resolve)",
    "Q129279898": "identifier applies to formatter URL no longer used",
    "Q91778954": "formatter URL no longer available",
    "Q1193907": "link rot",
    "Q127789575": "website address has changed",
    "Q111083433": "this wiki has been closed",
    "Q23009439": "replacement",
    "Q107356532": "obsolete",
}
# What P1480 (sourcing circumstances) or P5102 (nature of statement) can say of
# a value that is not certain; labels read from Wikidata on 2027-01-01. Not
# here: "near" (Q21818619), which is for places.
UNCERTAIN: dict[str, str] = {
    "Q5727902": "circa",
    "Q18122778": "presumably",
    "Q56644435": "probably",
    "Q30230067": "possibly",
    "Q32188232": "allegedly",
    "Q18912752": "disputed",
}
_P_UNCERTAIN = ("P1480", "P5102")
_P_ISO639_1 = "P218"
_P_WIKIMEDIA_LANG = "P424"
_P_ISO3166_1 = "P297"

_RANK_ORDER = {"preferred": 0, "normal": 1, "deprecated": 2}
_UNITS = {"Q7727": 1.0, "Q11574": 1 / 60.0, "Q25235": 60.0}   # minute, second, hour
_PUNCT_RE = re.compile(r"[\W_]+", re.UNICODE)


def _get(d: Any, *path: str) -> Any:
    for p in path:
        if not isinstance(d, dict) or p not in d:
            return None
        d = d[p]
    return d


def claims(entity: Mapping[str, Any], prop: str, *,
           include_deprecated: bool = False) -> list[dict[str, Any]]:
    """The property's statements: deprecated rank dropped (unless asked
    for), preferred before normal before deprecated, then statement order
    within a rank. An unknown rank sorts as normal."""
    out = [c for c in ((entity.get("claims") or {}).get(prop) or [])
           if include_deprecated or c.get("rank") != "deprecated"]
    # Deprecated must sort LAST, not merely after preferred: external_ids
    # keeps the first relation per value, so a deprecated twin listed before
    # a normal statement of the same value would otherwise publish a value
    # Wikidata currently asserts as Relation=Deprecated. sorted() is stable,
    # so statement order holds within a rank.
    return sorted(out, key=lambda c: _RANK_ORDER.get(c.get("rank"), 1))


def _value(claim: Mapping[str, Any]) -> dict[str, Any] | None:
    dv = _get(claim, "mainsnak", "datavalue")
    return dv if isinstance(dv, dict) else None


def item_ids(entity: Mapping[str, Any], prop: str) -> list[str]:
    """The item IDs (QIDs) a property names, by rank, de-duplicated."""
    out: list[str] = []
    for c in claims(entity, prop):
        dv = _value(c)
        if dv and dv.get("type") == "wikibase-entityid":
            q = (dv.get("value") or {}).get("id")
            if q and q not in out:
                out.append(q)
    return out


def references(claim: Mapping[str, Any]) -> list[tuple[str, str]]:
    """``(property, item)`` for each P248 (stated in) and P143 (imported
    from) in the statement's references: where Wikidata says it got the
    value. An IMDb-sourced value is not an independent vote (OD-31)."""
    out: list[tuple[str, str]] = []
    for ref in claim.get("references") or []:
        for prop in (P_STATED_IN, P_IMPORTED_FROM):
            for snak in (ref.get("snaks") or {}).get(prop) or []:
                q = _get(snak, "datavalue", "value", "id")
                if q:
                    out.append((prop, q))
    return out


def is_uncertain(claim: Mapping[str, Any]) -> bool:
    """Whether the statement itself says that its value is not certain: a
    P1480 or P5102 qualifier with one of ``UNCERTAIN`` ("circa"), or a range
    around its value. A date or a length taken from it is marked provisional
    (``RD:Pro;``, ``AL:Pro;``)."""
    qualifiers = claim.get("qualifiers") or {}
    return _has_range(claim) or any(
        _get(snak, "datavalue", "value", "id") in UNCERTAIN
        for prop in _P_UNCERTAIN for snak in qualifiers.get(prop) or [])


def _has_range(claim: Mapping[str, Any]) -> bool:
    """Whether the value states a range wider than one unit (57.5 +/- 10.5).

    A range of one unit is no statement by anybody: Wikidata's editor used to
    save a plain number as +/- 1, and some tools saved a plain date with
    ``after`` 1. In a sample of 10,600 works of the 2026-12 dump, 22 lengths
    were exactly +/- 1 and one was wider; 11 dates had ``before`` 0 and
    ``after`` 1, most of them exact days, and no date had another range. To
    mark those would mark values the source gives directly.
    """
    dv = _value(claim) or {}
    v = dv.get("value")
    if not isinstance(v, dict):
        return False
    try:
        if dv.get("type") == "quantity":
            amount = float(v["amount"])
            return any(abs(float(v[b]) - amount) > 1
                       for b in ("upperBound", "lowerBound") if v.get(b) is not None)
        if dv.get("type") == "time":
            return any(int(v.get(k) or 0) > 1 for k in ("before", "after"))
    except (KeyError, TypeError, ValueError):
        pass        # an unreadable value is the value reader's to refuse
    return False


def label(entity: Mapping[str, Any] | None, lang: str = "en") -> str:
    """The entity's label in ``lang``, or ""."""
    return (_get(entity, "labels", lang, "value") or "") if entity else ""


def _lang2(lang: str | None) -> str:
    if not lang:
        return "und"
    primary = str(lang).strip().lower().split("-", 1)[0]
    if primary == "zh" or (len(primary) == 2 and primary.isalpha()):
        return primary
    return "und"


def _parse_time(time_str: str, precision: int | None) -> str:
    m = re.match(r"^[+-]?(\d{1,4})-(\d{2})-(\d{2})T", time_str or "")
    if not m:
        return ""
    year, month, day = m.groups()
    if month == "00" or day == "00" or (precision is not None and int(precision) < 11):
        return year
    return f"{year}-{month}-{day}"


class ReleaseDate(NamedTuple):
    """``date`` (YYYY or YYYY-MM-DD, "" for none); ``estimate``: it must
    carry ``RD:Pro;``; ``source``: the property, ``+P291`` when the date was
    territory-specific."""

    date: str
    estimate: bool
    source: str


def release_date(entity: Mapping[str, Any], referent_type: str = "") -> ReleaseDate:
    """The Release Date by the tiers (P577, then P580, then P571; within a
    property, general statements before territory-specific ones, preferred
    before normal; deprecated never), and whether it is an estimate.

    Of territory-specific dates the earliest is taken and rank does not
    count: "preferred" marks a country there, not the first release. A year
    alone sorts before a day in it. A statement that ``is_uncertain`` is an
    estimate from any property."""
    for prop in (P_PUBLICATION_DATE, P_START_TIME, P_INCEPTION):
        stmts = claims(entity, prop)
        general = [c for c in stmts if not (c.get("qualifiers") or {}).get(P_PLACE_OF_PUB)]
        territorial = [c for c in stmts if (c.get("qualifiers") or {}).get(P_PLACE_OF_PUB)]
        for tier, source in ((general, prop), (territorial, f"{prop}+{P_PLACE_OF_PUB}")):
            dated = []
            for c in tier:
                dv = _value(c)
                if not dv or dv.get("type") != "time":
                    continue
                v = dv.get("value") or {}
                date = _parse_time(v.get("time", ""), v.get("precision"))
                if date:
                    dated.append((date, c))
            if dated:
                date, c = dated[0] if tier is general else min(dated, key=lambda d: d[0])
                return ReleaseDate(date, _is_estimate(source, referent_type)
                                   or is_uncertain(c), source)
    return ReleaseDate("", False, "")


def _is_estimate(source: str, referent_type: str) -> bool:
    if source.endswith("+" + P_PLACE_OF_PUB) or source == P_INCEPTION:
        return True
    if source == P_START_TIME:
        # The P580 exception (operator, 2026-10-11): Wikidata models a
        # Series' or Season's first broadcast as its start time.
        return referent_type not in ("Series", "Season")
    return False


def _duration(entity: Mapping[str, Any]) -> tuple[float | None, bool]:
    """``(minutes, uncertain)``: the length, and whether the statement it was
    read from ``is_uncertain``. Both from one pass, so the mark can never
    describe another statement than the one used.

    The length is the first P2047 statement in a unit we know, as exact minutes; or the
    sum, when the statements are ONE length split over its units.

    Some editors enter 2 h 45 min as two statements, "2 hour" and "45 minute";
    the first alone reads as 120 minutes, and "0 hour, 28 minute, 50 second" as
    no length at all (eidr-wikidata, 2027-01-01: 102 items of its store). They
    are added up only when nothing speaks against one length: every statement
    of the rank that counts is in a known unit, they run from the larger unit
    to the smaller, each part is less than one of the unit before it, and none
    has a qualifier. "50 minute, 1 hour" are two claims, and the first stands.
    """
    # amount, factor, rank, no qualifiers, uncertain
    read: list[tuple[float, float, str, bool, bool]] = []
    for c in claims(entity, P_DURATION):
        rank = str(c.get("rank") or "normal")
        dv = _value(c)
        v = (dv.get("value") or {}) if dv and dv.get("type") == "quantity" else {}
        factor = _UNITS.get((v.get("unit") or "").rsplit("/", 1)[-1])
        try:
            amount = float(v.get("amount") or 0)
        except (TypeError, ValueError):
            factor = None
            amount = 0.0
        # A statement that cannot be read still counts against "one length".
        read.append((amount, factor or 0.0, rank, factor is not None and not c.get("qualifiers"),
                     is_uncertain(c)))
    first = next((r for r in read if r[1]), None)
    if first is None:
        return None, False
    parts = [r for r in read if r[2] == first[2]]
    one_length = len(parts) > 1 and all(r[3] and r[0] >= 0 for r in parts) and all(
        below[1] < above[1] and below[0] * below[1] < above[1]
        for above, below in zip(parts, parts[1:], strict=False))
    if one_length:
        return sum(r[0] * r[1] for r in parts), any(r[4] for r in parts)
    return first[0] * first[1], first[4]


def duration_is_uncertain(entity: Mapping[str, Any]) -> bool:
    """Whether Wikidata gives the length ``duration_minutes`` reads as
    uncertain ("circa", or 57.5 +/- 10.5): the row then carries
    ``AL:Pro;``. ``False`` when there is no length."""
    return _duration(entity)[1]


def duration_minutes(entity: Mapping[str, Any]) -> int | None:
    """Approx Length in whole minutes from P2047 (minutes, seconds or hours).

    One length split over several statements (2 hours, 45 minutes) is added
    up (0.140.0); statements that may be two claims give the first.

    ``None`` when there is no usable statement, and also when the stated
    length is zero, negative or under 30 seconds. Until 0.130.0 those came
    back as 0, which the registry refuses ("ApproximateLength must be greater
    than zero") and which is not the work's length (operator, 2026-12-29:
    "Never round to zero"). For a length under 30 seconds read
    ``duration_seconds`` and apply ``eidr_core.length.under_30_seconds``.
    """
    minutes = _duration(entity)[0]
    if minutes is None:
        return None
    whole = int(round(minutes))
    return whole if whole >= 1 else None


def duration_seconds(entity: Mapping[str, Any]) -> float | None:
    """The same P2047 length ``duration_minutes`` reads, in exact seconds.

    ``None`` when there is no usable statement or it is not positive. Use it
    where ``duration_minutes`` gave ``None`` to tell "no length stated" from
    "a length under 30 seconds": many of those are minutes typed into
    Wikidata as seconds, and what to do with one depends on the work's type
    (``eidr_core.length.under_30_seconds``). Rounded to the millisecond.
    """
    minutes = _duration(entity)[0]
    if minutes is None or minutes <= 0:
        return None
    return round(minutes * 60, 3)


def title(entity: Mapping[str, Any]) -> tuple[str, str]:
    """``(Title, Title Language)``: P1476, else the English label; the
    language as two letters (``und`` when there is none)."""
    for c in claims(entity, P_ORIGINAL_TITLE):
        dv = _value(c)
        if dv and dv.get("type") == "monolingualtext":
            v = dv.get("value") or {}
            if v.get("text"):
                return v["text"], _lang2(v.get("language"))
    lbl = label(entity)
    return lbl, ("en" if lbl else "und")


def _norm(s: str) -> str:
    return _PUNCT_RE.sub("", (s or "").strip().lower())


def alternate_titles(entity: Mapping[str, Any], primary: str = "") -> list[tuple[str, str]]:
    """``(Alternate Title, Alt Title Language)`` from aliases then labels,
    de-duplicated (punctuation and case folded) against each other and the
    primary title. An Alternate Title need not be a release title: any title
    by which third parties know the work counts, working and former titles
    included (operator, eidr-metadata-sources OD-36c2, 2026-10-19). Never
    P2441: a literal translation is not a title the work is known by.
    Whether labels and aliases qualify is still with the operator (OD-47),
    so this behaviour is unchanged until that ruling."""
    found: list[tuple[str, str]] = []
    for lang_key, arr in (entity.get("aliases") or {}).items():
        for a in arr or []:
            if (a or {}).get("value"):
                found.append((a["value"], _lang2(lang_key)))
    for lang_key, obj in (entity.get("labels") or {}).items():
        if (obj or {}).get("value"):
            found.append((obj["value"], _lang2(lang_key)))
    seen = {_norm(primary)} if primary else set()
    out: list[tuple[str, str]] = []
    for text, lang in found:
        k = _norm(text)
        if k and k not in seen:
            seen.add(k)
            out.append((text, lang or "und"))
    return out


def _codes(related: Mapping[str, Any], qids: Iterable[str], *props: str) -> list[str]:
    out: list[str] = []
    for q in qids:
        ent = related.get(q) or {}
        for prop in props:
            vals = [_value(c) for c in claims(ent, prop)]
            code = next((dv.get("value") for dv in vals
                         if dv and dv.get("type") in ("string", "external-id")), None)
            if code:
                if code not in out:
                    out.append(code)
                break
    return out


def bmr_facts(entity: Mapping[str, Any], related: Mapping[str, Any] | None = None, *,
              referent_type: str = "") -> dict[str, Any]:
    """The entity as BMR template fields, keyed by Template-22 header.

    ``related`` holds the fetched entities the statements point at (people,
    companies, language and country items). Lists are complete: every
    director and actor, for matching; ``bmr_rows.cap_credits`` cuts them for
    a sheet. Language codes are the items' ISO 639-1 (else Wikimedia) codes,
    unvalidated: pass them through ``bmr_rows.original_languages`` and the
    language authority. Country codes are normalised (SU -> SUHH).
    ``Registrant Extra`` carries ``RD:Pro;`` for an estimated date and
    ``AL:Pro;`` for a length Wikidata marks as uncertain.
    """
    rel = related or {}
    main, main_lang = title(entity)
    rd = release_date(entity, referent_type)
    minutes = duration_minutes(entity)
    flags = ["RD:Pro;"] if rd.estimate else []
    if minutes is not None and duration_is_uncertain(entity):
        flags.append("AL:Pro;")
    lang_ids = item_ids(entity, P_ORIGINAL_LANGUAGE)
    if not lang_ids and not any(_get(c, "mainsnak", "snaktype") == "novalue"
                                for c in claims(entity, P_ORIGINAL_LANGUAGE)):
        lang_ids = item_ids(entity, P_LANGUAGE_OF_WORK)
    countries = [normalize_country_code(c) for c in
                 _codes(rel, item_ids(entity, P_COUNTRY_OF_ORIGIN), _P_ISO3166_1)]

    def names(prop: str) -> list[str]:
        return [n for n in (label(rel.get(q)) for q in item_ids(entity, prop)) if n]

    return {
        "Title": main,
        "Title Language": main_lang if main else "",
        "Alternate Title": alternate_titles(entity, main),
        "Release Date": rd.date,
        "Registrant Extra": " ".join(flags),
        "Approx Length": minutes,
        "Original Language": _codes(rel, lang_ids, _P_ISO639_1, _P_WIKIMEDIA_LANG),
        "Country of Origin": [c for c in countries if c],
        "Director": names(P_DIRECTOR),
        "Actor": names(P_CAST_MEMBER),
        "Associated Org": names(P_PRODUCTION_COMPANY),
    }


def external_ids(entity: Mapping[str, Any], prop: str) -> list[tuple[str, str]]:
    """``(value, relation)`` for an external-identifier property.

    Normal and preferred statements give relation ``""`` (identity). A
    deprecated-rank statement gives ``"Deprecated"`` only when one of its
    P2241 reasons is in ``RETIRED_ID_REASONS`` (OD-43); otherwise it is
    dropped. De-duplicated by value, the first (best-ranked) relation kept.
    """
    out: dict[str, str] = {}
    for c in claims(entity, prop, include_deprecated=True):
        dv = _value(c)
        if not dv or dv.get("type") not in ("external-id", "string"):
            continue
        value = dv.get("value")
        if not value or value in out:
            continue
        if c.get("rank") == "deprecated":
            reasons = {_get(q, "datavalue", "value", "id")
                       for q in (c.get("qualifiers") or {}).get(P_DEPRECATION_REASON) or []}
            if not reasons & RETIRED_ID_REASONS.keys():
                continue
            out[value] = "Deprecated"
        else:
            out[value] = ""
    return list(out.items())


_QID = re.compile(r"Q\d+")


def imdb_qids(imdb_ids: Iterable[str], *, user_agent: str, pacer: RequestPacer | None = None,
              batch_size: int = 200, timeout: float = 60.0,
              outage_endpoints: set[str] | None = None,
              cooldowns: dict[str, float] | None = None,
              opener: Any = None) -> dict[str, str]:
    """``{tt id: QID}`` for the IMDb IDs Wikidata carries as P345.

    Batched SPARQL (200 per query) over ``wikimedia.SPARQL_CHAIN`` under the
    machine-wide SPARQL pacer. When several items claim one IMDb ID the
    lowest QID wins, for determinism. A failed batch is skipped, so an
    outage costs coverage for one run rather than aborting it; each skipped
    batch logs one warning with its size, so lost coverage is not mistaken
    for "no matches". The tt id is only a foreign key: what comes back is
    Wikidata's. Extracted from eidr-dq ``resolve_imdb_batch``; BMR-Review
    looks the same thing up one ID at a time through the Action API search.
    """
    # A set beside the list keeps first-seen order with O(1) membership: the
    # caller passes every IMDb id missing from its cache in one call, so a
    # list scan here was quadratic before the first request went out.
    clean: list[str] = []
    seen: set[str] = set()
    for raw in imdb_ids:
        tt = str(raw or "").strip().lower()
        if tt.startswith("tt") and tt[2:].isdigit() and tt not in seen:
            seen.add(tt)
            clean.append(tt)
    memo = outage_endpoints if outage_endpoints is not None else set()
    cooling = cooldowns if cooldowns is not None else {}
    pace = pacer if pacer is not None else _wm.sparql_pacer()
    out: dict[str, str] = {}
    n_batches = (len(clean) + batch_size - 1) // batch_size
    for i in range(0, len(clean), batch_size):
        batch = clean[i:i + batch_size]
        values = " ".join(f'"{tt}"' for tt in batch)
        query = (_wm.SPARQL_PREFIXES + "SELECT ?imdb ?item WHERE { VALUES ?imdb { "
                 + values + " } ?item wdt:P345 ?imdb . }")
        bindings, used = _wm.sparql_select(
            query, user_agent=user_agent, pacer=pace, timeout=timeout,
            outage_endpoints=memo, cooldowns=cooling, op_label="wikidata imdb_qids",
            opener=opener)
        if used is None:
            # The return shape stays {tt: qid} (a failed-batch out-parameter
            # is new public surface and waits for a consumer to ask), so the
            # loss is made visible here, in this function's own logger.
            log.warning("wikidata imdb_qids: batch %d/%d (%d ids) failed on every "
                        "endpoint; those ids are unresolved",
                        i // batch_size + 1, n_batches, len(batch))
        for b in bindings:
            tt = (b.get("imdb") or {}).get("value", "")
            qid = (b.get("item") or {}).get("value", "").rsplit("/", 1)[-1]
            if tt and _QID.fullmatch(qid or ""):
                prev = out.get(tt)
                if prev is None or int(qid[1:]) < int(prev[1:]):
                    out[tt] = qid
    return out
