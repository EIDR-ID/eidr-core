"""
THE portfolio factory for the EIDR Python SDK ``Client``.

Extracted verbatim from eidr-wikidata ``eidr/registry_client.py``
(2026-08-05, register Phase 3 item 5 / R5; original authored 2026-05-12 and
production-proven by the Alt ID registry remediation). Portfolio policy: ALL
registry API interaction goes through the Python SDK, and every SDK client is
constructed HERE — one place for credentials precedence, registry-target
selection (sandbox2 default; production is an explicit operator choice), the
superparty write gate, and one import path to audit when reviewing
registry-write changes. Consumers (refreshed by the dictionary audit
2026-10-02; 0.68.0):

  * eidr-wikidata -- via its shim ``eidr/registry_client.py`` and the
    registry scripts;
  * eidr-dq -- ``registry_sync_verify``, adopted 2026-08-27 with
    ``writable=False`` (read-only by design);
  * BMR-Review -- ``resubmit_unresolved.py``, ``validate_returned_ids.py``;
  * LanguageTool -- ``cli.py`` (factory) and ``runner.py``
    (``token_operation_status``);
  * ShortDOI -- ``shortdoi.py``;
  * python-tools -- ``probes/registry_probe.py``.

EIDR MCP stays exempt until the SDK grows mirror-ingest surfaces.

The originating project's rationale (its mirror read path versus the live
registry write path) is in the history of eidr-wikidata's
``eidr/registry_client.py``, from which this was extracted on 2026-08-05;
the policy it led to is the paragraph above.

Usage (Phase 4+ pattern)
------------------------
::

    from eidr_core.registry import get_registry_client, token_operation_status

    with get_registry_client() as client:
        record = client.resolve("10.5240/...")
        token = client.modify(record, immediate=False)

        # Do NOT trust token.operation_result() alone to tell you the write
        # succeeded: as of SDK v1.1.1 a REJECTED write still reports as
        # pending, because the rejection lives in an inner OperationStatus
        # the SDK does not surface. Ask for the registry's actual verdict.
        # See operation_status.py — that gap cost 62 production records.
        status = token_operation_status(token)
        if status is None:
            ...   # no verdict yet — poll again later, do not assume success
        elif status.is_registry_fault:
            ...   # the registry's own fault (0.105.0): same write, later;
                  # stop the run if these come in a row
        elif status.is_failure:
            log.error("registry rejected %s: %s", token.value, status)

Many writes, waited for together (0.94.0): ``await_operation_statuses``
polls them until each has a verdict or a deadline passes, and ``Stopper``
lets Ctrl-C end the wait cleanly::

    with Stopper() as stopper:
        got = await_operation_statuses(tokens, timeout=600,
                                       stopped=stopper.stopped)
    for token, status in zip(tokens, got.statuses):
        ...   # None: no verdict by got.ended ("timeout", "stopped", ...)

Or with explicit credentials lifted from the project's secrets:

::

    from eidr_core.secrets_loader import load_secrets
    from eidr_core.registry import (
        build_registry_credentials, get_registry_client,
    )

    secrets = load_secrets(default_secret_name="<project secret>")
    creds = build_registry_credentials(secrets)
    with get_registry_client(credentials=creds) as client:
        ...

Why a lazy import
-----------------
``eidr.Client`` requires the SDK's ``[client]`` extra (``httpx``).
Codec-only test paths and the existing mirror-DB pipeline don't need
that import — so the module imports ``eidr`` inside the factory
rather than at module load. Callers that only need the mirror DB
never pay for the SDK import or the httpx transport.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal

# The one live read of a record's children. In its own top-level module for the
# same reason: BMRTool vendors it (0.136.0).
from ..registry_children import Child, RegistryUnreadable, read_children

# The reading of a registry-side fault lives in the top-level registry_fault
# module so that it can be vendored alone (0.106.0); this is its public path
# for every consumer that installs the package.
from ..registry_fault import is_registry_fault

# Re-exported so callers get the factory and the verdict reader from one
# import. Stdlib-only, so this costs nothing to consumers that never write
# — unlike the SDK itself, which stays lazily imported below.
from .operation_status import (
    CODE_PENDING,
    CODE_SUCCESS,
    OperationStatus,
    parse_operation_status,
    parse_operation_statuses,
    token_operation_status,
)

# The verdict poller and Ctrl-C handling (0.94.0; FCR sdoiA-03, sdoiA-02(b)).
# Stdlib-only like operation_status, for the same reason.
from .waiting import AwaitedStatuses, Stopper, await_operation_statuses

__all__ = [
    "CODE_PENDING",
    "CODE_SUCCESS",
    "DEFAULT_REGISTRY",
    "AwaitedStatuses",
    "Child",
    "OperationStatus",
    "RegistryUnreadable",
    "Stopper",
    "await_operation_statuses",
    "build_registry_credentials",
    "get_registry_client",
    "is_registry_fault",
    "parse_operation_status",
    "parse_operation_statuses",
    "read_children",
    "token_operation_status",
]

if TYPE_CHECKING:
    # Type-check-only imports so static analysis sees the SDK types
    # without forcing the runtime import on mirror-DB-only callers.
    from eidr import Client as _SDKClient
    from eidr import Credentials as _SDKCredentials


log = logging.getLogger(__name__)


# Default registry target. Sandbox2 mirrors the production schema
# but is safe to write against — every Phase 4+ change starts there.
# Switch to ``"production"`` only after sandbox validation has signed
# off the operator. Production writes also require a live, party-id-
# bound credential — the project's ``.secrets.json`` must carry the
# write credentials at that point.
DEFAULT_REGISTRY = "sandbox2"

# The fields a registry credential cannot do without.
_REQUIRED_CREDENTIAL_FIELDS = ("user_id", "party_id", "password")


def _required_field(lower: Mapping[str, Any], field: str) -> str:
    """``lower[field]`` stripped, or ``KeyError`` when absent, null or blank.

    A JSON ``null`` used to pass through ``str()`` and reach the registry as
    the literal string ``'None'``, failing later as an opaque authentication
    error (code=4) instead of here, with the field named (dictionary audit
    2026-10-02; 0.68.0). Null and blank are treated as missing because that
    is what they are: the operator left the field unfilled.
    """
    value = lower.get(field)
    text = "" if value is None else str(value).strip()
    if not text:
        raise KeyError(
            f"registry credentials: {field.upper()} is missing, null or blank")
    return text


def build_registry_credentials(
        secrets: Mapping[str, Any] | None = None) -> _SDKCredentials:
    """
    Build SDK ``Credentials`` from the project's loaded secrets dict
    (the same shape ``load_secrets`` returns), falling back to the
    SDK's own auto-detection chain when no project-side section is
    present.

    Three shapes are accepted, tried in this order: a ``"registry"``
    section, the older ``"eidr_registry"`` section, and ``USER_ID`` /
    ``PARTY_ID`` / ``PASSWORD`` at the TOP level of the dict (the
    operator's live file, 2026-07-14). Every value is stripped of
    surrounding whitespace.

    Project secrets convention — the operator's actual ``.secrets.json``
    (added 2026-07-14) uses a
    ``"registry"`` section with uppercase keys and no base URL (the
    registry endpoint is selected per-run from the SDK's named
    registries, never stored in secrets)::

        {
            "mirror_db": { ... },
            "registry": {
                "USER_ID":  "10.5238/...",
                "PARTY_ID": "10.5237/...",
                "PASSWORD": "..."
            }
        }

    The pre-2026-07-14 anticipated shape (``eidr_registry`` section,
    lowercase keys, optional ``base_url``) is still honoured for
    backward compatibility. Keys in either section are matched
    case-insensitively.

    Falls back to ``eidr.Credentials.load()`` (env vars / EIDR XML
    config / SDK JSON / AWS Secrets Manager) when neither section is
    present — useful for ad-hoc scripts that prefer the SDK's own
    auto-detect.

    Raises:
        ``ImportError`` if the ``eidr`` SDK is not installed.
        ``KeyError`` if a section is present but incomplete -- a required
        field (USER_ID, PARTY_ID, PASSWORD) that is absent, ``null`` or
        blank counts as missing (0.68.0; a ``null`` used to be sent as the
        string ``'None'``).
        ``TypeError`` if the ``"registry"`` / ``"eidr_registry"`` value is
        not a mapping (for example a target name such as ``"sandbox2"``;
        0.68.0, previously an ``AttributeError``).
        ``EIDRCredentialsNotFoundError`` if no source can resolve (from
        ``eidr.Credentials.load()``).
        ``EIDRCredentialAmbiguityError`` if more than one source resolves
        (from ``eidr.Credentials.load()``, SDK 1.3.0+: it refuses to pick
        between, say, env vars and an SDK config file).
    """
    from eidr import Credentials  # lazy

    if secrets is not None:
        section = secrets.get("registry") or secrets.get("eidr_registry")
        if section and not isinstance(section, Mapping):
            # A target name in the section's slot ("registry": "sandbox2")
            # is a plausible mistake; say so rather than fail on .items()
            # with an AttributeError that names nothing (dictionary audit
            # 2026-10-02; 0.68.0).
            raise TypeError(
                "registry credentials: the 'registry' / 'eidr_registry' "
                "secrets value must be a mapping of USER_ID / PARTY_ID / "
                f"PASSWORD, got {type(section).__name__}. The registry "
                "TARGET is chosen with get_registry_client(registry=...), "
                "never in secrets.")
        if not section:
            # Top-level fallback (2026-07-14): the operator's live
            # .secrets.json carries USER_ID / PARTY_ID / PASSWORD at
            # the top level rather than nested under a "registry"
            # section (the sample file shows the nested shape; both
            # are accepted).
            top = {str(k).lower(): v for k, v in secrets.items()}
            if {"user_id", "party_id", "password"} <= set(top):
                section = secrets
        if section:
            # Case-insensitive key access: the operator's file uses
            # USER_ID / PARTY_ID / PASSWORD; older docs used lowercase.
            lower = {str(k).lower(): v for k, v in section.items()}
            log.debug(
                "registry_client: building Credentials from the secrets "
                "registry section"
            )
            user_id, party_id, password = (
                _required_field(lower, f) for f in _REQUIRED_CREDENTIAL_FIELDS)
            return Credentials(
                # Stripped (in _required_field): the file is hand-edited; a
                # stray leading/trailing space in any field yields an opaque
                # "authentication error" (code=4) from the registry.
                user_id=user_id,
                party_id=party_id,
                password=password,
                base_url=(str(lower["base_url"]).strip()
                          if lower.get("base_url") else None),
            )

    log.debug(
        "registry_client: no registry section in secrets; falling back "
        "to eidr.Credentials.load()"
    )
    return Credentials.load()


# The trust policies the factory accepts. "auto" is the SDK's own default
# (1.4.0+): system trust when truststore is installed, certifi otherwise.
_TRUST_CHOICES = ("auto", "certifi", "system")

# One WARNING per process, not one per client: a program that opens a client
# per record would otherwise repeat the same install advice thousands of times.
_certifi_fallback_warned = False


def _warn_once_if_auto_falls_back_to_certifi() -> None:
    """Say so, once, when ``trust="auto"`` will verify against certifi.

    Until 0.96.0 the factory forced ``trust="system"``, which without
    truststore still meant the OS store (through the standard library). The
    SDK's ``"auto"`` default, which the factory now leaves in charge
    (operator ruling 2026-12-02: "Consolidate the truststore in the SDK"),
    falls back to CERTIFI when truststore is absent. The ``registry`` extra
    declares ``eidr[trust]``, so an install made through it never gets here;
    one that installed ``eidr[client]`` by hand (eidr-dq's requirements at
    0.95.0) does, and behind local TLS inspection certifi cannot verify ANY
    host. That failure surfaces as ``CERTIFICATE_VERIFY_FAILED`` naming
    nothing about the install, so name the cause here. Logging only: the
    fix is the install, not a trust override in this factory.
    """
    global _certifi_fallback_warned
    if _certifi_fallback_warned:
        return
    try:
        from eidr import trust as sdk_trust  # lazy; stdlib-only in the SDK
    except ImportError:
        # Below the declared floor (no eidr.trust): nothing reliable to say.
        return
    if sdk_trust.is_available():
        return
    _certifi_fallback_warned = True
    log.warning(
        "registry_client: truststore is not installed, so the SDK's "
        "trust='auto' verifies the registry against certifi. Behind local "
        "TLS inspection (antivirus or a corporate proxy) every call then "
        "fails CERTIFICATE_VERIFY_FAILED. Install eidr-core[registry] (or "
        "eidr[trust]); trust='system' uses the OS store without it, and "
        "trust=None leaves the SDK default without this warning."
    )


def get_registry_client(
    *,
    registry: str | Any = DEFAULT_REGISTRY,
    credentials: _SDKCredentials | None = None,
    secrets: Mapping[str, Any] | None = None,
    transport_config: Any | None = None,
    tracing: Any | None = None,
    enforce_superparty_gate: bool = True,
    writable: bool | None = None,
    trust: Literal["auto", "certifi", "system"] | None = "auto",
) -> _SDKClient:
    """
    Construct a configured SDK ``Client`` ready for context-manager use.

    Args:
        registry: SDK registry selector. ``"sandbox2"`` (default),
            ``"sandbox1"``, ``"production"``, or a custom URL. The
            SDK's ``registries`` module enumerates the known
            endpoints. A fully-built SDK ``Registry`` instance is also
            accepted and passed straight through — that has always
            worked at runtime, but was not DECLARED until 2026-08-27,
            so a consumer with a gating mypy could not use it. Use it
            as the escape hatch for any target attribute this factory
            does not model.
        writable: When not None, assert whether the target may be
            written to. Applies only when ``registry`` is a URL
            string: a NAMED target's writability is the SDK's to
            decide, and a caller who passed a ``Registry`` has
            already set it themselves. Both of those raise rather
            than silently ignoring the argument.

            This one attribute is modelled explicitly, rather than
            left to the ``Registry`` escape hatch, because the write
            gate is precisely what this module exists to centralize
            (target selection, credentials, write gate — one place
            portfolio-wide). ``writable=False`` turns "this program
            never writes" from a convention the next reader has to
            verify into an assertion the SDK enforces. Requested by
            eidr-dq 2026-08-27, which is read-only by design and lost
            that assertion when it adopted this factory.
        credentials: Optional pre-built ``Credentials``. When None,
            built from ``secrets`` via ``build_registry_credentials``
            (which falls back to ``Credentials.load()`` if no
            project section is present).
        secrets: The project's loaded secrets dict (return value of
            ``load_secrets``). Only consulted when ``credentials`` is
            None.
        transport_config: Optional SDK ``TransportConfig`` for
            timeouts / retries / TLS verification. Passed through
            UNTOUCHED: its own ``trust`` (SDK default ``"auto"``)
            decides, so ``trust`` here must then be ``"auto"`` or None;
            ``"certifi"`` or ``"system"`` beside a config raises
            ``ValueError`` rather than being silently ignored.
        trust: TLS trust policy when the factory builds the transport,
            default ``"auto"`` (since 0.96.0; ``"system"`` before).
            ``"auto"`` is the SDK's own default (eidr 1.4.0+): verify
            against the operating system's trust store when truststore
            is installed, certifi otherwise. The ``registry`` extra
            installs ``eidr[trust]``, so through it ``"auto"`` IS system
            trust, by the platform's own verifier -- what a browser on
            the same machine does.

            WHY the default changed: the operator ruled on 2026-12-02
            "Consolidate the truststore in the SDK", so trust policy has
            one owner and one injection point (``eidr.trust``) instead of
            a second copy here. WHY system trust matters at all, as
            measured on 2026-09-20: this portfolio's machine has its TLS
            inspected by antivirus (every host -- EIDR's, github.com,
            pypi.org -- presents ONE certificate issued by ``Norton
            Web/Mail Shield Root``), a root that is in the OS store and
            can never be in certifi, so certifi fails every call
            (``CERTIFICATE_VERIFY_FAILED``, BMR-Review 2026-09-13). The
            registry itself serves a complete public chain that certifi
            verifies (measured with the inspection off; the 0.36.0
            "missing intermediate" note was the inspection's certificate
            misread).

            The one install whose behaviour moves: no truststore. Before
            0.96.0, ``"system"`` then meant the OS store through the
            standard library; ``"auto"`` now means certifi, and the
            factory logs one WARNING per process naming the fix (install
            ``eidr-core[registry]`` or ``eidr[trust]``).

            ``"system"`` and ``"certifi"`` are still honoured: the
            factory builds ``TransportConfig(trust=...)`` with them.
            ``None`` leaves the SDK default, as ``"auto"`` does, but
            without the warning (kept for callers that passed it before
            0.96.0 to mark the SDK default deliberate). Any other value
            raises ``ValueError`` before the SDK is imported.
        tracing: Optional SDK ``TraceSink`` (or ``True`` for the
            default file sink) to capture request / response
            diagnostics. Off by default.
        enforce_superparty_gate: Mirror the SDK default. Disable
            only when the caller has explicitly verified the
            party-write policy with the registry operator.

    Returns:
        A configured ``eidr.Client`` instance. Use it as a context
        manager — the SDK requires ``with`` for transport cleanup::

            with get_registry_client() as client:
                record = client.resolve(...)

    Raises:
        ``ValueError`` for ``writable=`` on a non-URL target, an unknown
        ``trust``, or ``trust="certifi"`` / ``"system"`` beside a
        ``transport_config``; all before the SDK is imported.
        ``ImportError`` if the SDK is not installed with the
        ``[client]`` extra (httpx).
    """
    # Validate arguments BEFORE the lazy SDK import and before any other
    # work, so a bad call fails on the argument rather than on a missing
    # optional dependency. Same discipline as bmr_io.open_sheet's stop rule.
    #
    # Raise rather than ignore: a caller passing writable= is making a
    # safety assertion, and silently dropping it on a target shape that
    # cannot carry one would leave them believing a guarantee they do not
    # have — the exact failure mode this argument exists to remove.
    if writable is not None and not (
        isinstance(registry, str)
        and registry.startswith(("http://", "https://"))
    ):
        raise ValueError(
            "writable= applies only to a URL registry target; got "
            f"{registry!r}. A named target's writability is the SDK's to "
            "decide, and a Registry instance already carries its own."
        )
    if trust is not None and trust not in _TRUST_CHOICES:
        raise ValueError(
            f"trust must be 'auto', 'certifi', 'system' or None, got {trust!r}")
    # The same discipline for trust: before 0.96.0 an explicit trust beside a
    # caller's config was ignored (the config won, with at most a warning).
    # A caller who writes trust="system" believes they get system trust; if
    # their config says otherwise, refuse rather than let them believe it.
    if transport_config is not None and trust in ("certifi", "system"):
        raise ValueError(
            f"trust={trust!r} applies only when the factory builds the "
            "transport; with your own transport_config, set trust on it "
            "(TransportConfig(trust=...)) and leave this argument out.")

    from eidr import Client  # lazy

    if credentials is None:
        credentials = build_registry_credentials(secrets)

    # The SDK accepts the registry as either a Registry instance,
    # a short string name ("sandbox2"), or a base URL. Lower-case
    # the input for the short-name path so call sites can spell it
    # however they like.
    registry_target: Any = registry
    is_url = isinstance(registry, str) and registry.startswith(("http://", "https://"))
    if isinstance(registry, str) and not is_url:
        registry_target = registry.lower()

    if writable is not None:
        # NOT a top-level export, unlike Client and Credentials. That
        # inconsistency in the SDK's own surface is the whole trap: this line
        # was originally written `from eidr import Registry` by analogy with
        # the imports above, which made writable= dead on arrival in 0.17.0
        # (found by eidr-dq the same day). The next lazy SDK import added
        # here will reach for `from eidr import X` for the same reason —
        # check the SDK's __init__ before assuming.
        from eidr.registries import Registry  # lazy

        # No type: ignore here (removed 2026-12-02, FCR core-CM-03): Registry
        # is a plain class in eidr.registries, not the conditional top-level
        # export, so the old [operator] ignore was unused with the SDK
        # installed and moot without it (eidr is then Any).
        registry_target = Registry(
            name="CUSTOM",
            url=registry,
            writable=writable,
            description="Configured via eidr_core.registry.get_registry_client",
        )

    if transport_config is None:
        if trust in ("certifi", "system"):
            # TransportConfig, like Registry, lives in a submodule. No feature
            # detection (removed 0.96.0): the extra's floor is eidr 1.4.0,
            # and trust= has been there since 1.3.0.
            from eidr.client import TransportConfig  # lazy; the [client] extra

            transport_config = TransportConfig(trust=trust)
        elif trust == "auto":
            # transport_config stays None: the SDK's TransportConfig() default
            # IS "auto", so building one here would only restate it.
            _warn_once_if_auto_falls_back_to_certifi()

    # No type: ignore (removed 0.96.0, FCR core-CM-01): since eidr 1.4.0 the
    # SDK declares its lazy top-level names under TYPE_CHECKING, so mypy sees
    # Client as the class it is. The [operator, no-any-return] ignore here and
    # the [valid-type] one on the return annotation were for 1.3.x, where it
    # typed `object`. Without the SDK (CI) eidr is Any and needed neither.
    return Client(
        registry=registry_target,
        credentials=credentials,
        transport_config=transport_config,
        tracing=tracing,
        enforce_superparty_gate=enforce_superparty_gate,
    )
