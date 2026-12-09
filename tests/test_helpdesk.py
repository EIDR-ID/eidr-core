"""eidr_core.helpdesk: the shared validation-error ledger and its daily digest.

Every failure here is silent. A lost ledger line is an error nobody hears
about; a suppression bug either floods the Help Desk or never reports an ID
again; a digest that updates its state on a failed send drops a day's errors.
"""
import json
import smtplib
import subprocess
import sys
import threading
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from eidr_core import helpdesk, mail
from eidr_core.mail import MailConfig, MailError

ID_A = "10.5240/AAAA-AAAA-AAAA-AAAA-AAAA-A"
ID_B = "10.5240/BBBB-BBBB-BBBB-BBBB-BBBB-B"
T0 = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)
CFG = MailConfig(host="smtp.example", port=587, from_addr="from@example.org")


class FakeSMTP:
    sent: list = []

    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        pass

    def login(self, *a):
        pass

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)
        return {}


@pytest.fixture
def outbox(monkeypatch):
    FakeSMTP.sent = []
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)
    return FakeSMTP.sent


@pytest.fixture
def ledger(tmp_path):
    return tmp_path / "shared" / "validation_errors.jsonl"


def _record(ledger, eidr_id, msg, when, source="LanguageTool"):
    assert helpdesk.record_validation_error(eidr_id, msg, source=source,
                                            ledger=ledger, when=when)


def _digest(ledger, now, **kw):
    return helpdesk.send_digest(ledger=ledger, recipients=["ops@example.org"],
                                reply_to="replies@example.org",
                                now=now, config=CFG, **kw)


# ---- the ledger -----------------------------------------------------------

def test_record_appends_one_json_line(ledger):
    _record(ledger, " 10.5240/aaaa-aaaa-aaaa-aaaa-aaaa-a ", "bad\nthing", T0, "ShortDOI")
    _record(ledger, ID_B, "other", T0)
    lines = ledger.read_bytes().split(b"\n")
    assert lines[-1] == b"" and len(lines) == 3
    first = json.loads(lines[0])
    # The ID is normalized so suppression has one key per ID.
    assert first == {"eidr_id": ID_A, "message": "bad\nthing", "source": "ShortDOI",
                     "when": T0.isoformat()}
    assert helpdesk.read_ledger(ledger)[1]["eidr_id"] == ID_B


def test_record_refuses_an_empty_id_or_source(ledger):
    with pytest.raises(ValueError):
        helpdesk.record_validation_error(" ", "m", source="x", ledger=ledger)
    with pytest.raises(ValueError):
        helpdesk.record_validation_error(ID_A, "m", source="", ledger=ledger)


def test_record_never_raises_for_io(tmp_path, caplog):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    ok = helpdesk.record_validation_error(ID_A, "m", source="x",
                                          ledger=blocker / "sub" / "ledger.jsonl")
    assert ok is False
    assert "could not record" in caplog.text


def test_a_torn_last_line_cannot_swallow_the_next(ledger):
    ledger.parent.mkdir(parents=True)
    ledger.write_bytes(b'{"eidr_id": "10.5240/TORN')
    _record(ledger, ID_A, "m", T0)
    entries = helpdesk.read_ledger(ledger)
    assert [e["eidr_id"] for e in entries] == [ID_A]


def test_concurrent_appends_lose_nothing(ledger):
    n_threads, per = 8, 50

    def work(k):
        for i in range(per):
            assert helpdesk.record_validation_error(
                f"10.5240/{k:04X}-{i:04X}-0000-0000-0000-0", "x" * 300,
                source=f"t{k}", ledger=ledger)

    threads = [threading.Thread(target=work, args=(k,)) for k in range(n_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    lines = ledger.read_text(encoding="utf-8").splitlines()
    assert len(lines) == n_threads * per
    assert all(json.loads(ln)["message"] == "x" * 300 for ln in lines)


def test_concurrent_appends_from_processes(ledger):
    code = ("import sys; from pathlib import Path; from eidr_core import helpdesk\n"
            "for i in range(40):\n"
            "    assert helpdesk.record_validation_error(f'10.5240/{sys.argv[2]}-{i}', 'y'*500,"
            " source='p', ledger=Path(sys.argv[1]))\n")
    procs = [subprocess.Popen([sys.executable, "-c", code, str(ledger), str(k)])
             for k in range(4)]
    assert all(p.wait(timeout=120) == 0 for p in procs)
    lines = ledger.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 160
    assert all(json.loads(ln)["message"] == "y" * 500 for ln in lines)


def test_default_ledger_resolution(monkeypatch, tmp_path):
    monkeypatch.delenv("HELPDESK_LEDGER", raising=False)
    default = helpdesk.default_ledger()
    if sys.platform == "win32":
        assert default == Path(r"D:\Software\shared\validation_errors.jsonl")
    else:
        assert default == Path.home() / ".eidr" / "validation_errors.jsonl"
    monkeypatch.setenv("HELPDESK_LEDGER", str(tmp_path / "env.jsonl"))
    assert helpdesk.default_ledger() == tmp_path / "env.jsonl"
    assert helpdesk.default_ledger({"HELPDESK_LEDGER": str(tmp_path / "s.jsonl")}) \
        == tmp_path / "s.jsonl"
    assert helpdesk.state_path(tmp_path / "l.jsonl") == tmp_path / "l.jsonl.sent.json"


def test_default_recipients_is_deprecated_and_reads_only_the_key(monkeypatch):
    # Deprecated for one release (0.99.0): it still answers, through
    # mail.recipients, but warns, and no longer falls back to the environment
    # variable or to an address in code.
    with pytest.warns(DeprecationWarning, match="mail.recipients"):
        assert helpdesk.default_recipients({"HELPDESK_TO": "a@x.org; b@x.org"}) \
            == ["a@x.org", "b@x.org"]
    monkeypatch.setenv("HELPDESK_TO", "env@x.org")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        with pytest.raises(MailError, match="HELPDESK_TO"):
            helpdesk.default_recipients()
        with pytest.raises(MailError, match="HELPDESK_TO"):
            helpdesk.default_recipients({"smtp": {}})


def test_the_removed_names_are_gone():
    # INTERIM_TO held a personal address in a public repository, and
    # PRODUCTION_TO an address in code; both went in 0.99.0. TO_KEY stays and
    # is mail's key, so the two modules cannot disagree on the spelling.
    assert not hasattr(helpdesk, "INTERIM_TO")
    assert not hasattr(helpdesk, "PRODUCTION_TO")
    assert helpdesk.TO_KEY == mail.HELPDESK_TO_KEY == "HELPDESK_TO"


# ---- the digest -----------------------------------------------------------

def test_an_empty_ledger_sends_nothing(ledger, outbox):
    assert _digest(ledger, T0) == 0
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("")
    assert _digest(ledger, T0) == 0
    assert outbox == []


def test_one_email_groups_by_id_with_the_full_message(ledger, outbox):
    long_msg = "Validation failed: " + "detail " * 200 + "\nsecond line END"
    _record(ledger, ID_A, "older problem", T0 - timedelta(hours=3), "ShortDOI")
    _record(ledger, ID_A, long_msg, T0 - timedelta(hours=1), "LanguageTool")
    _record(ledger, ID_B, "B broke", T0 - timedelta(hours=2), "ShortDOI")
    assert _digest(ledger, T0) == 2
    (msg,) = outbox
    assert msg["Subject"] == "Record Validation Errors"
    assert msg["To"] == "ops@example.org"
    body = msg.get_content()
    assert ID_A in body and ID_B in body
    assert body.index(ID_A) < body.index(ID_B)
    assert ("detail " * 200).strip() in body.replace("\n      ", "\n")
    assert "second line END" in body
    assert "LanguageTool, ShortDOI" in body
    assert "2 times" in body
    assert "older problem" in body          # an earlier distinct message is kept
    state = json.loads(helpdesk.state_path(ledger).read_text(encoding="utf-8"))
    assert set(state) == {ID_A, ID_B}


def test_an_id_is_reported_at_most_once_a_week(ledger, outbox):
    _record(ledger, ID_A, "first", T0 - timedelta(hours=1))
    assert _digest(ledger, T0) == 1
    # Same ID again within the week: held back.
    _record(ledger, ID_A, "again", T0 + timedelta(days=2))
    assert _digest(ledger, T0 + timedelta(days=3)) == 0
    # A second run on the same day sends nothing either.
    assert _digest(ledger, T0 + timedelta(days=3, hours=1)) == 0
    # After eight days the held-back error goes out, once.
    assert _digest(ledger, T0 + timedelta(days=8)) == 1
    assert "again" in outbox[-1].get_content()
    assert _digest(ledger, T0 + timedelta(days=9)) == 0
    assert len(outbox) == 2


def test_the_week_is_calendar_days(ledger, outbox):
    # A daily task that fires a little earlier than last week still reports
    # on day 7 rather than slipping to day 8.
    _record(ledger, ID_A, "first", T0 - timedelta(hours=1))
    _digest(ledger, T0 + timedelta(seconds=5))
    _record(ledger, ID_A, "again", T0 + timedelta(days=1))
    assert _digest(ledger, T0 + timedelta(days=6)) == 0
    assert _digest(ledger, T0 + timedelta(days=7)) == 1


def test_an_old_reported_error_is_not_sent_again(ledger, outbox):
    _record(ledger, ID_A, "once", T0 - timedelta(hours=1))
    _digest(ledger, T0)
    assert _digest(ledger, T0 + timedelta(days=30)) == 0
    assert len(outbox) == 1


def test_a_same_day_rerun_sends_only_new_ids(ledger, outbox):
    _record(ledger, ID_A, "a", T0 - timedelta(hours=1))
    _digest(ledger, T0)
    _record(ledger, ID_B, "b", T0 + timedelta(hours=2))
    assert _digest(ledger, T0 + timedelta(hours=3)) == 1
    body = outbox[-1].get_content()
    assert ID_B in body and ID_A not in body


def test_errors_after_now_wait_for_the_next_digest(ledger, outbox):
    _record(ledger, ID_A, "future", T0 + timedelta(minutes=1))
    assert _digest(ledger, T0) == 0
    assert _digest(ledger, T0 + timedelta(minutes=2)) == 1


def test_a_failed_send_leaves_the_state_for_a_retry(ledger, monkeypatch):
    _record(ledger, ID_A, "a", T0 - timedelta(hours=1))

    def down(*_a, **_k):
        raise ConnectionRefusedError("relay down")

    monkeypatch.setattr(smtplib, "SMTP", down)
    with pytest.raises(MailError):
        _digest(ledger, T0)
    assert not helpdesk.state_path(ledger).exists()


def test_dry_run_sends_nothing_and_suppresses_nothing(ledger, outbox):
    _record(ledger, ID_A, "a", T0 - timedelta(hours=1))
    assert _digest(ledger, T0, dry_run=True) == 1
    assert outbox == []
    assert not helpdesk.state_path(ledger).exists()
    assert _digest(ledger, T0) == 1
    assert len(outbox) == 1


def test_suppress_days_is_a_parameter(ledger, outbox):
    _record(ledger, ID_A, "a", T0 - timedelta(hours=1))
    _digest(ledger, T0, suppress_days=1)
    _record(ledger, ID_A, "b", T0 + timedelta(hours=1))
    assert _digest(ledger, T0 + timedelta(days=1), suppress_days=1) == 1


def test_a_corrupt_ledger_line_is_skipped_not_fatal(ledger, outbox, caplog):
    _record(ledger, ID_A, "a", T0 - timedelta(hours=1))
    with ledger.open("a", encoding="utf-8") as fh:
        fh.write("not json\n")
    _record(ledger, ID_B, "b", T0 - timedelta(hours=1))
    assert _digest(ledger, T0) == 2
    assert "not a ledger entry" in caplog.text


# ---- command line ---------------------------------------------------------

def test_cli_record_then_send(ledger, outbox, tmp_path, monkeypatch, capsys):
    secrets = tmp_path / ".secrets.json"
    secrets.write_text(json.dumps({"smtp": {"host": "h", "port": 587},
                                   "HELPDESK_TO": "cli@example.org",
                                   "MAIL_REPLY_TO": "replies@example.org",
                                   "HELPDESK_LEDGER": str(ledger)}), encoding="utf-8")
    assert helpdesk.main(["record", ID_A, "bad record", "--source", "ShortDOI",
                          "--ledger", str(ledger)]) == 0
    assert helpdesk.main(["send", "--secrets", str(secrets)]) == 0
    (msg,) = outbox
    assert msg["To"] == "cli@example.org"
    assert msg["Reply-To"] == "replies@example.org"
    assert "bad record" in msg.get_content()
    assert "reported 1 ID(s)" in capsys.readouterr().out
    # Next run: nothing new.
    assert helpdesk.main(["send", "--secrets", str(secrets)]) == 0
    assert len(outbox) == 1


def test_cli_send_without_mail_settings_fails(ledger, tmp_path):
    secrets = tmp_path / ".secrets.json"
    secrets.write_text("{}", encoding="utf-8")
    assert helpdesk.main(["send", "--secrets", str(secrets), "--ledger", str(ledger)]) == 1


def _cli_secrets(tmp_path, ledger, **keys):
    secrets = tmp_path / ".secrets.json"
    secrets.write_text(json.dumps({"smtp": {"host": "h", "port": 587},
                                   "HELPDESK_LEDGER": str(ledger), **keys}),
                       encoding="utf-8")
    return secrets


@pytest.mark.parametrize("missing", ["HELPDESK_TO", "MAIL_REPLY_TO"])
def test_cli_send_stops_on_a_missing_key_before_the_ledger(
        ledger, outbox, tmp_path, monkeypatch, caplog, missing):
    # Both keys are read at start-up; a missing one exits 1 naming it, sends
    # nothing and leaves the ledger's errors for the next run. The
    # environment variables of the same names are NOT a fallback.
    keys = {"HELPDESK_TO": "cli@example.org", "MAIL_REPLY_TO": "replies@example.org"}
    del keys[missing]
    monkeypatch.setenv("HELPDESK_TO", "env@example.org")
    monkeypatch.setenv("MAIL_REPLY_TO", "env@example.org")
    _record(ledger, ID_A, "a", T0 - timedelta(hours=1))
    secrets = _cli_secrets(tmp_path, ledger, **keys)
    assert helpdesk.main(["send", "--secrets", str(secrets)]) == 1
    assert not outbox
    assert missing in caplog.text
    assert not helpdesk.state_path(ledger).exists()


def test_cli_send_flags_replace_the_keys(ledger, outbox, tmp_path):
    _record(ledger, ID_A, "a", T0 - timedelta(hours=1))
    secrets = _cli_secrets(tmp_path, ledger)
    assert helpdesk.main(["send", "--secrets", str(secrets), "--to", "one@example.org",
                          "--reply-to", "r@example.org"]) == 0
    (msg,) = outbox
    assert (msg["To"], msg["Reply-To"]) == ("one@example.org", "r@example.org")


def test_cli_module_entry_point_dry_run(ledger, tmp_path):
    # The scheduled .bat runs `python -m eidr_core.helpdesk`; prove the module
    # form works end to end, with no secrets file and no mail sent.
    env_ledger = str(ledger)
    run = [sys.executable, "-m", "eidr_core.helpdesk"]
    rec = subprocess.run(run + ["record", ID_A, "multi\nline error", "--source", "LanguageTool",
                                "--ledger", env_ledger],
                         capture_output=True, text=True, timeout=120)
    assert rec.returncode == 0, rec.stderr
    out = subprocess.run(run + ["send", "--dry-run", "--ledger", env_ledger,
                                "--secrets", str(tmp_path / "absent.json"),
                                "--to", "ops@example.org",
                                "--reply-to", "replies@example.org"],
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert "would report 1 ID(s)" in out.stdout
    assert "multi" in out.stderr and "line error" in out.stderr
    assert "Reply-To: replies@example.org" in out.stderr
    assert not helpdesk.state_path(ledger).exists()


def test_the_digest_carries_the_reply_to(ledger, outbox):
    # The Help Desk tells internal tickets apart by Reply-To (operator ruling
    # 2026-12-08); a digest without it looks like a third party's mail.
    _record(ledger, ID_A, "a", T0 - timedelta(hours=1))
    assert _digest(ledger, T0) == 1
    (msg,) = outbox
    assert msg["To"] == "ops@example.org"
    assert msg["Reply-To"] == "replies@example.org"


def test_send_digest_requires_recipients_and_reply_to(ledger):
    # No default: the only default there ever was is an address in code.
    with pytest.raises(TypeError):
        helpdesk.send_digest(ledger=ledger, reply_to="r@example.org", config=CFG)
    with pytest.raises(TypeError):
        helpdesk.send_digest(ledger=ledger, recipients=["a@example.org"], config=CFG)


def test_send_digest_uses_mail_send(ledger, monkeypatch):
    # The digest goes through eidr_core.mail, not a second SMTP path.
    seen = {}

    def fake_send(**kw):
        seen.update(kw)
        return ""

    monkeypatch.setattr(mail, "send", fake_send)
    _record(ledger, ID_A, "a", T0 - timedelta(hours=1))
    assert _digest(ledger, T0) == 1
    assert seen["subject"] == "Record Validation Errors"
    assert seen["to"] == ["ops@example.org"]
    assert seen["reply_to"] == "replies@example.org"
