"""JsonFactCache: persists across instances, honours refresh and ttl, and a
crash mid-store leaves the previous file (0.35.0)."""
import json

from eidr_core.external import FactCache, JsonFactCache


def test_round_trips_across_instances_and_is_a_fact_cache(tmp_path):
    p = tmp_path / "facts.json"
    c1 = JsonFactCache(p)
    assert isinstance(c1, FactCache)
    c1.store({("tmdb", "1"): {"status": "found", "facts": {"year": 1939}}})
    c2 = JsonFactCache(p)
    got = c2.load([("tmdb", "1"), ("tmdb", "2")])
    assert got == {("tmdb", "1"): {"status": "found", "facts": {"year": 1939}}}
    assert c2.load([("tmdb", "1")], refresh=True) == {}


def test_ttl_hides_old_entries_and_a_store_overwrites(tmp_path, monkeypatch):
    import eidr_core.external as ext
    p = tmp_path / "facts.json"
    now = [1_000.0]
    monkeypatch.setattr(ext.time, "time", lambda: now[0])
    c = JsonFactCache(p, ttl_seconds=60)
    c.store({("wd", "Q1"): {"status": "found", "facts": {}}})
    assert ("wd", "Q1") in c.load([("wd", "Q1")])
    now[0] += 61
    assert c.load([("wd", "Q1")]) == {}
    c.store({("wd", "Q1"): {"status": "found", "facts": {"x": 1}}})
    assert c.load([("wd", "Q1")])[("wd", "Q1")]["facts"] == {"x": 1}


def test_the_file_is_replaced_atomically(tmp_path):
    p = tmp_path / "facts.json"
    c = JsonFactCache(p)
    c.store({("a", "1"): {"status": "found", "facts": {}}})
    assert not (tmp_path / "facts.json.tmp").exists()
    with open(p, encoding="utf-8") as fh:
        assert json.load(fh)[0][:2] == ["a", "1"]


def test_an_unserialisable_store_leaves_cache_file_and_tmp_as_they_were(tmp_path):
    """store merged into the live dict before json.dump, so one bad value
    poisoned the cache (every later store raised) and left a .tmp behind
    (dictionary audit 2026-10-02; 0.68.0)."""
    import pytest

    p = tmp_path / "facts.json"
    c = JsonFactCache(p)
    good = {("a", "1"): {"status": "found", "facts": {}}}
    c.store(good)
    before = p.read_text(encoding="utf-8")

    with pytest.raises(TypeError):
        c.store({("a", "2"): {"status": "found", "facts": {"bad": object()}}})

    assert not (tmp_path / "facts.json.tmp").exists()
    assert p.read_text(encoding="utf-8") == before
    assert c.load([("a", "1"), ("a", "2")]) == good
    # The poisoning symptom: the NEXT, valid store must succeed.
    c.store({("a", "3"): {"status": "not_found", "facts": {}}})
    assert set(JsonFactCache(p).load([("a", "1"), ("a", "2"), ("a", "3")])) == {
        ("a", "1"), ("a", "3")}


def test_a_damaged_file_raises_naming_the_file_and_never_starts_empty(tmp_path):
    """A truncated or hand-edited facts.json raised a bare JSONDecodeError or
    unpack ValueError that named no file; starting empty instead would
    discard the stored facts silently."""
    import pytest

    truncated = tmp_path / "truncated.json"
    truncated.write_text('[["a","1",1.0,', encoding="utf-8")
    with pytest.raises(ValueError, match="delete or repair it") as err:
        JsonFactCache(truncated)
    assert str(truncated) in str(err.value)

    wrong_shape = tmp_path / "wrong_shape.json"
    wrong_shape.write_text('[["a","1"]]', encoding="utf-8")
    with pytest.raises(ValueError, match="delete or repair it") as err:
        JsonFactCache(wrong_shape)
    assert str(wrong_shape) in str(err.value)
