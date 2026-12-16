"""The scorer's Alt ID comparison keys a domain by its declared group.

Tested through the public comparator, and against a pair the list does not
name, because the wrong answer is silent both ways: no fold hides a duplicate,
a fold too wide joins two works.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

pytest.importorskip("rapidfuzz")  # the comparator's own dependency (the compare extra)

from eidr_core.compare import alt_source, cmp_alt_ids, set_params  # noqa: E402
from eidr_core.compare.spec import load_spec  # noqa: E402


@pytest.fixture(autouse=True)
def _spec_params():
    # Restored after the test by tests/conftest.py's autouse fixture.
    set_params(SimpleNamespace(**load_spec()))


def _alt(domain, value, id_type="Proprietary", relation="IsSameAs"):
    return SimpleNamespace(id_type=id_type, domain=domain, value=value, relation=relation)


def _rec(*alts):
    return SimpleNamespace(alt_ids=list(alts))


def test_the_two_spellings_are_one_source():
    assert alt_source(_alt("wbd.com/MPM", "1")) == alt_source(_alt("WarnerBros.com/mpm", "1"))
    assert alt_source(_alt("wbd.com/MPM", "1")) == "warnerbros.com/mpm"
    # ...and nothing else moved: the full domain is still the namespace.
    assert alt_source(_alt("themoviedb.org/movie", "1")) != alt_source(
        _alt("themoviedb.org/tv", "1"))
    assert alt_source(_alt("wbd.com", "1")) == "wbd.com"


def test_a_domain_written_in_the_type_column_takes_the_same_fold():
    # With no Domain the type is the namespace (some submissions write it so).
    typed = _alt("", "1", id_type="wbd.com/MPM")
    assert alt_source(typed) == alt_source(_alt("warnerbros.com/MPM", "1"))
    # A named type in no group is untouched, and an opaque one still has no source.
    assert alt_source(_alt("", "tt1", id_type="IMDB")) == "imdb"
    assert alt_source(_alt("", "x", id_type="Proprietary")) is None


def test_same_number_under_the_two_spellings_agrees_like_one_domain():
    across = cmp_alt_ids(_rec(_alt("wbd.com/MPM", "2012345")),
                         _rec(_alt("warnerbros.com/MPM", "2012345")))
    within = cmp_alt_ids(_rec(_alt("warnerbros.com/MPM", "2012345")),
                         _rec(_alt("warnerbros.com/MPM", "2012345")))
    assert across == within


def test_different_numbers_under_the_two_spellings_conflict_like_one_domain():
    across = cmp_alt_ids(_rec(_alt("wbd.com/MPM", "2012345")),
                         _rec(_alt("warnerbros.com/MPM", "2099999")))
    within = cmp_alt_ids(_rec(_alt("warnerbros.com/MPM", "2012345")),
                         _rec(_alt("warnerbros.com/MPM", "2099999")))
    unrelated = cmp_alt_ids(_rec(_alt("wbd.com/MPM", "2012345")),
                            _rec(_alt("themoviedb.org/movie", "2099999")))
    assert across == within
    assert across != unrelated
