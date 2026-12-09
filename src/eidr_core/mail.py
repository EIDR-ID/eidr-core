"""One SMTP sender for the portfolio (operator ruling 2026-12-02).

Extracted from the two programs that each carried a copy:

* eidr-dq ``src/dq/emailing.py`` (``Mailer``): implicit TLS on port 465,
  otherwise plain SMTP upgraded by STARTTLS when ``starttls`` is set, login
  only when both credentials are present, plain-text body plus attachments.
  Its defaults (Amazon SES us-west-2, port 587, STARTTLS on, From
  ``support@eidr.org``) are the defaults here.
* eidr-imdb ``src/eidr_imdb/helpdesk.py`` (``send``): the same connection
  rules, written to follow eidr-dq, over a prebuilt ``EmailMessage``.

Both read one secrets section with the same keys, so the section is the
contract::

    "smtp": {"host": ..., "port": 465 | 587 | 25, "username": ...,
             "password": ..., "starttls": true | false,
             "from_addr": ...,
             "timeout": 30, "ca_bundle": "C:/path/root.pem"}   # optional

``timeout`` and ``ca_bundle`` are new and optional: eidr-dq read them from
``DQ_SMTP_TIMEOUT`` / ``DQ_SMTP_CA_BUNDLE`` environment variables, which stay
eidr-dq's own names. A program whose keys differ builds a ``MailConfig``
itself and passes it as ``config=``. EIDR MCP has its own sender and stays
out by ruling.

What this module deliberately does NOT carry:

* eidr-dq's ``DQ_SMTP_INSECURE`` switch (certificate verification off). A
  shared sender with an off switch is a switch every program inherits;
  a program that needs it for a diagnosis passes its own ``context=``.
* eidr-dq's certificate diagnostics (fetching the presented leaf on a
  verification failure). The ``ssl.SSLCertVerificationError`` survives as
  the ``__cause__`` of the ``MailError``, so a caller can still add them.
* a recipients policy in code (eidr-dq's admin fallback, eidr-imdb's support
  address). Which KIND of mail a message is stays the caller's decision; the
  addresses for each kind live in the caller's secrets file (below).

Who receives mail (operator ruling 2026-12-08). Every program keeps three
top-level keys in its own secrets file, spelled the same everywhere:

* ``HELPDESK_TO`` (``HELPDESK_TO_KEY``): mail that requires someone to act.
  Expected value support@eidr.org, a list that opens a Jira ticket.
* ``NOTIFY_TO`` (``NOTIFY_TO_KEY``): informational or advisory mail that
  requires no action. Expected value alerts@eidr.org, which opens no ticket.
* ``MAIL_REPLY_TO`` (``REPLY_TO_KEY``): the Reply-To on every mail of both
  kinds. Expected value alerts@eidr.org. Why: the Help Desk's Jira credits
  mail from support@eidr.org to the list rather than to the real sender, so
  a ticket the portfolio sends from support@ looks like a third party's;
  Reply-To alerts@ tells the Help Desk it is internal.

``recipients(secrets, key)`` and ``reply_to(secrets)`` read them. There is no
address in this module for either: eidr-core is public, and a built-in
fallback would send mail somewhere nobody chose when a key is forgotten.

Certificates are verified against the system trust store by default
(``ssl.create_default_context``): on this portfolio's machine TLS is
re-signed by a local inspection root that only the OS store carries.

No import-time side effects and no module state: every call takes its
configuration as an argument or loads it on demand.
"""
from __future__ import annotations

import logging
import os
import re
import smtplib
import ssl
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from email.message import EmailMessage
from typing import Any

from eidr_core.secrets_loader import load_local, load_secrets

__all__ = [
    "DEFAULT_FROM_ADDR",
    "DEFAULT_HOST",
    "DEFAULT_PORT",
    "DEFAULT_SECRET_NAME",
    "DEFAULT_TIMEOUT",
    "HELPDESK_TO_KEY",
    "IMPLICIT_TLS_PORT",
    "NOTIFY_TO_KEY",
    "REPLY_TO_KEY",
    "SECRETS_SECTION",
    "MailConfig",
    "MailError",
    "build_message",
    "load_config",
    "recipients",
    "reply_to",
    "send",
]

log = logging.getLogger("eidr_core.mail")

# The section name and defaults eidr-dq's dq.config applies when a key is
# absent. eidr-imdb requires host, port and from_addr in its own validator,
# so taking eidr-dq's defaults changes nothing for eidr-imdb.
SECRETS_SECTION = "smtp"
DEFAULT_HOST = "email-smtp.us-west-2.amazonaws.com"
DEFAULT_PORT = 587
DEFAULT_FROM_ADDR = "support@eidr.org"
DEFAULT_TIMEOUT = 30.0
# SMTPS: TLS from the first byte. Every other port starts in clear text and
# is upgraded by STARTTLS when the config asks for it (both sources' rule).
IMPLICIT_TLS_PORT = 465
# The AWS Secrets Manager name ``load_config`` asks for when no local file is
# named. No program owns it yet; it is the name to create when the shared
# senders (the help-desk digest first) move to AWS. AWS_SECRET_ID overrides.
DEFAULT_SECRET_NAME = "EIDR_Mail_Secrets"
# The three top-level secrets keys of the operator's ruling of 2026-12-08,
# the same names in every program's file. Top level and upper case, like
# HELPDESK_LEDGER, rather than inside "smtp": they say who, not how.
HELPDESK_TO_KEY = "HELPDESK_TO"
NOTIFY_TO_KEY = "NOTIFY_TO"
REPLY_TO_KEY = "MAIL_REPLY_TO"
# One "@" with text on both sides and no whitespace. Deliberately shallow:
# it catches a name typed without its domain or two addresses run together;
# the SMTP server is the authority on everything else.
_ADDRESS = re.compile(r"[^@\s]+@[^@\s]+")


class MailError(RuntimeError):
    """Any failure to configure or send. The original exception is ``__cause__``.

    One type, so a caller that must not stop on a mail failure (a nightly run
    that also sends a report) has exactly one thing to catch.
    """


@dataclass(frozen=True)
class MailConfig:
    """Where and how to send. ``password`` is kept out of ``repr`` so a logged
    config never carries it."""

    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    username: str = ""
    password: str = field(default="", repr=False)
    starttls: bool = True
    from_addr: str = DEFAULT_FROM_ADDR
    timeout: float = DEFAULT_TIMEOUT
    # A PEM bundle to trust instead of the system store (eidr-dq's
    # DQ_SMTP_CA_BUNDLE, as a key). None means the system store.
    ca_bundle: str | None = None

    @property
    def implicit_tls(self) -> bool:
        """True when the connection is TLS from the start (port 465)."""
        return self.port == IMPLICIT_TLS_PORT

    @classmethod
    def from_secrets(cls, secrets: Mapping[str, Any], *,
                     section: str = SECRETS_SECTION) -> MailConfig:
        """Build a config from a loaded secrets mapping's ``smtp`` section.

        A missing section is an error rather than all-defaults: the defaults
        name a real relay that refuses unauthenticated mail, so a run without
        the section would fail later, at the send, with a less useful message.
        """
        sec = secrets.get(section)
        if not isinstance(sec, Mapping):
            found = ", ".join(sorted(str(k) for k in secrets)) or "(none)"
            raise MailError(f"secrets[{section!r}] is required but not present "
                            f"(sections found: {found})")
        try:
            port = int(sec.get("port", DEFAULT_PORT))
            timeout = float(sec.get("timeout", DEFAULT_TIMEOUT))
        except (TypeError, ValueError) as exc:
            raise MailError(f"secrets[{section!r}]: port and timeout must be "
                            f"numbers: {exc}") from exc
        return cls(
            host=str(sec.get("host") or DEFAULT_HOST),
            port=port,
            username=str(sec.get("username") or ""),
            password=str(sec.get("password") or ""),
            starttls=_flag(sec.get("starttls", True)),
            from_addr=str(sec.get("from_addr") or DEFAULT_FROM_ADDR),
            timeout=timeout,
            ca_bundle=str(sec["ca_bundle"]) if sec.get("ca_bundle") else None,
        )


def _flag(value: Any) -> bool:
    # The file is hand-edited: "false" as a string must mean false. bool()
    # alone (eidr-dq's reading) turns the string "false" into True.
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "y", "on")
    return bool(value)


def load_config(path: str | os.PathLike[str] | None = None, *,
                section: str = SECRETS_SECTION,
                default_secret_name: str = DEFAULT_SECRET_NAME) -> MailConfig:
    """Load secrets and return their mail config.

    ``path`` names a local secrets file. Without it the portfolio's standard
    resolution applies (``eidr_core.secrets_loader.load_secrets``: a local
    file when ``USE_LOCAL_SECRETS`` is set, from ``SECRETS_PATH`` or
    ``.secrets.json``; otherwise AWS Secrets Manager, ``AWS_SECRET_ID`` or
    ``default_secret_name``, falling back to the local file). Any failure is
    a ``MailError``.
    """
    try:
        secrets = (load_local(path) if path is not None
                   else load_secrets(default_secret_name=default_secret_name))
    except Exception as exc:
        raise MailError(f"could not load mail secrets: {exc}") from exc
    return MailConfig.from_secrets(secrets, section=section)


def _addresses(value: str | Sequence[str] | None) -> list[str]:
    # A comma- or semicolon-separated string (what a secrets value or a CLI
    # argument holds) or a list; empties dropped.
    if value is None:
        return []
    items = [value] if isinstance(value, str) else list(value)
    out: list[str] = []
    for item in items:
        out += [a.strip() for a in item.replace(";", ",").split(",") if a.strip()]
    return out


def _key_addresses(secrets: Mapping[str, Any], key: str) -> list[str]:
    # The one reader behind recipients() and reply_to(). It reads the mapping
    # and nothing else: no environment variable, no case folding, no search
    # inside "smtp" or "admin". A misspelled or misplaced key is reported
    # missing, which is the fix the file needs (the portfolio's rule for
    # inputs under our control: fix the producer, not the reader).
    if key not in secrets:
        found = ", ".join(sorted(str(k) for k in secrets)) or "(none)"
        # Key names only, never values: the mapping also holds passwords.
        raise MailError(f"secrets[{key!r}] is required but not present. "
                        f"Top-level keys found: {found}")
    value = secrets[key]
    if isinstance(value, str):
        items: list[str] = [value]
    elif isinstance(value, (list, tuple)) and all(isinstance(v, str) for v in value):
        items = list(value)
    else:
        raise MailError(f"secrets[{key!r}] must be a string or a list of strings, "
                        f"not {type(value).__name__}")
    out: list[str] = []
    for address in _addresses(items):
        if not _ADDRESS.fullmatch(address):
            raise MailError(f"secrets[{key!r}]: not an email address: {address!r}")
        if address not in out:  # file order kept, repeats dropped
            out.append(address)
    if not out:
        raise MailError(f"secrets[{key!r}] is empty; it must hold at least one address")
    return out


def recipients(secrets: Mapping[str, Any], key: str) -> list[str]:
    """The addresses under a top-level secrets key, in file order.

    ``key`` is the KIND of mail, and choosing it is the caller's one
    decision: ``HELPDESK_TO_KEY`` for mail that requires someone to act (it
    opens a Help Desk ticket), ``NOTIFY_TO_KEY`` for informational mail that
    requires no action. There is no default, so no call site can skip that
    choice. Any other top-level key is read by the same rules.

    The value is a string holding one address, or several separated by
    commas or semicolons, or a JSON list of such strings. Blanks are
    dropped, order is kept and repeats are removed.

    Raises ``MailError``, naming the key, when the key is absent (the message
    lists the top-level key names found, never values), when its value is
    empty, or when it is not a string or list of strings, or holds something
    that is not an address (one ``@``, text on both sides, no whitespace).
    Nothing falls back to another key, an environment variable or an address
    in code.

    Call it ONCE at start-up, when the program loads its secrets, and stop
    there if it raises. A lookup at send time fails after the work is done:
    eidr-dq builds its monthly report for over an hour before it mails, and
    a fatal-error path can only print a ``MailError``.
    """
    return _key_addresses(secrets, key)


def reply_to(secrets: Mapping[str, Any]) -> str:
    """The Reply-To for every portfolio mail: the ``MAIL_REPLY_TO`` key's address.

    Read by the same rules as ``recipients`` (same errors, same value forms),
    and it must hold exactly ONE address: the Reply-To is how the Help Desk
    recognises a ticket as internal (operator ruling 2026-12-08), and a
    second address there is far more likely a pasted recipient list than a
    choice. Call it once at start-up, beside ``recipients``, and pass the
    result as ``send(..., reply_to=...)`` on every message.
    """
    found = _key_addresses(secrets, REPLY_TO_KEY)
    if len(found) != 1:
        raise MailError(f"secrets[{REPLY_TO_KEY!r}] must hold exactly one address, "
                        f"not {len(found)}")
    return found[0]


def build_message(to: str | Sequence[str], subject: str, body: str, *,
                  from_addr: str = DEFAULT_FROM_ADDR,
                  cc: str | Sequence[str] | None = None,
                  attachments: Iterable[tuple[str, bytes, str]] = (),
                  reply_to: str | Sequence[str] | None = None) -> EmailMessage:
    """A plain-text message, with optional ``(filename, content, mimetype)``
    attachments (eidr-dq's tuple form; its dict form stays in eidr-dq).
    ``reply_to`` sets the Reply-To header (normally ``reply_to(secrets)``)."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = ", ".join(_addresses(to))
    if cc:
        msg["Cc"] = ", ".join(_addresses(cc))
    if reply_to:
        msg["Reply-To"] = ", ".join(_addresses(reply_to))
    msg.set_content(body or "")
    for filename, content, mimetype in attachments:
        maintype, _, subtype = mimetype.partition("/")
        msg.add_attachment(content, maintype=maintype or "application",
                           subtype=subtype or "octet-stream", filename=filename)
    return msg


def _context(config: MailConfig) -> ssl.SSLContext:
    return ssl.create_default_context(cafile=config.ca_bundle)


def send(message: EmailMessage | None = None, *,
         to: str | Sequence[str] | None = None,
         subject: str | None = None,
         body: str | None = None,
         config: MailConfig | None = None,
         dry_run: bool = False,
         context: ssl.SSLContext | None = None,
         reply_to: str | Sequence[str] | None = None) -> str:
    """Send one message and return it rendered as text.

    Pass either a prebuilt ``message`` or the fields ``to`` / ``subject`` /
    ``body`` (not both). A message without ``From`` gets ``config.from_addr``.

    ``reply_to`` sets the Reply-To header, in either form. Every portfolio
    mail should pass ``reply_to(secrets)`` (operator ruling 2026-12-08); it
    is optional here only so that programs adopt it in their own cycle. A
    prebuilt message that already has a Reply-To and is given ``reply_to``
    as well raises ``TypeError``: two answers to one question is a
    programming error, and silently picking one would hide it.

    ``config`` None loads it with ``load_config()``, except in a dry run,
    which never loads secrets or opens a connection: it renders the message,
    logs it at INFO and returns it. A dry run therefore proves the message,
    not the configuration.

    ``context`` replaces the TLS context (default: system trust store, or
    ``config.ca_bundle``). Port 465 is implicit TLS; any other port is plain
    SMTP upgraded by STARTTLS when ``config.starttls``. Login happens only
    when both username and password are set.

    Raises ``MailError`` for a missing recipient, a configuration problem or
    any SMTP / network / TLS failure, with the original as ``__cause__``.
    A recipient the server refuses while accepting others is logged as a
    WARNING, not raised: the message was sent.
    """
    if message is not None and (to is not None or subject is not None or body is not None):
        raise TypeError("send() takes a message or to/subject/body, not both")
    if message is not None and reply_to and message["Reply-To"] is not None:
        raise TypeError("send(): the message already has a Reply-To; do not pass reply_to too")
    if config is None and not dry_run:
        config = load_config()
    from_addr = config.from_addr if config is not None else DEFAULT_FROM_ADDR
    if message is None:
        message = build_message(to or [], subject or "", body or "", from_addr=from_addr,
                                reply_to=reply_to)
    else:
        if message["From"] is None:
            message["From"] = from_addr
        if reply_to:
            message["Reply-To"] = ", ".join(_addresses(reply_to))

    recipients = _addresses(message.get_all("To", [])) + \
        _addresses(message.get_all("Cc", [])) + _addresses(message.get_all("Bcc", []))
    if not recipients:
        raise MailError("message has no recipients (To, Cc or Bcc)")
    rendered = message.as_string()

    if dry_run:
        log.info("dry run, not sent:\n%s", rendered)
        return rendered

    assert config is not None  # loaded above unless dry_run
    try:
        ctx = context or _context(config)
        server: smtplib.SMTP
        if config.implicit_tls:
            server = smtplib.SMTP_SSL(config.host, config.port,
                                      timeout=config.timeout, context=ctx)
        else:
            server = smtplib.SMTP(config.host, config.port, timeout=config.timeout)
        with server:
            # smtplib sends EHLO itself before STARTTLS, login and the
            # message (ehlo_or_helo_if_needed), and again after STARTTLS.
            if not config.implicit_tls and config.starttls:
                server.starttls(context=ctx)
            if config.username and config.password:
                server.login(config.username, config.password)
            refused = server.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        # OSError covers socket timeouts, refused connections and every
        # ssl.SSLError, including certificate verification failures.
        raise MailError(f"sending mail via {config.host}:{config.port} failed: "
                        f"{type(exc).__name__}: {exc}") from exc
    if refused:
        log.warning("server refused some recipients: %s", refused)
    log.info("sent %r to %s via %s:%s", message["Subject"], ", ".join(recipients),
             config.host, config.port)
    return rendered
