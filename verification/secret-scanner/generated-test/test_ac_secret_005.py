# hotdocs-criterion: sha256:96a4c1e9f87d410f979d913f2950b03bae7d9bdd27b6b79ac05d5d1590ceff61
import json
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_CACHE_MANAGER_SOURCE = (
    "import dataclasses\n"
    "import json\n"
    "import os\n"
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
    "def _f(value, name):\n"
    "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
    "\n"
    "\n"
    "def _key_dict(key):\n"
    "    names = ['spec_bundle_hash', 'gate_inputs_hash', 'gate_version', 'model_pin']\n"
    "    out = dict()\n"
    "    for n in names:\n"
    "        out[n] = _f(key, n)\n"
    "    return out\n"
    "\n"
    "\n"
    "def _log(call, key):\n"
    "    path = os.environ.get('AC005_CM_LOG')\n"
    "    if path:\n"
    "        with open(path, 'a', encoding='utf-8') as fh:\n"
    "            fh.write(json.dumps(dict(call=call, key=_key_dict(key))) + '\\n')\n"
    "\n"
    "\n"
    "def get(cache_key, *, repo_root=None):\n"
    "    _log('get', cache_key)\n"
    "    if os.environ.get('AC005_CM_MODE') == 'hit':\n"
    "        expected = json.loads(os.environ.get('AC005_CM_EXPECTED_KEY', 'null'))\n"
    "        if _key_dict(cache_key) == expected:\n"
    "            payload = json.loads(os.environ['AC005_CM_PAYLOAD'])\n"
    "            return CachedResult(\n"
    "                gate_type='secret_scanner',\n"
    "                payload=payload,\n"
    "                stored_at='2026-01-01T00:00:00Z',\n"
    "            )\n"
    "    return Miss()\n"
    "\n"
    "\n"
    "def put(cache_key, result, *, repo_root=None):\n"
    "    _log('put', cache_key)\n"
    "    return None\n"
    "\n"
    "\n"
    "def now_iso():\n"
    "    return '2026-01-01T00:00:00Z'\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return dict(entry_count=0)\n"
)


def read_log(log_path):
    if not log_path.exists():
        return []
    lines = log_path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def test_cache_hit_returns_cached_result_without_put(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    log_path = outside / "cm_log.jsonl"
    webhook_log = []

    # Ordinary, clean scanned files: a fresh scan would find nothing here.
    (repo_root / "specs").mkdir()
    (repo_root / "specs" / "README.md").write_text("# Specs\n\nNothing here.\n", encoding="utf-8")
    (repo_root / "src").mkdir()
    (repo_root / "src" / "hello.py").write_text("print('hello')\n", encoding="utf-8")

    # Fake cache-manager, flat-module shape.
    cm_dir = repo_root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER_SOURCE, encoding="utf-8")

    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)

    def fake_urlopen(*args, **kwargs):
        webhook_log.append(args)
        raise AssertionError("webhook must not be called")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("AC005_CM_LOG", str(log_path))

    # Run 1: miss, to learn the exact full-scan cache key the scanner uses.
    monkeypatch.setenv("AC005_CM_MODE", "miss")
    secret_scanner.scan(repo_root)
    first_calls = read_log(log_path)
    gets = [c for c in first_calls if c["call"] == "get"]
    assert gets, "scan must consult cache-manager get before scanning"
    exact_key = gets[-1]["key"]

    expected_gate_version = secret_scanner.gate_version(repo_root)
    assert exact_key["gate_version"] == expected_gate_version
    assert exact_key["model_pin"] == "none"
    assert exact_key["spec_bundle_hash"].startswith("sha256:")
    assert exact_key["gate_inputs_hash"].startswith("sha256:")

    # Cached matches deliberately differ from what a fresh scan would find.
    cached_match = {
        "rule_id": "AWS Access Key",
        "risk_tier": "high",
        "file": "gen/foo/config.py",
        "line": 12,
    }
    payload = {
        "scope": "full",
        "gate_version": expected_gate_version,
        "flagged": True,
        "matches": [cached_match],
        "allowed": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }

    # Run 2: the cache holds a result for exactly that key.
    log_path.unlink()
    monkeypatch.setenv("AC005_CM_MODE", "hit")
    monkeypatch.setenv("AC005_CM_EXPECTED_KEY", json.dumps(exact_key))
    monkeypatch.setenv("AC005_CM_PAYLOAD", json.dumps(payload))

    result = secret_scanner.scan(repo_root)

    assert field(result, "cache_hit") is True
    matches = [dict(m) for m in field(result, "matches")]
    assert matches == [cached_match]

    second_calls = read_log(log_path)
    second_gets = [c for c in second_calls if c["call"] == "get"]
    assert second_gets, "scan must consult cache-manager get"
    assert any(c["key"] == exact_key for c in second_gets)
    puts = [c for c in second_calls if c["call"] == "put"]
    assert puts == [], "put must not be called on a cache hit"