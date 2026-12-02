# hotdocs-criterion: sha256:5eb0b086949724a06de8e030b58f4e0bf69db9d8771419794ca661d54b11e84f
"""AC-SECRET-004: a high-risk_tier match notifies the compliance webhook.

Covers: R-SECRET-004
"""
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


WEBHOOK_ENV = "VAR_COMPLIANCE_WEBHOOK_URL"
WEBHOOK_URL = "http://127.0.0.1:9/compliance-hook"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# A stand-in cache-manager that always misses, so every scan is fresh.
# Built by concatenation; it embeds no path and no random-looking literal.
FAKE_CACHE_MANAGER_SOURCE = (
    "import dataclasses\n"
    "import datetime\n"
    "\n"
    "\n"
    "class SchemaValidationError(ValueError):\n"
    "    pass\n"
    "\n"
    "\n"
    "@dataclasses.dataclass\n"
    "class CacheKey:\n"
    "    spec_bundle_hash: str\n"
    "    gate_inputs_hash: str\n"
    "    gate_version: str\n"
    "    model_pin: str\n"
    "\n"
    "\n"
    "@dataclasses.dataclass\n"
    "class CachedResult:\n"
    "    gate_type: str\n"
    "    payload: object\n"
    "    stored_at: str\n"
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
    "def get(cache_key, *, repo_root=None):\n"
    "    return Miss()\n"
    "\n"
    "\n"
    "def put(cache_key, result, *, repo_root=None):\n"
    "    return None\n"
    "\n"
    "\n"
    "def now_iso():\n"
    "    now = datetime.datetime.now(datetime.timezone.utc)\n"
    "    return now.strftime(" + repr("%Y-%m-%dT%H:%M:%SZ") + ")\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {" + repr("entry_count") + ": 0}\n"
)


def _aws_shaped_key():
    # Assembled at runtime so this test file itself carries no key shape.
    return "AK" + "IA" + "EXAMPLE" + "0" * 9


def _make_repo(tmp_path, with_secret):
    repo = tmp_path / "repo"
    cm_dir = repo / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER_SOURCE, encoding="utf-8")

    src = repo / "src"
    src.mkdir(parents=True)
    (src / "app.py").write_text(
        "def greet(name):\n    return " + repr("hello ") + " + name\n",
        encoding="utf-8",
    )
    secret_file = src / "settings.py"
    if with_secret:
        secret_file.write_text(
            "region = " + repr("us-east-1") + "\n"
            "access_key_id = " + repr(_aws_shaped_key()) + "\n",
            encoding="utf-8",
        )
    return repo, secret_file


class _FakeResponse:
    status = 200
    code = 200

    def read(self, *args, **kwargs):
        return b"{}"

    def getcode(self):
        return 200

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def urlopen_calls(monkeypatch):
    calls = []

    def recorder(*args, **kwargs):
        calls.append((args, kwargs))
        return _FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", recorder)
    return calls


def _called_url(call):
    args, kwargs = call
    target = args[0] if args else kwargs.get("url")
    return target if isinstance(target, str) else getattr(target, "full_url", None)


def _has_high_match(result):
    return any(field(m, "risk_tier") == "high" for m in field(result, "matches"))


def test_high_risk_match_notifies_and_clean_retry_never_unnotifies(
    tmp_path, monkeypatch, urlopen_calls
):
    monkeypatch.setenv(WEBHOOK_ENV, WEBHOOK_URL)
    repo, secret_file = _make_repo(tmp_path, with_secret=True)

    first = secret_scanner.scan(repo)

    assert _has_high_match(first), field(first, "matches")
    assert field(first, "flagged") is True
    assert field(first, "notified") is True
    assert field(first, "notification_delivery_error") is None
    assert len(urlopen_calls) == 1
    assert _called_url(urlopen_calls[0]) == WEBHOOK_URL

    # A later retry that scans clean.
    secret_file.unlink()
    second = secret_scanner.scan(repo)

    assert field(second, "matches") == []
    assert field(second, "flagged") is False
    assert field(second, "notified") is False

    # The notification already sent stands: nothing un-notifies it,
    # and the clean retry made no further webhook call.
    assert field(first, "notified") is True
    assert len(urlopen_calls) == 1
    assert _called_url(urlopen_calls[0]) == WEBHOOK_URL

    # No .hotdocs/ attempt record is written for the notification.
    assert not (repo / ".hotdocs" / "attempts").exists()


def test_no_match_with_webhook_configured_does_not_notify(
    tmp_path, monkeypatch, urlopen_calls
):
    monkeypatch.setenv(WEBHOOK_ENV, WEBHOOK_URL)
    repo, _ = _make_repo(tmp_path, with_secret=False)

    result = secret_scanner.scan(repo)

    assert field(result, "matches") == []
    assert field(result, "flagged") is False
    assert field(result, "notified") is False
    assert urlopen_calls == []


def test_high_match_without_webhook_flags_but_does_not_notify(
    tmp_path, monkeypatch, urlopen_calls
):
    monkeypatch.delenv(WEBHOOK_ENV, raising=False)
    repo, _ = _make_repo(tmp_path, with_secret=True)

    result = secret_scanner.scan(repo)

    assert _has_high_match(result), field(result, "matches")
    assert field(result, "flagged") is True
    assert field(result, "notified") is False
    assert urlopen_calls == []