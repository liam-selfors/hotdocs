# hotdocs-criterion: sha256:59f7892be86080efea46e6df96f3ddf4c06c93f36d2a75e893882b14aad67000
import email.message
import socket
import urllib.error
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


WEBHOOK_URL = "http://127.0.0.1:9/compliance-hook"


FAKE_CACHE_MANAGER_SOURCE = (
    "from dataclasses import dataclass\n"
    "from datetime import datetime, timezone\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class CacheKey:\n"
    "    spec_bundle_hash: object\n"
    "    gate_inputs_hash: object\n"
    "    gate_version: object\n"
    "    model_pin: object\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class CachedResult:\n"
    "    gate_type: object\n"
    "    payload: object\n"
    "    stored_at: object\n"
    "\n"
    "\n"
    "class Miss:\n"
    "    def __eq__(self, other):\n"
    "        return isinstance(other, Miss)\n"
    "\n"
    "    def __hash__(self):\n"
    "        return 0\n"
    "\n"
    "\n"
    "class SchemaValidationError(ValueError):\n"
    "    pass\n"
    "\n"
    "\n"
    "def get(cache_key, *, repo_root=None):\n"
    "    return Miss()\n"
    "\n"
    "\n"
    "def put(cache_key, result, *, repo_root=None):\n"
    "    return None\n"
    "\n"
    "\n"
    "def now_iso():\n"
    "    return datetime.now(timezone.utc).strftime(" + repr("%Y-%m-%dT%H:%M:%SZ") + ")\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {" + repr("entry_count") + ": 0}\n"
)


def _planted_key():
    # Built at run time so this test file itself never holds the literal.
    return "AK" + "IA" + "IOSF" + "ODNN" + "7EXA" + "MPLE"


def _build_repo(root: Path) -> Path:
    cm_dir = root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER_SOURCE, encoding="utf-8")

    src_dir = root / "gen" / "foo"
    src_dir.mkdir(parents=True)
    (src_dir / "config.py").write_text(
        "aws_access_key_id = " + repr(_planted_key()) + "\n",
        encoding="utf-8",
    )
    return root


class _OkResponse:
    status = 200

    def read(self, *args, **kwargs):
        return b""

    def getcode(self):
        return 200

    def close(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _http_error(code):
    return urllib.error.HTTPError(
        WEBHOOK_URL, code, "error " + str(code), email.message.Message(), None
    )


def _raise_network():
    raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))


def _raise_401():
    raise _http_error(401)


def _raise_timeout():
    raise socket.timeout("timed out")


def _raise_500():
    raise _http_error(500)


def _run_scan(repo_root, monkeypatch, behavior):
    calls = []

    def fake_urlopen(*args, **kwargs):
        calls.append((args, kwargs))
        if behavior is None:
            return _OkResponse()
        behavior()

    monkeypatch.setenv("VAR_COMPLIANCE_WEBHOOK_URL", WEBHOOK_URL)
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    result = secret_scanner.scan(repo_root)
    return result, calls


@pytest.mark.parametrize(
    "behavior, expected_category",
    [
        (_raise_network, "network"),
        (_raise_401, "auth"),
        (_raise_timeout, "timeout"),
        (_raise_500, "network"),
    ],
    ids=["network-error", "http-401", "socket-timeout", "http-500"],
)
def test_webhook_failure_is_recorded_not_raised(tmp_path, monkeypatch, behavior, expected_category):
    # Baseline: same repo, webhook succeeds.
    ok_root = _build_repo(tmp_path / "ok")
    ok_result, ok_calls = _run_scan(ok_root, monkeypatch, None)

    ok_matches = field(ok_result, "matches")
    assert any(field(m, "risk_tier") == "high" for m in ok_matches), ok_matches
    assert field(ok_result, "notified") is True
    assert field(ok_result, "notification_delivery_error") is None
    assert len(ok_calls) == 1

    # Failing webhook: the scan must still complete without raising.
    fail_root = _build_repo(tmp_path / "fail")
    result, calls = _run_scan(fail_root, monkeypatch, behavior)

    matches = field(result, "matches")
    assert any(field(m, "risk_tier") == "high" for m in matches), matches

    # Attempted exactly once.
    assert len(calls) == 1

    # notified is true: a notification was due.
    assert field(result, "notified") is True

    # notification_delivery_error populated with the right category.
    err = field(result, "notification_delivery_error")
    assert err is not None
    assert field(err, "category") == expected_category
    assert isinstance(field(err, "message"), str)

    as_dict = result.to_dict()
    assert as_dict["notified"] is True
    assert as_dict["notification_delivery_error"]["category"] == expected_category

    # flagged unaffected by the failure.
    assert field(result, "flagged") is (len(matches) > 0)
    assert field(result, "flagged") is True
    assert field(result, "flagged") == field(ok_result, "flagged")
    assert as_dict["flagged"] is True