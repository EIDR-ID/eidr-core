"""The declared list of equivalent Alt ID domains.

A wrong answer here is silent in both directions: a fold that does not happen
leaves duplicate records unseen (the same MPM number under two domains shares
"no" Alt ID), and a fold that happens too widely makes two different works
share one. So the tests pin the one ruled pair, that nothing else moves, and
that the three accessors agree with each other.
"""
from __future__ import annotations

import json
from importlib.resources import files

import pytest

from eidr_core import altidtool_io as io


def test_the_operators_pair_compares_equal_whatever_the_case():
    keys = {io.domain_key(d) for d in
            ("warnerbros.com/MPM", "wbd.com/MPM", "WBD.COM/mpm", "  Warnerbros.com/mpm ")}
    assert keys == {"warnerbros.com/mpm"}


@pytest.mark.parametrize("domain", [
    "themoviedb.org/movie", "themoviedb.org/tv", "warnerbros.com", "wbd.com",
    "warnerbros.com/MPM2", "wbd.com/MPM/x", "warnerbros./MPM", "IMDB",
])
def test_no_other_domain_moves(domain):
    # Only the trim and the case fold the portfolio already applied.
    assert io.domain_key(domain) == domain.strip().casefold()
    assert io.canonical_domain(domain) == domain
    assert io.equivalent_domains(domain) == (domain.casefold(),)


def test_blank_and_none():
    for nothing in (None, "", "   "):
        assert io.domain_key(nothing) == ""
        assert io.canonical_domain(nothing) == ""
        assert io.equivalent_domains(nothing) == ()


def test_the_canonical_form_is_shown_and_every_spelling_is_probed():
    assert io.canonical_domain("wbd.com/mpm") == "warnerbros.com/MPM"
    assert io.canonical_domain(" Warnerbros.com/MPM ") == "warnerbros.com/MPM"
    for domain in ("wbd.com/MPM", "warnerbros.com/MPM"):
        assert io.equivalent_domains(domain) == ("warnerbros.com/mpm", "wbd.com/mpm")


def test_the_three_accessors_agree_over_the_whole_file():
    # Two code paths that must agree are tested against each other: every
    # spelling of a group has the group's key, the canonical spelling keys to
    # itself, and the spellings of any member are the same tuple.
    raw = json.loads((files("eidr_core.altidtool_io") / "equivalent_domains.json")
                     .read_text(encoding="utf-8"))
    assert raw["groups"], "the file declares at least the ruled pair"
    seen: set[str] = set()
    for group in raw["groups"]:
        assert group["ruling"].strip(), "every group names the ruling it rests on"
        spellings = [group["canonical"], *group["equivalents"]]
        key = io.domain_key(group["canonical"])
        assert key == group["canonical"].casefold()
        for s in spellings:
            assert io.domain_key(s) == key
            assert io.canonical_domain(s) == group["canonical"]
            assert io.equivalent_domains(s) == tuple(x.casefold() for x in spellings)
            assert s.casefold() not in seen, "a domain belongs to one group"
            seen.add(s.casefold())


def test_a_domain_listed_in_two_groups_is_refused(monkeypatch, tmp_path):
    import importlib.resources as res

    bad = {"groups": [{"canonical": "a.com/x", "equivalents": ["b.com/x"], "ruling": "r"},
                      {"canonical": "c.com/x", "equivalents": ["B.com/x"], "ruling": "r"}]}
    (tmp_path / "equivalent_domains.json").write_text(json.dumps(bad), encoding="utf-8")
    monkeypatch.setattr(res, "files", lambda _name: tmp_path)
    io._domain_groups.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="twice"):
            io.domain_key("a.com/x")
    finally:
        io._domain_groups.cache_clear()
