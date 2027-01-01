"""
One writer of whole records at a time on this machine: the hold file.

Why this exists. Several portfolio programs change a registry record by
reading it whole, editing it and writing it whole back (eidr-wikidata's
applier, AltIDTool, LanguageTool, python-tools' Gchange, ShortDOI). When two
of them reach the same record in the same seconds, the later write silently
undoes the earlier one, and both report success. A long correction run and
the scheduled sweep (operator D134 and D149, 2026-12-15 and 2026-12-16) made
that a daily possibility. So every applied production run takes this hold
while it writes, short runs too, and a run that finds another program's hold
writes nothing.

It is NOT an approval and not a security measure. It says nothing about
whether a run may write to production; that is the operator's word. It only
keeps two runs from writing at once, and any process on the machine can
delete the file.

Rules (design: eidr-core-ops ``designs/write-approval-DESIGN.md``, section 5,
agreed with the four writing programs on 2026-12-15):

* ``acquire`` creates the file in one exclusive step, so two programs cannot
  both find it absent.
* A live holder is never replaced. A program may replace ITS OWN dead hold
  (same ``program``, and the process that wrote it no longer exists). Nobody
  replaces another program's hold, dead or alive: an unfinished long list is
  usually something the operator wants to resume, not sweep over.
* A holder that cannot be checked counts as alive: another host, a process
  this user may not query, a file that cannot be read or parsed.
* ``release`` removes only the caller's own hold.

Two holds (0.137.0; operator, 2027-01-01: TVmaze and Wikidata "can run in
parallel because their work types don't overlap"). A run that only creates
records edits none, so it cannot undo another run's change, and for an hours-long
Alt ID run to keep it out gains nothing. What a Create must be kept from is another Create:
with forced accept the registry compares nothing, so two at once could both
register one work. Hence, by what a run does:

* changes existing records without touching who their parent is or whether they
  exist (Alt IDs, languages, lengths): this hold;
* only creates records: the create hold, the same functions with
  ``path=create_hold_path()``;
* can give a parent a child, or writes whole records from a file (alias,
  delete, merge, a changed parent): BOTH, the create hold first. A forced
  Create rests on its parent having no child it has not seen. One fixed order
  means that two such runs cannot each hold what the other needs.

A top-level module with nothing but the standard library, like
``registry_fault``, so a program that vendors instead of installing can copy
this one file.
"""

from __future__ import annotations

import contextlib
import json
import os
import socket
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

__all__ = [
    "DEFAULT_PATH",
    "ENV_VAR",
    "EXIT_HELD",
    "Held",
    "Hold",
    "HoldError",
    "acquire",
    "create_hold_path",
    "current",
    "hold_path",
    "holding",
    "release",
    "update",
]

# The portfolio machine's shared folder. A caller on another machine passes
# its own path or sets the variable; vendored code must not depend on this.
DEFAULT_PATH = Path(r"D:\Software\shared\registry-writes.hold")
ENV_VAR = "EIDR_REGISTRY_HOLD"

# What a program run by the scheduled sweep exits with when it found the hold
# and wrote nothing (agreed with LanguageTool, 2026-12-15). The sweep reports
# it as held, not as a failure. 0 to 3 keep their meanings in each program.
EXIT_HELD = 4

# How long the short guard file around "replace my own dead hold" may exist
# before it is taken to be left over from a crash.
_GUARD_STALE_SECONDS = 60.0


class HoldError(Exception):
    """The hold file could not be written, updated or released as asked."""


class Held(HoldError):
    """Another run holds the registry. ``hold`` says who and why."""

    def __init__(self, hold: Hold) -> None:
        self.hold = hold
        super().__init__(hold.describe())


@dataclass(frozen=True)
class Hold:
    """What the hold file says, and whether its writer is still running.

    ``alive`` is None-free on purpose: when the holder cannot be checked it is
    True, and ``checked`` is False so a caller can say "could not check".
    ``readable`` is False for a file that exists and cannot be read or parsed;
    such a file still counts as a hold, with ``program`` empty.
    """

    program: str
    reason: str
    since: str
    expected_end: str | None
    pid: int | None
    process_started: str | None
    host: str
    run_id: str | None
    path: Path
    alive: bool
    checked: bool
    readable: bool = True

    def describe(self) -> str:
        """One line for a log or a mail: who holds, why, since when."""
        if not self.readable:
            return f"registry hold at {self.path} cannot be read; treated as held"
        state = "running" if self.alive and self.checked else (
            "could not be checked, treated as running" if self.alive else "NOT running"
        )
        end = f", expected to end {self.expected_end}" if self.expected_end else ""
        return (
            f"registry held by {self.program} since {self.since}{end}: "
            f"{self.reason} (holder is {state}; {self.path})"
        )


def hold_path(path: str | os.PathLike[str] | None = None) -> Path:
    """The hold file: the caller's path, else ``EIDR_REGISTRY_HOLD``, else the
    portfolio default."""
    if path is not None:
        return Path(path)
    env = os.environ.get(ENV_VAR, "").strip()
    return Path(env) if env else DEFAULT_PATH


def create_hold_path(path: str | os.PathLike[str] | None = None) -> Path:
    """The hold of a run that only creates records: pass it as ``path``.

    It lies beside the main hold and takes its name from it
    (``registry-writes.hold`` -> ``registry-writes.creates.hold``), so the one
    variable that moves the main hold moves both, and a test that points it at
    a scratch file can never touch the real create hold. ``path`` is the MAIN
    hold's path, for a caller that passes its own.
    """
    main = hold_path(path)
    return main.with_name(f"{main.stem}.creates{main.suffix}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _process_started(pid: int) -> tuple[bool | None, str | None]:
    """(exists, start time) of a process on this machine.

    ``exists`` is None when it cannot be told (no right to query, or a
    platform without a way). The start time tells a holder from a later
    process that was given the same pid; it is None where it cannot be read.
    """
    if sys.platform == "win32":
        return _process_started_windows(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False, None
    except PermissionError:
        return None, None  # it exists but is not ours to signal
    except OSError:
        return None, None
    try:
        # Field 22 of /proc/<pid>/stat is the start time in clock ticks since
        # boot; the command name (field 2) may contain spaces, so split after
        # its closing parenthesis.
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="ascii", errors="replace")
        return True, "ticks:" + stat.rsplit(")", 1)[1].split()[19]
    except (OSError, IndexError):
        return True, None


def _process_started_windows(pid: int) -> tuple[bool | None, str | None]:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    query_limited, invalid_parameter, still_active = 0x1000, 87, 259
    handle = kernel32.OpenProcess(query_limited, False, pid)
    if not handle:
        # 87 is Windows' answer for a pid that names no process. Anything
        # else (5, access denied, for another user's process) leaves it
        # unknown, and unknown counts as alive.
        error = ctypes.get_last_error()  # type: ignore[attr-defined]
        return (False, None) if error == invalid_parameter else (None, None)
    try:
        code = wintypes.DWORD()
        if kernel32.GetExitCodeProcess(handle, ctypes.byref(code)) and code.value != still_active:
            return False, None  # a finished process whose handle is still open somewhere
        created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
        if not kernel32.GetProcessTimes(
            handle, ctypes.byref(created), ctypes.byref(exited),
            ctypes.byref(kernel), ctypes.byref(user),
        ):
            return True, None
        return True, f"filetime:{(created.dwHighDateTime << 32) | created.dwLowDateTime}"
    finally:
        kernel32.CloseHandle(handle)


def _alive(data: dict[str, Any]) -> tuple[bool, bool]:
    """(alive, checked) for the process a hold names."""
    pid = data.get("pid")
    if data.get("host") != socket.gethostname() or not isinstance(pid, int) or pid <= 0:
        return True, False
    exists, started = _process_started(pid)
    if exists is None:
        return True, False
    if not exists:
        return False, True
    recorded = data.get("process_started")
    if recorded and started and recorded != started:
        return False, True  # the pid now belongs to a later process
    return True, True


def _read(path: Path) -> Hold | None:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError:
        return _unreadable(path)
    try:
        data = json.loads(text)
        if not isinstance(data, dict) or not isinstance(data.get("program"), str):
            raise ValueError("not a hold")
    except ValueError:
        # Includes the instant between another program's exclusive create and
        # its write: an empty file is a hold being taken.
        return _unreadable(path)
    alive, checked = _alive(data)
    pid = data.get("pid")
    return Hold(
        program=data["program"],
        reason=str(data.get("reason") or ""),
        since=str(data.get("since") or ""),
        expected_end=data.get("expected_end") or None,
        pid=pid if isinstance(pid, int) else None,
        process_started=data.get("process_started") or None,
        host=str(data.get("host") or ""),
        run_id=data.get("run_id") or None,
        path=path,
        alive=alive,
        checked=checked,
    )


def _unreadable(path: Path) -> Hold:
    return Hold("", "", "", None, None, None, "", None, path, alive=True, checked=False,
                readable=False)


def current(path: str | os.PathLike[str] | None = None) -> Hold | None:
    """The hold in force, or None when there is none.

    A hold whose writer is not running is still returned (``alive`` False):
    the caller decides what a dead hold means for it. For the scheduled sweep
    it means skip and tell someone.
    """
    return _read(hold_path(path))


def _mine(hold: Hold) -> bool:
    return hold.readable and hold.host == socket.gethostname() and hold.pid == os.getpid()


def _write_new(path: Path, data: dict[str, Any]) -> bool:
    """Create the file exclusively. False when it already exists."""
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    except OSError as exc:
        raise HoldError(f"cannot create the registry hold at {path}: {exc}") from exc
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=1)
        handle.write("\n")
    return True


def acquire(
    program: str,
    reason: str,
    *,
    expected_end: str | None = None,
    run_id: str | None = None,
    path: str | os.PathLike[str] | None = None,
) -> Hold:
    """Take the hold for this process, or raise ``Held``.

    ``program`` is the program's name as the portfolio writes it
    (``LanguageTool``, ``eidr-wikidata``); it decides whose dead hold this
    call may replace. ``reason`` is for the person who finds the file: what
    is being written. ``expected_end`` is an ISO time, the caller's estimate.

    Raises ``Held`` when any other run holds the registry, alive or dead,
    this program's own LIVE run included. Replaces only this program's own
    dead hold. Calling it twice from one process returns the hold it has.
    """
    if not program or not reason:
        raise HoldError("a registry hold needs a program name and a reason")
    target = hold_path(path)
    _exists, started = _process_started(os.getpid())
    data: dict[str, Any] = {
        "program": program,
        "reason": reason,
        "since": _now(),
        "expected_end": expected_end,
        "pid": os.getpid(),
        "process_started": started,
        "host": socket.gethostname(),
        "run_id": run_id,
    }
    if _write_new(target, data):
        return _own(target)
    found = _read(target)
    if found is None:
        # Released between our create and our read: one more try, no loop.
        if _write_new(target, data):
            return _own(target)
        found = _read(target) or _unreadable(target)
    if _mine(found):
        return found
    if not (found.readable and found.program == program and found.checked and not found.alive):
        raise Held(found)
    _replace_own_dead(target, found, data)
    return _own(target)


def _own(path: Path) -> Hold:
    hold = _read(path)
    if hold is None or not _mine(hold):
        raise HoldError(f"the registry hold at {path} is not the one this run wrote")
    return hold


def _replace_own_dead(path: Path, dead: Hold, data: dict[str, Any]) -> None:
    """Remove this program's dead hold and write the new one.

    Two instances of one program could both see the dead hold; without a
    guard the second would delete the hold the first has just written. The
    guard file is itself created exclusively, and the dead hold is read again
    under it.
    """
    guard = path.with_name(path.name + ".replacing")
    try:
        if time.time() - guard.stat().st_mtime > _GUARD_STALE_SECONDS:
            guard.unlink()
    except OSError:
        pass
    if not _write_new(guard, {"pid": os.getpid(), "at": _now()}):
        raise Held(dead)
    try:
        again = _read(path)
        same = (
            again is not None and again.readable and again.program == dead.program
            and again.pid == dead.pid and again.since == dead.since and not again.alive
        )
        if again is not None and not same:
            raise Held(again)
        if again is not None:
            path.unlink()
        if not _write_new(path, data):
            raise Held(_read(path) or _unreadable(path))
    finally:
        with contextlib.suppress(OSError):
            guard.unlink()


def update(
    *,
    expected_end: str | None,
    path: str | os.PathLike[str] | None = None,
) -> Hold:
    """Correct the expected end of this process's own hold, as a long run
    learns its pace. Raises ``HoldError`` when this process does not hold."""
    target = hold_path(path)
    hold = _read(target)
    if hold is None or not _mine(hold):
        raise HoldError(f"this run does not hold the registry ({target})")
    data = json.loads(target.read_text(encoding="utf-8"))
    data["expected_end"] = expected_end
    # Written beside and moved over, so a reader never sees half a file.
    scratch = target.with_name(target.name + f".{os.getpid()}.tmp")
    scratch.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(scratch, target)
    return _own(target)


def release(path: str | os.PathLike[str] | None = None) -> bool:
    """Remove this process's own hold. True when it was removed.

    False, and nothing is touched, when there is no hold or it is another
    run's: a run that never got the hold must be able to call this on its way
    out without taking someone else's away.
    """
    target = hold_path(path)
    hold = _read(target)
    if hold is None or not _mine(hold):
        return False
    try:
        target.unlink()
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise HoldError(f"cannot remove the registry hold at {target}: {exc}") from exc
    return True


@contextlib.contextmanager
def holding(
    program: str,
    reason: str,
    *,
    expected_end: str | None = None,
    run_id: str | None = None,
    path: str | os.PathLike[str] | None = None,
) -> Iterator[Hold]:
    """``acquire`` on entry and ``release`` on exit, also when the body
    raises or stops early. Raises ``Held`` before the body runs."""
    hold = acquire(program, reason, expected_end=expected_end, run_id=run_id, path=path)
    try:
        yield hold
    finally:
        release(path)
