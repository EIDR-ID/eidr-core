"""Trust policy lives in the factory (0.36.0): system trust by default, passed
through only when the installed SDK knows the parameter, never over a caller's
own TransportConfig.

The SDK is faked (FCR core-CR-02, 2026-12-02), as in test_registry_credentials
and test_registry_operation_status, so these run in CI, which deliberately
does not install the registry extra (ci.yml records why). Until then every
case here importorskipped ``eidr`` and was skipped on every CI run. One test
at the end still uses the REAL SDK, behind importorskip, so a drift between
this fake and the SDK's actual TransportConfig shows up in a developer run.
"""
from __future__ import annotations

import inspect
import sys
import types

import pytest


class _CapturingClient:
    last_kwargs: dict = {}

    def __init__(self, **kwargs):
        type(self).last_kwargs = kwargs


class _TransportConfigWithTrust:
    """The 1.3.0+ surface: declares trust=."""

    def __init__(self, connect_timeout=5.0, trust="certifi", ca_bundle=None):
        self.connect_timeout = connect_timeout
        self.trust = trust
        self.ca_bundle = ca_bundle


class _TransportConfigWithoutTrust:
    """The 1.2.0 surface: no trust policy at all."""

    def __init__(self, connect_timeout=5.0):
        self.connect_timeout = connect_timeout


def _install_fake_sdk(monkeypatch, transport_config_cls):
    fake_eidr = types.ModuleType("eidr")
    fake_client = types.ModuleType("eidr.client")
    fake_eidr.Client = _CapturingClient  # type: ignore[attr-defined]
    fake_client.TransportConfig = transport_config_cls  # type: ignore[attr-defined]
    fake_eidr.client = fake_client  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "eidr", fake_eidr)
    monkeypatch.setitem(sys.modules, "eidr.client", fake_client)
    _CapturingClient.last_kwargs = {}
    return _CapturingClient


@pytest.fixture
def capture(monkeypatch):
    """A fake SDK whose TransportConfig knows trust= (1.3.0+)."""
    return _install_fake_sdk(monkeypatch, _TransportConfigWithTrust)


def test_default_is_system_trust_when_the_sdk_knows_the_parameter(capture):
    from eidr_core.registry import get_registry_client
    get_registry_client(registry="sandbox2", credentials=object())
    tc = capture.last_kwargs["transport_config"]
    assert isinstance(tc, _TransportConfigWithTrust)
    assert tc.trust == "system"


def test_a_callers_transport_config_is_passed_through_untouched(capture):
    from eidr_core.registry import get_registry_client
    mine = object()
    get_registry_client(registry="sandbox2", credentials=object(), transport_config=mine)
    assert capture.last_kwargs["transport_config"] is mine


def test_trust_none_leaves_the_sdk_default(capture):
    from eidr_core.registry import get_registry_client
    get_registry_client(registry="sandbox2", credentials=object(), trust=None)
    assert capture.last_kwargs["transport_config"] is None


def test_feature_detection_against_an_sdk_without_trust(monkeypatch):
    """A TransportConfig that does not declare trust= must not be called with it."""
    capture = _install_fake_sdk(monkeypatch, _TransportConfigWithoutTrust)
    from eidr_core.registry import get_registry_client
    get_registry_client(registry="sandbox2", credentials=object())
    assert capture.last_kwargs["transport_config"] is None


class _Cfg:
    """Stands in for a caller's TransportConfig: only the two attributes
    the factory reads."""

    def __init__(self, trust="certifi", ca_bundle=None):
        self.trust = trust
        self.ca_bundle = ca_bundle


def _warnings(caplog):
    return [r for r in caplog.records
            if r.levelname == "WARNING" and "certifi" in r.getMessage()]


def test_a_callers_certifi_config_is_passed_through_but_warned(capture, caplog):
    """Built for timeouts, lost the trust default: never mutated, never silent."""
    from eidr_core.registry import get_registry_client
    mine = _Cfg()
    with caplog.at_level("WARNING", logger="eidr_core.registry"):
        get_registry_client(registry="sandbox2", credentials=object(),
                            transport_config=mine)
    assert capture.last_kwargs["transport_config"] is mine
    assert mine.trust == "certifi", "the caller's config must not be rewritten"
    assert len(_warnings(caplog)) == 1


@pytest.mark.parametrize("cfg, trust", [
    (_Cfg(trust="system"), "system"),          # the caller already has it
    (_Cfg(ca_bundle="corp-ca.pem"), "system"),  # a trust decision was made
    (_Cfg(), None),                             # deliberate: trust=None says so
])
def test_no_warning_when_the_trust_choice_is_visible(capture, caplog, cfg, trust):
    from eidr_core.registry import get_registry_client
    with caplog.at_level("WARNING", logger="eidr_core.registry"):
        get_registry_client(registry="sandbox2", credentials=object(),
                            transport_config=cfg, trust=trust)
    assert capture.last_kwargs["transport_config"] is cfg
    assert _warnings(caplog) == []


def test_the_real_sdk_transport_config_matches_what_the_fake_assumes(monkeypatch):
    """Against the INSTALLED SDK (developer runs; CI has no ``eidr``): the
    factory builds TransportConfig(trust="system") exactly when the real
    class declares trust=, and leaves the SDK default otherwise."""
    pytest.importorskip("eidr")
    import eidr
    from eidr.client import TransportConfig

    monkeypatch.setattr(eidr, "Client", _CapturingClient)
    _CapturingClient.last_kwargs = {}
    from eidr_core.registry import get_registry_client
    get_registry_client(registry="sandbox2", credentials=object())
    tc = _CapturingClient.last_kwargs["transport_config"]
    if "trust" in inspect.signature(TransportConfig).parameters:
        assert isinstance(tc, TransportConfig)
        assert getattr(tc, "trust", None) == "system"
    else:
        assert tc is None, "1.2.0 has no trust parameter; the default must stay the SDK's"
