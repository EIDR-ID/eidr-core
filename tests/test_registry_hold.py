"""registry_hold: one writer of whole records at a time.

Every wrong answer here is silent. A hold that is taken twice lets two
programs overwrite each other's record changes with both reporting success; a
hold that is replaced when its holder is alive does the same; a hold that is
never released keeps the scheduled sweep off for ever. So the cases below are
the rules of the design, one each, with a real second process where the rule
is about another process.
"""
from __future__ import annotations

import json
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from eidr_core import registry_hold as rh


@pytest.fixture
def hold(tmp_path):
    return tmp_path / "registry-writes.hold"


def _dead_pid() -> int:
    """The pid of a process that has finished."""
    done = subprocess.run([sys.executable, "-c", "import os; print(os.getpid())"],
                          capture_output=True, text=True, check=True)
    return int(done.stdout)


def _write(path: Path, **over) -> dict:
    data = {"program": "LanguageTool", "reason": "sweep", "since": "2026-12-16T10:00:00+00:00",
            "expected_end": None, "pid": _dead_pid(), "process_started": "filetime:1",
            "host": socket.gethostname(), "run_id": None}
    data.update(over)
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def test_acquire_writes_the_file_and_release_removes_it(hold):
    got = rh.acquire("ShortDOI", "sweep", expected_end="2026-12-16T11:00:00+00:00",
                     run_id="r1", path=hold)
    on_disk = json.loads(hold.read_text(encoding="utf-8"))
    assert set(on_disk) == {"program", "reason", "since", "expected_end", "pid",
                            "process_started", "host", "run_id"}
    assert (got.program, got.reason, got.run_id) == ("ShortDOI", "sweep", "r1")
    assert got.alive and got.checked and got.readable
    assert rh.current(hold) == got
    assert rh.release(hold) is True
    assert not hold.exists() and rh.current(hold) is None
    assert rh.release(hold) is False


def test_a_live_holder_is_never_replaced_not_even_by_its_own_program(hold):
    # A real second process holds it and stays alive until told to stop.
    code = ("import sys; from eidr_core import registry_hold as rh; "
            "rh.acquire('LanguageTool', 'long list', path=sys.argv[1]); "
            "print('held', flush=True); sys.stdin.read()")
    other = subprocess.Popen([sys.executable, "-c", code, str(hold)], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, text=True)
    try:
        assert other.stdout is not None and other.stdout.readline().strip() == "held"
        before = hold.read_bytes()
        for program in ("ShortDOI", "LanguageTool"):
            with pytest.raises(rh.Held) as caught:
                rh.acquire(program, "sweep", path=hold)
            assert caught.value.hold.program == "LanguageTool"
            assert caught.value.hold.alive and caught.value.hold.checked
        assert rh.release(hold) is False          # not ours to remove
        assert hold.read_bytes() == before
    finally:
        other.communicate("")
    # The holder ended without releasing: now it is a dead hold.
    left = rh.current(hold)
    assert left is not None and left.alive is False and left.checked


def test_a_program_replaces_its_own_dead_hold_and_nobody_elses(hold):
    _write(hold, program="LanguageTool")
    with pytest.raises(rh.Held) as caught:
        rh.acquire("ShortDOI", "sweep", path=hold)
    assert caught.value.hold.alive is False
    assert "NOT running" in str(caught.value)
    got = rh.acquire("LanguageTool", "resume", path=hold)
    assert got.reason == "resume" and got.alive
    assert not hold.with_name(hold.name + ".replacing").exists()
    assert rh.release(hold) is True


def test_a_reused_pid_is_a_dead_holder(hold):
    # This test's own pid, with another start time: a later process that was
    # given the dead holder's pid must not keep the hold alive.
    import os
    _write(hold, pid=os.getpid(), process_started="filetime:1")
    assert rh.current(hold).alive is False
    # ...and with no recorded start time the pid alone decides: alive.
    _write(hold, pid=os.getpid(), process_started=None)
    found = rh.current(hold)
    assert found.alive and found.checked


@pytest.mark.parametrize("content", [b"", b"not json", b"[1, 2]", b'{"reason": "no program"}'])
def test_a_file_that_cannot_be_read_counts_as_a_hold(hold, content):
    hold.write_bytes(content)
    found = rh.current(hold)
    assert found is not None and found.readable is False and found.alive
    with pytest.raises(rh.Held):
        rh.acquire("LanguageTool", "sweep", path=hold)
    assert hold.read_bytes() == content           # never deleted, never rewritten


def test_a_holder_on_another_host_cannot_be_checked_and_counts_as_alive(hold):
    _write(hold, host="some-other-machine")
    found = rh.current(hold)
    assert found.alive and not found.checked
    with pytest.raises(rh.Held):
        rh.acquire("LanguageTool", "sweep", path=hold)   # same program, still not replaced
    assert "could not be checked" in found.describe()


def test_update_changes_only_the_expected_end_of_the_callers_own_hold(hold):
    with pytest.raises(rh.HoldError):
        rh.update(expected_end="2026-12-17T00:00:00+00:00", path=hold)
    first = rh.acquire("eidr-wikidata", "garance", path=hold)
    later = rh.update(expected_end="2026-12-17T20:00:00+00:00", path=hold)
    assert later.expected_end == "2026-12-17T20:00:00+00:00"
    assert (later.since, later.pid, later.reason) == (first.since, first.pid, first.reason)
    rh.release(hold)
    _write(hold)
    with pytest.raises(rh.HoldError):
        rh.update(expected_end=None, path=hold)


def test_holding_releases_on_an_early_stop_and_never_runs_the_body_when_held(hold):
    with pytest.raises(RuntimeError), rh.holding("ShortDOI", "sweep", path=hold):
        assert rh.current(hold).program == "ShortDOI"
        raise RuntimeError("registry kept failing")
    assert not hold.exists()
    _write(hold)
    ran = False
    with pytest.raises(rh.Held), rh.holding("ShortDOI", "sweep", path=hold):
        ran = True
    assert ran is False and hold.exists()


def test_the_path_comes_from_the_caller_then_the_environment_then_the_default(
        tmp_path, monkeypatch):
    monkeypatch.delenv(rh.ENV_VAR, raising=False)
    assert rh.hold_path() == rh.DEFAULT_PATH
    monkeypatch.setenv(rh.ENV_VAR, str(tmp_path / "env.hold"))
    assert rh.hold_path() == tmp_path / "env.hold"
    assert rh.hold_path(tmp_path / "given.hold") == tmp_path / "given.hold"
    rh.acquire("ShortDOI", "sweep")
    assert (tmp_path / "env.hold").exists()
    assert rh.release() is True


def test_a_create_run_goes_beside_a_run_that_changes_records(hold):
    """Each keeps out its own kind only, and one variable moves both files."""
    creates = rh.create_hold_path(hold)
    assert creates == hold.with_name("registry-writes.creates.hold")
    with rh.holding("AltIDTool", "Alt IDs", path=hold):
        with rh.holding("BMRTool", "Create", path=creates) as got:
            assert got.path == creates
            assert rh.current(hold).program == "AltIDTool"
            assert rh.current(creates).program == "BMRTool"
        assert rh.current(creates) is None and rh.current(hold) is not None


def test_a_second_create_run_is_kept_out(hold):
    creates = rh.create_hold_path(hold)
    _write(creates, program="BMRTool")
    with pytest.raises(rh.Held) as held:
        rh.acquire("RegisterTool", "Create", path=creates)
    assert held.value.hold.program == "BMRTool"
    assert rh.acquire("AltIDTool", "Alt IDs", path=hold).program == "AltIDTool"


def test_the_create_hold_follows_the_environment_and_the_default(monkeypatch, tmp_path):
    monkeypatch.setenv(rh.ENV_VAR, str(tmp_path / "scratch.hold"))
    assert rh.create_hold_path() == tmp_path / "scratch.creates.hold"
    monkeypatch.delenv(rh.ENV_VAR)
    assert rh.create_hold_path().parent == rh.DEFAULT_PATH.parent
    assert rh.create_hold_path() != rh.DEFAULT_PATH


def test_a_name_and_a_reason_are_required(hold):
    for program, reason in (("", "sweep"), ("ShortDOI", "")):
        with pytest.raises(rh.HoldError):
            rh.acquire(program, reason, path=hold)
    assert not hold.exists()


def test_the_module_vendors_alone(tmp_path):
    """A consumer that vendors copies this one file; it must import and work
    with no eidr_core beside it (python-tools vendors; the design promises a
    standard-library-only module)."""
    src = Path(rh.__file__)
    shutil.copy(src, tmp_path / "registry_hold.py")
    code = (
        "import sys, registry_hold as rh\n"
        "assert 'eidr_core' not in sys.modules\n"
        "h = rh.acquire('python-tools', 'vendored', path=sys.argv[1])\n"
        "assert h.alive and rh.release(sys.argv[1])\n"
        "print('ok')\n"
    )
    done = subprocess.run([sys.executable, "-I", "-c",
                           f"import sys; sys.path.insert(0, {str(tmp_path)!r})\n" + code,
                           str(tmp_path / "v.hold")], capture_output=True, text=True)
    assert done.stdout.strip() == "ok", done.stderr
