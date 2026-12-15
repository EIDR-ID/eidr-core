"""
The registry's verdict on a submitted write — success, failure, or no verdict yet.

Why this module exists (2026-08-09)
-----------------------------------
A registry status lookup nests TWO statuses, and only the outer one is
obvious:

* the **envelope** status — did the status-lookup call itself work;
* the **operation** status — what happened to the write you submitted.

When the registry REJECTS a write, the envelope still says success. The
rejection lives in the inner ``OperationStatus``, captured verbatim from
production (token ``1786308010989200992``)::

    <Response><Status><Code>0</Code><Type>success</Type></Status>
      <RequestStatusResults><OperationStatus>
        <Token>1786308010989200992</Token>
        <Status><Code>4</Code><Type>validation error</Type>
          <Details>Duplicate Alternate ID: Proprietary, 640..., comcast.com</Details>
        </Status>
      </OperationStatus></RequestStatusResults></Response>

As of SDK v1.1.1 ``Token.poll()`` / ``Token.operation_result()`` leave that
token reporting **pending** — the ``Code 4`` is never surfaced, and
``last_response.status_code`` carries the ENVELOPE's ``0 / success``. A
caller reading the obvious fields sees a successful lookup of a pending
operation, which is the exact opposite of the truth.

The cost is measured, not theoretical: the 2026-07-18 production
remediation left 62 of 152,639 records unapplied. The applier logged them
as timeouts, the operator never learned a validation error existed, and the
records sat broken for three weeks until a re-run reproduced the failure
identically. The registry had been reporting precisely what was wrong the
whole time.

Why it lives in eidr-core rather than in one consumer
-----------------------------------------------------
This module's sibling ``__init__`` documents ``token.operation_result()``
as THE portfolio write pattern, so eidr-core was advertising the unsafe
call. Three independent implementations of this parse already exist
(eidr-wikidata's ``eidr/registry_errors.py``; BulkMatchRegister's
``ApplyModBaseToolWrapper`` and ``StatusToolWrapper``, over Java CLI
stdout), which is the duplication trigger in OVERLAPS.md / register R5.

**This is a seam, not a workaround.** The three-way distinction below is a
fact about the registry protocol and stays useful after the SDK is fixed;
only the *implementation* underneath is temporary. When the SDK surfaces
operation status natively, rewrite the body of ``token_operation_status``
to read it and leave this API alone — consumers should not have to change.

"Pending" inside the block (2026-10-01)
---------------------------------------
The registry can also put its "still processing" state INSIDE the
``<OperationStatus>`` block, as ``<Code>2</Code><Type>pending</Type>``.
LanguageTool polled five sandbox1 writes on 2026-10-01: four came back that
way, read as REJECTED (``is_failure`` is ``not is_success``), and a minute
later all four were ``0 / success``. That is the 2026-07-18 incident
inverted -- successes reported as rejections, and a caller that retries on
``is_failure`` re-submits writes that already landed. Such a block is no
verdict, so the parse skips it: "no verdict yet" again has exactly one
representation, ``None`` (or absence from the batch list).

The registry's own fault (2026-12-14)
-------------------------------------
"Not success" is two different things, and since 2026-08-09 this module
gave them one name. A verdict of ``4 / validation error`` is a fault in the
RECORD: sending it again changes nothing, and a person has to look. A
verdict of ``5 / other error / net.cnri.eidr.SystemException: system
error`` is a fault in the REGISTRY: the same write goes through later,
unchanged. From 2026-12-14T19:01:37Z production answered writes that way,
for every user, and each consumer had decided alone what it meant:
LanguageTool would have filed every refused record with the Help Desk as a
faulty record and never tried it again, ShortDOI still did, and
eidr-wikidata's applier would have run through 13,401 records collecting
refusals. ``is_registry_fault`` is the one reading, on a verdict or on an
exception from the call (the read-only answer arrives that way).

It tests the code and type, and for code 5 the details as well, because
"other error" is the registry's catch-all and only the system-error form
has ever been seen to clear on a retry. An answer it does not recognise
stays a plain failure, so that it is shown to a person, not retried for
ever.

The parse is deliberately regex-over-raw-XML rather than ElementTree:
``raw_body`` is the one field the SDK hands over untouched, so this keeps
working even if the SDK's own parsing changes underneath us.
"""

from __future__ import annotations

import contextlib
import html
import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

__all__ = [
    "CODE_PENDING",
    "CODE_SUCCESS",
    "OperationStatus",
    "is_registry_fault",
    "parse_operation_status",
    "parse_operation_statuses",
    "token_operation_status",
]

# Anchored on <OperationStatus> so the ENVELOPE's Status can never match —
# that confusion is the entire bug this module exists to prevent, so the
# anchor is load-bearing and is pinned by a test.
# <Details> is optional: the registry omits it for some outcomes.
# The gap before <Code> may not cross a block boundary (</OperationStatus>,
# or a following <OperationStatus> in a malformed body). It was an unbounded
# ``.*?`` under re.S, so a block without its own <Code> silently took the
# NEXT block's verdict -- attributing it to the wrong token -- and swallowed
# that block, losing one verdict from the batch list (dictionary audit
# 2026-10-02; 0.68.0). A block with no <Code> now yields nothing: no verdict.
_OP_STATUS_RE = re.compile(
    r"<OperationStatus>\s*"
    r"(?:<Token>(?P<token>[^<]*)</Token>\s*)?"
    r"(?:(?!</?OperationStatus>).)*?"
    r"<Code>(?P<code>\d+)</Code>\s*"
    r"<Type>(?P<type>[^<]*)</Type>"
    r"(?:\s*<Details>(?P<details>[^<]*)</Details>)?",
    re.S,
)

# The registry's only success code. Everything else is a rejection with a
# reason; there is no "partially applied" verdict — see register R5 on the
# all-or-nothing transaction semantics.
CODE_SUCCESS = 0

# The registry's in-block "still processing" status (observed 2026-10-01 on
# sandbox1: Code 2 / Type pending). Not a verdict: skipped by the parse.
CODE_PENDING = 2
_PENDING_TYPES = frozenset({"pending"})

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
# Code 2 is shared with "pending", so the read-only form is told apart by
# its type; code 5 "other error" is the registry's catch-all, so that form
# is told apart by its details.
_CODE_READ_ONLY = 2
_CODE_OTHER_ERROR = 5
_READ_ONLY_RE = re.compile(r"read[- ]only", re.I)
_SYSTEM_ERROR_RE = re.compile(r"SystemException|system error", re.I)


def _is_read_only_type(type_: str) -> bool:
    return bool(_READ_ONLY_RE.search(type_))


def is_registry_fault(answer: Any) -> bool:
    """True when a registry answer is the REGISTRY's fault, not the record's.

    ``answer`` is an ``OperationStatus`` or an SDK exception raised by a
    write call: anything carrying ``code``, ``type`` and ``details``. Both
    occur (see the table above), and a caller that meets both must read
    them the same way, hence one function and not only a property.

    True means: the write was not applied, nothing is wrong with the record,
    and the same write should be tried again later. It does NOT say how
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


@dataclass(frozen=True)
class OperationStatus:
    """The registry's verdict on ONE submitted write.

    An instance always represents a verdict that has been *reached*. "No
    verdict yet" is represented by ``None`` from the parse functions, never
    by an instance — keeping those two apart is the whole point, so there
    is deliberately no ``is_pending`` here to blur them.

    ``type`` and ``details`` are decoded text (XML character references
    such as ``&amp;`` resolved); ``token`` is kept as sent.
    """

    code: int
    type: str
    details: str
    token: str = ""

    @property
    def is_success(self) -> bool:
        return self.code == CODE_SUCCESS

    @property
    def is_failure(self) -> bool:
        """True when the registry has actually REJECTED the write.

        Safe as the negation of success only because an instance never
        represents "unknown" (see the class docstring). Callers holding an
        ``OperationStatus | None`` must branch on ``None`` first; treating
        a missing verdict as failure just inverts the SDK bug.
        """
        return not self.is_success

    @property
    def is_registry_fault(self) -> bool:
        """True when this failure is the registry's own fault: try again later.

        A subset of ``is_failure``. See the module-level ``is_registry_fault``,
        which this calls, for what counts and why the test is narrow.
        """
        return is_registry_fault(self)

    @property
    def is_record_fault(self) -> bool:
        """True when the registry rejected the RECORD: a person has to look.

        ``is_failure and not is_registry_fault``. This, not ``is_failure``,
        is the test for "report it to the Help Desk".
        """
        return self.is_failure and not self.is_registry_fault

    def __str__(self) -> str:
        base = f"code={self.code} type={self.type or '?'}"
        return f"{base} details={self.details}" if self.details else base


def _iter_matches(raw_body: str | bytes | None) -> Iterator[OperationStatus]:
    if not raw_body:
        return
    text = (raw_body.decode("utf-8", "replace")
            if isinstance(raw_body, bytes) else raw_body)
    for m in _OP_STATUS_RE.finditer(text):
        code = int(m.group("code"))
        # Element text arrives XML-escaped: an organisation "A & B" is
        # "A &amp; B" on the wire, and was logged and reported that way.
        # html.unescape, not saxutils.unescape, because it also decodes the
        # numeric references XML allows (&#38;, &#x26;); HTML-only named
        # entities cannot occur in registry XML. The token is an ID: left raw.
        type_ = html.unescape((m.group("type") or "").strip())
        # A pending block is the registry saying "no verdict yet" in-band.
        # Yielding it would make is_failure true for a write that may still
        # succeed (see the module docstring, 2026-10-01).
        # Code 2 is also the read-only error. It has only been seen raised by
        # the call, but inside a block it would otherwise read as "no verdict
        # yet" until the caller's deadline, for a write the registry has
        # already refused. So the type decides for code 2.
        if type_.lower() in _PENDING_TYPES or (
            code == CODE_PENDING and not _is_read_only_type(type_)
        ):
            continue
        yield OperationStatus(
            code=code,
            type=type_,
            details=html.unescape((m.group("details") or "").strip()),
            token=(m.group("token") or "").strip(),
        )


def parse_operation_statuses(raw_body: str | bytes | None) -> list[OperationStatus]:
    """Extract EVERY operation status from a status-lookup body.

    A status lookup is paged (the envelope carries ``PageSize``, default
    25), so one body can carry a verdict per submitted operation. Batch
    writers must read all of them — taking only the first would silently
    drop the other 24 verdicts, which is the same class of data loss this
    module exists to stop.

    Returns an empty list when the body carries no ``<OperationStatus>``
    block at all — i.e. no verdict has been reached yet. A block that says
    pending (code 2) is likewise left out: the list holds verdicts reached,
    and a token missing from it is still in flight.
    """
    return list(_iter_matches(raw_body))


def parse_operation_status(raw_body: str | bytes | None,
                           token: str = "") -> OperationStatus | None:
    """Extract the FIRST operation status from a status-lookup body.

    The single-write convenience form. Returns ``None`` when the body
    carries no ``<OperationStatus>`` block, or only a pending one (code 2) —
    read that as "still pending", never as success or failure.

    ``token`` supplies the token value for bodies that omit it from the
    block; a token parsed out of the body always wins.
    """
    for status in _iter_matches(raw_body):
        if status.token or not token:
            return status
        # Body had no <Token> in the block — attribute it to the caller's.
        return OperationStatus(code=status.code, type=status.type,
                               details=status.details, token=token)
    return None


def token_operation_status(token: Any) -> OperationStatus | None:
    """Poll a live SDK ``Token`` and return the registry's verdict on it.

    Best-effort by design: a token that cannot be polled yields ``None``
    rather than raising, because this runs on the error path of a write
    loop and must never itself become the reason a run dies.

    ``None`` means "no verdict available" — either the registry has not
    reached one or the poll failed. Callers deciding whether to retry
    should treat it as "ask again later", not as either outcome.
    """
    return _read_token_status(token, raise_poll_errors=False)


def _read_token_status(token: Any, *, raise_poll_errors: bool) -> OperationStatus | None:
    """Poll ``token`` once and read the verdict from its last response.

    The one reading behind ``token_operation_status`` (which hides a failed
    poll, see there) and ``waiting.await_operation_statuses`` (which must
    see it, to count failures and stop on a refused login). Keeping both on
    this body means the two can never read a token differently.
    """
    if raise_poll_errors:
        token.poll()
    else:
        with contextlib.suppress(Exception):  # never fail the caller
            token.poll()
    resp = getattr(token, "last_response", None)
    return parse_operation_status(getattr(resp, "raw_body", None),
                                  getattr(token, "value", "") or "")
