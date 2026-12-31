"""
Is a registry answer the registry's own fault, or the record's?

A top-level module with nothing but the standard library, so that it can be
vendored alone (0.106.0, python-tools' request of 2026-12-14). The
``registry`` package re-exports ``is_registry_fault`` and its
``OperationStatus`` has it as a property; a consumer that installs the
package uses those and never needs this path. The background, and why the
test is narrow, is in ``registry/operation_status.py``.

The answer is duck-typed on ``code``, ``type`` and ``details``, because the
consumers hold three kinds of object: the shared ``OperationStatus``, the
SDK's exceptions, and python-tools' own verdicts (whose code is a string).
"""

from __future__ import annotations

import re
from typing import Any

__all__ = ["is_registry_fault"]

# The registry's own faults: the write was sound and the registry could not
# take it. Every form here was captured from production, and each cleared on
# a later try of the same write:
#   * 2 / "registry in read-only error", no details. 120 writes in
#     LanguageTool on 2026-11-28 (all 120 applied on one re-run) and 237 in
#     eidr-wikidata since 2026-09-04. So far only ever raised by the modify
#     call itself, never seen inside an OperationStatus block.
#   * 5 / "other error" / "net.cnri.eidr.SystemException: system error".
#     Two in eidr-wikidata in October (both applied on the next run) and the
#     production outage of 2026-12-14. Always a verdict on a token.
#   * 5 / "other error" / "system busy: de-duplication connection failure".
#     Three consecutive match queries in eidr-wikidata's production Match of
#     2026-12-31 (00:17 UTC); all three answered on the next try, 28 minutes
#     later. The first form seen on a READ: the registry asks its
#     de-duplication service for a match query too, and that connection was
#     what failed. The test is on "system busy" alone, since the part after
#     the colon names whichever internal service was unreachable.
# Code 2 is shared with "pending", so the read-only form is told apart by
# its type; code 5 "other error" is the registry's catch-all, so that form
# is told apart by its details.
_CODE_READ_ONLY = 2
_CODE_OTHER_ERROR = 5
_READ_ONLY_RE = re.compile(r"read[- ]only", re.I)
_SYSTEM_ERROR_RE = re.compile(r"SystemException|system error|system busy", re.I)


def _is_read_only_type(type_: str) -> bool:
    return bool(_READ_ONLY_RE.search(type_))


def is_registry_fault(answer: Any) -> bool:
    """True when a registry answer is the REGISTRY's fault, not the record's.

    ``answer`` is an ``OperationStatus`` or an SDK exception raised by a
    write call or, since 0.132.2, by a match query: anything carrying
    ``code``, ``type`` and ``details``. Both
    occur (see the table above), and a caller that meets both must read
    them the same way, hence one function and not only a property.

    True means: the request was not carried out, nothing is wrong with the
    record, and the same request should be tried again later. It does NOT say how
    soon; a caller keeps its own limit, and should stop a run on a streak of
    these, since each further write is a wasted request to a registry
    already in trouble.

    False for success, for a record fault, and for anything not recognised
    (including an object without a usable ``code``): an unknown answer has
    to reach a person, and "retry" would hide it.
    """
    raw = getattr(answer, "code", None)
    if raw is None:
        return False
    try:
        code = int(raw)  # the SDK's exceptions may keep the code as a string
    except (TypeError, ValueError):
        return False
    type_ = str(getattr(answer, "type", "") or "")
    details = str(getattr(answer, "details", "") or "")
    if code == _CODE_READ_ONLY:
        return _is_read_only_type(type_)
    if code == _CODE_OTHER_ERROR:
        return type_.strip().lower() == "other error" and bool(_SYSTEM_ERROR_RE.search(details))
    return False
