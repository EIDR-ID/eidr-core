"""Vendoring mechanism — one implementation of shared logic inside a
package that cannot depend on eidr-core.

Why this exists (python-tools proposal 2026-09-08; accepted 2026-09-10;
python-sdk's consumer shape 2026-09-10; landed 0.31.0 on 2026-09-11)
-------------------------------------------------------------------------
Two portfolio deliverables must be self-contained: the Python SDK (``eidr``
on PyPI, which eidr-core's ``registry`` module imports -- optional
``registry`` extra -- so the arrow cannot point back) and
the command-line tools (``.py`` files that must run with only the SDK
installed). Both need logic that lives here — the SDK carries a second
implementation of ``eidr_core.ids`` today (``eidr.models._checkchar``),
which is the class of duplicate this repository exists to prevent, and the
one whose wrong answer looks like a confident one.

The dependency direction forbids importing. So the only way to have ONE
implementation is a mechanical, verified copy — and the mechanism itself
must have one home, or each consumer writes its own copier and the copies
drift in the copying. This module is that home; consumers run it, they do
not write their own.

The contract (``specs/vendoring.md``):

* ``vendor.toml`` in the consumer pins a **commit**, never a branch. The
  vendored copy is a release artefact of the consumer, so it must be
  reproducible; ``@main`` pinning stays the rule for consumers that depend
  on the package instead.
* ``sync`` copies the listed modules from that commit, rewrites every
  ``eidr_core`` import to the consumer's package, refuses a module list
  that is not closed under imports, and writes a manifest of SHA-256s.
* ``check`` (the consumer's CI gate, beside ruff / mypy / pytest) recomputes
  the hashes and refuses local edits, extra files, a pin, module list or
  package that changed without a sync, and any residual reference to
  ``eidr_core`` in the copied text.
* **The copied package imports with no other eidr-core file present** —
  the SDK's stated requirement. The generated ``__init__.py`` imports
  nothing, ``_version.py`` is self-contained, and the closure rule means
  nothing in the copy reaches outside it. ``tests/test_vendor.py`` proves
  it by importing the copy in a subprocess with ``eidr_core`` blocked.
* A vendored module is read-only in the consumer. Fixes go to eidr-core
  and reach the consumer by moving the pin. Tests for the logic stay
  here; the consumer runs ``check`` and its own conformance tests.
* **The pin and the contract version move together** (2026-11-29). ``sync``
  refuses when the pinned commit's own tool implements a different
  contract (``SPEC_VERSION``) from the running tool: a consumer whose CI
  installs the tool from the pin would refuse the manifest written. When a
  release bumps the contract, a consumer re-syncs by moving its pin to that
  release (or a later one), never by re-syncing at the old pin with the new
  tool. (Stated here rather than in ``specs/vendoring.md``, whose version is
  this ``SPEC_VERSION``: amending the document would bump the contract and
  make every consumer re-sync.)
"""
from __future__ import annotations

import ast
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from eidr_core import _pyproject_version

__all__ = ["VendorError", "Manifest", "SyncReport", "load_manifest", "sync", "check",
           "MANIFEST_FILE", "SPEC_VERSION"]

# 1.1.0 (2026-11-28): check also refuses a vendor.toml whose package differs
# from the one MANIFEST.json recorded (audit #134). A change to what check
# refuses is a contract bump (specs/vendoring.md section 8).
SPEC_VERSION = "1.1.0"
MANIFEST_FILE = "MANIFEST.json"
_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
_PACKAGE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
_MODULE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class VendorError(RuntimeError):
    """The manifest, the source, or the vendored tree is not what the
    contract requires. The message says which and what to do."""


@dataclass(frozen=True)
class Manifest:
    """``vendor.toml``'s ``[vendor]`` table, validated."""
    source: str          # git URL or local path of eidr-core
    commit: str          # 40-hex, the exact commit vendored
    target: str          # directory in the consumer, relative to the manifest
    package: str         # import path the rewritten code uses, e.g. "eidr._core"
    modules: tuple[str, ...]
    path: Path = field(compare=False, default=Path("vendor.toml"))

    @property
    def target_dir(self) -> Path:
        return (self.path.parent / self.target).resolve()


def _strip_comment(raw: str) -> str:
    """``raw`` up to its first ``#`` OUTSIDE a quoted string.

    Splitting at the first ``#`` anywhere cut ``source = "...git#main"``
    inside its quotes, so the 3.10 fallback refused a manifest tomllib
    reads (FCR CM-09). The manifest's strings have no escapes (see
    _parse_flat_toml), so toggling on every quote is exact."""
    in_str = False
    for i, ch in enumerate(raw):
        if ch == '"':
            in_str = not in_str
        elif ch == "#" and not in_str:
            return raw[:i]
    return raw


def _parse_flat_toml(text: str) -> dict[str, dict[str, object]]:
    """The subset of TOML a vendor manifest uses — tables, string values,
    arrays of strings — for Python 3.10, which has no ``tomllib``. Anything
    outside that subset is refused rather than guessed.

    Needed only while requires-python is >=3.10 (eidr-dq holds the floor;
    both vendoring consumers already require 3.11). Delete it and the
    ``ModuleNotFoundError`` branch in load_manifest with the floor bump."""
    tables: dict[str, dict[str, object]] = {}
    cur: dict[str, object] | None = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = _strip_comment(raw).strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            cur = tables.setdefault(line[1:-1].strip(), {})
            continue
        if cur is None or "=" not in line:
            raise VendorError(f"vendor.toml line {lineno}: cannot parse {raw!r}")
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip()
        if val.startswith('"') and val.endswith('"'):
            cur[key] = val[1:-1]
        elif val.startswith("[") and val.endswith("]"):
            items = [v.strip() for v in val[1:-1].split(",") if v.strip()]
            bad = [v for v in items if not (v.startswith('"') and v.endswith('"'))]
            if bad:
                raise VendorError(f"vendor.toml line {lineno}: array items must be strings")
            cur[key] = [v[1:-1] for v in items]
        else:
            raise VendorError(f"vendor.toml line {lineno}: unsupported value {val!r} "
                              f"(strings and arrays of strings only)")
    return tables


def load_manifest(path: str | os.PathLike[str]) -> Manifest:
    """Read and validate ``vendor.toml``. Every way it can be wrong -- a
    missing or unreadable file, a TOML syntax error, a missing or invalid
    key -- raises ``VendorError`` (the CLI's exit 2)."""
    p = Path(path)
    # A missing file and a TOML syntax error used to escape as raw
    # FileNotFoundError / TOMLDecodeError tracebacks, exit 1 -- the code the
    # CLI reserves for "check found drift" (dictionary audit 2026-10-02;
    # 0.68.0). They are manifest errors like the rest, so exit 2.
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        raise VendorError(f"{p}: cannot read the vendor manifest ({e.strerror or e})") from e
    except UnicodeDecodeError as e:
        raise VendorError(f"{p}: not UTF-8 text ({e})") from e
    try:
        import tomllib  # Python 3.11+
    except ModuleNotFoundError:
        data = _parse_flat_toml(text)
    else:
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as e:
            raise VendorError(f"{p}: not valid TOML: {e}") from e
    table = data.get("vendor")
    if not isinstance(table, dict):
        raise VendorError(f"{p}: no [vendor] table")
    missing = [k for k in ("source", "commit", "target", "package", "modules") if k not in table]
    if missing:
        raise VendorError(f"{p}: [vendor] is missing {missing}")
    commit = str(table["commit"]).strip().lower()
    if not _COMMIT_RE.match(commit):
        raise VendorError(f"{p}: commit must be a 40-hex SHA, never a branch or tag: "
                          f"{table['commit']!r}")
    package = str(table["package"]).strip()
    if not _PACKAGE_RE.match(package):
        raise VendorError(f"{p}: package {package!r} is not a dotted import path")
    modules = table["modules"]
    if not isinstance(modules, list) or not modules or not all(
            isinstance(m, str) and _MODULE_RE.match(m) for m in modules):
        raise VendorError(f"{p}: modules must be a non-empty list of eidr_core module names")
    if len(set(modules)) != len(modules):
        raise VendorError(f"{p}: modules lists a module twice")
    return Manifest(source=str(table["source"]).strip(), commit=commit,
                    target=str(table["target"]).strip(), package=package,
                    modules=tuple(modules), path=p.resolve())


# ── source acquisition ───────────────────────────────────────────────────

def _git(*args: str, cwd: str | os.PathLike[str] | None = None) -> str:
    # No git on PATH raised a bare FileNotFoundError traceback, exit 1, which
    # reads as a missing FILE (dictionary audit 2026-10-02; 0.68.0).
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    except FileNotFoundError as e:
        raise VendorError(f"git is not installed or not on PATH (needed for "
                          f"`git {' '.join(args)}`)") from e
    if r.returncode != 0:
        raise VendorError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def _git_bytes(*args: str, cwd: str | os.PathLike[str] | None = None) -> bytes:
    """``_git`` for content: stdout exactly as git wrote it, undecoded."""
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True)
    except FileNotFoundError as e:
        raise VendorError(f"git is not installed or not on PATH (needed for "
                          f"`git {' '.join(args)}`)") from e
    if r.returncode != 0:
        raise VendorError(f"git {' '.join(args)} failed: "
                          f"{r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout


# -> Iterator[Path] (FCR core-CM-03, 2026-12-02): unannotated, the yielded
# `src` was Any through sync/check, so a typo in their path arithmetic
# went unchecked.
@contextlib.contextmanager
def _source_checkout(manifest: Manifest,
                     source_path: str | os.PathLike[str] | None) -> Iterator[Path]:
    """Yield a directory holding eidr-core AT THE PINNED COMMIT.

    With ``source_path`` (``--from``), a local checkout is used and its
    HEAD must equal the pin — a local tree that has moved on would make the
    manifest lie about what was copied. Without it, the pin is fetched
    into a temporary clone, so what is vendored is what the URL holds at
    that SHA and nothing else.

    The directory is used for the commit's OBJECTS and for the two files the
    tool reads about itself (``pyproject.toml``, ``vendor/__init__.py``).
    Module content is never read from its working files (0.97.1).
    """
    if source_path is not None:
        src = Path(source_path).resolve()
        if not (src / "src" / "eidr_core").is_dir():
            raise VendorError(f"{src} is not an eidr-core checkout (no src/eidr_core)")
        head = _git("rev-parse", "HEAD", cwd=src)
        if head != manifest.commit:
            raise VendorError(f"local checkout {src} is at {head[:12]}, manifest pins "
                              f"{manifest.commit[:12]}; check out the pin or move the pin")
        if _git("status", "--porcelain", "--", "src/eidr_core", cwd=src):
            raise VendorError(f"local checkout {src} has uncommitted changes under "
                              f"src/eidr_core; a vendored copy must come from a commit")
        yield src
        return
    with tempfile.TemporaryDirectory(prefix="eidr-core-vendor-") as tmp:
        _git("clone", "--quiet", "--no-checkout", manifest.source, tmp)
        _git("checkout", "--quiet", manifest.commit, cwd=tmp)
        yield Path(tmp)


def _source_version(src: Path) -> str:
    # The pinned checkout's pyproject, through the package's one reading of
    # a version line (FCR CA-07). Importing eidr_core.vendor already imports
    # the package __init__, and neither is ever vendored, so this adds no
    # coupling. An unreadable file now refuses here as a VendorError too,
    # where it used to escape as a raw OSError.
    version = _pyproject_version(src / "pyproject.toml")
    if version is None:
        raise VendorError(f"{src}/pyproject.toml has no version")
    return version


_SPEC_VERSION_RE = re.compile(r'(?m)^SPEC_VERSION\s*=\s*"([^"]+)"')


def _source_contract(src: Path) -> str | None:
    """The vendoring contract the source checkout's OWN tool implements
    (``SPEC_VERSION`` in its ``src/eidr_core/vendor``), None when the commit
    predates the tool, ``"unknown"`` when the constant cannot be read. Read
    as text: importing the pinned tree would run its code and could shadow
    the running tool."""
    tool = src / "src" / "eidr_core" / "vendor" / "__init__.py"
    if not tool.is_file():
        return None
    m = _SPEC_VERSION_RE.search(tool.read_text(encoding="utf-8"))
    return m.group(1) if m else "unknown"


def _require_pinned_contract(src: Path, manifest: Manifest) -> None:
    """Refuse a sync whose pin carries a different vendoring contract.

    The pin and the contract move together. A consumer's CI may install the
    tool FROM THE PIN (python-sdk does: ``pip install eidr-core@<pin>`` then
    ``check --resync``), and ``check`` refuses a manifest written under
    another contract. So a newer tool re-syncing at an old pin writes a
    manifest that the consumer's own CI then refuses: python-sdk's
    ``b7f6ada`` (2026-11-28) re-synced at 0.78.0's pin with the 0.83.0 tool,
    wrote a contract-1.1.0 manifest, and the pinned 1.0.0 tool turned every
    CI job red. Refusing here, before anything is written, says what to do.
    ``check --resync`` re-runs sync, so it meets the same refusal.
    """
    theirs = _source_contract(src)
    if theirs == SPEC_VERSION:
        return
    held = (f"carries vendoring contract {theirs}" if theirs is not None
            else "predates the vendoring tool")
    raise VendorError(
        f"the pinned commit {manifest.commit[:12]} {held}, and this tool writes contract "
        f"{SPEC_VERSION}: a manifest written now would be refused by the tool installed "
        f"from the pin. Move the pin to a release that carries contract {SPEC_VERSION}, "
        f"or run the tool installed from the pin (pin and contract move together)")


# ── copy and rewrite ─────────────────────────────────────────────────────

_IMPORT_RE = re.compile(
    r"^(?P<indent>\s*)(?:from\s+eidr_core(?P<sub>(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\s+import\s+(?P<names>.+)"
    r"|import\s+eidr_core(?P<sub2>(?:\.[A-Za-z_][A-Za-z0-9_]*)+)(?P<rest>.*))$")


# Relative imports are left as written (they resolve inside the copy), but
# one that climbs out of its module reaches a SIBLING top-level module,
# which must be listed too.
def _relative_tops(node: ast.ImportFrom, relpath: str) -> list[str]:
    """Top-level eidr_core modules a relative import in ``relpath`` reaches,
    or ``[]`` when it stays inside its own module.

    Until 0.68.1 only absolute ``eidr_core`` imports were checked, so
    bmr_io's function-local ``from ..ids import is_valid_eidr_id`` passed a
    bmr_io-only sync, and the copy's ``resolve_parent`` then failed with
    ModuleNotFoundError (python-tools' trial, 2026-10-18).
    """
    # The file's package, as path parts under eidr_core: "bmr_io/writer.py"
    # and "bmr_io/__init__.py" are both in package ("bmr_io",); a root-level
    # "foo.py" is in the root package ().
    pkg = relpath.split("/")[:-1]
    up = node.level - 1
    if up < len(pkg):
        return []                       # still inside the module's own package
    if up > len(pkg):
        return ["<beyond eidr_core>"]   # climbs past the root: never valid
    if node.module:
        return [node.module.split(".")[0]]
    return [a.name for a in node.names]


def _check_closure(text: str, relpath: str, manifest: Manifest) -> None:
    """Refuse any import in ``text`` that reaches an eidr_core module outside
    the closed list (relative imports that climb out of their module
    included).

    Read from the file's ``ast``, not line by line (FCR CR-10): a line regex
    sees only the first physical line of a parenthesised ``from eidr_core
    import (`` (which ruff format produces for any long import list), read
    its names as ``['']`` and refused with no module named, never looking at
    the continuation lines that hold the real names. The ast gives module,
    level and names whatever the wrapping. Nodes are checked in source order
    so the first offending line is the one reported, as before.
    """
    try:
        tree = ast.parse(text, filename=relpath)
    except SyntaxError as e:
        raise VendorError(f"{relpath}:{e.lineno}: does not parse ({e.msg}), so its imports "
                          "cannot be checked") from e
    allowed = set(manifest.modules)
    nodes = sorted((n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))),
                   key=lambda n: (n.lineno, n.col_offset))
    for node in nodes:
        lineno = node.lineno
        if isinstance(node, ast.ImportFrom) and node.level:
            bad = [t for t in _relative_tops(node, relpath) if t not in allowed]
            if bad:
                raise VendorError(
                    f"{relpath}:{lineno}: a relative import reaches eidr_core.{bad[0]}, which is "
                    f"not in modules={list(manifest.modules)}; the module list must be closed "
                    "under imports")
            continue
        if isinstance(node, ast.ImportFrom):
            subs = [node.module or ""]
        else:
            # `import eidr_core` alone names no module and is not rewritten
            # (the line regex needs a `.x`), so only dotted forms count.
            subs = [a.name for a in node.names]
        for name in subs:
            if name == "eidr_core" and isinstance(node, ast.ImportFrom):
                # `from eidr_core import X, Y` — every X must be a listed module.
                bad = [a.name for a in node.names if a.name not in allowed]
                if bad:
                    raise VendorError(
                        f"{relpath}:{lineno}: `from eidr_core import {', '.join(bad)}` reaches "
                        f"outside modules={list(manifest.modules)}")
            elif name.startswith("eidr_core."):
                top = name.split(".")[1]
                if top not in allowed:
                    raise VendorError(
                        f"{relpath}:{lineno}: imports eidr_core.{top}, which is not in modules="
                        f"{list(manifest.modules)}; the module list must be closed under imports")


def _rewrite(text: str, relpath: str, manifest: Manifest) -> str:
    """Rewrite ``eidr_core`` imports to ``manifest.package``, after refusing
    any that reach a module outside the closed list (``_check_closure``).
    The rewrite itself stays textual and per line: only the first line of a
    parenthesised import names the package, and that line is the one the
    regex matches."""
    _check_closure(text, relpath, manifest)
    out = []
    for line in text.splitlines(keepends=True):
        if not _IMPORT_RE.match(line.rstrip("\r\n")):
            out.append(line)
            continue
        eol = line[len(line.rstrip("\r\n")):]
        new = line.rstrip("\r\n").replace("eidr_core", manifest.package, 1)
        out.append(new + eol)
    return "".join(out)


def _iter_module_files(src: Path, module: str, commit: str) -> Iterable[tuple[str, str]]:
    """(blob id, path relative to the target) for one module, read from the
    COMMIT's tree and never from the working directory.

    The working tree is git's rendering of the commit under the local
    configuration, not the commit. On Windows, ``core.autocrlf=true`` with
    ``* text=auto`` checks package data (the ``.xsd`` schemas) out with CRLF,
    so a sync that read files hashed bytes that exist nowhere in git and the
    consumer's CI, on an LF checkout, failed ``check`` (python-sdk,
    2026-12-08; 0.97.1). Listing the tree also keeps untracked and ignored
    files (``__pycache__``, editor leftovers) out by construction.
    """
    prefix = "src/eidr_core/"
    listing = _git("ls-tree", "-r", "-z", "--full-tree", commit, "--",
                   f"{prefix}{module}", f"{prefix}{module}.py", cwd=src)
    in_package: list[tuple[str, str]] = []
    single: list[tuple[str, str]] = []
    for entry in listing.split("\0"):
        if not entry:
            continue
        meta, _, path = entry.partition("\t")
        _mode, kind, blob = meta.split(" ")
        if kind != "blob":
            continue
        rel = path[len(prefix):]
        (in_package if rel.startswith(f"{module}/") else single).append((blob, rel))
    # A package wins over a same-named module file, as the import system has it.
    found = sorted(in_package, key=lambda t: t[1]) or single
    if not found:
        raise VendorError(f"eidr_core has no module {module!r} at the pinned commit")
    yield from found


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class SyncReport:
    target: str
    commit: str
    version: str
    files: dict[str, str]          # relpath -> sha256 after rewriting


def _write_generated(target: Path, manifest: Manifest, version: str) -> None:
    """The three generated files. ``__init__.py`` imports NOTHING — the
    SDK's requirement is that the copy import with no other eidr_core file
    present, and an ``__init__`` that reached for a sibling would break
    that the day a sibling was not vendored."""
    # No literal "eidr_core" in the generated .py files: check() scans every
    # copied module for residual references, and the generated files must
    # pass the same scan. Commands live in README.md.
    (target / "__init__.py").write_text(
        f'"""Vendored from eidr-core {version} @ {manifest.commit[:12]} by the\n'
        f"eidr-core vendoring tool (specs/vendoring.md {SPEC_VERSION}). GENERATED,\n"
        f"READ-ONLY: fix in eidr-core and move the pin in {manifest.path.name}; see\n"
        f'README.md beside this file. This file imports nothing on purpose."""\n',
        encoding="utf-8", newline="\n")
    (target / "_version.py").write_text(
        '"""Provenance of this vendored copy. GENERATED by the eidr-core vendoring tool."""\n'
        f'__version__ = "{version}"\n'
        f'__commit__ = "{manifest.commit}"\n'
        f'__source__ = "{manifest.source}"\n'
        f"__modules__ = {list(manifest.modules)!r}\n"
        f'__spec_version__ = "{SPEC_VERSION}"\n', encoding="utf-8", newline="\n")
    (target / "README.md").write_text(
        f"# Vendored eidr-core (GENERATED)\n\n"
        f"eidr-core **{version}** at commit `{manifest.commit}`, modules "
        f"{', '.join(f'`{m}`' for m in manifest.modules)}, rewritten to import as "
        f"`{manifest.package}`.\n\n"
        f"Read-only. Fixes go to eidr-core; move the pin in `{manifest.path.name}` and run\n\n"
        f"    python -m eidr_core.vendor sync --config {manifest.path.name}\n\n"
        f"`python -m eidr_core.vendor check --config {manifest.path.name}` is the CI gate.\n"
        f"Contract: eidr-core `specs/vendoring.md` {SPEC_VERSION}.\n",
        encoding="utf-8", newline="\n")


def sync(manifest: Manifest, *, source_path: str | os.PathLike[str] | None = None) -> SyncReport:
    """Replace ``manifest.target_dir`` with the listed modules from the
    pinned commit, rewritten, plus the generated files and MANIFEST.json.

    Raises ``VendorError``, before writing anything, when the pinned commit's
    own tool implements a different vendoring contract (``SPEC_VERSION``)
    from this one: the pin and the contract move together (2026-11-29), so a
    contract bump is adopted by moving the pin to a release that carries it."""
    target = manifest.target_dir
    with _source_checkout(manifest, source_path) as src:
        _require_pinned_contract(src, manifest)
        version = _source_version(src)
        staged: dict[str, bytes] = {}
        for module in manifest.modules:
            for blob, rel in _iter_module_files(src, module, manifest.commit):
                # The blob, not the file: see _iter_module_files.
                data = _git_bytes("cat-file", "blob", blob, cwd=src)
                if rel.endswith(".py"):
                    data = _rewrite(data.decode("utf-8"), rel, manifest).encode("utf-8")
                staged[rel] = data
    # Residual references — a string like importlib.resources.files("eidr_core.specs")
    # would survive the import rewrite and fail at runtime in the consumer.
    residual = [rel for rel, data in staged.items()
                if rel.endswith(".py") and b"eidr_core" in data]
    if residual:
        raise VendorError(f"residual reference to eidr_core after rewriting in {residual}; "
                          f"the module is not vendorable as-is (see specs/vendoring.md)")
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for rel, data in staged.items():
        p = target / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    _write_generated(target, manifest, version)
    files = {rel: _sha256(target / rel) for rel in _tracked_files(target)}
    (target / MANIFEST_FILE).write_text(json.dumps({
        "spec_version": SPEC_VERSION,
        "source": manifest.source, "commit": manifest.commit, "version": version,
        "package": manifest.package, "modules": list(manifest.modules),
        "synced_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": files,
    }, indent=2) + "\n", encoding="utf-8", newline="\n")
    return SyncReport(target=str(target), commit=manifest.commit, version=version, files=files)


def _tracked_files(target: Path) -> list[str]:
    out = []
    for p in sorted(target.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.name != MANIFEST_FILE:
            out.append(str(p.relative_to(target)).replace(os.sep, "/"))
    return out


def check(manifest: Manifest, *, source_path: str | os.PathLike[str] | None = None,
          resync: bool = False) -> list[str]:
    """Return the list of drift problems (empty means clean).

    Raises ``VendorError`` when MANIFEST.json exists but cannot be read as
    a JSON object (0.68.0); a missing one is a returned problem.

    Always: MANIFEST.json present and at this contract; its commit equals
    the pin; its modules and package equal vendor.toml's (the package since
    contract 1.1.0); every tracked file's hash matches; no extra or missing files;
    no residual ``eidr_core`` text. With ``resync=True`` (or a
    ``source_path``): also re-run the copy from the pin into a temporary
    directory and compare byte-for-byte, which catches a hand-edit that
    kept the hash table consistent by re-running sync locally against an
    edited checkout.
    """
    target = manifest.target_dir
    problems: list[str] = []
    mpath = target / MANIFEST_FILE
    if not mpath.is_file():
        return [f"{mpath} missing: run sync"]
    # Unparseable MANIFEST.json raised JSONDecodeError (exit 1, a traceback);
    # it is a broken vendored tree, which the CLI reports as exit 2 with a
    # message (dictionary audit 2026-10-02; 0.68.0).
    try:
        recorded = json.loads(mpath.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:   # JSONDecodeError and UnicodeDecodeError are ValueErrors
        raise VendorError(f"{mpath} is unreadable or not valid JSON ({e}): "
                          f"run sync") from e
    if not isinstance(recorded, dict):
        raise VendorError(f"{mpath} is not a JSON object: run sync")
    if recorded.get("spec_version") != SPEC_VERSION:
        problems.append(f"MANIFEST.json is contract {recorded.get('spec_version')!r}, "
                        f"this tool is {SPEC_VERSION}: run sync")
    if recorded.get("commit") != manifest.commit:
        problems.append(f"pin moved: MANIFEST.json has {str(recorded.get('commit'))[:12]}, "
                        f"{manifest.path.name} pins {manifest.commit[:12]}: run sync")
    if list(recorded.get("modules", [])) != list(manifest.modules):
        problems.append("modules list changed since the last sync: run sync")
    # The package is written INTO the copied files by the import rewrite, so
    # a vendor.toml whose package moved without a sync leaves every hash
    # matching while the copy imports the old package name. Only a --resync
    # byte comparison would have noticed (audit #134; contract 1.1.0).
    if recorded.get("package") != manifest.package:
        problems.append(f"package changed: MANIFEST.json has {recorded.get('package')!r}, "
                        f"{manifest.path.name} says {manifest.package!r}: run sync")
    on_disk = _tracked_files(target)
    files: dict[str, str] = recorded.get("files", {})
    for rel in on_disk:
        if rel not in files:
            problems.append(f"extra file not in MANIFEST.json: {rel}")
        elif _sha256(target / rel) != files[rel]:
            problems.append(f"locally modified: {rel} (vendored files are read-only; "
                            f"fix in eidr-core and move the pin)")
    for rel in files:
        if rel not in on_disk:
            problems.append(f"missing file: {rel}")
    for rel in on_disk:
        if rel.endswith(".py") and b"eidr_core" in (target / rel).read_bytes():
            problems.append(f"residual reference to eidr_core in {rel}")
    if (resync or source_path is not None) and not problems:
        with tempfile.TemporaryDirectory(prefix="eidr-core-vendor-check-") as tmp:
            shadow = Manifest(source=manifest.source, commit=manifest.commit,
                              target="shadow", package=manifest.package,
                              modules=manifest.modules, path=Path(tmp) / manifest.path.name)
            sync(shadow, source_path=source_path)
            for rel in _tracked_files(shadow.target_dir):
                if rel in ("README.md",):
                    continue
                a, b = shadow.target_dir / rel, target / rel
                if not b.is_file() or a.read_bytes() != b.read_bytes():
                    problems.append(f"differs from a fresh sync of the pin: {rel}")
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m eidr_core.vendor",
                                 description="Vendor eidr-core modules into a self-contained "
                                             "package (specs/vendoring.md).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    # The pin/contract rule lives in the help text and docstrings, not in
    # specs/vendoring.md, because that document's version IS SPEC_VERSION
    # and amending it would force every consumer to re-sync (2026-11-29).
    helps = {
        "sync": (f"Copy the pinned modules into the target and write MANIFEST.json "
                 f"(contract {SPEC_VERSION}). Refused when the pinned commit's own tool "
                 f"implements a different contract: the pin and the contract move "
                 f"together, so after a contract bump move the pin to a release that "
                 f"carries it rather than re-syncing the old pin with a newer tool."),
        "check": ("Verify the vendored copy against MANIFEST.json and the pin (the CI "
                  "gate); --resync also re-copies the pin, under sync's rules."),
    }
    for name in ("sync", "check"):
        s = sub.add_parser(name, help=helps[name], description=helps[name])
        s.add_argument("--config", default="vendor.toml", help="path to vendor.toml")
        s.add_argument("--from", dest="source_path", default=None,
                       help="local eidr-core checkout at the pinned commit (no fetch)")
    sub.choices["check"].add_argument("--resync", action="store_true",
                                      help="also re-copy from the pin and compare")
    args = ap.parse_args(argv)
    try:
        manifest = load_manifest(args.config)
        if args.cmd == "sync":
            rep = sync(manifest, source_path=args.source_path)
            print(f"synced eidr-core {rep.version} @ {rep.commit[:12]} -> {rep.target} "
                  f"({len(rep.files)} files)")
            return 0
        problems = check(manifest, source_path=args.source_path, resync=args.resync)
        if problems:
            print("vendor check FAILED:", file=sys.stderr)
            for p in problems:
                print("  -", p, file=sys.stderr)
            return 1
        print(f"vendor check OK: {manifest.target_dir} matches {manifest.commit[:12]}")
        return 0
    except VendorError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
