# hotdocs-criterion: sha256:a9b91061d9877e325e347de7f86917c13a194760afdffaeb3320a1fc315a2ba3
import email.message
import socket
import urllib.error
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


WEBHOOK_URL = "http://127.0.0.1:9/compliance-hook"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# A fake cache-manager that always misses, so every scan is fresh.
# Its signatures and return shapes follow cache-manager's documented interface.
CACHE_MANAGER_SRC = (
    "import dataclasses\n"
    "from datetime import datetime, timezone\n"
    "\n"
    "\n"
    "class SchemaValidationError(ValueError):\n"
    "    pass\n"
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
    "    payload: dict\n"
    "    stored_at: str\n"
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
    "    return " + repr({"entry_count": 0}) + "\n"
    "\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def _planted_aws_key():
    # Built from parts so this test file itself holds no detectable key.
    return "AKIA" + "QWERTYUIOP" + "ASDFGH"


def _make_repo(root: Path) -> Path:
    cm_dir = root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(CACHE_MANAGER_SRC, encoding="utf-8")

    target = root / "gen" / "foo"
    target.mkdir(parents=True)
    (target / "config.py").write_text(
        "access_id = " + repr(_planted_aws_key()) + "\n", encoding="utf-8"
    )
    return root


class _OkResponse:
    status = 200

    def read(self, *args, **kwargs):
        return b""

    def getcode(self):
        return 200

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _http_error(code):
    return urllib.error.HTTPError(
        WEBHOOK_URL, code, "error " + str(code), email.message.Message(), None
    )


def _raise_url_error():
    raise urllib.error.URLError("connection refused")


def _raise_401():
    raise _http_error(401)


def _raise_timeout():
    raise socket.timeout("timed out")


def _raise_500():
    raise _http_error(500)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = _make_repo(tmp_path / "repo")
    monkeypatch.setenv("VAR_COMPLIANCE_WEBHOOK_URL", WEBHOOK_URL)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    return root


def _baseline(repo, monkeypatch):
    calls = []

    def ok_urlopen(*args, **kwargs):
        calls.append(1)
        return _OkResponse()

    monkeypatch.setattr(urllib.request, "urlopen", ok_urlopen)
    result = secret_scanner.scan(repo)
    return result


@pytest.mark.parametrize(
    "raiser, expected_category",
    [
        (_raise_url_error, "network"),
        (_raise_401, "auth"),
        (_raise_timeout, "timeout"),
        (_raise_500, "network"),
    ],
    ids=["network-error", "http-401", "socket-timeout", "http-500"],
)
def test_webhook_failure_is_recorded_not_raised(repo, monkeypatch, raiser, expected_category):
    baseline = _baseline(repo, monkeypatch)
    baseline_matches = field(baseline, "matches")
    assert any(field(m, "risk_tier") == "high" for m in baseline_matches), baseline_matches
    assert field(baseline, "flagged") is True
    assert field(baseline, "notified") is True
    assert field(baseline, "notification_delivery_error") is None

    calls = []

    def failing_urlopen(*args, **kwargs):
        calls.append(1)
        raiser()

    monkeypatch.setattr(urllib.request, "urlopen", failing_urlopen)

    result = secret_scanner.scan(repo)

    # The webhook call is attempted at most once, and it was due here.
    assert len(calls) == 1

    assert field(result, "notified") is True

    err = field(result, "notification_delivery_error")
    assert err is not None
    assert field(err, "category") == expected_category
    assert isinstance(field(err, "message"), str)

    # flagged is unaffected by the delivery failure.
    matches = field(result, "matches")
    assert field(result, "flagged") is True
    assert field(result, "flagged") == field(baseline, "flagged")
    assert field(result, "flagged") == bool(matches)
    assert matches == baseline_matches
    assert any(field(m, "risk_tier") == "high" for m in matches)