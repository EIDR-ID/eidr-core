"""Every EIDR ID in the golden corpus has a valid check character.

An invalid synthetic ID can silently take a fallback path, so a fixture
passes for a reason other than the one it names (compare-spec.md, history
entry 26: ``crosstype-family-gate-ineligible`` reached its Reject through
"no Family ID" because its parents' IDs did not validate). Nothing reports
that; the fixture stays green. So it is checked here.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from eidr_core.ids import is_valid_eidr_id

CORPUS = Path(__file__).resolve().parent.parent / "src" / "eidr_core" / "specs" / "golden_pairs"
_ID = re.compile(r"10\.5240/[0-9A-F]{4}(?:-[0-9A-F]{4}){4}-[0-9A-Z]")

# Fixtures whose LESSON is an invalid ID: {file stem: reason}. Empty today.
EXEMPT: dict[str, str] = {}

FIXTURES = sorted(CORPUS.glob("*.json"))


def test_the_corpus_is_found():
    # A moved directory must not turn the check below into zero cases.
    assert len(FIXTURES) >= 133


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.stem)
def test_every_eidr_id_validates(path):
    if path.stem in EXEMPT:
        pytest.skip(EXEMPT[path.stem])
    ids = set(_ID.findall(path.read_text(encoding="utf-8")))
    bad = sorted(i for i in ids if not is_valid_eidr_id(i))
    assert not bad, f"{path.name}: invalid check character in {bad}"


def test_the_pattern_sees_an_invalid_id():
    # The pattern and the validator must be able to fail: this ID was in the
    # corpus until 2.40.0 with the wrong check character.
    old = "10.5240/FEED-0001-0002-0003-0007-B"
    assert _ID.fullmatch(old) and not is_valid_eidr_id(old)
    assert is_valid_eidr_id("10.5240/FEED-0001-0002-0003-0007-G")
