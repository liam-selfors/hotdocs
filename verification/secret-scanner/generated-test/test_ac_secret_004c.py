# hotdocs-criterion: sha256:3fd836fc304bb95be121cf7270aa3fa2e7bab66d6835e9ef56076a93ba022b93
"""AC-SECRET-004c: a clean scan with no match at all leaves notified false.

Covers: R-SECRET-004
"""

import json
import urllib.request

import pytest

import secret_scanner


WEBHOOK_URL = "https://example.invalid/compliance-hook"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_CACHE_MANAGER_SOURCE = (
    "from dataclasses import dataclass\n"
    "from datetime import datetime, timezone\n"
    "from typing import Any\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class CacheKey:\n"
    "    spec_bundle_hash: str\n"
    "    gate_inputs_hash: str\n"
    "    gate_version: str\n"
    "    model_pin: str\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class CachedResult:\n"
    "    gate_type: str\n"
    "    payload: Any\n"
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
    "    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("
    + repr("+00:00")
    + ", "
    + repr("Z")
    + ")\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return dict(entry_count=0)\n"
)


@pytest.fixture
def clean_repo(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # A fake cache-manager that always misses, so the scan runs fresh.
    cm_dir = repo_root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER_SOURCE, encoding="utf-8")

    # Ordinary content with nothing secret-shaped in it.
    (repo_root / "README.md").write_text(
        "# Example\n\nA plain project with nothing sensitive in it.\n", encoding="utf-8"
    )
    src = repo_root / "src"
    src.mkdir()
    (src / "app.py").write_text(
        "def greet(name):\n    return 'hello ' + name\n", encoding="utf-8"
    )

    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    # Configure the webhook so notified being false is about the absence
    # of any match, not about a missing webhook URL.
    monkeypatch.setenv("VAR_COMPLIANCE_WEBHOOK_URL", WEBHOOK_URL)

    calls = []

    def fake_urlopen(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("webhook must not be called for a clean scan")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return repo_root, calls


def test_clean_scan_library_not_notified(clean_repo):
    repo_root, calls = clean_repo

    result = secret_scanner.scan(repo_root)

    assert list(field(result, "matches")) == []
    assert field(result, "flagged") is False
    assert field(result, "notified") is False
    assert field(result, "notification_delivery_error") is None
    assert calls == []

    as_dict = result.to_dict()
    assert as_dict["notified"] is False


def test_clean_scan_cli_json_not_notified(clean_repo, capsys):
    repo_root, calls = clean_repo

    code = secret_scanner.main(["--repo-root", str(repo_root), "--format=json"])
    out = capsys.readouterr().out

    assert code == 0
    doc = json.loads(out)
    assert doc["matches"] == []
    assert doc["flagged"] is False
    assert doc["notified"] is False
    assert doc["notification_delivery_error"] is None
    assert calls == []