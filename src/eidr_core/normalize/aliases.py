"""
Word-alias normalisation (third-party WordAlias list + ordinals).

The list maps a submitted word to a canonical form applied token-by-token before
string-distance comparison. Two domains: CT (titles / company terms / symbols /
international name variants) and T (personal-name nicknames). Maps are made
idempotent: cycles in the source (e.g. & -> and -> &) are collapsed to a single
representative so repeated application is stable. The name map is CT + T
resolved together, so a chain that crosses the two domains is idempotent too
(tests/test_normalize_aliases.py pins both maps).

Symbols ('&', '+') are handled in normalize.py (-> "and") before tokenising, so
they are dropped from the token maps here.

The table (``data/word_alias.csv``) is required. A missing file raises
``RuntimeError`` at first use of the table, never at import. Until the Full
Code Review of 2026-12-02 (FCR core-AA-16) a missing file was swallowed and
both maps came back empty, which silently shifted every title and name key
while still looking plausible: the silent wrong answer this library's tests
exist to catch. Every install path ships the file (wheel package-data, the
vendoring tool's rglob, python-tools' vendored copy), so its absence is a
packaging defect, reported the way altidtool_io reports its vendored data.
"""
import csv
import functools
import os

# The public surface, as DICTIONARY.md documents it (2026-10-02).
# Star-imports (BMR-Review's shims use them) now take only these names,
# not the stdlib and third-party modules this file imports.
__all__ = [
    "ORDINALS",
    "alias_name",
    "alias_title",
]

_DATA = os.path.join(os.path.dirname(__file__), "data", "word_alias.csv")

# spelled ordinals -> cardinal digit (numeric ordinals like 1st/10th come from
# the CT list; roman numerals and spelled cardinals are handled in normalize)
ORDINALS = {
    "first": "1", "second": "2", "third": "3", "fourth": "4", "fifth": "5",
    "sixth": "6", "seventh": "7", "eighth": "8", "ninth": "9", "tenth": "10",
    "eleventh": "11", "twelfth": "12",
}


def _resolve(raw: dict[str, str]) -> dict[str, str]:
    """Collapse the raw word->hash map to an idempotent canonical map."""
    canon: dict[str, str] = {}
    for w in raw:
        seen: list[str] = []
        cur = w
        while cur in raw and raw[cur] != cur and cur not in seen:
            seen.append(cur)
            cur = raw[cur]
        if cur in raw and raw[cur] in seen:        # cycle -> stable representative
            cur = min(seen + [cur])
        canon[w] = cur
    return canon


@functools.lru_cache(maxsize=1)
def _load() -> tuple[dict[str, str], dict[str, str]]:
    ct_raw: dict[str, str] = {}
    t_raw: dict[str, str] = {}
    # Raised here, in the lazy load, so importing normalize has no side
    # effect and cannot fail; the first title or name key that needs the
    # table reports the defect instead of computing a key without it.
    try:
        with open(_DATA, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
    except FileNotFoundError:
        raise RuntimeError(
            f"normalize: the word-alias table {_DATA} is missing; "
            "the package data was not shipped or vendored with the normalize "
            "package. Reinstall eidr-core, or re-run the vendoring tool so "
            "normalize/data/word_alias.csv is copied.") from None
    for row in rows:
        w, dom, h = row["word"], row.get("domain", ""), row["hash"]
        if not w or h is None:
            continue
        if not w.isalnum() or not h.isalnum():   # drop symbol entries (&,+,b.v.)
            continue
        (ct_raw if dom == "CT" else t_raw)[w] = h
    ct = _resolve(ct_raw)
    # Names get CT + T, resolved as ONE map (2026-10-02). Resolving each domain
    # alone and then merging left a chain that crosses domains unresolved:
    # T 'jacque' -> 'jacques' and CT 'jacques' -> 'jacob' gave
    # norm_name('Jacque Brel') = 'jacques brel' but norm_name('Jacques Brel') =
    # 'jacob brel', a silent mismatch between two spellings of one name. T wins
    # where a word is in both domains, as before; only the chain is followed.
    names_raw = dict(ct_raw); names_raw.update(t_raw)
    return ct, _resolve(names_raw)


def alias_title(tok: str) -> str:
    """Canonicalise a title/company token (ordinals + CT list)."""
    if tok in ORDINALS:
        return ORDINALS[tok]
    return _load()[0].get(tok, tok)


def alias_name(tok: str) -> str:
    """Canonicalise a personal/org-name token (ordinals + CT + T lists)."""
    if tok in ORDINALS:
        return ORDINALS[tok]
    return _load()[1].get(tok, tok)
