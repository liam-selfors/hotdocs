# hotdocs-criterion: sha256:b8ac220d567db2f51308545d701a9abf2a03e87c4d8546147c86bf1e8f8083b1
import json
import sys
import urllib.request
from pathlib import Path

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_CACHE_MANAGER_SOURCE = (
    "import dataclasses\n"
    "import json\n"
    "import os\n"
    "from pathlib import Path\n"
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
    "_KEY_FIELDS = ('spec_bundle_hash', 'gate_inputs_hash', 'gate_version', 'model_pin')\n"
    "\n"
    "\n"
    "def _state():\n"
    "    return Path(os.environ['FAKE_CACHE_STATE_DIR'])\n"
    "\n"
    "\n"
    "def _get_field(value, name):\n"
    "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
    "\n"
    "\n"
    "def _key_dict(cache_key):\n"
    "    return dict((n, _get_field(cache_key, n)) for n in _KEY_FIELDS)\n"
    "\n"
    "\n"
    "def _log(name, record):\n"
    "    with open(_state() / name, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(record, sort_keys=True) + '\\n')\n"
    "\n"
    "\n"
    "def get(cache_key, *, repo_root=None):\n"
    "    key = _key_dict(cache_key)\n"
    "    _log('get.log', key)\n"
    "    stored = _state() / 'stored_key.json'\n"
    "    if stored.is_file() and json.loads(stored.read_text(encoding='utf-8')) == key:\n"
    "        payload = json.loads((_state() / 'cached_payload.json').read_text(encoding='utf-8'))\n"
    "        return CachedResult(gate_type='secret_scanner', payload=payload, stored_at='2026-01-01T00:00:00Z')\n"
    "    return Miss()\n"
    "\n"
    "\n"
    "def put(cache_key, result, *, repo_root=None):\n"
    "    _log('put.log', _key_dict(cache_key))\n"
    "\n"
    "\n"
    "def now_iso():\n"
    "    return '2026-01-01T00:00:00Z'\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {'entry_count': 0}\n"
)


def _read_log(path):
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_secret_005_cache_hit_returns_cached_result_without_put(tmp_path, monkeypatch):
    # Keep bytecode caches out of the scanned tree so the file set is stable
    # between the two scans.
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)

    def _no_network(*args, **kwargs):
        raise AssertionError("no webhook call expected")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)

    repo_root = tmp_path / "repo"
    state_dir = tmp_path / "state"
    repo_root.mkdir()
    state_dir.mkdir()
    monkeypatch.setenv("FAKE_CACHE_STATE_DIR", str(state_dir))

    fake_dir = repo_root / "gen" / "cache-manager"
    fake_dir.mkdir(parents=True)
    (fake_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER_SOURCE, encoding="utf-8")

    # Clean, ordinary files: a fresh scan finds no secret matches here.
    spec_dir = repo_root / "specs" / "components" / "foo"
    spec_dir.mkdir(parents=True)
    (spec_dir / "component.md").write_text("# Foo\n\nA plain component.\n", encoding="utf-8")
    code_dir = repo_root / "gen" / "foo"
    code_dir.mkdir(parents=True)
    (code_dir / "config.py").write_text("NAME = 'foo'\nCOUNT = 3\n", encoding="utf-8")

    get_log = state_dir / "get.log"
    put_log = state_dir / "put.log"

    # First scan: a miss, a fresh scan, and a put under the full-scan key.
    first = secret_scanner.scan(repo_root)
    assert field(first, "cache_hit") is False
    fresh_matches = list(field(first, "matches"))
    puts = _read_log(put_log)
    assert len(puts) == 1, puts
    full_scan_key = puts[0]

    # Seed the cache with a result for that exact key whose matches differ
    # from what a fresh scan of the current files finds.
    cached_matches = [
        {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "gen/foo/config.py", "line": 12}
    ]
    assert cached_matches != fresh_matches
    cached_payload = {
        "scope": "full",
        "gate_version": full_scan_key["gate_version"],
        "flagged": True,
        "matches": cached_matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    (state_dir / "stored_key.json").write_text(json.dumps(full_scan_key), encoding="utf-8")
    (state_dir / "cached_payload.json").write_text(json.dumps(cached_payload), encoding="utf-8")

    gets_before = len(_read_log(get_log))
    puts_before = len(_read_log(put_log))

    # Second scan with matching inputs: must be a hit.
    second = secret_scanner.scan(repo_root)

    gets_after = _read_log(get_log)
    assert len(gets_after) > gets_before
    assert gets_after[-1] == full_scan_key

    assert field(second, "cache_hit") is True
    assert list(field(second, "matches")) == cached_matches
    assert len(_read_log(put_log)) == puts_before, "put must not be called on a cache hit"