"""Runtime parameter source for the L2 comparators.

The comparators read tuning constants (NL_MODIFIER, FIELD_BONUS_CAP,
NAME_MATCH_MIN, DATE_*, DUR_*, ...) through this module via
plain attribute access (``config.NAME_MATCH_MIN`` style — the extracted code
is textually unchanged from its BMR-Review origin). A consumer registers its
parameter object once at startup:

    import eidr_core.compare
    eidr_core.compare.set_params(<module or object with the constants>)

Who registers what, today:

* BMR-Review registers its ``eidr_dedup_score.config`` in its compare shim.
  That module is the AUTHORING surface: ``compare-spec.json`` is generated
  from it (see ``spec``, "Direction of authority"), so BMR-Review tunes
  there, per creation type, as always.
* De-Dupe UI's vector generator inherits that registration through
  BMR-Review's shim.
* eidr-core's own tests register ``SimpleNamespace(**load_spec())``, the
  packaged spec.

The authoring direction is RATIFIED (operator 2026-12-02, Full Code Review
conflict 20): BMR-Review's ``config.py`` stays the authoring surface and its
``regen_compare_spec.py`` generates ``compare-spec.json`` from it. This
process-global registration is therefore the standing mechanism, not an
interim one.

All comparator reads are lazy (inside function bodies — verified at
extraction time), so registration only needs to happen before the first
scoring call, not before import.
"""
from __future__ import annotations

from typing import Any

_source = None


def set_source(obj: Any) -> None:
    """Register the object whose attributes supply the tuning constants."""
    global _source
    _source = obj


def get_source() -> Any:
    return _source


def __getattr__(name: str):
    # PEP 562 module-level attribute hook: forwards config.X reads to the
    # registered source. Only called for names not defined above.
    #
    # Underscore/dunder probes MUST raise AttributeError, not our helpful
    # RuntimeError: the import system itself does hasattr(module, '__path__')
    # during `from ._params import ...`, and hasattr() only swallows
    # AttributeError — anything else aborts the package import. Tuning
    # constants are UPPERCASE names, never underscore-prefixed, so this
    # split loses nothing.
    if name.startswith("_"):
        raise AttributeError(name)
    if _source is None:
        raise RuntimeError(
            "eidr_core.compare: no parameter source registered. Call "
            "eidr_core.compare.set_params(<config module or spec object>) "
            "before scoring. (BMR-Review does this in its compare shim.)")
    return getattr(_source, name)
