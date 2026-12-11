"""Copy a LanguageCode EIDR-code export into eidr_core.language_codes.

Why this exists. ``eidr_core.language_codes`` ships LanguageCode's
``exports/eidr-codes/`` files byte for byte (0.101.0), and LanguageCode
re-exports after every data package it applies (Arabic codes and an LMT
``de-CH`` change were pending at 2026-12-11). Copying the files by hand would
let a half-copied or stale set ship, and every consumer installs ``@main``.
So the copy is a tool that refuses before it replaces anything:

* every file is read from the export first, and the whole set is checked by
  ``language_codes._validate``, the same check the module runs on first
  load (each TSV's sha256 and row count against the export's own manifest,
  its header, its fields), so a set this tool accepts is one the module
  accepts;
* only then are the four files written, each through a temporary file and a
  rename, LF bytes exactly as exported (``.gitattributes`` marks the data
  folder ``-text`` so git never converts them);
* the old and the new ``registry_fingerprint`` are printed, so the release
  note can name both.

LanguageCode's README is not copied: the module docstring carries what a
consumer needs. After a sync: run the test suite (its whole-table invariants
are the check that the new export still means what the module assumes),
then update DICTIONARY.md's Changes with the new fingerprint.

Usage::

    python tools/sync_language_codes.py [EXPORT_DIR]

EXPORT_DIR defaults to LanguageCode's export folder on the portfolio machine.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from eidr_core.language_codes import (  # noqa: E402  (the path is set just above)
    _FILES,
    LanguageCodesError,
    _validate,
)

DEFAULT_EXPORT = Path(r"D:\Software\LanguageCode\exports\eidr-codes")
DATA = ROOT / "src" / "eidr_core" / "language_codes" / "data"


def _fingerprint(folder: Path) -> str:
    """The fingerprint of the set in ``folder``, or why there is none."""
    try:
        man, _ = _validate({n: (folder / n).read_bytes() for n in _FILES})
    except (OSError, LanguageCodesError) as exc:
        return f"(none: {exc})"
    return str(man["registry_fingerprint"])


def sync(export: Path, data: Path = DATA) -> tuple[str, str]:
    """Check the export, then replace the packaged files; return the old and
    new fingerprints. Raises ``LanguageCodesError`` (or ``OSError`` for an
    unreadable export) with nothing replaced."""
    incoming = {n: (export / n).read_bytes() for n in _FILES}
    man, _ = _validate(incoming)
    old = _fingerprint(data)
    data.mkdir(parents=True, exist_ok=True)
    for name, raw in incoming.items():
        fd, tmp = tempfile.mkstemp(prefix=f".{name}.", suffix=".tmp", dir=data)
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(raw)
            os.replace(tmp, data / name)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
    return old, str(man["registry_fingerprint"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("export", nargs="?", type=Path, default=DEFAULT_EXPORT,
                        help=f"the export folder (default {DEFAULT_EXPORT})")
    args = parser.parse_args(argv)
    try:
        old, new = sync(args.export)
    except (OSError, LanguageCodesError) as exc:
        print(f"refused, nothing replaced: {exc}", file=sys.stderr)
        return 2
    print(f"old fingerprint: {old}")
    print(f"new fingerprint: {new}")
    if old == new:
        print("unchanged: the packaged table already is this export")
    else:
        print("next: run the tests, then add the fingerprint to DICTIONARY.md's Changes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
