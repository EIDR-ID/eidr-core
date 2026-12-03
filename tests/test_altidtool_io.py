"""AltIDTool format: the strict feed parser and the edit-file superset.

Why (2026-09-11): python-tools' ``AltIDTool`` reads removal lines (1 or 2
columns, or an empty value) that the v1 spec never described, so a vendored
``altidtool_io`` would have broken its removal path. ``parse_edit_line`` is
the superset; ``parse_line`` stays strict so a feed generator can never emit
a removal by accident. Both directions are pinned here.

Spec v1.6 (operator ruling 2026-10-19) narrowed removals to two valid forms
-- a named type, and Proprietary with its domain -- and refuses the rest,
every spelling of remove-all first among them.
"""
from __future__ import annotations

import pytest

from eidr_core.altidtool_io import (
    AltIdRemoval,
    AltIdRow,
    format_line,
    format_removal,
    parse_edit_line,
    parse_line,
)

ID = "10.5240/7791-8534-2C23-9030-8610-5"


@pytest.mark.parametrize("line,expected", [
    (f"{ID}\tIMDB\ttt0133093", AltIdRow(ID, "IMDB", "tt0133093")),
    (f"{ID}\tProprietary\t603\tthemoviedb.org/movie",
     AltIdRow(ID, "Proprietary", "603", "themoviedb.org/movie")),
    (f"{ID}\tIMDB\ttt9999999\t\tDeprecated", AltIdRow(ID, "IMDB", "tt9999999", "", "Deprecated")),
    (f"{ID}\tIMDB\ttt0133093\t\t", AltIdRow(ID, "IMDB", "tt0133093")),   # fixed-5 dialect
])
def test_parse_line_accepts_the_three_widths_and_the_fixed_five_dialect(line, expected):
    assert parse_line(line) == expected
    assert parse_edit_line(line) == expected


@pytest.mark.parametrize("line", [ID, f"{ID}\tIMDB", "a\tb\tc\td\te\tf"])
def test_parse_line_stays_strict(line):
    with pytest.raises(ValueError, match="not an AltIDTool line"):
        parse_line(line)


# Dictionary audit 2026-10-02; 0.68.0. Both of these used to come back as
# rows: an empty Value as value='' (a removal handed to addition-only code)
# and a // comment with the comment text as the EIDR ID. parse_edit_line
# reads the same lines as a removal and a comment; that is unchanged.
@pytest.mark.parametrize("line", [
    f"{ID}\tIMDB\t",            # three columns, empty Value: a removal per the spec
    f"{ID}\tIMDB\t \t",         # whitespace-only Value is empty too
    f"{ID}\tIMDB\t\t\t",        # fixed-5 dialect with no Value
])
def test_parse_line_refuses_an_empty_value(line):
    with pytest.raises(ValueError, match="empty Value"):
        parse_line(line)
    assert parse_edit_line(line) == AltIdRemoval(ID, "IMDB")


@pytest.mark.parametrize("line", ["// c\tx\ty", "  // note\tIMDB\ttt1\n"])
def test_parse_line_refuses_a_comment(line):
    with pytest.raises(ValueError, match="comment"):
        parse_line(line)
    assert parse_edit_line(line) is None


@pytest.mark.parametrize("line,expected", [
    (f"{ID}\tIMDB\r\n", AltIdRemoval(ID, "IMDB")),       # remove every IMDB
    (f"{ID}\tIMDB\t", AltIdRemoval(ID, "IMDB")),         # empty value == removal of the type
    (f"  {ID}  \t IMDB \t tt0133093 ", AltIdRow(ID, "IMDB", "tt0133093")),  # per-column trim
    ("", None), ("   \n", None), ("// a comment\n", None),
])
def test_parse_edit_line_reads_removals_and_comments(line, expected):
    assert parse_edit_line(line) == expected


# Spec v1.6, operator ruling 2026-10-19: "Refuse removing all alt IDs. The
# pattern ID<tab>Proprietary<tab><tab>Domain should remove all IDs of that
# domain only (Proprietary by itself without a domain should be refused)."
# Every removal the ruling leaves valid is pinned first, then every refused
# spelling. A refused line used to come back as a removal that removed MORE
# than its author meant, which is silent until the registry has lost the IDs.

@pytest.mark.parametrize("line,expected", [
    # Named-type removals are unchanged, in every width that means them.
    (f"{ID}\tIMDB", AltIdRemoval(ID, "IMDB")),
    (f"{ID}\tISAN\t", AltIdRemoval(ID, "ISAN")),
    (f"{ID}\tIMDB\t\t\t", AltIdRemoval(ID, "IMDB")),                # fixed-5, no value
    # The domain-scoped Proprietary removal, the one new valid form.
    (f"{ID}\tProprietary\t\tthemoviedb.org/movie",
     AltIdRemoval(ID, "Proprietary", "themoviedb.org/movie")),
    (f"{ID}\tProprietary\t\tthemoviedb.org/movie\t",                # fixed-5 trailing tab
     AltIdRemoval(ID, "Proprietary", "themoviedb.org/movie")),
    (f"{ID}\t proprietary \t \t wikidata.org \n",                   # case and per-column trim
     AltIdRemoval(ID, "proprietary", "wikidata.org")),
])
def test_parse_edit_line_valid_removals(line, expected):
    assert parse_edit_line(line) == expected


def test_a_named_type_removal_carries_no_domain():
    # A caller matching on domain must see '' for a named type, so the two
    # shapes are told apart by the field, not by the type string alone.
    removal = parse_edit_line(f"{ID}\tIMDB")
    assert isinstance(removal, AltIdRemoval) and removal.domain == ""


@pytest.mark.parametrize("line", [
    ID,                                   # one column
    f"{ID}\n",
    f"{ID}\t",                            # stray tab
    f"{ID}\t\t",                          # stray tabs
    f"{ID}\t\t\t",
    f"{ID}\t\t\t\t",
    f"{ID}\t \t ",                        # whitespace-only Type and Value
    f"{ID}\t\t\tthemoviedb.org/movie",    # a domain with no type
    f"{ID}\t\t\t\tDeprecated",            # a relation with no type
])
def test_parse_edit_line_refuses_every_remove_all(line):
    with pytest.raises(ValueError, match="no Type would remove every Alt ID"):
        parse_edit_line(line)


@pytest.mark.parametrize("line", [
    f"{ID}\tProprietary",
    f"{ID}\tProprietary\t",
    f"{ID}\tProprietary\t\t",
    f"{ID}\tProprietary\t\t\t",
    f"{ID}\tPROPRIETARY",                 # the type compares without case
])
def test_parse_edit_line_refuses_proprietary_without_a_domain(line):
    with pytest.raises(ValueError, match="must name its Domain"):
        parse_edit_line(line)


def test_parse_edit_line_refuses_a_domain_on_a_named_type_removal():
    # Before v1.6 the domain was dropped and the WHOLE type was removed.
    with pytest.raises(ValueError, match="Proprietary removals only"):
        parse_edit_line(f"{ID}\tIMDB\t\timdb.com")


@pytest.mark.parametrize("line", [
    f"{ID}\tIMDB\t\t\tDeprecated",
    f"{ID}\tProprietary\t\twikidata.org\tIsSameAs",
])
def test_parse_edit_line_refuses_a_relation_on_a_removal(line):
    # Before v1.6 the relation was dropped and every relation's IDs removed.
    with pytest.raises(ValueError, match="carries no Relation"):
        parse_edit_line(line)


@pytest.mark.parametrize("line", [
    f"{ID}\t\ttt0133093",
    f"{ID}\t\t603\tthemoviedb.org/movie",
])
def test_parse_edit_line_refuses_a_value_with_no_type(line):
    # Dictionary audit 2026-10-02: this came back as an AltIdRow with an
    # empty Type, which the AltIDTool cannot place.
    with pytest.raises(ValueError, match="a Value with no Type"):
        parse_edit_line(line)


def test_alt_id_removal_still_constructs_without_a_domain():
    # The domain field was added with a default (v1.6) so existing
    # constructors and attribute readers keep working.
    assert AltIdRemoval(ID, "IMDB") == AltIdRemoval(ID, "IMDB", "")
    assert AltIdRemoval(ID, "IMDB").alt_type == "IMDB"


def test_parse_edit_line_refuses_a_line_without_an_id_and_over_five_columns():
    with pytest.raises(ValueError, match="no EIDR ID"):
        parse_edit_line("\tIMDB\ttt1")
    with pytest.raises(ValueError, match="6 columns"):
        parse_edit_line("a\tb\tc\td\te\tf")


@pytest.mark.parametrize("line", ["\tIMDB\ttt1", "  \tIMDB\ttt1", "\tIMDB\ttt1\t\t"])
def test_parse_line_refuses_an_addition_with_no_eidr_id(line):
    """FCR BR-09: parse_line returned an addition with an empty EIDR ID,
    which the AltIDTool cannot place; it now refuses with parse_edit_line's
    message, so both parsers refuse the same line the same way."""
    for parser in (parse_line, parse_edit_line):
        with pytest.raises(ValueError, match="no EIDR ID in column 1"):
            parser(line)


def test_the_parsers_differ_on_padding_exactly_as_documented():
    """FCR BR-09 (owner ruling 2026-12-02): parse_line returns columns
    verbatim, because eidr-wikidata reads back what format_line wrote and
    probes the mirror with those values; parse_edit_line trims, as the
    AltIDTool does. Pinned so neither drifts toward the other unnoticed."""
    line = f" {ID} \tIMDB \t tt123 \t\t"
    assert parse_line(line) == AltIdRow(f" {ID} ", "IMDB ", " tt123 ", "", "")
    assert parse_edit_line(line) == AltIdRow(ID, "IMDB", "tt123")
    padded = AltIdRow(ID, "IMDB", " tt123 ")
    assert parse_line(format_line(*padded)) == padded


def test_format_line_round_trips_through_both_parsers():
    for row in (AltIdRow(ID, "IMDB", "tt1"),
                AltIdRow(ID, "Proprietary", "Q42", "wikidata.org", "IsEntirelyContainedBy"),
                AltIdRow(ID, "IMDB", "tt2", "", "Deprecated")):
        line = format_line(*row)
        assert parse_line(line) == row and parse_edit_line(line) == row


# -- format_removal: the writer for the two removal forms (eidr-imdb R4.1g,
# 2026-11-24). The writer and parse_edit_line must never disagree, so each
# direction is tested against the other rather than against a copied rule:
# every valid removal the parser reads is reproduced by the writer, and
# every form the spec refuses is refused by both.

@pytest.mark.parametrize("alt_type,domain,line", [
    ("IMDB", "", f"{ID}\tIMDB"),
    ("ISAN", "", f"{ID}\tISAN"),
    ("Proprietary", "themoviedb.org/movie", f"{ID}\tProprietary\t\tthemoviedb.org/movie"),
    ("proprietary", "wikidata.org", f"{ID}\tproprietary\t\twikidata.org"),
])
def test_format_removal_writes_the_two_v16_forms_and_round_trips(alt_type, domain, line):
    assert format_removal(ID, alt_type, domain) == line
    assert parse_edit_line(line) == AltIdRemoval(ID, alt_type, domain)


@pytest.mark.parametrize("line", [
    # Every spelling parse_edit_line accepts as a removal (the valid-removal
    # table above): the writer rebuilds it from the parsed fields, and the
    # rebuilt line parses to the same removal.
    f"{ID}\tIMDB", f"{ID}\tISAN\t", f"{ID}\tIMDB\t\t\t",
    f"{ID}\tProprietary\t\tthemoviedb.org/movie",
    f"{ID}\tProprietary\t\tthemoviedb.org/movie\t",
    f"{ID}\t proprietary \t \t wikidata.org \n",
])
def test_every_removal_the_parser_reads_the_writer_reproduces(line):
    parsed = parse_edit_line(line)
    assert isinstance(parsed, AltIdRemoval)
    assert parse_edit_line(format_removal(*parsed)) == parsed


@pytest.mark.parametrize("line", [
    # The refused table above, every spelling: none of them can come out of
    # the writer, whatever fields a caller passes. Splitting the line into
    # (id, type, domain) the way the columns read and handing those to the
    # writer must raise, because the writer composes only lines the parser
    # accepts and a refused line has no accepted spelling.
    f"{ID}\t", f"{ID}\t\t", f"{ID}\t\t\tthemoviedb.org/movie",
    f"{ID}\tProprietary", f"{ID}\tPROPRIETARY", f"{ID}\tProprietary\t\t",
    f"{ID}\tIMDB\t\timdb.com",
])
def test_every_removal_the_parser_refuses_the_writer_refuses(line):
    with pytest.raises(ValueError):
        parse_edit_line(line)
    cols = (line.split("\t") + ["", "", ""])[:4]
    with pytest.raises(ValueError):
        format_removal(cols[0], cols[1], cols[3])


@pytest.mark.parametrize("alt_type,domain,match", [
    ("", "", "no Type would remove every Alt ID"),                 # ID<TAB>
    ("", "themoviedb.org/movie", "no Type would remove every Alt ID"),
    ("Proprietary", "", "must name its Domain"),
    ("PROPRIETARY", "", "must name its Domain"),
    ("IMDB", "imdb.com", "Proprietary removals only"),
])
def test_format_removal_refuses_what_v16_refuses_with_the_parsers_reason(
        alt_type, domain, match):
    with pytest.raises(ValueError, match=match):
        format_removal(ID, alt_type, domain)


@pytest.mark.parametrize("eidr_id,alt_type,domain", [
    (ID, "IMDB\t", ""), (ID, "IM\nDB", ""), (f"{ID}\r", "IMDB", ""),
    (ID, "Proprietary", "wiki\tdata.org"), (ID, "Proprietary", "wikidata.org\n"),
])
def test_format_removal_refuses_a_tab_or_line_break_in_any_field(eidr_id, alt_type, domain):
    # An interior newline would split the line in the file, and the parser,
    # which reads one line at a time, could never see that.
    with pytest.raises(ValueError, match="tab or line break"):
        format_removal(eidr_id, alt_type, domain)


@pytest.mark.parametrize("eidr_id,alt_type,domain", [
    (ID, " IMDB", ""),                         # the reader trims: would not read back
    (f" {ID}", "IMDB", ""),
    (ID, "Proprietary", " wikidata.org"),
    ("// note", "IMDB", ""),                  # the reader takes it for a comment
])
def test_format_removal_refuses_fields_that_would_read_back_differently(
        eidr_id, alt_type, domain):
    with pytest.raises(ValueError, match="would read back as"):
        format_removal(eidr_id, alt_type, domain)


@pytest.mark.parametrize("eidr_id,alt_type,domain", [
    ("", "IMDB", ""),                          # no EIDR ID
    (ID, "Proprietary", "   "),                # whitespace-only domain is no domain
])
def test_format_removal_refuses_an_empty_id_or_blank_domain(eidr_id, alt_type, domain):
    with pytest.raises(ValueError):
        format_removal(eidr_id, alt_type, domain)


def test_a_line_from_format_removal_is_never_an_addition_to_parse_line():
    # parse_line stays strict: a feed generator handed a removal line by
    # mistake must still fail loudly.
    with pytest.raises(ValueError):
        parse_line(format_removal(ID, "IMDB"))


# -- 2026-11-28: emission_problem's new refusals, offered_once, the extracted
# eidr-wikidata checks. Each wrong answer here is silent: a line the registry
# refuses is written, or a value is dropped or changed without a report.

def test_the_relation_constant_equals_the_schema_enumeration():
    # The constant is a literal so the module vendors; merge reads the XSD.
    # A schema update that one side sees and the other does not fails here.
    from eidr_core.altidtool_io import ALT_ID_RELATIONS
    from eidr_core.merge import _enumeration
    assert _enumeration("alternateIDRelationType") == ALT_ID_RELATIONS


@pytest.mark.parametrize("alt_type", ["ShortDOI", "shortdoi", " SHORTDOI "])
def test_emission_problem_refuses_a_supplied_short_doi(alt_type):
    from eidr_core.altidtool_io import emission_problem
    problem = emission_problem(AltIdRow(ID, alt_type, "10/abc12"))
    assert problem is not None and problem[0] == "ALT_ID_SYSTEM_ASSIGNED"


@pytest.mark.parametrize("relation", ["Q42", "wikidata.org", "1368337", "isSameAs",
                                      "deprecated", "Is Same As"])
def test_emission_problem_refuses_a_relation_outside_the_schema(relation):
    # BMRtoAltID's case (2026-11-28): this row used to come back None and be
    # written, and the registry refused the line.
    from eidr_core.altidtool_io import emission_problem
    problem = emission_problem(AltIdRow(ID, "IMDB", "tt0133093", "", relation))
    assert problem is not None and problem[0] == "ALT_ID_INVALID_RELATION"


@pytest.mark.parametrize("relation", ["", "   ", "IsSameAs", " Deprecated ", "IsDerivedFrom"])
def test_emission_problem_accepts_blank_and_every_schema_relation(relation):
    from eidr_core.altidtool_io import emission_problem
    assert emission_problem(AltIdRow(ID, "IMDB", "tt0133093", "", relation)) is None


def test_emission_problem_reports_a_source_defect_before_the_transport_limit():
    from eidr_core.altidtool_io import emission_problem
    assert emission_problem(AltIdRow(ID, "ShortDOI", "10/é"))[0] == "ALT_ID_SYSTEM_ASSIGNED"
    assert emission_problem(AltIdRow(ID, "IMDB", "tt1", "", "Ré"))[0] == \
        "ALT_ID_INVALID_RELATION"


def test_offered_once_drops_exact_repeats_and_names_values_under_two_relations():
    from eidr_core.altidtool_io import AltId, offered_once
    a = AltId("IMDB", "", "tt1")
    b = AltId("IMDB", "", "tt2", "Deprecated")
    unique, split = offered_once([a, a._replace(relation="IsSameAs"), b,
                                  b._replace(relation="deprecated"),
                                  a._replace(relation="Deprecated")])
    assert unique == [a, b, a._replace(relation="Deprecated")]   # first occurrence wins
    assert split == frozenset({("IMDB", "", "tt1")})


def test_offered_once_never_puts_a_blank_value_in_split():
    # C5's semantics, kept: a blank value is the emission check's to refuse,
    # so naming it here too would report one defect twice.
    from eidr_core.altidtool_io import AltId, offered_once
    blank = AltId("IMDB", "", "")
    unique, split = offered_once([blank, blank._replace(relation="Deprecated")])
    assert len(unique) == 2 and split == frozenset()


# 2026-11-29 (BMRtoAltID's handoff of 2026-11-28, section 4): of repeats that
# differ only in the case of their relation, the copy the registry accepts is
# kept whatever the column order. Before, `deprecated`, `Deprecated` kept the
# first, which emission_problem refuses, so C5 wrote nothing. A wrong keep is
# silent: the row looks handled and one valid Alt ID is gone.

@pytest.mark.parametrize("order", [("Deprecated", "deprecated"), ("deprecated", "Deprecated")])
def test_offered_once_keeps_the_schema_spelling_in_either_column_order(order):
    from eidr_core.altidtool_io import AltId, emission_problem, offered_once
    first, second = (AltId("IMDB", "", "tt1", rel, f"Alt ID {i}")
                     for i, rel in enumerate(order, 1))
    unique, split = offered_once([first, second])
    [kept] = unique
    assert kept.relation == "Deprecated" and split == frozenset()
    assert emission_problem(AltIdRow(ID, kept.alt_type, kept.value, kept.domain,
                                     kept.relation)) is None


def test_offered_once_keeps_the_first_slot_and_first_acceptable_copy():
    from eidr_core.altidtool_io import AltId, offered_once
    tmdb = AltId("Proprietary", "themoviedb.org/movie", "603")
    imdb = AltId("IMDB", "", "tt1", "deprecated", "Alt ID 1")
    later = [imdb._replace(relation="Deprecated", source="Alt ID 3"),
             imdb._replace(relation="Deprecated", source="Alt ID 4")]
    unique, _ = offered_once([imdb, tmdb, *later])
    # The kept copy takes the first occurrence's place, so no line moves,
    # and of two acceptable repeats the first is kept.
    assert unique == [later[0], tmdb]


def test_offered_once_counts_blank_as_acceptable_and_otherwise_keeps_the_first():
    from eidr_core.altidtool_io import AltId, offered_once
    a = AltId("IMDB", "", "tt1")
    # Blank is IsSameAs and the registry takes it: neither copy replaces it.
    assert offered_once([a, a._replace(relation="IsSameAs")])[0] == [a]
    # A miscased identity relation gives way to the blank that follows.
    assert offered_once([a._replace(relation="isSameAs"), a])[0] == [a]
    # No acceptable spelling at all: the first occurrence, as before.
    bad = [a._replace(relation="deprecated"), a._replace(relation="DEPRECATED")]
    assert offered_once(bad)[0] == [bad[0]]


# eidr-wikidata's own cases (tests/test_bmr/test_altidtool_validation.py,
# rules 1 and 4), on the extracted functions.

@pytest.mark.parametrize("value,reason", [
    ('Entity["Movie", "MoiEtMonBlanc::9h8j3"]', "internal whitespace"),
    ('Entity["Movie","MoiEtMonBlanc::9h8j3"]', "invalid URI characters"),
    ("Entity(x", None),
    ("Entity[x", "invalid URI characters"),
    ("abc def", "internal whitespace"),
    ("a|b", "invalid URI characters"),
    ("a\\b", "invalid URI characters"),
    ("a^b", "invalid URI characters"),
    ("a`b", "invalid URI characters"),
    ("<a>", "invalid URI characters"),
    ("  ", "empty value"),
    ("123456", None),
    (" 123456 ", None),            # trimmed first, as validate_alt_id does
    ("movies/x-1931", None),
])
def test_value_uri_problem(value, reason):
    from eidr_core.altidtool_io import value_uri_problem
    got = value_uri_problem(value)
    assert (got is None) if reason is None else (got is not None and got.startswith(reason))


@pytest.mark.parametrize("given,expected", [
    (("AMG", "v123456"), ("AMG", "V123456", "")),
    (("AMG", "e12"), ("AMG", "E12", "")),
    (("AMG", ""), ("AMG", "", "")),
    (("ISAN", "0000-0001-B8CF"), ("Proprietary", "0000-0001-B8CF", "isan.org/serial")),
    (("ISAN", "0000 0001 B8CF"), ("Proprietary", "0000 0001 B8CF", "isan.org/serial")),
    (("ISAN", "0000-0001-B8CF-0000-Q"), ("ISAN", "0000-0001-B8CF-0000-Q", "")),
    (("IMDB", "tt0133093"), ("IMDB", "tt0133093", "")),
])
def test_apply_altid_corrections(given, expected):
    from eidr_core.altidtool_io import apply_altid_corrections
    assert apply_altid_corrections(*given) == expected
