"""eidr_core.mail: the connection rules both source senders shared, and the dry run.

A wrong answer here is quiet: a message sent in clear text where the config
asked for TLS, a login skipped, or a dry run that actually sends all "work".
So each rule is pinned against a fake SMTP that records what was called.
"""
import json
import smtplib
import ssl

import pytest

from eidr_core import mail
from eidr_core.mail import MailConfig, MailError


class FakeSMTP:
    """Records every call; one instance list per test via the fixture."""

    instances: list = []

    def __init__(self, host, port, timeout=None, context=None):
        self.host, self.port, self.timeout, self.context = host, port, timeout, context
        self.calls = []
        self.sent = []
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.calls.append("quit")
        return False

    def starttls(self, context=None):
        self.calls.append("starttls")

    def login(self, user, password):
        self.calls.append(("login", user, password))

    def send_message(self, msg):
        self.calls.append("send")
        self.sent.append(msg)
        return {}


class FakeSSL(FakeSMTP):
    pass


@pytest.fixture
def fake(monkeypatch):
    FakeSMTP.instances = []
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSSL)
    return FakeSMTP.instances


def _cfg(**kw):
    base = dict(host="smtp.example", port=587, username="u", password="p",
                from_addr="from@example.org")
    base.update(kw)
    return MailConfig(**base)


# ---- config ---------------------------------------------------------------

def test_config_from_secrets_reads_the_shared_section():
    secrets = {"smtp": {"host": "h", "port": "465", "username": "u", "password": "p",
                        "starttls": "false", "from_addr": "f@x", "timeout": 5,
                        "ca_bundle": "root.pem"}}
    cfg = MailConfig.from_secrets(secrets)
    assert (cfg.host, cfg.port, cfg.username, cfg.password) == ("h", 465, "u", "p")
    # "false" as a string is false (bool("false") would be True).
    assert cfg.starttls is False
    assert (cfg.from_addr, cfg.timeout, cfg.ca_bundle) == ("f@x", 5.0, "root.pem")
    assert cfg.implicit_tls


def test_config_defaults_are_eidr_dqs():
    cfg = MailConfig.from_secrets({"smtp": {}})
    assert cfg.host == mail.DEFAULT_HOST
    assert (cfg.port, cfg.starttls, cfg.from_addr) == (587, True, "support@eidr.org")
    assert cfg.ca_bundle is None


def test_a_missing_section_is_an_error():
    with pytest.raises(MailError, match="smtp"):
        MailConfig.from_secrets({"registry": {}})


def test_another_section_name_can_be_used():
    cfg = MailConfig.from_secrets({"mailer": {"host": "h2"}}, section="mailer")
    assert cfg.host == "h2"


def test_the_password_never_reaches_repr():
    assert "s3cret" not in repr(_cfg(password="s3cret"))


def test_load_config_from_a_local_file(tmp_path):
    p = tmp_path / ".secrets.json"
    p.write_text(json.dumps({"smtp": {"host": "file-host", "port": 25}}), encoding="utf-8")
    cfg = mail.load_config(p)
    assert (cfg.host, cfg.port) == ("file-host", 25)


def test_load_config_wraps_a_secrets_failure(tmp_path):
    with pytest.raises(MailError):
        mail.load_config(tmp_path / "absent.json")


def test_send_without_config_loads_it(fake, monkeypatch):
    monkeypatch.setattr(mail, "load_config", lambda: _cfg(host="loaded"))
    mail.send(to="a@x", subject="s", body="b")
    assert fake[0].host == "loaded"


# ---- connection rules -----------------------------------------------------

def test_port_465_is_implicit_tls_without_starttls(fake):
    mail.send(to="a@x", subject="s", body="b", config=_cfg(port=465, starttls=True))
    (srv,) = fake
    assert isinstance(srv, FakeSSL)
    assert isinstance(srv.context, ssl.SSLContext)
    assert "starttls" not in srv.calls
    assert ("login", "u", "p") in srv.calls


def test_other_ports_upgrade_with_starttls_before_login(fake):
    mail.send(to="a@x", subject="s", body="b", config=_cfg(port=587))
    (srv,) = fake
    assert type(srv) is FakeSMTP
    assert srv.calls.index("starttls") < srv.calls.index(("login", "u", "p")) \
        < srv.calls.index("send")


def test_starttls_off_sends_in_clear(fake):
    mail.send(to="a@x", subject="s", body="b", config=_cfg(port=25, starttls=False))
    assert "starttls" not in fake[0].calls


def test_no_login_without_both_credentials(fake):
    mail.send(to="a@x", subject="s", body="b", config=_cfg(password=""))
    assert not [c for c in fake[0].calls if isinstance(c, tuple)]


def test_the_message_carries_from_to_subject_body(fake):
    rendered = mail.send(to=["a@x", "b@x"], subject="Hello", body="line 1\nline 2",
                         config=_cfg())
    msg = fake[0].sent[0]
    assert msg["From"] == "from@example.org"
    assert msg["To"] == "a@x, b@x"
    assert msg["Subject"] == "Hello"
    assert msg.get_content() == "line 1\nline 2\n"
    assert "Subject: Hello" in rendered


def test_a_prebuilt_message_keeps_its_from(fake):
    msg = mail.build_message("a@x", "s", "b", from_addr="own@x",
                             attachments=[("r.tsv", b"x\ty\n", "text/tab-separated-values")])
    mail.send(msg, config=_cfg())
    sent = fake[0].sent[0]
    assert sent["From"] == "own@x"
    assert [a.get_filename() for a in sent.iter_attachments()] == ["r.tsv"]


def test_message_and_fields_together_is_refused(fake):
    with pytest.raises(TypeError):
        mail.send(mail.build_message("a@x", "s", "b"), to="c@x", config=_cfg())


def test_no_recipient_is_an_error(fake):
    with pytest.raises(MailError, match="recipients"):
        mail.send(to=[], subject="s", body="b", config=_cfg())
    assert not fake


def test_smtp_failures_become_mail_error_with_the_cause(monkeypatch):
    class Refusing(FakeSMTP):
        def login(self, user, password):
            raise smtplib.SMTPAuthenticationError(535, b"bad credentials")

    monkeypatch.setattr(smtplib, "SMTP", Refusing)
    with pytest.raises(MailError) as info:
        mail.send(to="a@x", subject="s", body="b", config=_cfg())
    assert isinstance(info.value.__cause__, smtplib.SMTPAuthenticationError)


def test_network_failures_become_mail_error(monkeypatch):
    def unreachable(*_a, **_k):
        raise ConnectionRefusedError("no route")

    monkeypatch.setattr(smtplib, "SMTP", unreachable)
    with pytest.raises(MailError) as info:
        mail.send(to="a@x", subject="s", body="b", config=_cfg())
    assert isinstance(info.value.__cause__, ConnectionRefusedError)


# ---- dry run --------------------------------------------------------------

def test_dry_run_renders_and_never_connects(fake, monkeypatch, caplog):
    def no_secrets():
        raise AssertionError("a dry run must not load secrets")

    monkeypatch.setattr(mail, "load_config", no_secrets)
    with caplog.at_level("INFO", logger="eidr_core.mail"):
        out = mail.send(to="a@x", subject="Dry", body="the body", dry_run=True)
    assert not fake
    assert "Subject: Dry" in out and "the body" in out
    assert "From: support@eidr.org" in out
    assert "the body" in caplog.text


# ---- who receives it (operator ruling 2026-12-08) ---------------------------
# A wrong answer here is mail to the wrong person with no error, so every rule
# of recipients() / reply_to() is pinned.

def test_the_three_keys_are_named_once():
    assert (mail.HELPDESK_TO_KEY, mail.NOTIFY_TO_KEY, mail.REPLY_TO_KEY) == \
        ("HELPDESK_TO", "NOTIFY_TO", "MAIL_REPLY_TO")


def test_recipients_a_string_or_a_list():
    assert mail.recipients({"NOTIFY_TO": "a@x.org"}, mail.NOTIFY_TO_KEY) == ["a@x.org"]
    # Commas or semicolons; blanks dropped; file order kept; repeats removed.
    assert mail.recipients({"NOTIFY_TO": " b@x.org; a@x.org,, b@x.org "},
                           mail.NOTIFY_TO_KEY) == ["b@x.org", "a@x.org"]
    assert mail.recipients({"HELPDESK_TO": ["b@x.org", "a@x.org"]},
                           mail.HELPDESK_TO_KEY) == ["b@x.org", "a@x.org"]


def test_recipients_missing_key_names_it_and_lists_only_key_names():
    secrets = {"smtp": {"password": "hunter2"}, "HELPDESK_TO": "h@x.org"}
    with pytest.raises(MailError) as info:
        mail.recipients(secrets, mail.NOTIFY_TO_KEY)
    text = str(info.value)
    assert "NOTIFY_TO" in text and "HELPDESK_TO, smtp" in text
    assert "hunter2" not in text and "h@x.org" not in text


def test_recipients_key_read_exactly_as_written():
    # No case folding and no search inside a section: a misspelled or
    # misplaced key is reported missing, which is the fix the file needs.
    for secrets in ({"notify_to": "a@x.org"}, {"smtp": {"NOTIFY_TO": "a@x.org"}},
                    {"NOTIFY_TO ": "a@x.org"}):
        with pytest.raises(MailError, match="not present"):
            mail.recipients(secrets, mail.NOTIFY_TO_KEY)


@pytest.mark.parametrize("value", ["", "   ", " ; , ", [], [""]])
def test_recipients_empty_is_an_error(value):
    with pytest.raises(MailError, match="NOTIFY_TO.*empty"):
        mail.recipients({"NOTIFY_TO": value}, mail.NOTIFY_TO_KEY)


@pytest.mark.parametrize("value", ["rkroon", "a@b@c.org", "a b@c.org", "@x.org", "a@",
                                   ["a@x.org", "nobody"], None, 5, {"to": "a@x.org"},
                                   ["a@x.org", 3]])
def test_recipients_malformed_is_an_error(value):
    with pytest.raises(MailError, match="NOTIFY_TO"):
        mail.recipients({"NOTIFY_TO": value}, mail.NOTIFY_TO_KEY)


def test_no_environment_fallback(monkeypatch):
    # The secrets file is the one home; same-named variables are never read.
    for name in ("HELPDESK_TO", "NOTIFY_TO", "MAIL_REPLY_TO"):
        monkeypatch.setenv(name, "env@x.org")
    with pytest.raises(MailError, match="HELPDESK_TO"):
        mail.recipients({}, mail.HELPDESK_TO_KEY)
    with pytest.raises(MailError, match="NOTIFY_TO"):
        mail.recipients({}, mail.NOTIFY_TO_KEY)
    with pytest.raises(MailError, match="MAIL_REPLY_TO"):
        mail.reply_to({})


def test_recipients_takes_no_default_key():
    # Choosing the kind of mail is the caller's one decision; no default.
    with pytest.raises(TypeError):
        mail.recipients({"NOTIFY_TO": "a@x.org"})  # type: ignore[call-arg]


def test_reply_to_is_exactly_one_address():
    assert mail.reply_to({"MAIL_REPLY_TO": " r@x.org "}) == "r@x.org"
    assert mail.reply_to({"MAIL_REPLY_TO": ["r@x.org"]}) == "r@x.org"
    with pytest.raises(MailError, match="exactly one"):
        mail.reply_to({"MAIL_REPLY_TO": "r@x.org, s@x.org"})
    with pytest.raises(MailError, match="empty"):
        mail.reply_to({"MAIL_REPLY_TO": ""})
    with pytest.raises(MailError, match="not an email address"):
        mail.reply_to({"MAIL_REPLY_TO": "alerts"})


def test_send_sets_reply_to_on_fields_and_on_a_prebuilt_message(fake):
    mail.send(to="a@x", subject="s", body="b", config=_cfg(), reply_to="r@x")
    assert fake[0].sent[0]["Reply-To"] == "r@x"
    mail.send(mail.build_message("a@x", "s", "b"), config=_cfg(), reply_to="r@x")
    assert fake[1].sent[0]["Reply-To"] == "r@x"
    built = mail.build_message("a@x", "s", "b", reply_to=["r@x"])
    assert built["Reply-To"] == "r@x"
    # Without reply_to nothing is added: optional until every program adopts.
    mail.send(to="a@x", subject="s", body="b", config=_cfg())
    assert fake[2].sent[0]["Reply-To"] is None


def test_a_second_reply_to_for_a_prebuilt_message_is_refused(fake):
    msg = mail.build_message("a@x", "s", "b", reply_to="own@x")
    with pytest.raises(TypeError, match="Reply-To"):
        mail.send(msg, config=_cfg(), reply_to="r@x")
    assert not fake
