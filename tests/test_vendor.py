"""Tests for the vendoring mechanism — the guarantees specs/vendoring.md makes.

Why (2026-09-11, python-sdk's consumer shape)
---------------------------------------------
The SDK will replace its own ID implementation with a vendored copy of
``eidr_core.ids`` on the strength of three claims: the copy imports with no
other eidr-core file present, ``check`` catches every kind of drift, and the
module list is refused when it is not closed. A consumer deleting working
code on the strength of a docstring is the "documented but unproven" shape
the register has recorded twice, so each claim is pinned here, with a real
git repository as the source (the pin is a SHA and the tool verifies it —
a fake source would test a different tool).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from eidr_core.vendor import (
    MANIFEST_FILE,
    SPEC_VERSION,
    VendorError,
    _parse_flat_toml,
    check,
    load_manifest,
    main,
    sync,
)

REAL_IDS = Path(__file__).resolve().parent.parent / "src" / "eidr_core" / "ids" / "__init__.py"

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not on PATH")


def _git(*args, cwd):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return r.stdout.strip()


@pytest.fixture
def source(tmp_path):
    """A miniature eidr-core checkout, committed, with the REAL ids module
    (so the importability claim is tested on the thing the SDK will vendor),
    a module that imports it, and one that reaches outside the list."""
    src = tmp_path / "eidr-core"
    pkg = src / "src" / "eidr_core"
    (pkg / "ids").mkdir(parents=True)
    (pkg / "ids" / "__init__.py").write_bytes(REAL_IDS.read_bytes())
    (pkg / "__init__.py").write_text('"""root: must NOT be needed by a vendored copy"""\n'
                                     "raise RuntimeError('eidr_core root imported')\n")
    (pkg / "uses_ids.py").write_text(
        "from eidr_core.ids import is_valid_eidr_id\n"
        "import eidr_core.ids as _ids\n"
        "from eidr_core import ids\n"
        "def ok(x):\n    return is_valid_eidr_id(x) and _ids.is_valid_eidr_id(x)\n")
    (pkg / "reaches_out.py").write_text("from eidr_core.codes import something\n")
    (pkg / "string_ref.py").write_text(
        "import importlib.resources as r\n"
        "def f():\n    return r.files('eidr_core.specs')\n")
    (pkg / "normalize").mkdir()
    (pkg / "normalize" / "__init__.py").write_text("from .data import X\n")
    (pkg / "normalize" / "data").mkdir()
    (pkg / "normalize" / "data" / "__init__.py").write_text("X = 1\n")
    (pkg / "normalize" / "data" / "table.csv").write_text("a,b\n1,2\n")
    (src / "pyproject.toml").write_text('[project]\nname = "eidr-core"\nversion = "9.9.9"\n')
    # The source's own vendoring tool, at THIS tool's contract: sync refuses
    # a pin whose tool implements another one (2026-11-29).
    (pkg / "vendor").mkdir()
    (pkg / "vendor" / "__init__.py").write_text(f'SPEC_VERSION = "{SPEC_VERSION}"\n')
    _git("init", "-q", cwd=src)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A", cwd=src)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "seed", cwd=src)
    return src


def _manifest(tmp_path, source, modules, package="eidr._core", commit=None):
    consumer = tmp_path / "consumer"
    (consumer / "src" / "eidr").mkdir(parents=True, exist_ok=True)
    (consumer / "src" / "eidr" / "__init__.py").write_text("")
    commit = commit or _git("rev-parse", "HEAD", cwd=source)
    mods = ", ".join(f'"{m}"' for m in modules)
    (consumer / "vendor.toml").write_text(
        f'[vendor]\nsource = "{source.as_posix()}"\ncommit = "{commit}"\n'
        f'target = "src/eidr/_core"\npackage = "{package}"\nmodules = [{mods}]\n')
    return load_manifest(consumer / "vendor.toml")


# ── the SDK's requirement: imports with no other eidr-core file present ──

def test_vendored_ids_imports_with_eidr_core_blocked(tmp_path, source):
    m = _manifest(tmp_path, source, ["ids"])
    rep = sync(m, source_path=source)
    assert rep.version == "9.9.9"
    assert set(rep.files) == {"ids/__init__.py", "__init__.py", "_version.py", "README.md"}
    code = (
        "import sys\n"
        "sys.modules['eidr_core'] = None\n"          # any import of eidr_core raises
        f"sys.path.insert(0, {str(tmp_path / 'consumer' / 'src')!r})\n"
        "from eidr._core.ids import is_valid_eidr_id, category\n"
        "from eidr._core import _version\n"
        "assert is_valid_eidr_id('10.5240/7791-8534-2C23-9030-8610-5')\n"
        "assert category('10.5237/9DD9-E249') == 'party'\n"
        "assert _version.__version__ == '9.9.9' and len(_version.__commit__) == 40\n"
        "print('ok')\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "ok"


def test_generated_init_imports_nothing(tmp_path, source):
    m = _manifest(tmp_path, source, ["ids"])
    sync(m, source_path=source)
    init = (m.target_dir / "__init__.py").read_text()
    assert "import" not in init.replace("imports nothing", "")


# ── rewriting and closure ────────────────────────────────────────────────

def test_all_three_import_forms_are_rewritten_and_data_is_copied(tmp_path, source):
    m = _manifest(tmp_path, source, ["ids", "uses_ids", "normalize"], package="eidr_tools._core")
    sync(m, source_path=source)
    text = (m.target_dir / "uses_ids.py").read_text()
    assert "from eidr_tools._core.ids import is_valid_eidr_id" in text
    assert "import eidr_tools._core.ids as _ids" in text
    assert "from eidr_tools._core import ids" in text
    assert "eidr_core" not in text
    assert (m.target_dir / "normalize" / "data" / "table.csv").read_text() == "a,b\n1,2\n"
    assert (m.target_dir / "normalize" / "__init__.py").read_text() == "from .data import X\n"


def test_module_list_not_closed_under_imports_is_refused(tmp_path, source):
    m = _manifest(tmp_path, source, ["reaches_out"])
    with pytest.raises(VendorError, match=r"reaches_out\.py:1: imports eidr_core\.codes"):
        sync(m, source_path=source)
    assert not m.target_dir.exists(), "a refused sync leaves no target"


def _add_and_commit(source, files):
    pkg = source / "src" / "eidr_core"
    for rel, text in files.items():
        (pkg / rel).parent.mkdir(parents=True, exist_ok=True)
        (pkg / rel).write_text(text)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A", cwd=source)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "rel", cwd=source)


def test_a_relative_import_out_of_the_module_must_be_listed_too(tmp_path, source):
    # 0.68.1: only absolute imports were checked, so a function-local
    # `from ..ids import x` passed a sync without ids and failed at call time.
    _add_and_commit(source, {
        "relmod/__init__.py": "from .inner import Y\n"
                              "def f():\n    from ..ids import is_valid_eidr_id\n"
                              "    return is_valid_eidr_id\n",
        "relmod/inner.py": "from . import __name__ as _n\nY = 1\n",
    })
    m = _manifest(tmp_path, source, ["relmod"])
    with pytest.raises(VendorError, match=r"relmod/__init__\.py:3: a relative import reaches "
                                          r"eidr_core\.ids"):
        sync(m, source_path=source)
    m = _manifest(tmp_path, source, ["relmod", "ids"])
    sync(m, source_path=source)    # listed: accepted, imports left relative
    assert "from ..ids import" in (m.target_dir / "relmod" / "__init__.py").read_text()


def test_a_parenthesised_import_is_checked_by_its_real_names(tmp_path, source):
    """FCR CR-10: the line regex read `from eidr_core import (` as the name
    '' and refused with no module named, never seeing the continuation
    lines. ruff format wraps long import lists this way. Listed names sync
    (and the first line is rewritten); an unlisted one is refused BY NAME."""
    _add_and_commit(source, {
        "wrapped.py": "from eidr_core import (\n    ids,\n)\n"
                      "from eidr_core.ids import (\n    is_valid_eidr_id,\n)\n",
        "wrapped_out.py": "from eidr_core import (\n    ids,\n    codes,\n)\n",
        "wrapped_rel/__init__.py": "def f():\n    from ..ids import (\n"
                                   "        is_valid_eidr_id,\n    )\n    return 1\n",
    })
    m = _manifest(tmp_path, source, ["ids", "wrapped"], package="eidr_tools._core")
    sync(m, source_path=source)
    text = (m.target_dir / "wrapped.py").read_text()
    assert text.startswith("from eidr_tools._core import (\n    ids,\n)\n")
    assert "from eidr_tools._core.ids import (\n" in text and "eidr_core" not in text
    with pytest.raises(VendorError,
                       match=r"wrapped_out\.py:1: `from eidr_core import codes` reaches outside"):
        sync(_manifest(tmp_path, source, ["ids", "wrapped_out"]), source_path=source)
    with pytest.raises(VendorError, match=r"wrapped_rel/__init__\.py:2: a relative import "
                                          r"reaches eidr_core\.ids"):
        sync(_manifest(tmp_path, source, ["wrapped_rel"]), source_path=source)
    sync(_manifest(tmp_path, source, ["wrapped_rel", "ids"]), source_path=source)


def test_an_import_named_only_in_a_docstring_is_not_a_reference(tmp_path, source):
    """With the ast, text that merely LOOKS like an import (a docstring
    example) is not checked; only real import statements are. The line
    regex refused this module for a module nothing imports. The textual
    rewrite still renames the package on that line, as it always did."""
    _add_and_commit(source, {
        "doc_example.py": '"""Usage:\n\nfrom eidr_core.codes import x\n"""\nX = 1\n',
    })
    m = _manifest(tmp_path, source, ["doc_example"], package="eidr_tools._core")
    sync(m, source_path=source)
    assert "from eidr_tools._core.codes import x" in (m.target_dir / "doc_example.py").read_text()


def test_a_relative_import_past_the_root_is_refused(tmp_path, source):
    _add_and_commit(source, {"climber.py": "from .. import anything\n"})
    with pytest.raises(VendorError, match="beyond eidr_core"):
        sync(_manifest(tmp_path, source, ["climber"]), source_path=source)


def test_real_bmr_io_alone_is_refused_for_its_relative_ids_import(tmp_path, source):
    # The case python-tools hit on 2026-10-18: bmr_io's resolve_parent
    # imports ids relatively, so bmr_io alone is not closed.
    import shutil
    shutil.copytree(_SRC / "bmr_io", source / "src" / "eidr_core" / "bmr_io",
                    ignore=shutil.ignore_patterns("__pycache__"))
    _add_and_commit(source, {})
    with pytest.raises(VendorError, match=r"bmr_io/__init__\.py:\d+: a relative import reaches "
                                          r"eidr_core\.ids"):
        sync(_manifest(tmp_path, source, ["bmr_io"]), source_path=source)


def test_residual_string_reference_is_refused(tmp_path, source):
    m = _manifest(tmp_path, source, ["string_ref"])
    with pytest.raises(VendorError, match="residual reference to eidr_core"):
        sync(m, source_path=source)


def test_unknown_module_is_refused(tmp_path, source):
    m = _manifest(tmp_path, source, ["nope"])
    with pytest.raises(VendorError, match="no module 'nope'"):
        sync(m, source_path=source)


# ── the pin is honoured ──────────────────────────────────────────────────

def test_local_checkout_must_be_at_the_pin_and_clean(tmp_path, source):
    m = _manifest(tmp_path, source, ["ids"], commit="0" * 40)
    with pytest.raises(VendorError, match="manifest pins 000000000000"):
        sync(m, source_path=source)
    m = _manifest(tmp_path, source, ["ids"])
    (source / "src" / "eidr_core" / "ids" / "__init__.py").write_text("# edited\n", newline="\n")
    with pytest.raises(VendorError, match="uncommitted changes"):
        sync(m, source_path=source)


def test_both_sources_copy_the_commits_bytes_not_the_working_trees(tmp_path, source, monkeypatch):
    """A checkout is git's rendering of a commit under the local config, not
    the commit. With core.autocrlf=true and `* text=auto` (a Windows default
    plus eidr-core's own .gitattributes) package data is checked out CRLF, and
    a sync that read files wrote a MANIFEST.json hashing bytes that exist
    nowhere in git, so every LF checkout of the consumer failed `check`
    (python-sdk, 2026-12-08). Both ways of obtaining the pin are compared with
    each other and with the blob: a per-path test could not see them diverge."""
    blob = b"<a>\n  <b/>\n</a>\n"
    data = source / "src" / "eidr_core" / "normalize" / "data" / "schema.xsd"
    data.write_bytes(blob)
    (source / ".gitattributes").write_bytes(b"* text=auto\n")
    _git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A", cwd=source)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "data", cwd=source)
    # Force the condition on every platform, for the temporary clone as well.
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.autocrlf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "true")
    data.unlink()
    _git("checkout", "--", "src/eidr_core/normalize/data/schema.xsd", cwd=source)
    assert b"\r\n" in data.read_bytes(), "the fixture no longer reproduces a CRLF checkout"
    assert _git("status", "--porcelain", cwd=source) == ""

    local = _manifest(tmp_path / "a", source, ["normalize"])
    cloned = _manifest(tmp_path / "b", source, ["normalize"])
    from_local = sync(local, source_path=source)
    from_clone = sync(cloned)
    for m in (local, cloned):
        assert (m.target_dir / "normalize" / "data" / "schema.xsd").read_bytes() == blob
    assert from_local.files == from_clone.files
    assert check(local) == [] and check(cloned, resync=True) == []


def test_an_ignored_file_in_a_module_is_not_vendored(tmp_path, source):
    # Ignored files never show in `git status`, so the clean-tree refusal
    # cannot keep them out; reading the commit's tree does.
    (source / ".gitignore").write_text("*.bak\n", newline="\n")
    _git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A", cwd=source)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "ignore", cwd=source)
    (source / "src" / "eidr_core" / "normalize" / "notes.bak").write_text("scratch")
    m = _manifest(tmp_path, source, ["normalize"])
    sync(m, source_path=source)
    assert not (m.target_dir / "normalize" / "notes.bak").exists()


def test_manifest_validation():
    with pytest.raises(VendorError, match="40-hex"):
        _load('commit = "main"')
    with pytest.raises(VendorError, match="closed|non-empty"):
        _load('modules = []')
    with pytest.raises(VendorError, match="dotted import path"):
        _load('package = "eidr-core"')
    with pytest.raises(VendorError, match="missing"):
        _load("", drop="target")


def _load(override: str, drop: str | None = None):
    import tempfile
    base = {"source": '"x"', "commit": '"' + "a" * 40 + '"', "target": '"t"',
            "package": '"p.q"', "modules": '["ids"]'}
    if drop:
        del base[drop]
    if override:
        k = override.split("=")[0].strip()
        base[k] = override.split("=", 1)[1].strip()
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "vendor.toml"
        p.write_text("[vendor]\n" + "\n".join(f"{k} = {v}" for k, v in base.items()) + "\n")
        return load_manifest(p)


def test_flat_toml_fallback_matches_the_subset_the_manifest_uses():
    text = ('# comment\n[vendor]\nsource = "https://x/y.git"  # trailing\n'
            'modules = ["ids", "codes"]\n')
    assert _parse_flat_toml(text) == {"vendor": {"source": "https://x/y.git",
                                                 "modules": ["ids", "codes"]}}
    with pytest.raises(VendorError, match="unsupported value"):
        _parse_flat_toml("[vendor]\nn = 3\n")


def test_flat_toml_keeps_a_hash_inside_quotes():
    """FCR CM-09: the 3.10 fallback cut a value at a `#` inside its quotes
    (a URL fragment), then refused the manifest tomllib reads. Only a `#`
    outside quotes starts a comment."""
    text = ('[vendor]\nsource = "file:///x#y"  # comment\n'
            'modules = ["a#b", "c"]  # another\n')
    assert _parse_flat_toml(text) == {"vendor": {"source": "file:///x#y",
                                                 "modules": ["a#b", "c"]}}
    try:
        import tomllib
    except ModuleNotFoundError:
        return
    assert tomllib.loads(text) == _parse_flat_toml(text)


# ── check: every kind of drift ───────────────────────────────────────────

def test_check_is_clean_after_sync_and_catches_each_drift(tmp_path, source):
    m = _manifest(tmp_path, source, ["ids"])
    sync(m, source_path=source)
    assert check(m) == []
    assert check(m, source_path=source) == [], "byte comparison against a fresh copy"
    # local edit
    f = m.target_dir / "ids" / "__init__.py"
    f.write_text(f.read_text() + "\n# tweak\n")
    assert any("locally modified: ids/__init__.py" in p for p in check(m))
    sync(m, source_path=source)
    # extra file
    (m.target_dir / "extra.py").write_text("x = 1\n")
    assert any("extra file" in p for p in check(m))
    sync(m, source_path=source)
    # missing file
    (m.target_dir / "README.md").unlink()
    assert any("missing file: README.md" in p for p in check(m))
    sync(m, source_path=source)
    # pin moved without a sync
    moved = _manifest(tmp_path, source, ["ids"], commit="f" * 40)
    assert any("pin moved" in p for p in check(moved))
    # no manifest at all
    (m.target_dir / MANIFEST_FILE).unlink()
    assert check(m) == [f"{m.target_dir / MANIFEST_FILE} missing: run sync"]


def test_check_refuses_a_package_that_moved_without_a_sync(tmp_path, source):
    # Contract 1.1.0 (audit #134): the rewritten imports name the package,
    # so a vendor.toml package changed without a sync leaves every hash
    # matching while the copy still imports the old name. check compared
    # commit and modules but never package, so it reported the tree clean.
    m = _manifest(tmp_path, source, ["ids", "uses_ids"])
    sync(m, source_path=source)
    assert check(m) == []
    moved = _manifest(tmp_path, source, ["ids", "uses_ids"], package="eidr.vendored")
    problems = check(moved)
    assert problems == ["package changed: MANIFEST.json has 'eidr._core', vendor.toml says "
                        "'eidr.vendored': run sync"]
    assert "from eidr._core.ids" in (m.target_dir / "uses_ids.py").read_text()
    # A MANIFEST.json written without a package is drift too, not a pass.
    man = json.loads((m.target_dir / MANIFEST_FILE).read_text())
    del man["package"]
    (m.target_dir / MANIFEST_FILE).write_text(json.dumps(man))
    assert any("package changed" in p for p in check(m))


def test_resync_comparison_catches_a_consistent_hand_edit(tmp_path, source):
    """A hand-edit followed by regenerating MANIFEST.json keeps the hash
    table consistent; only a fresh copy of the pin exposes it."""
    m = _manifest(tmp_path, source, ["ids"])
    sync(m, source_path=source)
    f = m.target_dir / "ids" / "__init__.py"
    f.write_text(f.read_text() + "\n# tweak\n")
    import hashlib
    man = json.loads((m.target_dir / MANIFEST_FILE).read_text())
    man["files"]["ids/__init__.py"] = hashlib.sha256(f.read_bytes()).hexdigest()
    (m.target_dir / MANIFEST_FILE).write_text(json.dumps(man))
    assert check(m) == [], "hash table is consistent, so the cheap check passes"
    assert any("differs from a fresh sync" in p for p in check(m, source_path=source))


def test_cli_exit_codes(tmp_path, source, capsys):
    m = _manifest(tmp_path, source, ["ids"])
    cfg = str(m.path)
    assert main(["sync", "--config", cfg, "--from", str(source)]) == 0
    assert main(["check", "--config", cfg]) == 0
    (m.target_dir / "extra.py").write_text("x = 1\n")
    assert main(["check", "--config", cfg]) == 1
    assert "extra file" in capsys.readouterr().err
    bad = _manifest(tmp_path, source, ["reaches_out"])
    assert main(["sync", "--config", str(bad.path), "--from", str(source)]) == 2


# -- the pin and the contract move together (2026-11-29) ---------------------
# python-sdk's b7f6ada re-synced at 0.78.0's pin with the 0.83.0 tool: the
# manifest said contract 1.1.0, its CI installed the tool FROM THE PIN
# (contract 1.0.0), and check refused it on every job while every local run
# passed. sync now refuses a pin whose own tool implements another contract,
# before writing anything, and check --resync (which re-runs sync) too.

def _commit_tool(source, text):
    (source / "src" / "eidr_core" / "vendor" / "__init__.py").write_text(text)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qam", "tool", cwd=source)


@pytest.mark.parametrize("tool_text,said", [
    ('SPEC_VERSION = "1.0.0"\n', "carries vendoring contract 1.0.0"),
    ('"""a tree with no contract constant"""\n', "carries vendoring contract unknown"),
])
def test_sync_refuses_a_pin_whose_tool_has_another_contract(tmp_path, source, tool_text, said):
    m = _manifest(tmp_path, source, ["ids"])
    sync(m, source_path=source)                        # the matching pin syncs
    before = (m.target_dir / MANIFEST_FILE).read_bytes()
    _commit_tool(source, tool_text)
    moved = _manifest(tmp_path, source, ["ids"])       # same tree, pin at the new commit
    with pytest.raises(VendorError) as e:
        sync(moved, source_path=source)
    msg = str(e.value)
    assert said in msg and f"contract {SPEC_VERSION}" in msg and "Move the pin" in msg
    # Nothing written: the copy from the matching pin is untouched.
    assert (m.target_dir / MANIFEST_FILE).read_bytes() == before
    assert main(["sync", "--config", str(moved.path), "--from", str(source)]) == 2


def test_sync_refuses_a_pin_older_than_the_tool(tmp_path, source):
    import shutil as _shutil
    _shutil.rmtree(source / "src" / "eidr_core" / "vendor")
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qam", "no tool", cwd=source)
    with pytest.raises(VendorError, match="predates the vendoring tool"):
        sync(_manifest(tmp_path, source, ["ids"]), source_path=source)


def test_check_resync_meets_the_same_refusal(tmp_path, source):
    m = _manifest(tmp_path, source, ["ids"])
    sync(m, source_path=source)
    head = _git("rev-parse", "HEAD", cwd=source)
    assert check(m, source_path=source) == []          # matching contract: clean
    _commit_tool(source, 'SPEC_VERSION = "0.9.0"\n')
    # A copy pinned at the commit with the other contract cannot be
    # re-derived, so check --resync stops with sync's message. (The
    # manifest's commit is moved by hand so the cheap checks pass and the
    # re-sync runs; ids is byte-identical at both commits.) Fetch mode, no
    # --from: the shape of python-sdk's CI, a clone of the source at the pin.
    # The refusal comes before any byte comparison, so a clone's line-ending
    # conversion on Windows cannot mask it.
    newer = _git("rev-parse", "HEAD", cwd=source)
    assert newer != head
    m2 = _manifest(tmp_path, source, ["ids"], commit=newer)
    recorded = json.loads((m.target_dir / MANIFEST_FILE).read_text(encoding="utf-8"))
    recorded["commit"] = newer
    (m.target_dir / MANIFEST_FILE).write_text(json.dumps(recorded))
    with pytest.raises(VendorError, match="Move the pin"):
        check(m2, resync=True)


# -- the REAL vendored modules stay vendorable (2026-10-02) ------------------
# altidtool_io named its own package in a string from 0.39.0 to 0.45.0, so
# sync refused it and python-tools' pin froze at 0.34.1 with nobody noticing:
# the refusal only appears when someone tries to move the pin. This runs the
# real module through sync, so the next such edit fails HERE.
#
# 2026-11-29: the whole module directory is copied, not only __init__.py,
# because multi_form_kinds.json now lives in it (python-tools' ask 3a). The
# copy must answer multi_form_domains() with eidr-core's own list; until then
# it raised, and python-tools kept a byte copy of the file.

REAL_ALTIDTOOL = (Path(__file__).resolve().parent.parent
                  / "src" / "eidr_core" / "altidtool_io")


def test_real_altidtool_io_vendors_and_works_without_eidr_core(tmp_path, source):
    from eidr_core.altidtool_io import multi_form_domains
    pkg = source / "src" / "eidr_core"
    shutil.copytree(REAL_ALTIDTOOL, pkg / "altidtool_io",
                    ignore=shutil.ignore_patterns("__pycache__"))
    _git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A", cwd=source)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "altidtool", cwd=source)
    m = _manifest(tmp_path, source, ["altidtool_io"])
    sync(m, source_path=source)
    code = (
        "import sys\n"
        "sys.modules['eidr_core'] = None\n"
        f"sys.path.insert(0, {str(tmp_path / 'consumer' / 'src')!r})\n"
        "from eidr._core.altidtool_io import format_line, parse_line, multi_form_domains\n"
        "from eidr._core.altidtool_io import format_removal, parse_edit_line\n"
        "line = format_line('10.5240/7791-8534-2C23-9030-8610-5', 'IMDB', 'tt0000001')\n"
        "assert parse_line(line).value == 'tt0000001'\n"
        # format_removal (2026-11-26) is stdlib-only like the rest; python-tools
        # gains it with its next pin move, so the vendored copy must carry it.
        "gone = format_removal('10.5240/7791-8534-2C23-9030-8610-5', 'IMDB')\n"
        "assert parse_edit_line(gone).alt_type == 'IMDB'\n"
        "print(sorted(multi_form_domains()))\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == str(sorted(multi_form_domains()))
    assert "altidtool_io/multi_form_kinds.json" in json.loads(
        (m.target_dir / MANIFEST_FILE).read_text(encoding="utf-8"))["files"]


# -- bmr_map vendors with its closure (B5, 2026-10-13) -----------------------
# python-tools adopts bmr_map by vendoring (its blocker B3: the tools run with
# only the SDK installed). bmr_map imports bmr_io (family_layout) and
# inheritance (is_absent), and bmr_io imports ids relatively, so the closure is
# four modules; ordering joined it at 0.58.0 (is_shortdoi) and mddf_json with
# record_to_xml (its schema-ordered writer, and the bundled XSDs it reads as
# package data). Until 2026-10-13 bmr_io and inheritance named their own
# package in comments, which sync refuses; this test runs the REAL closure
# through sync and uses the copy with eidr_core blocked, so such text returning
# fails HERE rather than when python-tools next moves its pin.

_SRC = Path(__file__).resolve().parent.parent / "src" / "eidr_core"


def test_real_bmr_map_closure_vendors_and_works_without_eidr_core(tmp_path, source):
    import shutil
    pkg = source / "src" / "eidr_core"
    for mod in ("bmr_map", "bmr_io", "inheritance", "ordering", "mddf_json"):
        shutil.copytree(_SRC / mod, pkg / mod, ignore=shutil.ignore_patterns("__pycache__"))
    _git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A", cwd=source)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "bmr_map", cwd=source)
    m = _manifest(tmp_path, source,
                  ["bmr_map", "bmr_io", "inheritance", "ids", "ordering", "mddf_json"])
    sync(m, source_path=source)
    code = (
        "import sys\n"
        "sys.modules['eidr_core'] = None\n"
        f"sys.path.insert(0, {str(tmp_path / 'consumer' / 'src')!r})\n"
        "from eidr._core.bmr_map import row_from_blocks, record_from_row, record_from_xml\n"
        "from eidr._core.bmr_map import record_to_xml\n"
        "xml = '<FullMetadata xmlns=\"http://www.eidr.org/schema\"><BaseObjectData>'\n"
        "xml += '<ID>x</ID></BaseObjectData></FullMetadata>'\n"
        "assert record_from_xml(xml)['FullMetadata']['BaseObjectData'] == {'ID': 'x'}\n"
        "base = {'ResourceName': [{'Title': 'T'}],\n"
        "        'AlternateID': [{'AltID': 'tt1', 'Type': 'IMDB'}]}\n"
        "row = row_from_blocks(base, {}, 'non_episodic')\n"
        "assert row['Title'] == 'T' and row['IMDb'] == 'tt1'\n"
        "cells = {'Title': 'T', 'Alt ID 2': 'x', 'Domain 2': 'example.org'}\n"
        "rec = record_from_row(cells, 'non_episodic')\n"
        "assert rec['SelfDefinedMetadata']['BaseObjectData']['AlternateID'] == "
        "[{'AltID': 'x', 'Domain': 'example.org'}]\n"
        # record_to_xml reads the copy's bundled XSDs (Alt ID types, order).
        "out = record_to_xml(rec)\n"
        "assert 'xsi:type=\"Proprietary\"' in out, out\n"
        "assert record_from_xml(out)['SelfDefinedMetadata']['BaseObjectData']['AlternateID'] "
        "== [{'AltID': 'x', 'Type': 'Proprietary', 'Domain': 'example.org'}]\n"
        "print('ok')\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "ok"


# -- merge vendors with its closure (S3, 2026-11-26) -------------------------
# merge-rules.md places the engine in python-tools' MergeTool by vendoring, so
# eidr_core.merge must stay stdlib-only and closed over modules that vendor.
# That is why rule 18 imports C5's identity helpers from altidtool_io (they
# moved there for this) and never altid_audit, whose db_schemas dependency
# names its own package. Since 2026-11-29 the multi-form list ships inside
# altidtool_io, so the copy also merges with MergeOptions() left at its
# default (None reads the list); before, that raised in a vendored copy.

_MERGE_CLOSURE = ["merge", "bmr_map", "bmr_io", "inheritance", "ids", "ordering", "mddf_json",
                  "altidtool_io", "normalize", "codes"]


def test_real_merge_closure_vendors_and_works_without_eidr_core(tmp_path, source):
    import shutil
    pkg = source / "src" / "eidr_core"
    shutil.rmtree(pkg / "normalize")       # the fixture's toy normalize; the real one is used
    for mod in _MERGE_CLOSURE:
        if mod == "ids":
            continue                       # the fixture already carries the real ids
        shutil.copytree(_SRC / mod, pkg / mod, ignore=shutil.ignore_patterns("__pycache__"))
    _git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A", cwd=source)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "merge", cwd=source)
    m = _manifest(tmp_path, source, _MERGE_CLOSURE)
    sync(m, source_path=source)
    code = (
        "import sys\n"
        "sys.modules['eidr_core'] = None\n"
        f"sys.path.insert(0, {str(tmp_path / 'consumer' / 'src')!r})\n"
        "from eidr._core.merge import merge, MergeOptions\n"
        "from eidr._core.bmr_map import record_to_xml\n"
        "base = {'ResourceName': [{'Title': 'T', '_lang': 'en'}], 'CountryOfOrigin': ['US']}\n"
        "cur = record_to_xml({'SelfDefinedMetadata': {'BaseObjectData': dict(base, ID='x')}})\n"
        "sup = {'SelfDefinedMetadata': {'BaseObjectData': dict(base, CountryOfOrigin=['US', 'FR'],"
        " AlternateID=[{'AltID': '603', 'Type': 'Proprietary', 'Domain': 'themoviedb.org'}])}}\n"
        "rep = merge(cur, sup, MergeOptions(multi_form_domains=frozenset()))\n"
        "assert [c.field for c in rep.changes] == ['country_of_origin', "
        "'alt_id:proprietary|themoviedb.org'], rep.changes\n"
        "assert '<CountryOfOrigin>FR</CountryOfOrigin>' in rep.merged_xml\n"
        "assert merge(cur, sup, MergeOptions()).merged_xml == rep.merged_xml\n"
        "print('ok')\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "ok"


def test_real_verdicts_closure_vendors_and_works_without_eidr_core(tmp_path, source):
    """C4 (0.53.0) is meant to be vendorable with bmr_io and ids."""
    import shutil
    pkg = source / "src" / "eidr_core"
    for mod in ("verdicts", "bmr_io"):
        shutil.copytree(_SRC / mod, pkg / mod, ignore=shutil.ignore_patterns("__pycache__"))
    _git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A", cwd=source)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "verdicts", cwd=source)
    m = _manifest(tmp_path, source, ["verdicts", "bmr_io", "ids"])
    sync(m, source_path=source)
    code = (
        "import sys\n"
        "sys.modules['eidr_core'] = None\n"
        f"sys.path.insert(0, {str(tmp_path / 'consumer' / 'src')!r})\n"
        "from eidr._core.verdicts import resolve_row\n"
        "row = {'EIDR Assessment': 'Accept: sole match',\n"
        "       'EIDR Proposed Match': '10.5240/7791-8534-2C23-9030-8610-5'}\n"
        "assert resolve_row(row, 4).status == 'CONFIRMED'\n"
        "print('ok')\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "ok"



def test_real_registry_fault_vendors_alone_and_agrees_with_the_package(tmp_path, source):
    """0.106.0: python-tools vendors the reading without the registry package.

    The vendored copy and the installed property are two ways to the same
    answer, so they are asserted against each other on the answers of record.
    """
    import shutil

    from eidr_core.registry import OperationStatus
    pkg = source / "src" / "eidr_core"
    shutil.copy(_SRC / "registry_fault.py", pkg / "registry_fault.py")
    _git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A", cwd=source)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "fault", cwd=source)
    m = _manifest(tmp_path, source, ["registry_fault"])
    sync(m, source_path=source)
    answers = [
        (0, "success", ""),
        ("2", "registry in read-only error", ""),
        (2, "pending", ""),
        (4, "validation error", "Duplicate Director"),
        ("5", "other error", "net.cnri.eidr.SystemException: system error"),
        (5, "other error", "something new"),
    ]
    code = (
        "import sys, types\n"
        "sys.modules['eidr_core'] = None\n"
        f"sys.path.insert(0, {str(tmp_path / 'consumer' / 'src')!r})\n"
        "from eidr._core.registry_fault import is_registry_fault\n"
        f"for c, t, d in {answers!r}:\n"
        "    print(int(is_registry_fault(types.SimpleNamespace(code=c, type=t, details=d))))\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    vendored = [bool(int(x)) for x in r.stdout.split()]
    installed = [OperationStatus(int(c), t, d).is_registry_fault for c, t, d in answers]
    assert vendored == installed == [False, True, False, False, True, False]


def test_real_registry_children_vendors_alone(tmp_path, source):
    """0.136.0: BMRTool vendors the children read without the registry package.

    Run with a stand-in for the SDK, because the point is that the copy needs
    nothing else of eidr-core; the installed names must be the same objects."""
    import shutil

    from eidr_core import registry, registry_children
    for name in registry_children.__all__:
        assert getattr(registry, name) is getattr(registry_children, name)
    pkg = source / "src" / "eidr_core"
    shutil.copy(_SRC / "registry_children.py", pkg / "registry_children.py")
    _git("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A", cwd=source)
    _git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "children", cwd=source)
    sync(_manifest(tmp_path, source, ["registry_children"]), source_path=source)
    code = (
        "import sys, types\n"
        "sys.modules['eidr_core'] = None\n"
        f"sys.path.insert(0, {str(tmp_path / 'consumer' / 'src')!r})\n"
        "from eidr._core.registry_children import RegistryUnreadable, read_children\n"
        "import eidr\n"
        "class E(Exception): pass\n"
        "eidr.EIDRError, eidr.EIDRClientError = E, type('C', (E,), {})\n"
        "eidr.EIDRAuthenticationError = type('A', (E,), {})\n"
        "eidr.GraphTraversalType = types.SimpleNamespace(GET_CHILDREN='c')\n"
        "def ask(answer):\n"
        "    def call(kind, eidr_id):\n"
        "        if isinstance(answer, Exception): raise answer\n"
        "        return answer\n"
        "    return read_children(types.SimpleNamespace(graph_traversal_xml=call), 'P')\n"
        "print(ask('<r><SimpleMetadata><ID>C</ID></SimpleMetadata></r>')[0].eidr_id)\n"
        "print(ask(E('no children')))\n"
        "try: ask(E('timed out'))\n"
        "except RegistryUnreadable: print('unreadable')\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.split() == ["C", "[]", "unreadable"]


# -- every manifest or tree error is a VendorError, exit 2 (0.68.0) ----------
# Dictionary audit 2026-10-02: a missing vendor.toml, a TOML syntax error, an
# unparseable MANIFEST.json and a missing git each escaped as a raw traceback
# with exit 1 -- the code the CLI reserves for "check found drift", so a CI
# gate read a broken setup as drift.

def test_missing_vendor_toml_is_a_vendor_error(tmp_path, capsys):
    cfg = tmp_path / "vendor.toml"
    with pytest.raises(VendorError, match="cannot read"):
        load_manifest(cfg)
    assert main(["check", "--config", str(cfg)]) == 2
    assert "error:" in capsys.readouterr().err


def test_toml_syntax_error_is_a_vendor_error(tmp_path):
    cfg = tmp_path / "vendor.toml"
    cfg.write_text('[vendor]\nsource = "unterminated\n')
    # 3.11+ reports it through tomllib, 3.10 through the flat parser; both
    # must surface as VendorError.
    with pytest.raises(VendorError):
        load_manifest(cfg)
    assert main(["sync", "--config", str(cfg)]) == 2


def test_bad_manifest_json_is_a_vendor_error(tmp_path, source, capsys):
    m = _manifest(tmp_path, source, ["ids"])
    sync(m, source_path=source)
    (m.target_dir / MANIFEST_FILE).write_text("{not json")
    with pytest.raises(VendorError, match="not valid JSON"):
        check(m)
    assert main(["check", "--config", str(m.path)]) == 2
    (m.target_dir / MANIFEST_FILE).write_text("[]")
    with pytest.raises(VendorError, match="not a JSON object"):
        check(m)


def test_missing_git_is_a_vendor_error(tmp_path, source, monkeypatch):
    import eidr_core.vendor as vendor_mod

    def no_git(*a, **k):
        raise FileNotFoundError(2, "No such file or directory", "git")
    m = _manifest(tmp_path, source, ["ids"])
    monkeypatch.setattr(vendor_mod.subprocess, "run", no_git)
    with pytest.raises(VendorError, match="git is not installed"):
        sync(m, source_path=source)
    assert main(["sync", "--config", str(m.path), "--from", str(source)]) == 2


# ── FCR CA-06 / CA-07: one reading of the pyproject version ──────────────

def test_the_pyproject_version_has_one_reading_and_vendor_uses_it(tmp_path):
    """CA-07: eidr_core._pyproject_version is the package's one reading;
    __version__ (editable install) and vendor's pinned-checkout version both
    go through it. An unreadable or version-less file is None, which vendor
    refuses as a VendorError."""
    from eidr_core import __version__, _pyproject_version
    from eidr_core.vendor import _source_version
    root = Path(__file__).resolve().parent.parent
    assert __version__ == _pyproject_version(root / "pyproject.toml") is not None
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\nversion = "1.2.3"\n')
    assert _pyproject_version(tmp_path / "pyproject.toml") == _source_version(tmp_path) == "1.2.3"
    assert _pyproject_version(tmp_path / "absent.toml") is None
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n')
    with pytest.raises(VendorError, match="has no version"):
        _source_version(tmp_path)


def test_importing_the_package_does_not_load_importlib_metadata():
    """CA-06: an editable install answers __version__ from pyproject.toml,
    so `import eidr_core` must not pay for importlib.metadata."""
    code = ("import sys, eidr_core\n"
            "print('importlib.metadata' in sys.modules, eidr_core.__version__)\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                       cwd=Path(__file__).resolve().parent.parent)
    assert r.returncode == 0, r.stderr
    loaded, version = r.stdout.split()
    assert loaded == "False" and version != "0.0.0+unknown"
