"""Portfolio secrets loader (register Phase 3 item 7; OVERLAPS row 12).

One implementation of the local-file / AWS-Secrets-Manager loading skeleton
that eidr-dq, XML_to_JSON, and eidr-wikidata each carried a variant of.
Extraction unified the BEST behavior from each variant:

* AWS → local fallback with a VISIBLE warning (from eidr-dq's 2026-07
  fix: a production AWS misconfiguration must never be silently masked,
  but must also not be fatal when a valid local file exists). Since the
  2026-12 code review it goes through ``logging`` (logger
  ``eidr_core.secrets_loader``), not ``print``: with no logging configured
  the same ``[secrets WARNING]`` line still reaches stderr through
  logging's last-resort handler, and a program that configures logging
  gets it in its log;
* trailing-comma tolerance in the local file (from eidr-wikidata's
  2026-07-14 fix: the file is hand-edited and a trailing comma broke every
  pipeline command). The repair runs only after a first parse fails, and
  since 2026-10-02 it skips string values: the original regex also rewrote
  `,}` / `,]` INSIDE strings, so a password containing them was silently
  altered. A UTF-8 byte-order mark (Windows Notepad) is tolerated too;
* broad truthiness for the local-mode flag (1/true/yes/on).

What deliberately stays OUT (per-program decisions, LOCAL tier):
* schema validation of the loaded dict — pass a ``validate`` callable;
* section normalization (e.g. eidr-wikidata's legacy-registry flattening);
* the env-var names themselves — each consumer passes its historical names
  so operator environments keep working unchanged.

Consumers of ``load_secrets`` (each a thin wrapper passing its env names +
validator):
  eidr-dq        src/dq/secrets_loader.py
  XML_to_JSON    secrets_loader.py
  eidr-wikidata  src/eidr_wikidata/secrets.py
  BMRtoAltID     bmr_altid/secrets.py
  eidr-imdb      src/eidr_imdb/secrets.py (and load_local in db.py)
Importers of ``load_local`` alone (a local file, never AWS): BMR-Review
(resubmit_unresolved.py, validate_returned_ids.py), LanguageTool
(src/language_tool/cli.py), ShortDOI (shortdoi.py), python-tools
(probes/registry_probe.py).
(Consumer list refreshed by the dictionary audit 2026-10-02; 0.68.0.)
EIDR MCP's copy is NOT ported (standing decision: MCP is only touched when
it independently needs a major update; its loader is noted in OVERLAPS).

boto3 is imported lazily — consumers that only ever load locally don't
need it installed (pyproject extra: ``eidr-core[aws]``).
"""
from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, overload

# The public surface, as DICTIONARY.md documents it (2026-10-02).
# Star-imports (BMR-Review's shims use them) now take only these names,
# not the stdlib and third-party modules this file imports.
__all__ = [
    "load_aws",
    "load_local",
    "load_secrets",
    "SecretsError",
]

log = logging.getLogger(__name__)


class SecretsError(RuntimeError):
    pass


def _truthy(val: str | None) -> bool:
    return str(val or "").strip().lower() in ("1", "true", "yes", "on")


# Overloaded so a non-None default yields a non-Optional return — callers
# passing a literal default (default_local_path, default_region, ...) hand
# the result straight to Path()/load_aws(), which reject None.
@overload
def _first_env(names: Sequence[str], default: str) -> str: ...
@overload
def _first_env(names: Sequence[str], default: str | None = None) -> str | None: ...
def _first_env(names: Sequence[str], default: str | None = None) -> str | None:
    for n in names:
        v = os.getenv(n)
        if v:
            return v
    return default


def _strip_trailing_commas(text: str) -> str:
    """Drop a comma that is followed (past whitespace) by ``}`` or ``]``.

    A tiny scanner rather than a regex so that string values are never
    touched: ``{"pw": "a,}"}`` keeps its password. Escapes inside strings are
    honoured, so ``"\\"`` and ``"\""`` do not end a string early.
    """
    out: list[str] = []
    in_str = escaped = False
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
            out.append(ch)
        elif ch == ",":
            j = i + 1
            while j < n and text[j] in " \t\r\n":
                j += 1
            if j >= n or text[j] not in "}]":
                out.append(ch)
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def load_local(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Load a local secrets JSON file, tolerating trailing commas and a BOM.
    The top level must be a JSON object, else SecretsError."""
    p = Path(path)
    if not p.exists():
        raise SecretsError(f"Secrets file not found: {p.resolve()}")
    # utf-8-sig: a file saved with a byte-order mark (Windows Notepad) is
    # otherwise rejected as "Unexpected UTF-8 BOM"; eidr-imdb and LanguageCode
    # kept local copies of this loader for that one reason.
    raw = p.read_text(encoding="utf-8-sig")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        try:
            data = json.loads(_strip_trailing_commas(raw))
        except json.JSONDecodeError as exc:
            raise SecretsError(
                f"Secrets file is not valid JSON: {p}: {exc}") from exc
    # Every consumer reads sections out of a mapping. A file saved as `[]` or
    # `""` would otherwise pass here and fail in the consumer as an
    # AttributeError that names no file.
    if not isinstance(data, dict):
        raise SecretsError(f"Secrets file is not a JSON object: {p}")
    return data


def load_aws(secret_name: str, region: str,
             profile: str | None = None) -> dict[str, Any]:
    """Fetch and parse a secret from AWS Secrets Manager. The payload must be
    a JSON object, else SecretsError."""
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError as exc:
        # Only "not installed" earns the install hint. A boto3 that is present
        # but broken raises something else, which propagates as itself rather
        # than sending the operator to reinstall a package they already have.
        raise SecretsError(
            "boto3 is required to load secrets from AWS "
            "(pip install eidr-core[aws]).") from exc
    try:
        session = (boto3.Session(profile_name=profile) if profile
                   else boto3.Session())
        client = session.client("secretsmanager", region_name=region)
        resp = client.get_secret_value(SecretId=secret_name)
        raw = resp.get("SecretString")
        if not raw and "SecretBinary" in resp:
            raw = resp["SecretBinary"].decode("utf-8")
        if not raw:
            raise SecretsError("AWS secret returned empty payload.")
        data = json.loads(raw)
        # Same rule as load_local: a secret stored as a plain string or a
        # list is refused here, naming the secret. SecretsError is not caught
        # by the clauses below, so it passes through unchanged.
        if not isinstance(data, dict):
            raise SecretsError(f"AWS secret {secret_name!r} is not a JSON object")
        return data
    except (BotoCoreError, ClientError) as exc:
        raise SecretsError(f"AWS Secrets Manager error: {exc}") from exc
    except json.JSONDecodeError as exc:
        # A payload that is not JSON is a secrets failure like any other;
        # direct callers expect SecretsError, not a parser exception.
        raise SecretsError(f"AWS secret {secret_name!r} is not valid JSON: {exc}") from exc


def load_secrets(
    path: str | os.PathLike[str] | None = None,
    *,
    default_secret_name: str,
    secret_name_envs: Sequence[str] = ("AWS_SECRET_ID",),
    region_envs: Sequence[str] = ("AWS_REGION",),
    default_region: str = "us-west-2",
    profile_envs: Sequence[str] = ("AWS_PROFILE",),
    default_profile: str | None = None,
    local_flag_envs: Sequence[str] = ("USE_LOCAL_SECRETS",),
    local_path_envs: Sequence[str] = ("SECRETS_PATH",),
    default_local_path: str = ".secrets.json",
    aws_fallback_to_local: bool = True,
    validate: Callable[[dict[str, Any]], Any] | None = None,
) -> dict[str, Any]:
    """Load secrets with the portfolio resolution order:

    1. explicit ``path`` argument (local file);
    2. local file when any of ``local_flag_envs`` is truthy
       (path from the first set env in ``local_path_envs``, else
       ``default_local_path``);
    3. AWS Secrets Manager (name from ``secret_name_envs`` /
       ``default_secret_name``); on ANY AWS failure, fall back to the
       local file if it exists (``aws_fallback_to_local``) with a visible
       warning, logged at WARNING on ``eidr_core.secrets_loader`` (on
       stderr when the program configures no logging) — otherwise raise.

    Either loader raises SecretsError for a payload that is not a JSON
    object, naming the file or the secret.

    ``validate`` (if given) is called with the loaded dict before return
    and may mutate it (e.g. to inject defaults); raise SecretsError (or
    anything) from it to reject.
    """
    local_path = _first_env(local_path_envs, default_local_path)
    if path is not None:
        cfg = load_local(path)
    elif any(_truthy(os.getenv(e)) for e in local_flag_envs):
        if not Path(local_path).exists():
            raise SecretsError(
                f"{'/'.join(local_flag_envs)} is set but secrets file "
                f"not found: {local_path}")
        cfg = load_local(local_path)
    else:
        try:
            cfg = load_aws(
                _first_env(secret_name_envs, default_secret_name),
                _first_env(region_envs, default_region),
                _first_env(profile_envs, default_profile))
        except Exception as aws_err:
            if aws_fallback_to_local and Path(local_path).exists():
                # Through logging, not print: a program with no logging
                # configured still sees this exact line on stderr (logging's
                # last-resort handler prints WARNING and above), and one that
                # configures logging gets it in its log instead of in a
                # stream it may redirect. Same text as the old print.
                log.warning("[secrets WARNING] AWS secrets unavailable (%s); "
                            "falling back to local secrets file: %s",
                            aws_err, local_path)
                cfg = load_local(local_path)
            else:
                # The hint names only env vars the caller actually has.
                # Indexing [0] unconditionally turned this SecretsError into
                # an IndexError for a caller that passes an empty sequence
                # (dictionary audit 2026-10-02; 0.68.0).
                hint = []
                if local_flag_envs:
                    hint.append(f"{local_flag_envs[0]}=1")
                if local_path_envs:
                    hint.append(f"a valid {local_path_envs[0]}")
                todo = (f"Set {' with '.join(hint)}, or fix" if hint
                        else "Fix")
                raise SecretsError(
                    f"AWS secrets unavailable ({aws_err}) and no local "
                    f"secrets file found at {local_path}. {todo} the AWS "
                    f"configuration.") from aws_err

    if validate is not None:
        validate(cfg)
    return cfg
