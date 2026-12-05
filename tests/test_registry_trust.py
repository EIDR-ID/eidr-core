"""Trust policy belongs to the SDK (0.96.0, operator ruling 2026-12-02:
"Consolidate the truststore in the SDK"). The factory leaves the SDK's
``trust="auto"`` default in charge, still honours an explicit ``"certifi"``
or ``"system"``, never touches a caller's own TransportConfig, and refuses an
explicit trust beside one rather than ignoring it.

From 0.36.0 to 0.95.0 the factory forced ``trust="system"`` and
feature-detected the parameter; both went with the move to eidr 1.4.0 as the
``registry`` extra's floor.

The SDK is faked (FCR core-CR-02, 2026-12-02), as in test_registry_credentials
and test_registry_operation_status, so these run in CI, which deliberately
does not install the registry extra (ci.yml records why). One test at the end
uses the REAL SDK, behind importorskip, so a drift between this fake and the
SDK's actual TransportConfig shows up in a developer run.
"""
from __future__ import annotations

import sys
import types

import pytest

import eidr_core.registry as registry_mod


class _CapturingClient:
    last_kwargs: dict = {}

    def __init__(self, **kwargs):
        type(self).last_kwargs = kwargs


class _TransportConfig:
    """The SDK 1.4.0 surface the factory relies on: trust=, default "auto"."""

    def __init__(self, connect_timeout=5.0, trust="auto", ca_bundle=None):
        self.connect_timeout = connect_timeout
        self.trust = trust
        self.ca_bundle = ca_bundle


def _install_fake_sdk(monkeypatch, *, truststore_available: bool = True):
    fake_eidr = types.ModuleType("eidr")
    fake_client = types.ModuleType("eidr.client")
    fake_trust = types.ModuleType("eidr.trust")
    fake_eidr.Client = _CapturingClient  # type: ignore[attr-defined]
    fake_client.TransportConfig = _TransportConfig  # type: ignore[attr-defined]
    fake_trust.is_available = lambda: truststore_available  # type: ignore[attr-defined]
    # `from eidr.x import y` and `from eidr import x` both resolve the
    # submodule as an ATTRIBUTE of the parent; sys.modules alone is not enough.
    fake_eidr.client = fake_client  # type: ignore[attr-defined]
    fake_eidr.trust = fake_trust  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "eidr", fake_eidr)
    monkeypatch.setitem(sys.modules, "eidr.client", fake_client)
    monkeypatch.setitem(sys.modules, "eidr.trust", fake_trust)
    # The fallback warning is once per process; each test starts unwarned.
    monkeypatch.setattr(registry_mod, "_certifi_fallback_warned", False)
    _CapturingClient.last_kwargs = {}
    return _CapturingClient


@pytest.fixture
def capture(monkeypatch):
    """A fake SDK with truststore installed (what the registry extra gives)."""
    return _install_fake_sdk(monkeypatch)


def _fallback_warnings(caplog):
    return [r for r in caplog.records
            if r.levelname == "WARNING" and "truststore is not installed" in r.getMessage()]


def test_default_leaves_the_sdk_auto_default_in_charge(capture, caplog):
    """No config is built: the SDK's own TransportConfig() default is "auto",
    which with truststore installed is system trust."""
    with caplog.at_level("WARNING", logger="eidr_core.registry"):
        registry_mod.get_registry_client(registry="sandbox2", credentials=object())
    assert capture.last_kwargs["transport_config"] is None
    assert _fallback_warnings(caplog) == []


@pytest.mark.parametrize("trust", ["system", "certifi"])
def test_an_explicit_trust_is_still_honoured(capture, trust):
    registry_mod.get_registry_client(registry="sandbox2", credentials=object(), trust=trust)
    tc = capture.last_kwargs["transport_config"]
    assert isinstance(tc, _TransportConfig)
    assert tc.trust == trust


def test_trust_none_leaves_the_sdk_default(capture):
    registry_mod.get_registry_client(registry="sandbox2", credentials=object(), trust=None)
    assert capture.last_kwargs["transport_config"] is None


def test_a_callers_transport_config_is_passed_through_untouched(capture, caplog):
    """Even one on certifi: since SDK 1.4.0 a config's default is "auto", so
    "certifi" can only be the caller's explicit choice, and the 0.36.0-0.95.0
    warning about a config that silently lost system trust has no case left."""
    mine = _TransportConfig(trust="certifi")
    with caplog.at_level("WARNING", logger="eidr_core.registry"):
        registry_mod.get_registry_client(registry="sandbox2", credentials=object(),
                                         transport_config=mine)
    assert capture.last_kwargs["transport_config"] is mine
    assert mine.trust == "certifi", "the caller's config must not be rewritten"
    assert [r for r in caplog.records if r.levelname == "WARNING"] == []


@pytest.mark.parametrize("trust", ["system", "certifi"])
def test_an_explicit_trust_beside_a_callers_config_is_refused(trust):
    """Before the SDK import (no fake needed): a caller who writes trust=
    believes they get it, and their own config would silently win."""
    with pytest.raises(ValueError, match="applies only when the factory builds"):
        registry_mod.get_registry_client(registry="sandbox2", credentials=object(),
                                         transport_config=object(), trust=trust)


def test_an_unknown_trust_is_refused_before_the_sdk_import():
    with pytest.raises(ValueError, match="trust must be"):
        registry_mod.get_registry_client(registry="sandbox2", credentials=object(),
                                         trust="System")  # type: ignore[arg-type]


def test_auto_without_truststore_warns_once_per_process(monkeypatch, caplog):
    """The one install whose behaviour moved in 0.96.0: no truststore means
    certifi under "auto" (it meant the OS store under the old forced
    "system"). Name the fix once, not per client."""
    _install_fake_sdk(monkeypatch, truststore_available=False)
    with caplog.at_level("WARNING", logger="eidr_core.registry"):
        registry_mod.get_registry_client(registry="sandbox2", credentials=object())
        registry_mod.get_registry_client(registry="sandbox2", credentials=object())
    warned = _fallback_warnings(caplog)
    assert len(warned) == 1
    assert "eidr-core[registry]" in warned[0].getMessage()


@pytest.mark.parametrize("trust", [None, "system", "certifi"])
def test_no_fallback_warning_when_the_choice_is_explicit(monkeypatch, caplog, trust):
    _install_fake_sdk(monkeypatch, truststore_available=False)
    with caplog.at_level("WARNING", logger="eidr_core.registry"):
        registry_mod.get_registry_client(registry="sandbox2", credentials=object(),
                                         trust=trust)
    assert _fallback_warnings(caplog) == []


def test_the_real_sdk_matches_what_the_fake_assumes(monkeypatch):
    """Against the INSTALLED SDK (developer runs; CI has no ``eidr``): its
    TransportConfig defaults to "auto" and accepts the two explicit values,
    and eidr.trust offers the is_available() the warning reads."""
    pytest.importorskip("eidr")
    import eidr
    from eidr import trust as sdk_trust
    from eidr.client import TransportConfig

    assert TransportConfig().trust == "auto"
    assert callable(sdk_trust.is_available)
    monkeypatch.setattr(eidr, "Client", _CapturingClient)
    _CapturingClient.last_kwargs = {}
    registry_mod.get_registry_client(registry="sandbox2", credentials=object(),
                                     trust="system")
    tc = _CapturingClient.last_kwargs["transport_config"]
    assert isinstance(tc, TransportConfig)
    assert tc.trust == "system"
    registry_mod.get_registry_client(registry="sandbox2", credentials=object())
    assert _CapturingClient.last_kwargs["transport_config"] is None
