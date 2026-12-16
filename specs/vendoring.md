# Vendoring — one implementation inside a package that cannot depend on eidr-core

**Version:** 1.1.5 (contract 1.1.0; history in section 9). 1.0.0 LANDED 2026-09-11 (eidr-core 0.31.0, `eidr_core.vendor`).
**Proposed by:** python-tools (2026-09-08). **Accepted:** 2026-09-10.
**First consumer shape:** python-sdk (2026-09-10). **Owner of the mechanism:** eidr-core.

## 1. Why a copy, and why a mechanism

Two portfolio deliverables must be self-contained. The Python SDK (`eidr`, on
PyPI) is something eidr-core depends ON, so the SDK cannot depend back. The
command-line tools ship as `.py` files that must run with only the SDK
installed. Both need logic that lives here — the SDK today carries a second
implementation of `eidr_core.ids`, which is exactly the class of duplicate
this repository exists to prevent, in the module whose wrong answer looks
like a confident one.

The dependency direction is the proof that R13's "a copy is a bug until
proven otherwise" asks for: the copy is unavoidable. What is avoidable is a
copy made by hand, or by a copier each consumer writes for itself. So the
mechanism has one home (`eidr_core.vendor`), consumers run it, and the two
self-contained consumers get byte-identical copies whenever their pins are
equal — and exactly the pin's difference otherwise.

## 2. The consumer's manifest — `vendor.toml`

```toml
[vendor]
source  = "https://github.com/EIDR-ID/eidr-core.git"
commit  = "<40-hex sha>"          # the exact commit vendored; never a branch or tag
target  = "src/eidr/_core"        # directory, relative to this file; REPLACED on sync
package = "eidr._core"            # import path the rewritten code uses
modules = ["ids"]                 # eidr_core modules to copy; must be closed under imports
```

* `commit` is a SHA. A branch would make the vendored copy a moving target
  inside a release artefact; `@main` pinning stays the rule for consumers
  that depend on the *package*.
* `modules` must be **closed under imports**: if a listed module imports
  `eidr_core.X`, `X` must be listed too. `sync` refuses otherwise, naming
  the file and line. (`ids` imports only `re`, so `["ids"]` is closed.)
* `target` is owned by the tool. Nothing in it is hand-edited.

## 3. What `sync` does

```
python -m eidr_core.vendor sync --config vendor.toml            # fetch the pin
python -m eidr_core.vendor sync --config vendor.toml --from D:\Software\eidr-core
```

1. Obtains eidr-core **at the pinned commit**: a temporary clone, or with
   `--from` a local checkout whose `HEAD` must equal the pin and whose
   `src/eidr_core` must be clean. A local tree that has moved on would make
   the manifest lie about what was copied. **The pinned commit's own tool
   must implement this tool's contract** (its `vendor.SPEC_VERSION`, read as
   text). A consumer whose CI installs the tool from the pin would refuse a
   manifest written under another contract, so `sync` refuses first, before
   anything is written (eidr-core 0.85.0).
   **Module content is read from the commit's objects, never from working
   files** (eidr-core 0.97.1). A checkout is git's rendering of a commit
   under the local configuration: on Windows, `core.autocrlf=true` checks
   package data out with CRLF, and a manifest hashing those bytes fails
   `check` on every LF checkout of the consumer. Untracked and ignored
   files are never copied for the same reason.
2. Copies `src/eidr_core/<module>/` (or `<module>.py`) for each listed
   module into `<target>/<module>`, package data included, `__pycache__`
   excluded.
3. Rewrites imports in every copied `.py`: `from eidr_core.X import Y`,
   `from eidr_core import X`, `import eidr_core.X` become `<package>...`.
   Relative imports are untouched. Any import reaching a module not in
   `modules` is an error.
4. Refuses the sync if any copied `.py` still contains the text
   `eidr_core` after rewriting — a string such as
   `importlib.resources.files("eidr_core.specs")` survives an import
   rewrite and fails at runtime in the consumer. A module that does that is
   not vendorable as-is; it needs a seam here first.
5. Writes the generated files: `__init__.py` (a docstring, **no
   imports**), `_version.py` (`__version__`, `__commit__`, `__source__`,
   `__modules__`, `__spec_version__`), `README.md`.
6. Writes `MANIFEST.json`: contract version, source, commit, eidr-core
   version, package, modules, sync time, and the SHA-256 of every file
   **after** rewriting. The manifest is the contract.

## 4. What `check` does — the consumer's CI gate

```
python -m eidr_core.vendor check --config vendor.toml            # hashes only
python -m eidr_core.vendor check --config vendor.toml --resync   # also re-copy the pin and compare
```

Exit 1 with a list of problems, or 0. Always: `MANIFEST.json` present and
at this contract; its commit equals the pin (a moved pin without a sync is
drift); its `modules` and its `package` equal `vendor.toml`'s (the package
since 1.1.0: the import rewrite writes the package name into the copied
files, so a package changed without a sync left every hash matching while
the copy still imported the old name); every tracked file's hash matches (a local edit is drift); no extra
or missing files; no residual `eidr_core` text. With `--resync` or
`--from`, additionally a fresh copy of the pin is made in a temporary
directory and compared byte-for-byte, which catches a hand-edit that kept
the hash table consistent by re-running `sync` against an edited checkout.

## 4a. The consumer's own tests must not skip when eidr-core is absent

Absent eidr-core is the SHIPPING configuration -- it is the whole reason the
copy exists -- so a consumer test that `importorskip`s eidr-core passes on
exactly the machines the copy is for. `check` needs eidr-core installed (it
re-derives the closure), so it is the CI gate, not the deployment test.
The consumer's suite should verify the manifest with nothing but the
standard library: the pin equals `MANIFEST.json`'s commit, every SHA-256
matches, nothing is extra or missing, no residual `eidr_core` text -- and
run `check` as the authority *in addition* when eidr-core is importable.
A third test that no module in the consumer's package imports `eidr_core`
directly is the deployment promise itself, and it is otherwise invisible on
a developer machine. (python-tools `tests/test_vendor_pin.py`, 2026-09-12;
both paths mutation-tested against a hand edit.)

A vendored module lands inside the consumer's own package and so meets the
consumer's gate, including `mypy --strict` if that is what they run: keep
every public function here fully annotated (`write_lines` was not, 0.33.0).

## 5. Guarantees

* **The copy imports with no other eidr-core file present.** This is the
  SDK's stated requirement and it is tested: `tests/test_vendor.py` imports
  a vendored `ids` in a subprocess with `eidr_core` blocked from
  `sys.modules`. The generated `__init__.py` imports nothing, so a consumer
  may vendor a single module.
* **Behaviour does not change.** The consumer keeps its own conformance
  vectors (the SDK's 229 IDs) as tests against the vendored copy; the
  mechanism moves text, not semantics.
* **Deterministic.** Same pin, same modules, same package name → same bytes
  (the only non-deterministic field, `synced_at`, lives in `MANIFEST.json`
  and is excluded from comparison).

## 6. Policy

* A vendored module is **read-only** in the consumer. Fixes go to eidr-core
  and reach the consumer by moving the pin.
* **The pin and the contract version move together.** A contract bump is
  adopted by moving the pin to a release that carries it (or a later one),
  then running `sync`. Never re-sync the old pin with a newer tool. python-sdk
  `b7f6ada` (2026-11-28) did, and its CI, which installs the tool from the
  pin, refused the manifest.
* **The consumer's repository checks the target out byte for byte.** Declare
  `<target>/** -text` in the consumer's `.gitattributes` (a rule that gives
  every file there `eol=lf` also serves). `check` hashes the files as they
  are on disk, and `sync` writes the commit's bytes (eidr-core 0.97.1).
  Without the rule, a Windows checkout with `core.autocrlf=true` renders
  vendored package data (schemas, CSV tables) with CRLF, so the same commit
  passes `check` on one machine and fails on another (python-tools'
  tree, measured 2026-12-08: index LF, working files CRLF).
* Tests for vendored logic stay in eidr-core. The consumer runs `check` and
  its own conformance tests against `specs/`.
* Extras are the consumer's problem: a vendored `bmr_io.read_sheet` still
  needs openpyxl; the vendored module keeps its lazy imports and the
  consumer declares what it uses.
* A consumer documents the target as generated and not part of its public
  API (the SDK: `eidr._core`, in `STABILITY.md`).

## 7. What is vendorable today

Regenerated 2026-11-28 from a trial `sync` of every top-level module into a
temporary consumer (eidr-core after 0.82.0). At 1.1.1 (eidr-core 0.85.0)
`multi_form_kinds.json` moved into `altidtool_io`, so every closure that
includes `altidtool_io` now copies it; those four rows are updated. Each module was synced alone;
when `sync` refused it for a missing import, the named module was added and
the sync retried, so "closure" is the smallest `modules` list that syncs.
Third-party extras are not part of the closure (section 6): `compare` needs
rapidfuzz, the `bmr_io` sheet reader openpyxl, `registry` the SDK.

| module | closure (`modules` to list) | package data copied | `sync` |
|---|---|---|---|
| `ids` | `ids` | none | vendors |
| `codes` | `codes` | none | vendors |
| `ordering` | `ordering` | none | vendors |
| `inheritance` | `inheritance` | none | vendors |
| `swap` | `swap` | none | vendors |
| `verify` | `verify` | none | vendors |
| `secrets_loader` | `secrets_loader` | none | vendors |
| `uri_mapping` | `uri_mapping` | none | vendors |
| `altidtool_io` | `altidtool_io` | `altidtool_io/multi_form_kinds.json`, `altidtool_io/equivalent_domains.json` | vendors |
| `normalize` | + `codes` | `normalize/data/*.csv` | vendors |
| `mddf_json` | `mddf_json` | `mddf_json/schemas/` (the EIDR XSDs) | vendors |
| `bmr_io` | + `ids` | none | vendors |
| `lookup` | + `ids` | none | vendors |
| `bmr_rows` | + `swap` | none | vendors |
| `verdicts` | + `bmr_io`, `ids` | none | vendors |
| `bmr_map` | + `bmr_io`, `inheritance`, `mddf_json`, `ordering`, `ids` | `mddf_json/schemas/` | vendors |
| `confirmed_pairs` | + `altidtool_io`, `bmr_rows`, `ids`, `lookup`, `verdicts`, `swap`, `bmr_io` | `altidtool_io/multi_form_kinds.json`, `altidtool_io/equivalent_domains.json` | vendors |
| `merge` | + `altidtool_io`, `bmr_map`, `inheritance`, `mddf_json`, `normalize`, `bmr_io`, `ordering`, `codes`, `ids` | `normalize/data/`, `mddf_json/schemas/`, `altidtool_io/multi_form_kinds.json`, `altidtool_io/equivalent_domains.json` | vendors |
| `external` | + `codes` | none | **refused**, step 4: `eidr_core.` named in docstrings of `external/__init__.py` and `external/tmdb.py` (prose only; no runtime reference, so rewording is the whole seam) |
| `registry` | `registry` | none | **refused**, step 4: a runtime string in `registry/__init__.py` (`"Configured via eidr_core.registry.get_registry_client"`) |
| `db_schemas` | `db_schemas` | none | **refused**, step 4: `files("eidr_core")` reads its manifests by package name |
| `altid_audit` | + `altidtool_io`, `db_schemas`, `ids` | none | **refused**, step 4: comments in `altid_audit/__init__.py`, and `db_schemas` above |
| `compare` | + `normalize`, `inheritance`, `altidtool_io`, `ordering`, `codes` | none | **refused**, step 4: `compare/spec.py` reads `files("eidr_core") / "specs"`; `_params.py` names the package in its error text |
| `vendor`, `dictionary`, `scripts` | itself | none | **refused**, step 4: tooling that names `eidr_core` in commands and help; not meant to be vendored |

`sync` is the verifier; this table is not, and it is true only of the tree
it was made from: run `sync` at your own pin. A module that fails step 4
needs a seam in eidr-core before it can be vendored, and that is a proposal
like any other.

## 8. Versioning

This document is versioned independently of the package. A change to the
manifest format, the generated files, or what `check` refuses is a bump
here and a note in `eidr_core.vendor.SPEC_VERSION`; `check` refuses a
`MANIFEST.json` written under a different contract version until the
consumer re-syncs. A consumer adopts a new contract by moving its pin to the
release that carries it; `sync` refuses a pin whose own tool implements
another contract.

**Wording-only changes bump the patch level of this document, never the
contract** (operator ruling 2026-11-29). An edit that touches none of the
three triggers above (prose, a corrected table row, a new policy sentence)
gives `1.1.0 -> 1.1.1`, recorded in section 9. `SPEC_VERSION`, which `check`
compares, keeps naming the contract, so no consumer has to re-sync for
prose. A new `sync` refusal is not a trigger: `check` itself refuses
nothing new, and a manifest it accepted before it still accepts.

## 9. History

| version | date | change | what a consumer does |
|---|---|---|---|
| 1.0.0 | 2026-09-11 | First contract (eidr-core 0.31.0). | — |
| 1.1.0 | 2026-11-28 | `check` also refuses a `vendor.toml` whose `package` differs from the one `MANIFEST.json` recorded (audit #134). Section 7 regenerated from a trial `sync` of every module (audit #138). Manifest format and generated files unchanged except the contract version they carry. | Re-run `sync` at the same pin: `check` refuses a 1.0.0 `MANIFEST.json` (section 8) until then. |
| 1.1.1 | 2026-11-29 | Wording only; contract stays 1.1.0. The pin and the contract move together (section 3 step 1, section 6, section 8), and `sync` (so also `check --resync`) refuses a pin whose own tool implements another contract (eidr-core 0.85.0; python-sdk 2026-11-28). Section 7: closures with `altidtool_io` copy `altidtool_io/multi_form_kinds.json`. Section 8: wording-only changes bump this patch level, not the contract. | Nothing. A `MANIFEST.json` at contract 1.1.0 stays valid. |
| 1.1.2 | 2026-12-07 | Wording only; contract stays 1.1.0. Section 7 loses its `altid_apply` row: the module was removed in eidr-core 0.97.0 (deprecated in 0.96.0; no tree imports it). | Nothing. |
| 1.1.3 | 2026-12-08 | Wording only; contract stays 1.1.0. Section 3 step 1: `sync` reads module content from the pinned commit's objects, not from working files (eidr-core 0.97.1; python-sdk's finding: a Windows sync hashed CRLF package data that git stores as LF). Manifest format, generated files and what `check` refuses are unchanged. | Nothing, if `check` passes in your CI. If a `MANIFEST.json` was written on Windows and fails there on package data, move the pin to 0.97.1 or later and re-run `sync`. |
| 1.1.4 | 2026-12-08 | Wording only; contract stays 1.1.0. Section 6: the consumer's `.gitattributes` must check the target out byte for byte (`<target>/** -text`), because `check` hashes files as they are on disk. The tool is unchanged. | python-sdk: nothing (its rule already gives LF). python-tools: add the rule, move the pin to 0.97.1 or later, re-run `sync`. |
| 1.1.5 | 2026-12-16 | Wording only; contract stays 1.1.0. Section 7: `altidtool_io` has a second data file, `altidtool_io/equivalent_domains.json` (eidr-core 0.114.0; the declared list of equivalent Alt ID domains). `sync` copies a module's own directory, so the tool is unchanged. | A consumer that vendors `altidtool_io` gets the file at its next `sync` from a pin at 0.114.0 or later; nothing until it wants the new accessors. |
