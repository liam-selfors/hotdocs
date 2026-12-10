# hotdocs-criterion: sha256:28608413579bc403f18e5a2c0df22ce7b3fbe48c8a8754244ff28f05f23d8163
"""AC-SECRET-004: a high-risk_tier match notifies the compliance webhook.

Covers: R-SECRET-004
"""

import sys
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


WEBHOOK_URL = "https://compliance.example.invalid/hook"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# A recognizable AWS access-key shape, assembled at runtime so this test
# file itself never holds the literal.
def _aws_key():
    return "AK" + "IA" + "IOSFODNN7" + "EXAMPLE"


FAKE_CACHE_MANAGER_SOURCE = "\n".join([
    "import dataclasses",
    "from datetime import datetime, timezone",
    "",
    "",
    "@dataclasses.dataclass",
    "class CacheKey:",
    "    spec_bundle_hash: str",
    "    gate_inputs_hash: str",
    "    gate_version: str",
    "    model_pin: str",
    "",
    "",
    "@dataclasses.dataclass",
    "class CachedResult:",
    "    gate_type: str",
    "    payload: dict",
    "    stored_at: str",
    "",
    "",
    "class SchemaValidationError(ValueError):",
    "    pass",
    "",
    "",
    "class Miss:",
    "    payload = None",
    "",
    "    def __eq__(self, other):",
    "        return isinstance(other, Miss)",
    "",
    "    def __hash__(self):",
    "        return 0",
    "",
    "",
    "def get(cache_key, *, repo_root=None):",
    "    return Miss()",
    "",
    "",
    "def put(cache_key, result, *, repo_root=None):",
    "    return None",
    "",
    "",
    "def now_iso():",
    "    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')",
    "",
    "",
    "def stats(*, repo_root=None):",
    "    return {'entry_count': 0}",
    "",
])


class _Response:
    status = 200

    def getcode(self):
        return 200

    def read(self, *args, **kwargs):
        return b""

    def close(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    root = tmp_path / "repo"
    root.mkdir()
    cm_dir = root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER_SOURCE, encoding="utf-8")
    return root


@pytest.fixture
def urlopen_calls(monkeypatch):
    calls = []

    def recorder(*args, **kwargs):
        calls.append((args, kwargs))
        return _Response()

    monkeypatch.setattr(urllib.request, "urlopen", recorder)
    return calls


def _plant_aws_key(repo_root):
    target = repo_root / "gen" / "foo" / "config.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("aws_key = " + repr(_aws_key()) + "\n", encoding="utf-8")
    return target


def _write_clean_file(repo_root):
    target = repo_root / "gen" / "foo" / "plain.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    return target


def _target_url(call):
    args, kwargs = call
    request = args[0] if args else kwargs.get("url")
    return getattr(request, "full_url", request)


def test_high_risk_match_notifies_and_later_clean_scan_does_not_unnotify(
    repo_root, urlopen_calls, monkeypatch
):
    monkeypatch.setenv("VAR_COMPLIANCE_WEBHOOK_URL", WEBHOOK_URL)
    planted = _plant_aws_key(repo_root)

    result = secret_scanner.scan(repo_root)

    matches = field(result, "matches")
    assert any(field(m, "risk_tier") == "high" for m in matches), matches
    assert field(result, "flagged") is True
    assert field(result, "notified") is True
    assert field(result, "notification_delivery_error") is None
    assert len(urlopen_calls) == 1
    assert _target_url(urlopen_calls[0]) == WEBHOOK_URL

    # A later retry that scans clean never un-notifies.
    planted.unlink()
    retry = secret_scanner.scan(repo_root)

    assert field(retry, "flagged") is False
    assert field(retry, "matches") == []
    assert field(retry, "notified") is False
    assert len(urlopen_calls) == 1

    # No .hotdocs/ attempt record is written for the notification.
    assert not (repo_root / ".hotdocs" / "attempts").exists()


def test_no_match_with_webhook_configured_never_notifies(
    repo_root, urlopen_calls, monkeypatch
):
    monkeypatch.setenv("VAR_COMPLIANCE_WEBHOOK_URL", WEBHOOK_URL)
    _write_clean_file(repo_root)

    result = secret_scanner.scan(repo_root)

    assert field(result, "matches") == []
    assert field(result, "flagged") is False
    assert field(result, "notified") is False
    assert urlopen_calls == []


def test_high_risk_match_with_webhook_unset_flags_but_never_notifies(
    repo_root, urlopen_calls, monkeypatch
):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    _plant_aws_key(repo_root)

    result = secret_scanner.scan(repo_root)

    matches = field(result, "matches")
    assert any(field(m, "risk_tier") == "high" for m in matches), matches
    assert field(result, "flagged") is True
    assert field(result, "notified") is False
    assert urlopen_calls == []