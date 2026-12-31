"""
Pin the registry operation-status parse against captured production bodies.

These are the first tests in eidr-core. The library's testing story has so
far been "sibling programs' conformance tests are the propagation
mechanism" (CLAUDE.md), which works for spec-driven modules whose consumers
re-verify them — but this module is a *safety* surface: the whole reason it
exists is that a wrong answer is silent and costs production records. It
has to be pinned where it lives.

The XML bodies below are captured verbatim from the production registry
during the 2026-08-09 investigation (token 1786308010989200992), not
hand-written to match the implementation.
"""

from __future__ import annotations

import dataclasses

import pytest

from eidr_core.registry import (
    OperationStatus,
    is_registry_fault,
    parse_operation_status,
    parse_operation_statuses,
    token_operation_status,
)

# Captured verbatim from production. The shape that matters: the ENVELOPE
# says Code 0 / success while the OPERATION says Code 4 / validation error.
REJECTED = """<?xml version="1.0" encoding="UTF-8"?>
<Response xmlns="http://www.eidr.org/schema" version="2.7.1">
  <Status><Code>0</Code><Type>success</Type></Status>
  <RequestStatus><Token>1786308010989200992</Token>
    <PageNumber>1</PageNumber><PageSize>25</PageSize></RequestStatus>
  <RequestStatusResults><CurrentSize>1</CurrentSize><TotalMatches>1</TotalMatches>
    <OperationStatus>
      <Token>1786308010989200992</Token>
      <Status>
        <Code>4</Code>
        <Type>validation error</Type>
        <Details>Duplicate Alternate ID: Proprietary, 6406358491388851112, comcast.com</Details>
      </Status>
    </OperationStatus>
  </RequestStatusResults>
</Response>"""

APPLIED = """<Response>
  <Status><Code>0</Code><Type>success</Type></Status>
  <RequestStatusResults>
    <OperationStatus>
      <Token>1786308010989200993</Token>
      <Status><Code>0</Code><Type>success</Type></Status>
    </OperationStatus>
  </RequestStatusResults>
</Response>"""

# No verdict reached yet: envelope only, no OperationStatus block at all.
NO_VERDICT = """<Response>
  <Status><Code>0</Code><Type>success</Type></Status>
  <RequestStatus><Token>1786308010989200992</Token></RequestStatus>
  <RequestStatusResults><CurrentSize>0</CurrentSize><TotalMatches>0</TotalMatches>
  </RequestStatusResults>
</Response>"""

# A paged lookup carrying several verdicts — PageSize is 25, so a batch
# writer routinely gets more than one per body.
BATCH = """<Response>
  <Status><Code>0</Code><Type>success</Type></Status>
  <RequestStatusResults><CurrentSize>3</CurrentSize><TotalMatches>3</TotalMatches>
    <OperationStatus><Token>t1</Token>
      <Status><Code>0</Code><Type>success</Type></Status></OperationStatus>
    <OperationStatus><Token>t2</Token>
      <Status><Code>4</Code><Type>validation error</Type>
        <Details>Duplicate Alternate ID: Proprietary, 999, comcast.com</Details>
      </Status></OperationStatus>
    <OperationStatus><Token>t3</Token>
      <Status><Code>7</Code><Type>authorization error</Type></Status></OperationStatus>
  </RequestStatusResults>
</Response>"""


class TestRejection:
    """The bug that started this: a rejected write must not read as pending."""

    def test_rejection_is_surfaced(self):
        status = parse_operation_status(REJECTED)
        assert status is not None, "a rejected write must not parse as 'no verdict'"
        assert status.code == 4
        assert status.type == "validation error"
        assert status.is_failure
        assert not status.is_success

    def test_details_identifies_the_offending_alt_id(self):
        # Details is the only field naming WHICH Alt ID collided, so it is
        # the difference between an actionable report and "something broke".
        status = parse_operation_status(REJECTED)
        assert "6406358491388851112" in status.details
        assert "comcast.com" in status.details

    def test_envelope_success_can_never_be_read_as_the_verdict(self):
        # The load-bearing assertion. The envelope's Code 0 appears FIRST in
        # the document; an unanchored parse would return it and report a
        # rejected write as applied. If this fails, the module is worse than
        # useless -- it is confidently wrong.
        status = parse_operation_status(REJECTED)
        assert status.code != 0
        assert status.type != "success"

    def test_token_comes_from_the_operation_block(self):
        assert parse_operation_status(REJECTED).token == "1786308010989200992"


class TestThreeWayDistinction:
    """success / failed-with-reason / no-verdict-yet must stay distinguishable."""

    def test_applied_write_is_success(self):
        status = parse_operation_status(APPLIED)
        assert status is not None
        assert status.is_success and not status.is_failure

    def test_no_operation_block_means_no_verdict(self):
        # None, NOT a failure. Collapsing "unknown" into "failed" merely
        # inverts the original bug and would make the applier abandon
        # writes that are still legitimately in flight.
        assert parse_operation_status(NO_VERDICT) is None

    @pytest.mark.parametrize("body", [None, "", b""])
    def test_empty_bodies_yield_no_verdict(self, body):
        assert parse_operation_status(body) is None

    def test_instances_never_represent_unknown(self):
        # The invariant is_failure relies on: every OperationStatus is a
        # verdict that was actually reached, so is_failure == not is_success.
        for body in (REJECTED, APPLIED):
            status = parse_operation_status(body)
            assert status.is_success != status.is_failure


class TestBatch:
    """A paged body carries a verdict per operation; none may be dropped."""

    def test_every_verdict_is_returned(self):
        statuses = parse_operation_statuses(BATCH)
        assert [s.token for s in statuses] == ["t1", "t2", "t3"]
        assert [s.code for s in statuses] == [0, 4, 7]

    def test_failures_are_identifiable_within_the_batch(self):
        failed = [s for s in parse_operation_statuses(BATCH) if s.is_failure]
        assert {s.token for s in failed} == {"t2", "t3"}

    def test_missing_details_is_empty_not_an_error(self):
        # t3 carries no <Details>; the parse must still yield the verdict.
        t3 = [s for s in parse_operation_statuses(BATCH) if s.token == "t3"][0]
        assert t3.details == ""
        assert t3.type == "authorization error"

    def test_singular_form_returns_the_first(self):
        assert parse_operation_status(BATCH).token == "t1"

    def test_no_verdict_yields_empty_list(self):
        assert parse_operation_statuses(NO_VERDICT) == []


class TestEncodingAndFallbacks:
    def test_bytes_body_is_accepted(self):
        # raw_body arrives as bytes from some transports.
        status = parse_operation_status(REJECTED.encode("utf-8"))
        assert status.code == 4

    def test_undecodable_bytes_do_not_raise(self):
        assert parse_operation_status(b"\xff\xfe not xml") is None

    def test_caller_token_fills_in_when_the_block_omits_it(self):
        body = ("<Response><RequestStatusResults><OperationStatus>"
                "<Status><Code>4</Code><Type>validation error</Type></Status>"
                "</OperationStatus></RequestStatusResults></Response>")
        assert parse_operation_status(body, token="fallback").token == "fallback"

    def test_body_token_wins_over_caller_token(self):
        assert parse_operation_status(REJECTED, token="wrong").token == \
            "1786308010989200992"


class _FakeResponse:
    def __init__(self, raw_body):
        self.raw_body = raw_body
        # The envelope fields a caller would naively read. Present precisely
        # so a regression that starts trusting them fails loudly here.
        self.status_code = 0
        self.status_type = "success"


class _FakeToken:
    def __init__(self, raw_body, poll_raises=False):
        self.value = "1786308010989200992"
        self.last_response = _FakeResponse(raw_body)
        self._poll_raises = poll_raises
        self.polled = False

    def poll(self):
        self.polled = True
        if self._poll_raises:
            raise RuntimeError("transport died")


class TestTokenOperationStatus:
    def test_polls_then_reads_the_verdict(self):
        token = _FakeToken(REJECTED)
        status = token_operation_status(token)
        assert token.polled
        assert status.code == 4

    def test_poll_failure_yields_no_verdict_rather_than_raising(self):
        # This runs on the error path of a write loop; it must never be the
        # reason a run dies. The body is still readable, but a failed poll
        # means it may be stale -- callers get "ask again later".
        token = _FakeToken(NO_VERDICT, poll_raises=True)
        assert token_operation_status(token) is None

    def test_missing_response_is_tolerated(self):
        class _Bare:
            value = "t"

            def poll(self):
                pass

        assert token_operation_status(_Bare()) is None

    def test_str_is_operator_readable(self):
        # The applier logs this string; it must name the offending Alt ID.
        text = str(parse_operation_status(REJECTED))
        assert "code=4" in text and "comcast.com" in text


def test_dataclass_is_hashable_and_frozen():
    # Appliers accumulate these in sets/dicts keyed by outcome.
    status = parse_operation_status(REJECTED)
    assert isinstance(status, OperationStatus)
    hash(status)
    with pytest.raises(dataclasses.FrozenInstanceError):
        status.code = 0


# ---------------------------------------------------------------------------
# get_registry_client(writable=...) — raised by eidr-dq 2026-08-27.
#
# eidr-dq is read-only against the registry by design and previously passed
# writable=False when it built the Registry itself. Adopting the factory lost
# that assertion, turning a guarantee the SDK enforces into a convention the
# next reader has to re-verify. These pin the ARGUMENT CONTRACT without
# needing the SDK installed: the guard rejects target shapes that cannot
# carry the flag, and it does so BEFORE the lazy SDK import.
# ---------------------------------------------------------------------------

def test_writable_is_rejected_on_a_named_target():
    from eidr_core.registry import get_registry_client
    with pytest.raises(ValueError, match="only to a URL registry target"):
        get_registry_client(registry="sandbox2", writable=False)


def test_writable_is_rejected_rather_than_silently_ignored():
    # The whole point of the argument is to make a safety assertion. Dropping
    # it on an unsupported target shape would leave the caller believing a
    # guarantee they do not have -- the exact failure this removes.
    from eidr_core.registry import get_registry_client
    with pytest.raises(ValueError):
        get_registry_client(registry="production", writable=True)


def test_omitting_writable_does_not_reach_the_guard():
    # Default None must leave every existing call site byte-identical. With
    # no SDK installed the call fails at the lazy import, NOT at the guard --
    # proving the guard is not on the default path.
    from eidr_core.registry import get_registry_client
    with pytest.raises((ImportError, Exception)) as ei:
        get_registry_client(registry="sandbox2")
    assert "only to a URL registry target" not in str(ei.value)


def test_writable_success_path_constructs_a_registry(monkeypatch):
    """The HAPPY path — the one the guard short-circuits past.

    Why this exists (eidr-dq, 2026-08-28). The three tests above cover the
    REJECTION path, which returns before any SDK import, so `writable=` was
    dead on arrival in 0.17.0 and fully "tested": the real path imported
    `Registry` from `eidr` (top level) where it actually lives in
    `eidr.registries`, and nothing exercised it.

    The generalisable lesson, worth more than the fix: **a guard that
    short-circuits before the risky operation also short-circuits the test
    that would have exercised it.** When the cheap-to-test path and the real
    path diverge at a guard, the real path needs its own coverage.

    Fakes the SDK so this pins the IMPORT PATH and the constructor call
    without needing `eidr[client]` installed — which CI does not have.
    """
    import sys
    import types

    built = {}

    class _FakeRegistry:
        def __init__(self, **kw):
            built.update(kw)

    class _FakeClient:
        def __init__(self, **kw):
            self.kw = kw

    fake_eidr = types.ModuleType("eidr")
    fake_eidr.Client = _FakeClient
    # Deliberately NOT setting fake_eidr.Registry: if the code regresses to
    # `from eidr import Registry` this test fails, which is the point.
    fake_registries = types.ModuleType("eidr.registries")
    fake_registries.Registry = _FakeRegistry
    # `from eidr.registries import X` resolves the submodule as an ATTRIBUTE
    # of the parent package; sys.modules alone is not enough.
    fake_eidr.registries = fake_registries

    monkeypatch.setitem(sys.modules, "eidr", fake_eidr)
    monkeypatch.setitem(sys.modules, "eidr.registries", fake_registries)

    from eidr_core.registry import get_registry_client

    client = get_registry_client(
        registry="https://resolve.eidr.org/EIDR",
        credentials=object(),
        writable=False,
    )

    assert built["writable"] is False
    assert built["url"] == "https://resolve.eidr.org/EIDR"
    assert isinstance(client.kw["registry"], _FakeRegistry)


def test_writable_true_is_carried_through(monkeypatch):
    import sys
    import types

    built = {}

    class _FakeRegistry:
        def __init__(self, **kw):
            built.update(kw)

    fake_eidr = types.ModuleType("eidr")
    fake_eidr.Client = lambda **kw: kw
    fake_registries = types.ModuleType("eidr.registries")
    fake_registries.Registry = _FakeRegistry
    fake_eidr.registries = fake_registries
    monkeypatch.setitem(sys.modules, "eidr", fake_eidr)
    monkeypatch.setitem(sys.modules, "eidr.registries", fake_registries)

    from eidr_core.registry import get_registry_client

    get_registry_client(registry="https://x/EIDR", credentials=object(),
                        writable=True)
    assert built["writable"] is True


# --- 2026-10-01: "pending" INSIDE the OperationStatus block ------------------
# Shape reported by LanguageTool from sandbox1 (token 1790870733251057671):
# four of five writes polled as Code 2 / pending, which is_failure read as a
# REJECTION; a minute later all four were 0 / success.

PENDING_IN_BLOCK = """<Response>
  <Status><Code>0</Code><Type>success</Type></Status>
  <RequestStatusResults>
    <OperationStatus>
      <Token>1790870733251057671</Token>
      <Status><Code>2</Code><Type>pending</Type></Status>
    </OperationStatus>
  </RequestStatusResults>
</Response>"""


def test_a_pending_block_is_no_verdict():
    assert parse_operation_status(PENDING_IN_BLOCK) is None
    assert parse_operation_status(PENDING_IN_BLOCK, token="x") is None


def test_a_pending_block_is_left_out_of_a_batch():
    mixed = PENDING_IN_BLOCK.replace(
        "</RequestStatusResults>",
        "<OperationStatus><Token>1790870733251057672</Token>"
        "<Status><Code>0</Code><Type>success</Type></Status></OperationStatus>"
        "</RequestStatusResults>")
    got = parse_operation_statuses(mixed)
    assert [s.token for s in got] == ["1790870733251057672"]
    assert got[0].is_success


def test_type_pending_with_another_code_is_also_no_verdict():
    body = PENDING_IN_BLOCK.replace("<Code>2</Code>", "<Code>7</Code>")
    assert parse_operation_status(body) is None


def test_a_real_rejection_still_reads_as_failure():
    status = parse_operation_status(REJECTED)
    assert status is not None and status.is_failure


# --- 0.68.0: a block without its own <Code> --------------------------------
# The gap between <OperationStatus> and <Code> was an unbounded `.*?` under
# re.S, so a block lacking <Code> borrowed the NEXT block's verdict (wrong
# token) and swallowed that block (dictionary audit 2026-10-02).

NO_CODE_THEN_REJECTED = """<Response>
  <Status><Code>0</Code><Type>success</Type></Status>
  <RequestStatusResults>
    <OperationStatus>
      <Token>111</Token>
    </OperationStatus>
    <OperationStatus>
      <Token>222</Token>
      <Status><Code>4</Code><Type>validation error</Type>
        <Details>Duplicate Alternate ID</Details>
      </Status>
    </OperationStatus>
  </RequestStatusResults>
</Response>"""


def test_a_block_without_code_does_not_borrow_the_next_verdict():
    got = parse_operation_statuses(NO_CODE_THEN_REJECTED)
    assert [(s.token, s.code) for s in got] == [("222", 4)]
    assert got[0].details == "Duplicate Alternate ID"


def test_single_form_skips_a_block_without_code():
    status = parse_operation_status(NO_CODE_THEN_REJECTED)
    assert status is not None and status.token == "222"


def test_an_unclosed_block_does_not_borrow_the_next_verdict_either():
    body = NO_CODE_THEN_REJECTED.replace("</OperationStatus>\n    <Op", "<Op", 1)
    assert "</OperationStatus>" in body and body.count("</OperationStatus>") == 1
    got = parse_operation_statuses(body)
    assert [s.token for s in got] == ["222"]


# --- XML character references in Details and Type (code review 2026-12) ----
# Element text arrives escaped; details was kept as "A &amp; B" and logged
# and reported that way. Named and numeric references are both decoded.

def test_details_and_type_are_decoded_text():
    body = REJECTED.replace(
        "Duplicate Alternate ID: Proprietary, 6406358491388851112, comcast.com",
        "Duplicate: A &amp; B").replace(
        "<Type>validation error</Type>", "<Type>validation &#38; error</Type>")
    status = parse_operation_status(body)
    assert status is not None
    assert status.details == "Duplicate: A & B"
    assert status.type == "validation & error"
    assert status.token == "1786308010989200992"
    numeric = REJECTED.replace("comcast.com", "a &#x26; b &lt;c&gt;")
    got = parse_operation_status(numeric)
    assert got is not None and got.details.endswith("a & b <c>")


# --- 2026-12-14: the registry's own fault -------------------------------------
# From 2026-12-14T19:01:37Z production answered writes with a verdict of
# 5 / other error / "net.cnri.eidr.SystemException: system error". The strings
# are the ones eidr-wikidata logged for all 50 such verdicts it holds (token
# 1797301014082019627 is one of them); the body around them is the REJECTED
# capture's shape, because no raw body of this verdict was kept.

SYSTEM_ERROR = """<Response>
  <Status><Code>0</Code><Type>success</Type></Status>
  <RequestStatusResults>
    <OperationStatus>
      <Token>1797301014082019627</Token>
      <Status><Code>5</Code><Type>other error</Type>
        <Details>net.cnri.eidr.SystemException: system error</Details></Status>
    </OperationStatus>
  </RequestStatusResults>
</Response>"""


def test_a_system_error_is_the_registrys_fault_not_the_records():
    status = parse_operation_status(SYSTEM_ERROR)
    assert status is not None
    assert (status.code, status.type) == (5, "other error")
    assert status.is_failure
    assert status.is_registry_fault
    assert not status.is_record_fault


def test_a_rejected_record_is_not_the_registrys_fault():
    # The record faults the consumers hold: LanguageTool's 18 rejections
    # (code 4), ShortDOI's syntax error (9) and bad id (8).
    assert parse_operation_status(REJECTED).is_record_fault
    for code, type_, details in [
        (4, "validation error", "Resource names must be unique"),
        (4, "validation error", "Duplicate Director"),
        (9, "syntax error", "cvc-complex-type.2.4.a"),
        (8, "bad id error", ""),
    ]:
        status = OperationStatus(code, type_, details)
        assert status.is_record_fault and not status.is_registry_fault, status


def test_success_is_neither_fault():
    status = OperationStatus(0, "success", "")
    assert not status.is_registry_fault and not status.is_record_fault


def test_an_unrecognised_code_5_stays_a_record_fault():
    # "other error" is the registry's catch-all. Only the system-error form
    # has been seen to clear on a retry; anything else must reach a person.
    assert OperationStatus(5, "other error", "something new").is_record_fault
    assert OperationStatus(5, "other error", "").is_record_fault
    assert OperationStatus(5, "validation error", "system error").is_record_fault
    # The words in a record fault's details do not make it the registry's.
    quoted = OperationStatus(4, "validation error", "Title 'system error' is read-only")
    assert quoted.is_record_fault


class _Raised(Exception):
    # Stands for the SDK's EIDRRegistryError: code, type and details as
    # attributes. The read-only answer arrives this way, raised by the
    # modify call with no token (LanguageTool 2026-11-28, 120 writes).
    def __init__(self, code, type_, details=None):
        super().__init__(type_)
        self.code, self.type, self.details = code, type_, details


def test_the_read_only_answer_is_the_registrys_fault_as_an_exception():
    assert is_registry_fault(_Raised(2, "registry in read-only error"))
    assert is_registry_fault(_Raised("2", "registry in read-only error"))  # SDK keeps a str code
    assert not is_registry_fault(_Raised(4, "validation error", "Duplicate Director"))
    assert not is_registry_fault(_Raised(None, "registry in read-only error"))
    assert not is_registry_fault(RuntimeError("system error"))  # no code: not recognised
    assert not is_registry_fault(None)


def test_the_function_and_the_property_agree():
    # Two ways in, one answer: a status and an exception carrying the same
    # code, type and details must be read the same.
    for code, type_, details in [
        (0, "success", ""),
        (2, "registry in read-only error", ""),
        (4, "validation error", "Duplicate Director"),
        (5, "other error", "net.cnri.eidr.SystemException: system error"),
        (5, "other error", "system busy: de-duplication connection failure"),
        (5, "other error", "something new"),
    ]:
        status = OperationStatus(code, type_, details)
        assert status.is_registry_fault == is_registry_fault(status)
        assert status.is_registry_fault == is_registry_fault(_Raised(code, type_, details))


def test_read_only_inside_a_block_is_a_verdict_not_pending():
    # Code 2 is shared with "pending". Never seen in a block so far, but
    # skipped as pending it would hold a refused write as "no verdict yet"
    # until the caller's deadline.
    body = PENDING_IN_BLOCK.replace("<Type>pending</Type>",
                                    "<Type>registry in read-only error</Type>")
    status = parse_operation_status(body)
    assert status is not None and status.is_registry_fault
    assert [s.token for s in parse_operation_statuses(body)] == ["1790870733251057671"]
    # Plain pending, and code 2 with an empty or unknown type, are still no verdict.
    assert parse_operation_status(PENDING_IN_BLOCK) is None
    assert parse_operation_status(PENDING_IN_BLOCK.replace("pending", "")) is None


def test_system_busy_is_the_registrys_fault_and_is_retried():
    # Production, 2026-12-31: three match queries in a row answered
    # "system busy: de-duplication connection failure" and all three were
    # answered properly 28 minutes later. Read as a record fault they were
    # written ERROR and never asked again.
    busy = OperationStatus(5, "other error", "system busy: de-duplication connection failure")
    assert busy.is_registry_fault and not busy.is_record_fault
    assert is_registry_fault(_Raised("5", "other error", "System Busy: something else"))
    # The catch-all stays narrow: any other "other error" still reaches a person.
    assert not is_registry_fault(_Raised(5, "other error", "busy signal"))
    assert not is_registry_fault(_Raised(4, "validation error", "system busy"))
