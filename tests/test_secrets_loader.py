"""load_local's comma repair must never change a value, and BOM files must load.

Both failures were silent or confusing: the old regex rewrote ',}' inside a
string (a password containing it was altered with no error), and a file saved
with a byte-order mark was refused as invalid JSON (dictionary audit,
2026-10-02).

Also load_secrets' resolution order and AWS-to-local fallback, load_aws's
payload shapes, and the refusal of a payload that is not a JSON object
(code review 2026-12: none of that was covered).
"""
import json
import logging
import sys
import types

import pytest

import eidr_core.secrets_loader as sl
from eidr_core.secrets_loader import SecretsError, _strip_trailing_commas, load_local


def _write(tmp_path, text, encoding="utf-8"):
    p = tmp_path / ".secrets.json"
    p.write_text(text, encoding=encoding)
    return p


def test_trailing_commas_are_tolerated(tmp_path):
    p = _write(tmp_path, '{"registry": {"USER_ID": "u", "PASSWORD": "p",},}')
    assert load_local(p) == {"registry": {"USER_ID": "u", "PASSWORD": "p"}}


def test_a_comma_inside_a_string_is_never_touched(tmp_path):
    p = _write(tmp_path, '{"pw": "x,}", "list": ["a,]", "b",],}')
    assert load_local(p) == {"pw": "x,}", "list": ["a,]", "b"]}


def test_escaped_quotes_do_not_end_a_string():
    text = '{"pw": "q\\",}x", "k": 1,}'
    assert json.loads(_strip_trailing_commas(text)) == {"pw": 'q",}x', "k": 1}


def test_a_byte_order_mark_is_tolerated(tmp_path):
    p = _write(tmp_path, '{"a": 1}', encoding="utf-8-sig")
    assert load_local(p) == {"a": 1}


def test_valid_json_is_returned_as_parsed(tmp_path):
    p = _write(tmp_path, '{"a": ",}"}')
    assert load_local(p) == {"a": ",}"}


def test_broken_json_still_raises_secrets_error(tmp_path):
    p = _write(tmp_path, '{"a": }')
    with pytest.raises(SecretsError):
        load_local(p)


@pytest.mark.parametrize("flags, paths, named", [
    ((), (), []),
    ((), ("MY_PATH",), ["MY_PATH"]),
    (("MY_FLAG",), (), ["MY_FLAG=1"]),
    (("MY_FLAG",), ("MY_PATH",), ["MY_FLAG=1", "MY_PATH"]),
])
def test_aws_failure_hint_survives_empty_env_sequences(tmp_path, monkeypatch,
                                                       flags, paths, named):
    """The AWS-failure message indexed local_flag_envs[0] / local_path_envs[0],
    so an empty sequence raised IndexError instead of SecretsError
    (dictionary audit 2026-10-02; 0.68.0)."""
    import eidr_core.secrets_loader as sl

    def boom(*_a, **_k):
        raise SecretsError("no AWS here")

    monkeypatch.setattr(sl, "load_aws", boom)
    for env in ("MY_FLAG", "MY_PATH"):
        monkeypatch.delenv(env, raising=False)
    with pytest.raises(SecretsError) as info:
        sl.load_secrets(default_secret_name="x",
                        local_flag_envs=flags, local_path_envs=paths,
                        default_local_path=str(tmp_path / "absent.json"))
    msg = str(info.value)
    assert "no AWS here" in msg
    for name in named:
        assert name in msg


# -- load_secrets resolution order, the AWS fallback, and load_aws ------------
# (code review 2026-12: only load_local was covered). Every default env is
# cleared so a run does not depend on the operator's shell.

_DEFAULT_ENVS = ("AWS_SECRET_ID", "AWS_REGION", "AWS_PROFILE", "USE_LOCAL_SECRETS",
                 "SECRETS_PATH")


@pytest.fixture
def clean_env(monkeypatch):
    for env in _DEFAULT_ENVS:
        monkeypatch.delenv(env, raising=False)
    return monkeypatch


def _aws_returns(cfg, seen=None):
    def fake(name, region, profile):
        if seen is not None:
            seen.append((name, region, profile))
        return cfg
    return fake


def _aws_fails(*_a, **_k):
    raise SecretsError("no AWS here")


def test_an_explicit_path_wins_even_when_the_flag_is_set(tmp_path, clean_env):
    explicit = _write(tmp_path, '{"from": "path"}')
    other = tmp_path / "other.json"
    other.write_text('{"from": "flag"}', encoding="utf-8")
    clean_env.setenv("USE_LOCAL_SECRETS", "1")
    clean_env.setenv("SECRETS_PATH", str(other))
    clean_env.setattr(sl, "load_aws", _aws_fails)
    assert sl.load_secrets(explicit, default_secret_name="x") == {"from": "path"}


def test_the_flag_loads_the_local_file_and_names_itself_when_it_is_absent(
        tmp_path, clean_env):
    p = _write(tmp_path, '{"from": "flag"}')
    clean_env.setattr(sl, "load_aws", _aws_fails)
    clean_env.setenv("USE_LOCAL_SECRETS", "yes")
    clean_env.setenv("SECRETS_PATH", str(p))
    assert sl.load_secrets(default_secret_name="x") == {"from": "flag"}
    clean_env.setenv("SECRETS_PATH", str(tmp_path / "absent.json"))
    with pytest.raises(SecretsError, match="USE_LOCAL_SECRETS is set but secrets file"):
        sl.load_secrets(default_secret_name="x")


def test_aws_success_is_returned_unchanged_and_validate_sees_it(tmp_path, clean_env):
    seen, validated = [], []
    clean_env.setattr(sl, "load_aws", _aws_returns({"registry": {}}, seen))
    got = sl.load_secrets(default_secret_name="svc/secret", default_profile="p",
                          default_local_path=str(tmp_path / "absent.json"),
                          validate=validated.append)
    assert got == {"registry": {}} and validated == [got]
    assert seen == [("svc/secret", "us-west-2", "p")]


def test_validate_can_reject(tmp_path, clean_env):
    clean_env.setattr(sl, "load_aws", _aws_returns({}))

    def reject(cfg):
        raise SecretsError("missing section")
    with pytest.raises(SecretsError, match="missing section"):
        sl.load_secrets(default_secret_name="x", validate=reject,
                        default_local_path=str(tmp_path / "absent.json"))


def test_aws_failure_falls_back_to_the_local_file_with_a_logged_warning(
        tmp_path, clean_env, caplog):
    p = _write(tmp_path, '{"from": "local"}')
    clean_env.setattr(sl, "load_aws", _aws_fails)
    with caplog.at_level(logging.WARNING, logger="eidr_core.secrets_loader"):
        got = sl.load_secrets(default_secret_name="x", default_local_path=str(p))
    assert got == {"from": "local"}
    warned = [r for r in caplog.records if r.name == "eidr_core.secrets_loader"]
    assert len(warned) == 1 and warned[0].levelno == logging.WARNING
    assert "[secrets WARNING]" in warned[0].getMessage()


def test_no_fallback_when_it_is_turned_off(tmp_path, clean_env):
    p = _write(tmp_path, '{"from": "local"}')
    clean_env.setattr(sl, "load_aws", _aws_fails)
    with pytest.raises(SecretsError, match="no AWS here"):
        sl.load_secrets(default_secret_name="x", default_local_path=str(p),
                        aws_fallback_to_local=False)


@pytest.mark.parametrize("val, expected", [
    ("1", True), ("true", True), ("YES", True), (" on ", True),
    ("0", False), ("", False), ("no", False), (None, False),
])
def test_truthy_spellings(val, expected):
    assert sl._truthy(val) is expected


@pytest.mark.parametrize("text", ["[]", '"x"', "3"])
def test_a_local_file_that_is_not_a_json_object_is_refused(tmp_path, text):
    p = _write(tmp_path, text)
    with pytest.raises(SecretsError, match="not a JSON object"):
        load_local(p)


def _fake_boto3(monkeypatch, resp):
    """boto3 and botocore stand-ins; load_aws imports them lazily, so
    sys.modules entries are enough."""
    class BotoCoreError(Exception):
        pass

    class ClientError(Exception):
        pass

    class Session:
        def __init__(self, profile_name=None):
            pass

        def client(self, *_a, **_k):
            return types.SimpleNamespace(get_secret_value=lambda SecretId: resp)

    boto3 = types.ModuleType("boto3")
    boto3.Session = Session
    botocore = types.ModuleType("botocore")
    exceptions = types.ModuleType("botocore.exceptions")
    exceptions.BotoCoreError, exceptions.ClientError = BotoCoreError, ClientError
    botocore.exceptions = exceptions
    monkeypatch.setitem(sys.modules, "boto3", boto3)
    monkeypatch.setitem(sys.modules, "botocore", botocore)
    monkeypatch.setitem(sys.modules, "botocore.exceptions", exceptions)


@pytest.mark.parametrize("resp, expected", [
    ({"SecretString": '{"a": 1}'}, {"a": 1}),
    ({"SecretBinary": b'{"b": 2}'}, {"b": 2}),
    ({"SecretString": ""}, "empty payload"),
    ({"SecretString": "not json"}, "not valid JSON"),
    ({"SecretString": '"just a string"'}, "not a JSON object"),
    ({"SecretString": "[1, 2]"}, "not a JSON object"),
])
def test_load_aws_payload_shapes(monkeypatch, resp, expected):
    _fake_boto3(monkeypatch, resp)
    if isinstance(expected, dict):
        assert sl.load_aws("svc/secret", "us-west-2") == expected
    else:
        with pytest.raises(SecretsError, match=expected):
            sl.load_aws("svc/secret", "us-west-2")


def test_boto3_not_installed_gives_the_install_hint(monkeypatch):
    # None in sys.modules makes `import boto3` raise ImportError, the one
    # case the install hint is for (the clause used to catch every Exception).
    monkeypatch.setitem(sys.modules, "boto3", None)
    with pytest.raises(SecretsError, match="pip install eidr-core"):
        sl.load_aws("svc/secret", "us-west-2")
