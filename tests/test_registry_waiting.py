"""registry.await_operation_statuses and registry.Stopper (0.94.0).

A wrong answer from the poller is silent: a token reported without a verdict
when it had one is re-submitted, and one reported with a verdict it never got
is a write nobody checks (the 2026-07-18 incident, 62 records). So the loop is
pinned call by call, on fake tokens and a fake clock: nothing here sleeps for
real or needs the SDK (CI installs eidr-core without the registry extra).
"""
from __future__ import annotations

import signal
from types import SimpleNamespace

import pytest

from eidr_core.registry import AwaitedStatuses, Stopper, await_operation_statuses


def _body(code: int, type_: str = "success", details: str = "") -> str:
    d = f"<Details>{details}</Details>" if details else ""
    return (f"<Response><Status><Code>0</Code><Type>success</Type></Status>"
            f"<RequestStatusResults><OperationStatus><Token>t</Token>"
            f"<Status><Code>{code}</Code><Type>{type_}</Type>{d}</Status>"
            f"</OperationStatus></RequestStatusResults></Response>")


class FakeToken:
    """A token whose poll() answers from a script: a body (str), None (no
    block yet), or an exception to raise."""

    def __init__(self, value: str, script: list[object]) -> None:
        self.value = value
        self.script = list(script)
        self.polls = 0
        self.last_response: SimpleNamespace | None = None

    def poll(self) -> None:
        self.polls += 1
        step = self.script.pop(0) if self.script else self._last
        self._last = step
        if isinstance(step, BaseException):
            raise step
        self.last_response = SimpleNamespace(raw_body=step)

    _last: object = None


class Clock:
    """A fake monotonic clock that only moves when the poller sleeps."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, s: float) -> None:
        self.slept.append(s)
        self.now += s


def _run(tokens, clock, **kw):
    return await_operation_statuses(tokens, clock=clock, sleep=clock.sleep, **kw)


def test_verdicts_arrive_on_later_passes_and_keep_input_order():
    clock = Clock()
    a = FakeToken("a", [None, _body(0)])
    b = FakeToken("b", [_body(4, "validation error", "Duplicate")])
    c = FakeToken("c", [_body(2, "pending"), None, _body(0)])  # in-band pending is no verdict
    got = _run([a, b, c], clock, timeout=600)
    assert got.ended == "verdicts" and got.error is None
    assert [s.code if s else None for s in got.statuses] == [0, 4, 0]
    assert got.statuses[1].details == "Duplicate"
    assert (a.polls, b.polls, c.polls) == (2, 1, 3)       # b is never polled again
    # 2 s, then x1.5: the wait is sliced in half seconds so a Ctrl-C is heard
    assert sum(clock.slept) == pytest.approx(2.0 + 3.0)


def test_the_deadline_is_checked_before_every_poll_and_none_means_no_verdict():
    clock = Clock()
    never = [FakeToken(str(i), [None]) for i in range(3)]
    got = _run(never, clock, timeout=10, interval=4, backoff=2, max_interval=5)
    assert got.ended == "timeout"
    assert got.statuses == [None, None, None]
    # passes at t=0, 4 and 9 (waits 4, then min(8, 5)); the wait after the
    # third pass is cut to the 1 s left, and nothing polls at the deadline.
    assert [t.polls for t in never] == [3, 3, 3]
    assert sum(clock.slept) == pytest.approx(10.0)


def test_a_zero_timeout_polls_nothing():
    clock = Clock()
    t = FakeToken("t", [_body(0)])
    got = _run([t], clock, timeout=0)
    assert got == AwaitedStatuses([None], "timeout", None) and t.polls == 0


def test_stopped_ends_the_wait_before_the_next_poll():
    clock = Clock()
    flag = {"stop": False}
    a = FakeToken("a", [_body(0)])
    b = FakeToken("b", [None])

    def on_poll(i, status):
        flag["stop"] = True        # Ctrl-C pressed during the first poll

    got = _run([a, b], clock, timeout=600, stopped=lambda: flag["stop"], on_poll=on_poll)
    assert got.ended == "stopped"
    assert got.statuses[0].is_success and got.statuses[1] is None and b.polls == 0


def test_a_stop_during_the_wait_wakes_it_early():
    clock = Clock()
    t = FakeToken("t", [None])
    calls = {"n": 0}

    def stopped():
        calls["n"] += 1
        return clock.now >= 1001.0     # pressed one second into the 2 s wait

    got = _run([t], clock, timeout=600, stopped=stopped)
    assert got.ended == "stopped" and sum(clock.slept) == pytest.approx(1.0)


def test_failed_polls_in_a_row_trip_the_breaker_and_a_success_resets_it():
    clock = Clock()
    boom = OSError("connection reset")
    flaky = FakeToken("f", [boom, boom, None, boom, boom, boom])
    got = _run([flaky], clock, timeout=600, max_failures_in_a_row=3)
    assert got.ended == "failures" and got.error is boom
    assert flaky.polls == 6            # 2 failures, a reset, then 3 in a row


def test_an_authentication_error_ends_the_wait_at_once():
    EIDRAuthenticationError = type("EIDRAuthenticationError", (Exception,), {})
    Sub = type("Sub", (EIDRAuthenticationError,), {})   # recognised through the MRO
    clock = Clock()
    a = FakeToken("a", [_body(0)])
    b = FakeToken("b", [Sub("login refused")])
    c = FakeToken("c", [_body(0)])
    got = _run([a, b, c], clock, timeout=600)
    assert got.ended == "fatal" and isinstance(got.error, Sub)
    assert got.statuses[0].is_success and got.statuses[2] is None and c.polls == 0


def test_fatal_is_configurable():
    clock = Clock()
    t = FakeToken("t", [TimeoutError("slow")])
    got = _run([t], clock, timeout=600, fatal=lambda e: isinstance(e, TimeoutError))
    assert got.ended == "fatal"


def test_keyboard_interrupt_is_never_caught():
    clock = Clock()
    t = FakeToken("t", [KeyboardInterrupt()])
    with pytest.raises(KeyboardInterrupt):
        _run([t], clock, timeout=600)


def test_on_poll_sees_every_returned_poll():
    clock = Clock()
    seen = []
    t = FakeToken("t", [None, OSError("x"), _body(0)])
    _run([t], clock, timeout=600, on_poll=lambda i, s: seen.append((i, s and s.code)))
    assert seen == [(0, None), (0, 0)]                  # not the failed poll


def test_no_tokens_is_done_at_once():
    assert await_operation_statuses([], timeout=5) == AwaitedStatuses([], "verdicts", None)


# -- Stopper ------------------------------------------------------------------

def test_stopper_installs_and_restores_the_previous_handler(caplog):
    before = signal.getsignal(signal.SIGINT)
    with Stopper() as s:
        assert signal.getsignal(signal.SIGINT) == s._handle
        assert not s.stopped()
        s._handle(signal.SIGINT, None)                    # first press
        assert s.stop and s.stopped()
        assert "Stopping after the current record (Ctrl-C again to abort now)" in caplog.text
        with pytest.raises(KeyboardInterrupt):            # second press aborts
            s._handle(signal.SIGINT, None)
    assert signal.getsignal(signal.SIGINT) is before


def test_stopper_message_can_change_and_restore_is_idempotent(caplog):
    before = signal.getsignal(signal.SIGINT)
    s = Stopper()
    s.restore()                                           # before install: nothing
    assert signal.getsignal(signal.SIGINT) is before
    assert s.install() is s and s.install() is s          # twice: still one install
    s.message = "Stopping the wait for verdicts"
    s._handle(signal.SIGINT, None)
    assert "Stopping the wait for verdicts" in caplog.text
    s.restore()
    s.restore()
    assert signal.getsignal(signal.SIGINT) is before
