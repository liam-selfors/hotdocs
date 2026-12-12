# hotdocs-criterion: sha256:32be6168304bae567fd3e8d29b5f56b307c8bd39ae0e4813c2dc942ab99d7516
"""AC-SECRET-006: gate_version names the installed detect-secrets version,
and a cached result stored under a different gate_version is never reused."""

import importlib.metadata
import json
from pathlib import Path

import pytest

import secret_scanner


STATE_ENV = "SECRET_SCANNER_AC006_STATE_DIR"
STALE_GATE_VERSION = "secret_scanner@0.0.1+detect-secrets.0.0.0"
SENTINEL_RULE = "stale-cached-sentinel"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _fake_cache_manager_source():
    lines = [
        "import dataclasses",
        "import json",
        "import os",
        "from pathlib import Path",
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
        "class Miss:",
        "    def __eq__(self, other):",
        "        return isinstance(other, Miss)",
        "",
        "    def __hash__(self):",
        "        return 0",
        "",
        "",
        "class SchemaValidationError(ValueError):",
        "    pass",
        "",
        "",
        "def _state_dir():",
        "    return Path(os.environ[" + repr(STATE_ENV) + "])",
        "",
        "",
        "def _field(value, name):",
        "    return value[name] if isinstance(value, dict) else getattr(value, name)",
        "",
        "",
        "def _key_dict(cache_key):",
        "    names = ['spec_bundle_hash', 'gate_inputs_hash', 'gate_version', 'model_pin']",
        "    return dict((n, _field(cache_key, n)) for n in names)",
        "",
        "",
        "def _log(entry):",
        "    with open(_state_dir() / 'calls.log', 'a', encoding='utf-8') as fh:",
        "        fh.write(json.dumps(entry) + chr(10))",
        "",
        "",
        "def _entries():",
        "    store = _state_dir() / 'store.json'",
        "    if not store.is_file():",
        "        return []",
        "    return json.loads(store.read_text(encoding='utf-8'))",
        "",
        "",
        "def get(cache_key, *, repo_root=None):",
        "    key = _key_dict(cache_key)",
        "    _log(dict(op='get', key=key))",
        "    for entry in _entries():",
        "        if entry['key'] == key:",
        "            r = entry['result']",
        "            return CachedResult(gate_type=r['gate_type'], payload=r['payload'], stored_at=r['stored_at'])",
        "    return Miss()",
        "",
        "",
        "def put(cache_key, result, *, repo_root=None):",
        "    _log(dict(op='put', key=_key_dict(cache_key), gate_type=_field(result, 'gate_type')))",
        "    return None",
        "",
        "",
        "def now_iso():",
        "    import datetime",
        "    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')",
        "",
        "",
        "def stats(*, repo_root=None):",
        "    return dict(entry_count=len(_entries()))",
        "",
    ]
    return "\n".join(lines)


@pytest.fixture
def env(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    state_dir = tmp_path / "state"
    repo_root.mkdir()
    state_dir.mkdir()
    fake_dir = repo_root / "gen" / "cache-manager"
    fake_dir.mkdir(parents=True)
    (fake_dir / "cache_manager.py").write_text(
        _fake_cache_manager_source(), encoding="utf-8"
    )
    (repo_root / "app.py").write_text("print('hello')\n", encoding="utf-8")
    monkeypatch.setenv(STATE_ENV, str(state_dir))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    return repo_root, state_dir


def _read_calls(state_dir):
    log = state_dir / "calls.log"
    if not log.is_file():
        return []
    return [
        json.loads(line)
        for line in log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_gate_version_names_installed_detect_secrets_version(env):
    repo_root, _state_dir = env
    version = importlib.metadata.version("detect-secrets")

    result = secret_scanner.scan(repo_root)

    assert field(result, "gate_version") == (
        "secret_scanner@4.0.0+detect-secrets." + version
    )


def test_result_under_different_gate_version_is_not_reused(env):
    repo_root, state_dir = env
    version = importlib.metadata.version("detect-secrets")
    expected_gate_version = "secret_scanner@4.0.0+detect-secrets." + version

    # First scan: learn the exact key the scanner uses for this repository.
    secret_scanner.scan(repo_root)
    calls = _read_calls(state_dir)
    puts = [c for c in calls if c["op"] == "put"]
    assert puts, "a fresh scan should store its result via put"
    real_key = puts[-1]["key"]
    assert real_key["gate_version"] == expected_gate_version

    # Seed the cache with a result under the same hashes but a different
    # gate_version, carrying a sentinel match that a fresh scan never yields.
    stale_key = dict(real_key)
    stale_key["gate_version"] = STALE_GATE_VERSION
    stale_payload = {
        "scope": "full",
        "gate_version": STALE_GATE_VERSION,
        "flagged": True,
        "matches": [
            {
                "rule_id": SENTINEL_RULE,
                "risk_tier": "high",
                "file": "stale.py",
                "line": 1,
            }
        ],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    store = [
        {
            "key": stale_key,
            "result": {
                "gate_type": "secret_scanner",
                "payload": stale_payload,
                "stored_at": "2026-01-01T00:00:00Z",
            },
        }
    ]
    (state_dir / "store.json").write_text(json.dumps(store), encoding="utf-8")
    (state_dir / "calls.log").write_text("", encoding="utf-8")

    result = secret_scanner.scan(repo_root)

    calls = _read_calls(state_dir)
    gets = [c for c in calls if c["op"] == "get"]
    assert gets, "the full scan should consult the cache"
    looked_up = gets[-1]["key"]
    # The lookup shares the stored entry's hashes; only gate_version differs.
    assert looked_up["spec_bundle_hash"] == stale_key["spec_bundle_hash"]
    assert looked_up["gate_inputs_hash"] == stale_key["gate_inputs_hash"]
    assert looked_up["gate_version"] != STALE_GATE_VERSION

    # The stored result was not reused: a fresh scan ran.
    assert field(result, "cache_hit") is False
    assert field(result, "gate_version") == expected_gate_version
    rule_ids = [field(m, "rule_id") for m in field(result, "matches")]
    assert SENTINEL_RULE not in rule_ids
    assert [c for c in calls if c["op"] == "put"], (
        "a fresh scan should store its new result via put"
    )