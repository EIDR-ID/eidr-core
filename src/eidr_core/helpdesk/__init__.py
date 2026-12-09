"""Record validation errors, shared across programs, reported to the Help Desk once a day.

The operator's requirement (2026-12-02), verbatim:

    Language Tool and ShortDOI will both be scheduled, then later moved to
    AWS deployment. They could both encounter records that generate a
    validation error when they try to post a modification. They should share
    their lists and post a Help Desk ticket to support@eidr.org titled
    'Record Validation Errors' then giving the details of each ID affected
    and it's full error message. We don't want to flood the Help Desk with
    support requests, so it should only send one aggregate email per day and
    should report a given EIDR ID not more than once per week. For interim
    testing, send the email to [the operator's own address].

(The address in the last sentence is replaced by a description: eidr-core is
public, and since 0.99.0 no address is written in its code.)

Two halves, so that no program has to know when or how the ticket goes out:

* **The ledger** (``record_validation_error``). Any program appends one JSON
  line per error to ONE shared file. Appending is the whole of a program's
  part; it never reads the file and never sends mail.
* **The digest** (``send_digest``, or ``python -m eidr_core.helpdesk send``
  from a scheduled task). Reads the ledger and a small state file, picks the
  errors that are due, sends ONE email, then records which IDs it reported.

Once a day is the SCHEDULER's job (a daily Windows Task Scheduler entry now,
an EventBridge rule on AWS later). The state file is what keeps a second run
the same day from repeating itself: it reports only IDs that were not
reported in the last ``suppress_days`` and that have errors recorded since
their last report, so a rerun sends nothing, or only new IDs.

Ledger line (UTF-8, one JSON object per line, append-only)::

    {"eidr_id": "10.5240/XXXX-XXXX-XXXX-XXXX-XXXX-C", "message": "<full text>",
     "source": "LanguageTool", "when": "2026-12-02T14:03:11.123456+00:00"}

State file (``<ledger>.sent.json`` unless named; JSON object, rewritten
atomically)::

    {"10.5240/XXXX-XXXX-XXXX-XXXX-XXXX-C": "2026-12-02T06:00:04.512000+00:00"}

Each value is when the digest that reported the ID ran. It is a full
timestamp, not a bare date, because it doubles as the "covered through" mark:
an error recorded later that same day must count as new.

Where the files live (``default_ledger``): the ``HELPDESK_LEDGER`` key of a
secrets mapping the caller passes, else the ``HELPDESK_LEDGER`` environment
variable, else ``D:\\Software\\shared\\validation_errors.jsonl`` on Windows and
``~/.eidr/validation_errors.jsonl`` elsewhere. ``record_validation_error``
never loads a secrets file itself (see its docstring), so on one machine the
environment variable is the setting that moves the ledger for EVERY program;
the secrets key is for callers that pass their secrets, and for the AWS move,
where the secrets are shared.

Who gets the email (operator ruling 2026-12-08): the digest asks the Help
Desk to act, so it goes to the ``HELPDESK_TO`` key of the secrets file
(expected value support@eidr.org) with Reply-To from ``MAIL_REPLY_TO``
(expected alerts@eidr.org), both read with ``eidr_core.mail.recipients`` and
``eidr_core.mail.reply_to``. A missing key stops the send with a
``MailError`` naming it. There is no environment variable and no built-in
address: until 0.98.0 the ``HELPDESK_TO`` environment variable and a
hard-coded interim address could send the ticket somewhere the file no
longer said.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import warnings
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eidr_core import mail

__all__ = [
    "DEFAULT_SUBJECT",
    "DEFAULT_SUPPRESS_DAYS",
    "LEDGER_KEY",
    "TO_KEY",
    "DueError",
    "default_ledger",
    "default_recipients",
    "due_errors",
    "main",
    "read_ledger",
    "record_validation_error",
    "render_digest",
    "send_digest",
    "state_path",
]

log = logging.getLogger("eidr_core.helpdesk")

LEDGER_KEY = "HELPDESK_LEDGER"
# Kept under its old name for callers that already pass it; the value is
# eidr_core.mail's, so the two can never disagree.
TO_KEY = mail.HELPDESK_TO_KEY
DEFAULT_SUBJECT = "Record Validation Errors"
DEFAULT_SUPPRESS_DAYS = 7

_WINDOWS_LEDGER = Path(r"D:\Software\shared\validation_errors.jsonl")


# --------------------------------------------------------------------------
# Locations
# --------------------------------------------------------------------------


def default_ledger(secrets: Mapping[str, Any] | None = None) -> Path:
    """The shared ledger's path: secrets key, environment, platform default."""
    if secrets is not None and secrets.get(LEDGER_KEY):
        return Path(str(secrets[LEDGER_KEY])).expanduser()
    env = os.environ.get(LEDGER_KEY)
    if env:
        return Path(env).expanduser()
    if sys.platform == "win32":
        return _WINDOWS_LEDGER
    return Path.home() / ".eidr" / "validation_errors.jsonl"


def state_path(ledger: Path) -> Path:
    """The digest's state file for ``ledger``: ``<ledger>.sent.json``."""
    return ledger.with_name(ledger.name + ".sent.json")


def default_recipients(secrets: Mapping[str, Any] | None = None) -> list[str]:
    """Deprecated in 0.99.0, removed in the next release: use
    ``eidr_core.mail.recipients(secrets, eidr_core.mail.HELPDESK_TO_KEY)``.

    Kept for one release so a caller can move in its own cycle. It now reads
    only the secrets key, by ``mail.recipients``' rules: the environment
    variable and the interim address it used to fall back to are gone, so a
    missing key raises ``MailError`` instead of returning an address nobody
    chose. None is read as an empty mapping (the key is then missing).
    """
    warnings.warn("eidr_core.helpdesk.default_recipients is deprecated and will be "
                  "removed in the next release; use eidr_core.mail.recipients("
                  "secrets, eidr_core.mail.HELPDESK_TO_KEY)",
                  DeprecationWarning, stacklevel=2)
    return mail.recipients(secrets if secrets is not None else {}, TO_KEY)


# --------------------------------------------------------------------------
# Locking
# --------------------------------------------------------------------------

@contextmanager
def _locked(lock_path: Path) -> Iterator[None]:
    """An exclusive lock on a sidecar file, across processes.

    A sidecar rather than the ledger itself: on Windows a byte-range lock is
    mandatory, so locking the ledger would make a reader fail, not wait.
    msvcrt's LK_LOCK retries for about ten seconds before raising OSError;
    every holder here keeps the lock for one small read or write, never
    across a network call.
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        if sys.platform == "win32":
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _lock_for(path: Path) -> Path:
    return path.with_name(path.name + ".lock")


# --------------------------------------------------------------------------
# The ledger
# --------------------------------------------------------------------------

def _utc(when: datetime | None) -> datetime:
    # A naive datetime is read as local time (what datetime.now() gives),
    # which is what astimezone() assumes.
    return (when or datetime.now(timezone.utc)).astimezone(timezone.utc)


def _norm_id(eidr_id: str) -> str:
    # Suppression is per ID, so "10.5240/abcd..." and "10.5240/ABCD..." must
    # be one key. EIDR prefixes are digits, so upper() only touches the suffix.
    return eidr_id.strip().upper()


def record_validation_error(eidr_id: str, message: str, *, source: str,
                            ledger: Path | None = None,
                            when: datetime | None = None) -> bool:
    """Append one validation error to the shared ledger. True when written.

    ``message`` is stored in full: the ticket must carry the complete error.
    ``source`` names the program (``"LanguageTool"``, ``"ShortDOI"``).
    ``when`` defaults to now; pass it only for backfill or tests (an entry
    dated before the ID's last report counts as already reported).

    ``ledger`` None means ``default_ledger()``: the environment variable or
    the platform default, never a secrets file. Loading secrets here would
    tie the shared path to each program's working directory and secrets, so
    two programs could write two ledgers without a word.

    Never raises for an I/O failure: a validation error is a side report, and
    a full disk or a held lock must not end the run that found it. The
    failure is logged at ERROR and the call returns False. Empty ``eidr_id``
    or ``source`` is a programming error and raises ``ValueError``.

    The line is written with one ``write`` on an ``O_APPEND`` descriptor while
    holding ``<ledger>.lock``, so concurrent writers never interleave. A last
    line left without its newline by a crashed writer is terminated first, so
    it cannot swallow the new line.
    """
    if not eidr_id or not eidr_id.strip():
        raise ValueError("eidr_id is required")
    if not source or not source.strip():
        raise ValueError("source is required")
    path = ledger if ledger is not None else default_ledger()
    entry = {"eidr_id": _norm_id(eidr_id), "message": str(message),
             "source": source.strip(), "when": _utc(when).isoformat()}
    data = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with _locked(_lock_for(path)):
            # O_BINARY (Windows only): no "\n" -> "\r\n" translation, so the
            # bytes on disk are the bytes written on every platform.
            flags = os.O_RDWR | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0)
            fd = os.open(path, flags, 0o644)
            try:
                size = os.fstat(fd).st_size
                if size:
                    os.lseek(fd, size - 1, os.SEEK_SET)
                    if os.read(fd, 1) != b"\n":
                        data = b"\n" + data
                view = memoryview(data)
                while view:
                    view = view[os.write(fd, view):]
            finally:
                os.close(fd)
    except OSError:
        log.exception("could not record the validation error for %s in %s", eidr_id, path)
        return False
    return True


@dataclass(frozen=True)
class _Entry:
    eidr_id: str
    message: str
    source: str
    when: datetime


def read_ledger(ledger: Path) -> list[dict[str, str]]:
    """Every well-formed ledger entry, in file order (absent file: empty).

    A malformed line (a crashed writer's fragment) is skipped with a WARNING
    rather than failing the digest, which would hold back every other error.
    """
    return [{"eidr_id": e.eidr_id, "message": e.message, "source": e.source,
             "when": e.when.isoformat()} for e in _read_entries(ledger)]


def _read_entries(ledger: Path) -> list[_Entry]:
    if not ledger.exists():
        return []
    with _locked(_lock_for(ledger)):
        raw = ledger.read_bytes()
    out: list[_Entry] = []
    for n, line in enumerate(raw.decode("utf-8", errors="replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
            out.append(_Entry(_norm_id(str(obj["eidr_id"])), str(obj.get("message", "")),
                              str(obj.get("source", "")),
                              datetime.fromisoformat(str(obj["when"])).astimezone(timezone.utc)))
        except (ValueError, KeyError, TypeError) as exc:
            log.warning("%s line %d is not a ledger entry, skipped: %s", ledger, n, exc)
    return out


# --------------------------------------------------------------------------
# The digest
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class DueError:
    """One ID's errors that are due to be reported, grouped."""

    eidr_id: str
    #: the most recent error's full text
    message: str
    #: how many errors were recorded for the ID since its last report
    count: int
    #: the programs that recorded them, sorted
    sources: tuple[str, ...]
    first: datetime
    last: datetime
    #: every distinct message, oldest first (the latest is ``message``)
    messages: tuple[str, ...] = ()


def _read_state(path: Path) -> dict[str, datetime]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8") or "{}")
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a JSON object")
    return {_norm_id(k): datetime.fromisoformat(str(v)).astimezone(timezone.utc)
            for k, v in data.items()}


def _write_state(path: Path, state: Mapping[str, datetime]) -> None:
    # Temp file then os.replace: a crash mid-write leaves the old state, not
    # a truncated one (which would re-report every ID ever recorded).
    tmp = path.with_name(path.name + ".tmp")
    text = json.dumps({k: v.isoformat() for k, v in sorted(state.items())}, indent=1)
    tmp.write_text(text + "\n", encoding="utf-8")
    os.replace(tmp, path)


def due_errors(entries: Sequence[Mapping[str, str]] | None = None, *,
               ledger: Path | None = None,
               state: Mapping[str, datetime] | None = None,
               suppress_days: int = DEFAULT_SUPPRESS_DAYS,
               now: datetime | None = None) -> list[DueError]:
    """The IDs a digest at ``now`` would report, grouped, sorted by ID.

    An entry is due when (1) it was recorded at or before ``now``, (2) after
    its ID's last report, and (3) that report is at least ``suppress_days``
    calendar days (UTC) before ``now``. Calendar days, not 24-hour periods:
    a daily task that fires a few seconds earlier than last week must still
    report on day 7, not slip to day 8.

    Errors held back by (3) are not dropped; they are reported when the
    window ends.
    """
    at = _utc(now)
    seen = dict(state or {})
    if entries is None:
        rows = _read_entries(ledger if ledger is not None else default_ledger())
    else:
        rows = [_Entry(_norm_id(e["eidr_id"]), e.get("message", ""), e.get("source", ""),
                       datetime.fromisoformat(e["when"]).astimezone(timezone.utc))
                for e in entries]
    groups: dict[str, list[_Entry]] = {}
    for e in rows:
        if e.when > at:
            continue
        last = seen.get(e.eidr_id)
        if last is not None:
            if e.when <= last:
                continue
            if (at.date() - last.date()).days < suppress_days:
                continue
        groups.setdefault(e.eidr_id, []).append(e)
    out: list[DueError] = []
    for eidr_id in sorted(groups):
        es = sorted(groups[eidr_id], key=lambda e: e.when)
        distinct = list(dict.fromkeys(e.message for e in es))
        out.append(DueError(eidr_id=eidr_id, message=es[-1].message, count=len(es),
                            sources=tuple(sorted({e.source for e in es if e.source})),
                            first=es[0].when, last=es[-1].when,
                            messages=tuple(distinct)))
    return out


def _stamp(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M UTC")


def render_digest(due: Sequence[DueError], *,
                  suppress_days: int = DEFAULT_SUPPRESS_DAYS) -> str:
    """The email body: every ID with its full latest error message.

    The message is indented line by line, never cut. Earlier distinct
    messages for the same ID are listed too, since an ID can fail
    differently in two programs and the latest alone would hide one.
    """
    n = len(due)
    lines = [
        f"{n} EIDR record{'' if n == 1 else 's'} failed validation when an EIDR "
        f"program tried to post a modification.",
        f"Each ID is reported at most once every {suppress_days} days; errors "
        f"recorded in between are included in its next report.",
        "",
    ]
    for i, d in enumerate(due, 1):
        when = (_stamp(d.last) if d.count == 1
                else f"{d.count} times, {_stamp(d.first)} to {_stamp(d.last)}")
        lines += [f"{i}. {d.eidr_id}",
                  f"   Reported by: {', '.join(d.sources) or '(unknown)'}",
                  f"   Recorded: {when}",
                  "   Error:"]
        lines += [f"      {ln}" for ln in (d.message or "(no message given)").splitlines()]
        earlier = [m for m in d.messages if m != d.message]
        if earlier:
            lines.append("   Earlier errors for this ID:")
            for m in earlier:
                body = (m or "(no message given)").splitlines() or [""]
                lines.append(f"    - {body[0]}")
                lines += [f"      {ln}" for ln in body[1:]]
        lines.append("")
    return "\n".join(lines)


def send_digest(*, recipients: Sequence[str], reply_to: str,
                ledger: Path | None = None, state: Path | None = None,
                subject: str = DEFAULT_SUBJECT,
                suppress_days: int = DEFAULT_SUPPRESS_DAYS,
                now: datetime | None = None,
                config: mail.MailConfig | None = None,
                dry_run: bool = False) -> int:
    """Send one aggregate email of the due errors; return how many IDs it reported.

    Nothing due: no email, returns 0. ``recipients`` and ``reply_to`` are
    required: read them once at start-up with
    ``mail.recipients(secrets, mail.HELPDESK_TO_KEY)`` and
    ``mail.reply_to(secrets)`` (the digest asks the Help Desk to act, so it
    is ``HELPDESK_TO`` mail). They have no default because the only possible
    default was an address in code (operator ruling 2026-12-08).
    ``ledger`` None means ``default_ledger()``; ``state`` None means
    ``state_path(ledger)``; ``config`` None loads the mail config
    (``eidr_core.mail.load_config``).

    The state is updated only after the send succeeds, so a failed send
    (``mail.MailError``, raised) is retried in full by the next run. A dry
    run renders and logs the email and leaves the state alone: a test run
    must not suppress the real one.

    Runs hold ``<state>.lock`` throughout, so two digests started together
    cannot both report the same IDs; recorders use the ledger's own lock and
    are never kept waiting on the send.
    """
    ledger_path = ledger if ledger is not None else default_ledger()
    state_file = state if state is not None else state_path(ledger_path)
    to = list(recipients)
    at = _utc(now)
    state_file.parent.mkdir(parents=True, exist_ok=True)
    with _locked(_lock_for(state_file)):
        sent = _read_state(state_file)
        due = due_errors(ledger=ledger_path, state=sent, suppress_days=suppress_days, now=at)
        log.info("ledger %s: %d ID(s) due", ledger_path, len(due))
        if not due:
            return 0
        body = render_digest(due, suppress_days=suppress_days)
        mail.send(to=to, subject=subject, body=body, config=config, dry_run=dry_run,
                  reply_to=reply_to)
        if dry_run:
            return len(due)
        for d in due:
            sent[d.eidr_id] = at
        _write_state(state_file, sent)
    return len(due)


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------

def _load_secrets(path: Path | None) -> dict[str, Any]:
    from eidr_core.secrets_loader import load_local, load_secrets
    if path is not None:
        return load_local(path)
    return load_secrets(default_secret_name=mail.DEFAULT_SECRET_NAME)


def main(argv: Sequence[str] | None = None) -> int:
    """``python -m eidr_core.helpdesk send|record``. Returns the exit status.

    ``send`` loads secrets (``--secrets PATH``, else the portfolio's standard
    resolution) for the mail config, ``HELPDESK_LEDGER``, ``HELPDESK_TO`` and
    ``MAIL_REPLY_TO``, and reads the two addresses before it touches the
    ledger, so a missing key stops the run at once (exit 1, the key named).
    ``--to`` and ``--reply-to`` replace the keys for one run, since a person
    typed them. A dry run carries on without the ``smtp`` section, and
    without a loadable secrets file when both ``--to`` and ``--reply-to``
    are given; it still needs both addresses, because who the email goes to
    is part of what a dry run shows. ``record`` appends one entry and loads
    secrets only when ``--secrets`` is given. Exit 0 on success (including
    nothing to send), 1 on failure.
    """
    p = argparse.ArgumentParser(prog="python -m eidr_core.helpdesk",
                                description="Shared record-validation-error ledger "
                                            "and its daily Help Desk digest.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("send", help="send the digest of due errors (run once a day)")
    s.add_argument("--dry-run", action="store_true",
                   help="print the email instead of sending; the state is not updated")
    s.add_argument("--ledger", type=Path)
    s.add_argument("--state", type=Path)
    s.add_argument("--to", action="append", help="recipient (repeatable); "
                   "default: the HELPDESK_TO secrets key")
    s.add_argument("--reply-to", help="Reply-To address; default: the MAIL_REPLY_TO "
                   "secrets key")
    s.add_argument("--suppress-days", type=int, default=DEFAULT_SUPPRESS_DAYS)
    s.add_argument("--secrets", type=Path, help="local secrets file")
    r = sub.add_parser("record", help="append one validation error to the ledger")
    r.add_argument("eidr_id")
    r.add_argument("message")
    r.add_argument("--source", required=True)
    r.add_argument("--ledger", type=Path)
    r.add_argument("--secrets", type=Path, help="local secrets file (for HELPDESK_LEDGER)")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    if args.cmd == "record":
        secrets = _load_secrets(args.secrets) if args.secrets else None
        ok = record_validation_error(args.eidr_id, args.message, source=args.source,
                                     ledger=args.ledger or default_ledger(secrets))
        return 0 if ok else 1

    secrets_map: dict[str, Any] | None = None
    config: mail.MailConfig | None = None
    try:
        secrets_map = _load_secrets(args.secrets)
        config = mail.MailConfig.from_secrets(secrets_map)
    except Exception as exc:
        if not args.dry_run:
            log.error("cannot send: %s", exc)
            return 1
        log.warning("dry run without mail settings (%s)", exc)
    # Read the addresses at start-up, before the ledger: a forgotten key is
    # reported now, with its name, rather than after the work is done.
    try:
        to = args.to or mail.recipients(secrets_map or {}, TO_KEY)
        reply = args.reply_to or mail.reply_to(secrets_map or {})
    except mail.MailError as exc:
        log.error("cannot send: %s (or pass --to and --reply-to for this run)", exc)
        return 1
    ledger = args.ledger or default_ledger(secrets_map)
    try:
        n = send_digest(ledger=ledger, state=args.state, recipients=to, reply_to=reply,
                        suppress_days=args.suppress_days, config=config,
                        dry_run=args.dry_run)
    except (mail.MailError, OSError, ValueError) as exc:
        log.error("digest not sent: %s", exc)
        return 1
    # A dry run's email is in the log (eidr_core.mail logs it at INFO).
    print(f"{'would report' if args.dry_run else 'reported'} {n} ID(s) from {ledger}")
    return 0
