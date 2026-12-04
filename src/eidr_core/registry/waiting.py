"""Waiting for the registry's verdicts on submitted writes, and Ctrl-C.

Why this module exists (FCR sdoiA-03 and sdoiA-02(b), ruled 2026-12-04)
-----------------------------------------------------------------------
ShortDOI (``shortdoi.verify_tokens``) and LanguageTool (``Runner._verify``)
each wrote the same loop: poll every submitted token until it has a verdict
or a deadline passes, two seconds first and then 1.5 times longer each pass
up to thirty, treating ``None`` as "no verdict yet". They also each carried
the same ``Stopper`` class for Ctrl-C. The loop encodes registry behaviour
this package already owns (``operation_status``: "no verdict" has one
representation, ``None``), so a change to it -- a longer pending window, a
new in-band status -- had to be found and made twice.

They live beside ``operation_status`` in ``eidr_core.registry``, not in
``eidr_core.scripts`` (the writing-systems detector, whose name only
collides). Nothing here imports the SDK: tokens are duck-typed (``poll()``,
``last_response.raw_body``, ``value``), and an SDK error is recognised by
its class name, so CI, which installs eidr-core without the ``registry``
extra, imports and tests this module.
"""

from __future__ import annotations

import logging
import signal
import time
from collections.abc import Callable, Sequence
from types import FrameType
from typing import Any, NamedTuple

from .operation_status import OperationStatus, _read_token_status

__all__ = [
    "AwaitedStatuses",
    "Stopper",
    "await_operation_statuses",
]

log = logging.getLogger("eidr_core.registry")

_STOP_MESSAGE = "Stopping after the current record (Ctrl-C again to abort now)"

# How often a wait between passes looks at ``stopped()``: a single long
# sleep would hold a Ctrl-C until it ends.
_WAKE_S = 0.5


class AwaitedStatuses(NamedTuple):
    """What :func:`await_operation_statuses` learned, and why it stopped."""

    statuses: list[OperationStatus | None]
    """One entry per token, in the order given: the verdict, or ``None`` when
    the registry gave none before the wait ended."""
    ended: str
    """``"verdicts"`` (every token has one), ``"timeout"``, ``"stopped"``
    (``stopped()`` returned true), ``"failures"`` (the breaker: that many
    failed polls in a row) or ``"fatal"`` (a poll raised an error ``fatal``
    accepts, by default an authentication failure)."""
    error: Exception | None
    """The exception that ended the wait (``"failures"``, ``"fatal"``), else
    ``None``."""


def _is_authentication_error(exc: Exception) -> bool:
    # By class name, so this module needs no SDK import: the SDK raises
    # eidr.errors.EIDRAuthenticationError when the login is refused, and
    # polling on with credentials the registry refuses only repeats it
    # (ShortDOI stops its run on the same error).
    return any(c.__name__ == "EIDRAuthenticationError" for c in type(exc).__mro__)


def _wait(seconds: float, stopped: Callable[[], bool], clock: Callable[[], float],
          sleep: Callable[[float], None]) -> None:
    """Sleep up to ``seconds``, waking early once ``stopped()`` is true."""
    end = clock() + seconds
    while not stopped() and (left := end - clock()) > 0:
        sleep(min(left, _WAKE_S))


def await_operation_statuses(
    tokens: Sequence[Any],
    *,
    timeout: float,
    # The schedule both consumers used (2 s, x1.5, at most 30 s): the first
    # verdicts arrive within seconds, a slow one within a minute or two, and
    # polling hundreds of tokens more often than every 30 s only adds load.
    interval: float = 2.0,
    backoff: float = 1.5,
    max_interval: float = 30.0,
    # ShortDOI's breaker (MAX_ERRORS_IN_A_ROW): one failed poll happens (a
    # dropped connection); ten in a row is an outage, and polling on only
    # piles up errors.
    max_failures_in_a_row: int = 10,
    stopped: Callable[[], bool] | None = None,
    on_poll: Callable[[int, OperationStatus | None], None] | None = None,
    fatal: Callable[[Exception], bool] | None = None,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> AwaitedStatuses:
    """Poll submitted writes' tokens until each has a verdict or the wait ends.

    Each pass polls every token still without a verdict, in order, reading
    it as :func:`token_operation_status` does (``None`` is no verdict yet,
    including the registry's in-band pending block). Between passes it waits
    ``interval`` seconds, then ``backoff`` times longer each pass, never more
    than ``max_interval`` and never past the deadline (``timeout`` seconds
    from the call). The deadline and ``stopped()`` are checked before EVERY
    poll, not once per pass: a pass over hundreds of tokens is hundreds of
    registry calls.

    Unlike ``token_operation_status``, a poll that raises is not hidden: it
    counts as a failure, and ``max_failures_in_a_row`` of them in a row (any
    tokens) end the wait with ``ended="failures"``; a poll that returns
    resets the count. An exception ``fatal`` accepts ends it at once with
    ``ended="fatal"`` (default: the SDK's ``EIDRAuthenticationError``; a
    transport error counts toward the breaker instead, so one dropped
    connection does not end a long wait, operator 2026-12-03).
    ``KeyboardInterrupt`` is never caught.

    ``on_poll(index, status)`` is called after every poll that returned,
    ``status`` being ``None`` while the token has no verdict. ``clock`` and
    ``sleep`` exist for tests.
    """
    if stopped is None:
        def stopped() -> bool:
            return False
    is_fatal = fatal if fatal is not None else _is_authentication_error
    statuses: list[OperationStatus | None] = [None] * len(tokens)
    pending = list(range(len(tokens)))
    deadline = clock() + timeout
    delay = interval
    failures = 0
    while pending:
        still: list[int] = []
        for i in pending:
            if stopped():
                return AwaitedStatuses(statuses, "stopped", None)
            if clock() >= deadline:
                return AwaitedStatuses(statuses, "timeout", None)
            try:
                status = _read_token_status(tokens[i], raise_poll_errors=True)
            except Exception as exc:  # noqa: BLE001 -- classified, never swallowed
                if is_fatal(exc):
                    return AwaitedStatuses(statuses, "fatal", exc)
                failures += 1
                if failures >= max_failures_in_a_row:
                    return AwaitedStatuses(statuses, "failures", exc)
                still.append(i)
                continue
            failures = 0
            if on_poll is not None:
                on_poll(i, status)
            if status is None:
                still.append(i)
            else:
                statuses[i] = status
        pending = still
        if not pending:
            break
        if stopped():
            return AwaitedStatuses(statuses, "stopped", None)
        if clock() >= deadline:
            return AwaitedStatuses(statuses, "timeout", None)
        _wait(min(delay, deadline - clock()), stopped, clock, sleep)
        delay = min(delay * backoff, max_interval)
    return AwaitedStatuses(statuses, "verdicts", None)


class Stopper:
    """Ctrl-C for a long run: the first press asks the run to stop cleanly,
    the second aborts it.

    Installs a SIGINT handler on ``with`` (or :meth:`install`) and puts the
    one that was there before back on exit or :meth:`restore`. The first press
    logs ``message`` as a warning and sets :attr:`stop`; the second raises
    ``KeyboardInterrupt`` from the handler. Pass ``stopped=stopper.stopped``
    to :func:`await_operation_statuses`. ``message`` may be changed while the
    run moves on (ShortDOI says one thing while records are processed and
    another while it waits for verdicts).

    Why the restore: the copies this replaces installed a process-wide
    handler and never put the previous one back, so after one run inside
    pytest a Ctrl-C logged "Stopping after the current record" instead of
    interrupting the session (FCR sdoiA-02).

    ``signal.signal`` works only in the main thread; entering a Stopper in
    another thread raises ``ValueError``, as the signal module does.
    """

    def __init__(self, message: str | None = None) -> None:
        # None: the text both copies printed, so a program that adopts this
        # class logs exactly what it logged before.
        self.message = message if message is not None else _STOP_MESSAGE
        self.stop = False
        self._previous: Any = None
        self._installed = False

    def install(self) -> Stopper:
        """Install the handler now and return self: for a program that
        installs it in one place and calls :meth:`restore` in a ``finally``
        (ShortDOI's shape) rather than using ``with``. Installing twice
        does nothing more."""
        if not self._installed:
            self._previous = signal.signal(signal.SIGINT, self._handle)
            self._installed = True
        return self

    def __enter__(self) -> Stopper:
        return self.install()

    def __exit__(self, *_exc: object) -> None:
        self.restore()

    def restore(self) -> None:
        """Put back the SIGINT handler that was there before (once; a second
        call, or a call before ``with``, does nothing)."""
        if self._installed:
            signal.signal(signal.SIGINT, self._previous)
            self._installed = False

    def stopped(self) -> bool:
        """True once Ctrl-C has been pressed: the ``stopped`` callable for
        :func:`await_operation_statuses`."""
        return self.stop

    def _handle(self, _signum: int, _frame: FrameType | None) -> None:
        if self.stop:
            raise KeyboardInterrupt
        log.warning("%s", self.message)
        self.stop = True
