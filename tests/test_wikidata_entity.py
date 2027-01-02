"""external.wikidata (C8 part 2, 0.64.0) and bmr_rows.cap_credits: the rules
whose breach yields a plausible wrong value -- a deprecated date or cast
member, a territory-specific date passed off as the release, a cut cast list
used for matching."""
from __future__ import annotations

import pytest

from eidr_core import bmr_rows
from eidr_core.external import wikidata as WD


def item(q, rank="normal", refs=()):
    c = {"rank": rank, "mainsnak": {"snaktype": "value", "datavalue": {
        "type": "wikibase-entityid", "value": {"id": q}}}}
    if refs:
        c["references"] = [{"snaks": {p: [{"datavalue": {"value": {"id": v}}}] for p, v in refs}}]
    return c


def time_(t, prec=11, rank="normal", territory=False):
    c = {"rank": rank, "mainsnak": {"datavalue": {"type": "time",
                                                  "value": {"time": t, "precision": prec}}}}
    if territory:
        c["qualifiers"] = {"P291": [{"datavalue": {}}]}
    return c


def string(v, prop_type="external-id"):
    return {"rank": "normal", "mainsnak": {"datavalue": {"type": prop_type, "value": v}}}


def test_release_date_tiers_and_the_p580_exception():
    e = {"claims": {"P577": [time_("+1999-03-31T00:00:00Z", rank="deprecated"),
                             time_("+1999-05-01T00:00:00Z", territory=True),
                             time_("+1999-04-02T00:00:00Z")]}}
    assert WD.release_date(e) == WD.ReleaseDate("1999-04-02", False, "P577")
    only_terr = {"claims": {"P577": [time_("+1999-05-01T00:00:00Z", territory=True)]}}
    assert WD.release_date(only_terr) == WD.ReleaseDate("1999-05-01", True, "P577+P291")
    start = {"claims": {"P580": [time_("+2001-00-00T00:00:00Z", prec=9)]}}
    assert WD.release_date(start, "Movie") == WD.ReleaseDate("2001", True, "P580")
    assert WD.release_date(start, "Series").estimate is False      # the first broadcast
    made = {"claims": {"P571": [time_("+1990-01-01T00:00:00Z")]}}
    assert WD.release_date(made).estimate is True


def test_the_earliest_of_several_territory_dates():
    e = {"claims": {"P577": [time_("+1999-05-01T00:00:00Z", territory=True, rank="preferred"),
                             time_("+1998-11-20T00:00:00Z", territory=True),
                             time_("+1997-01-01T00:00:00Z", territory=True, rank="deprecated")]}}
    assert WD.release_date(e) == WD.ReleaseDate("1998-11-20", True, "P577+P291")


def test_a_value_wikidata_marks_as_uncertain_is_provisional():
    # Operator, 2027-01-01: a value the source itself marks as estimated is
    # marked by us too. The plain twin shows that the mark decides, not the
    # property; "near" is for places and "official" is no doubt at all.
    def marked(claim, prop, q):
        return {**claim, "qualifiers": {prop: [{"datavalue": {"value": {"id": q}}}]}}
    plain = time_("+1912-00-00T00:00:00Z", prec=9)
    length = {"rank": "normal", "mainsnak": {"datavalue": {"type": "quantity", "value": {
        "amount": "+12", "unit": "http://www.wikidata.org/entity/Q7727"}}}}
    for prop, q, want in (("P1480", "Q5727902", True), ("P5102", "Q56644435", True),
                          ("P1480", "Q21818619", False), ("P1810", "Q5727902", False)):
        e = {"claims": {"P577": [marked(plain, prop, q)], "P2047": [marked(length, prop, q)]}}
        assert WD.release_date(e) == WD.ReleaseDate("1912", want, "P577")
        assert WD.duration_is_uncertain(e) is want
        assert WD.bmr_facts(e)["Registrant Extra"] == ("RD:Pro; AL:Pro;" if want else "")
    # The mark of a statement that is not used says nothing about the value.
    e = {"claims": {"P577": [plain], "P2047": [length, marked(length, "P1480", "Q5727902")]}}
    assert WD.bmr_facts(e)["Registrant Extra"] == ""
    # A length that cannot be stated carries no mark.
    zero = {**length, "mainsnak": {"datavalue": {"type": "quantity", "value": {
        "amount": "+0", "unit": "http://www.wikidata.org/entity/Q7727"}}}}
    e = {"claims": {"P2047": [marked(zero, "P1480", "Q5727902")]}}
    assert WD.bmr_facts(e)["Registrant Extra"] == ""


def test_a_range_is_uncertain_but_the_editors_default_range_is_not():
    # +/- 1 on a number and ``after`` 1 on a date were saved by software, not
    # stated by anybody; marking them would mark direct values.
    def length(lower, upper):
        return {"claims": {"P2047": [{"rank": "normal", "mainsnak": {"datavalue": {
            "type": "quantity", "value": {"amount": "+57.5", "lowerBound": lower,
                                          "upperBound": upper,
                                          "unit": "http://www.wikidata.org/entity/Q7727"}}}}]}}
    for lower, upper, want in (("+47", "+68", True), ("+57.5", "+60", True), ("+50", "+57.5", True),
                               ("+56.5", "+58.5", False), ("+57.5", "+57.5", False),
                               (None, None, False)):
        assert WD.duration_is_uncertain(length(lower, upper)) is want
    for before, after, want in ((0, 0, False), (0, 1, False), (1, 0, False),
                                (0, 2, True), (5, 0, True)):
        c = time_("+1968-01-01T00:00:00Z", prec=9)
        c["mainsnak"]["datavalue"]["value"].update(before=before, after=after)
        assert WD.release_date({"claims": {"P577": [c]}}).estimate is want


def test_deprecated_is_dropped_and_preferred_comes_first():
    e = {"claims": {"P161": [item("Q1"), item("Q2", "deprecated"), item("Q3", "preferred")]}}
    assert WD.item_ids(e, "P161") == ["Q3", "Q1"]


def test_duration_units_and_title_fallback():
    def dur(amount, unit):
        return {"claims": {"P2047": [{"rank": "normal", "mainsnak": {"datavalue": {
            "type": "quantity", "value": {"amount": amount,
                                          "unit": f"http://www.wikidata.org/entity/{unit}"}}}}]}}
    assert WD.duration_minutes(dur("+90", "Q7727")) == 90
    assert WD.duration_minutes(dur("+5400", "Q11574")) == 90
    assert WD.duration_minutes(dur("+1.5", "Q25235")) == 90
    # Operator, 2026-12-29: "Never round to zero." 21.36 seconds used to come
    # back as 0, which the registry refuses; it is no whole-minute length.
    for amount, unit in (("+21.36", "Q11574"), ("+9.42", "Q11574"), ("+0", "Q7727"),
                         ("+29.9", "Q11574"), ("-5", "Q7727")):
        assert WD.duration_minutes(dur(amount, unit)) is None, amount
    assert WD.duration_minutes(dur("+30", "Q11574")) is None  # rounds to 0 (banker's)
    assert WD.duration_minutes(dur("+31", "Q11574")) == 1
    assert WD.duration_seconds(dur("+21.36", "Q11574")) == 21.36
    assert WD.duration_seconds(dur("+90", "Q7727")) == 5400
    assert WD.duration_seconds(dur("+0", "Q7727")) is None
    assert WD.duration_seconds({"claims": {}}) is None
    assert WD.title({"labels": {"en": {"value": "Metropolis"}}}) == ("Metropolis", "en")
    p1476 = {"claims": {"P1476": [{"rank": "normal", "mainsnak": {"datavalue": {
        "type": "monolingualtext", "value": {"text": "Metropolis", "language": "de"}}}}]}}
    assert WD.title(p1476) == ("Metropolis", "de")
    assert WD.title({}) == ("", "und")


def _lengths(*parts):
    units = {"h": "Q25235", "m": "Q7727", "s": "Q11574", "day": "Q573"}
    out = []
    for amount, unit, *more in parts:
        c = {"rank": "normal", "mainsnak": {"datavalue": {"type": "quantity", "value": {
            "amount": f"{amount:+}", "unit": f"http://www.wikidata.org/entity/{units[unit]}"}}}}
        c.update(*more)
        out.append(c)
    return {"claims": {"P2047": out}}


@pytest.mark.parametrize("parts, seconds", [
    ([(2, "h"), (45, "m")], 9900),                      # Q212451 read as 120 minutes
    ([(0, "h"), (28, "m"), (50, "s")], 1730),           # read as no length
    ([(19, "m"), (48, "s")], 1188),
    ([(1, "h", {"rank": "preferred"}), (50, "m")], 3600),   # the preferred one is the claim
])
def test_one_length_split_over_its_units_is_added_up(parts, seconds):
    assert WD.duration_seconds(_lengths(*parts)) == seconds


@pytest.mark.parametrize("parts, minutes", [
    ([(50, "m"), (1, "h")], 50),                        # two claims: three Star Trek episodes
    ([(30, "m"), (5, "h")], 30),
    ([(2, "h"), (120, "m")], 120),                      # the same length said twice
    ([(1, "h"), (45, "m"), (50, "m")], 60),             # a unit twice
    ([(1, "h"), (45, "m", {"qualifiers": {"P518": [{}]}})], 60),
    ([(1, "h"), (1, "day")], 60),                       # a statement that cannot be read
])
def test_statements_that_may_be_two_claims_give_the_first(parts, minutes):
    assert WD.duration_minutes(_lengths(*parts)) == minutes


def test_alternate_titles_fold_case_and_punctuation_against_the_title():
    e = {"aliases": {"en": [{"value": "metropolis!"}, {"value": "City of Tomorrow"}]},
         "labels": {"fr": {"value": "Métropolis"}, "de": {"value": "City of tomorrow"}}}
    assert WD.alternate_titles(e, "Metropolis") == [
        ("City of Tomorrow", "en"), ("Métropolis", "fr")]


def test_references_name_where_wikidata_got_a_value():
    c = item("Q5", refs=[("P248", "Q37312"), ("P143", "Q328")])
    assert WD.references(c) == [("P248", "Q37312"), ("P143", "Q328")]


def test_bmr_facts_keeps_the_full_cast_and_cap_credits_cuts_it_for_a_sheet():
    cast = [item(f"Q{100 + i}") for i in range(7)]
    e = {"labels": {"en": {"value": "Film"}},
         "claims": {"P161": cast, "P57": [item("Q1"), item("Q2"), item("Q3")],
                    "P364": [item("Q1860")], "P495": [item("Q15180")],
                    "P577": [time_("+1927-01-10T00:00:00Z")]}}
    related = {f"Q{100 + i}": {"labels": {"en": {"value": f"Actor {i}"}}} for i in range(7)}
    related.update({q: {"labels": {"en": {"value": f"Dir {q}"}}} for q in ("Q1", "Q2", "Q3")})
    related["Q1860"] = {"claims": {"P218": [string("en")]}}
    related["Q15180"] = {"claims": {"P297": [string("SU")]}}
    f = WD.bmr_facts(e, related)
    assert len(f["Actor"]) == 7 and len(f["Director"]) == 3        # matching: everything
    assert f["Original Language"] == ["en"] and f["Country of Origin"] == ["SUHH"]
    assert f["Release Date"] == "1927-01-10" and f["Registrant Extra"] == ""
    d, a = bmr_rows.cap_credits(f["Director"], f["Actor"])           # a BMR row: 2 and 4
    assert d == ["Dir Q1", "Dir Q2"] and a == ["Actor 0", "Actor 1", "Actor 2", "Actor 3"]


def test_language_of_work_is_the_fallback_unless_original_language_is_no_value():
    rel = {"Q150": {"claims": {"P218": [string("fr")]}}}
    e = {"claims": {"P407": [item("Q150")]}}
    assert WD.bmr_facts(e, rel)["Original Language"] == ["fr"]
    nov = {"claims": {"P364": [{"rank": "normal", "mainsnak": {"snaktype": "novalue"}}],
                      "P407": [item("Q150")]}}
    assert WD.bmr_facts(nov, rel)["Original Language"] == []


def test_a_deprecated_identifier_is_published_only_when_it_was_retired():
    # Operator OD-43 (2026-10-18): Deprecated when it no longer resolves or
    # redirects; one deprecated as wrong for the work, or with no reason, is
    # dropped. Same decision as eidr-wikidata on 100 live deprecated P345s.
    def ext(v, rank="normal", reason=None):
        c = {"rank": rank, "mainsnak": {"datavalue": {"type": "external-id", "value": v}}}
        if reason:
            c["qualifiers"] = {"P2241": [{"datavalue": {"value": {"id": reason}}}]}
        return c
    e = {"claims": {"P345": [ext("tt1"), ext("tt2", "deprecated", "Q45403344"),
                             ext("tt3", "deprecated", "Q28091153"), ext("tt4", "deprecated"),
                             ext("tt1", "deprecated", "Q21441764")]}}
    assert WD.external_ids(e, "P345") == [("tt1", ""), ("tt2", "Deprecated")]


def test_a_deprecated_twin_listed_before_its_normal_statement_does_not_win():
    # claims() sorted only "preferred first", so deprecated and normal kept
    # statement order and external_ids kept whichever came first: a live tt
    # id listed after its own retired twin was published as Deprecated.
    # Deprecated now sorts last (preferred, normal, deprecated).
    def ext(v, rank="normal", reason=None):
        c = {"rank": rank, "mainsnak": {"datavalue": {"type": "external-id", "value": v}}}
        if reason:
            c["qualifiers"] = {"P2241": [{"datavalue": {"value": {"id": reason}}}]}
        return c
    e = {"claims": {"P345": [ext("tt1", "deprecated", "Q21441764"), ext("tt1")]}}
    assert WD.external_ids(e, "P345") == [("tt1", "")]
    ranks = [c["rank"] for c in WD.claims(
        {"claims": {"P1": [ext("a", "deprecated"), ext("b", "odd"), ext("c", "preferred"),
                           ext("d")]}}, "P1", include_deprecated=True)]
    assert ranks == ["preferred", "odd", "normal", "deprecated"]   # unknown rank = normal
