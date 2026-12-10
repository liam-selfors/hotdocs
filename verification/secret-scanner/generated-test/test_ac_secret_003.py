# hotdocs-criterion: sha256:f04705730b7dcf24ac0bd71cf2e3156669019f6a142b91ae1b8228b887c84a56
"""AC-SECRET-003: a full scan with zero matches returns a complete,
clean SecretScanResult (flagged false, matches []), and its to_dict()
holds both."""

import os
from pathlib import Path

import pytest

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_CACHE_MANAGER_SOURCE = (
    "import os\n"
    "from dataclasses import dataclass, field\n"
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
    "        return hash(" + repr("Miss") + ")\n"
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
    "    payload: dict\n"
    "    stored_at: str\n"
    "\n"
    "\n"
    "def _log(line):\n"
    "    path = os.environ.get(" + repr("AC_SECRET_003_CACHE_LOG") + ")\n"
    "    if path:\n"
    "        with open(path, " + repr("a") + ") as fh:\n"
    "            fh.write(line + " + repr("\n") + ")\n"
    "\n"
    "\n"
    "def get(cache_key, *, repo_root=None):\n"
    "    _log(" + repr("get") + ")\n"
    "    return Miss()\n"
    "\n"
    "\n"
    "def put(cache_key, result, *, repo_root=None):\n"
    "    _log(" + repr("put") + ")\n"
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


@pytest.fixture
def clean_repo(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # A plain, secret-free source file to scan.
    (repo_root / "README.md").write_text(
        "# Clean project\n\nNothing secret lives here.\n", encoding="utf-8"
    )
    src = repo_root / "src"
    src.mkdir()
    (src / "app.py").write_text(
        "def greet(name):\n    return 'hello ' + name\n", encoding="utf-8"
    )

    # Fake cache-manager, flat-module shape, always a miss, so the scan is fresh.
    cm_dir = repo_root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER_SOURCE, encoding="utf-8")

    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    monkeypatch.setenv("AC_SECRET_003_CACHE_LOG", str(log_dir / "cache.log"))

    # No compliance webhook configured; and no network call may be made.
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    import urllib.request

    def _no_network(*args, **kwargs):
        raise AssertionError("no webhook call is expected for a clean scan")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)

    return repo_root


def test_clean_full_scan_returns_complete_unflagged_result(clean_repo):
    result = secret_scanner.scan(clean_repo)

    # A complete SecretScanResult object, never None, empty, or a dict.
    assert result is not None
    assert not isinstance(result, dict)

    assert field(result, "flagged") is False
    assert field(result, "matches") == []

    as_dict = result.to_dict()
    assert isinstance(as_dict, dict)
    assert "flagged" in as_dict
    assert "matches" in as_dict
    assert as_dict["flagged"] is False
    assert as_dict["matches"] == []