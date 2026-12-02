# hotdocs-criterion: sha256:c20af7555e311abc3dec165299f0382f3d29ac15fc00c84d5defe5bb41d0d636
import importlib.metadata
import json
import urllib.request

import pytest

import secret_scanner


CURRENT_ENV = "SECRET_SCANNER_TEST_CURRENT_GATE_VERSION"
LOG_ENV = "SECRET_SCANNER_TEST_FAKE_CACHE_LOG"
STALE_GATE_VERSION = "secret_scanner@0.0.1+detect-secrets.0.0.0"
STALE_RULE_ID = "stale-cached-entry"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def expected_gate_version():
    return "secret_scanner@3.1.0+detect-secrets." + importlib.metadata.version("detect-secrets")


FAKE_CACHE_MANAGER = (
    "import dataclasses\n"
    "import datetime\n"
    "import json\n"
    "import os\n"
    "\n"
    "\n"
    "class SchemaValidationError(ValueError):\n"
    "    pass\n"
    "\n"
    "\n"
    "@dataclasses.dataclass\n"
    "class CacheKey:\n"
    "    spec_bundle_hash: object = None\n"
    "    gate_inputs_hash: object = None\n"
    "    gate_version: object = None\n"
    "    model_pin: object = None\n"
    "\n"
    "\n"
    "@dataclasses.dataclass\n"
    "class CachedResult:\n"
    "    gate_type: object = None\n"
    "    payload: object = None\n"
    "    stored_at: object = None\n"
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
    "def _field(value, name):\n"
    "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
    "\n"
    "\n"
    "def _log(entry):\n"
    "    path = os.environ.get(" + repr(LOG_ENV) + ")\n"
    "    if path:\n"
    "        with open(path, 'a', encoding='utf-8') as handle:\n"
    "            handle.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "\n"
    "STALE_GATE_VERSION = " + repr(STALE_GATE_VERSION) + "\n"
    "\n"
    "\n"
    "def now_iso():\n"
    "    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')\n"
    "\n"
    "\n"
    "def get(cache_key, *, repo_root=None):\n"
    "    version = _field(cache_key, 'gate_version')\n"
    "    _log({'op': 'get', 'gate_version': version})\n"
    "    current = os.environ.get(" + repr(CURRENT_ENV) + ")\n"
    "    if version == current:\n"
    "        return Miss()\n"
    "    payload = {\n"
    "        'scope': 'full',\n"
    "        'gate_version': STALE_GATE_VERSION,\n"
    "        'flagged': True,\n"
    "        'matches': [{'rule_id': " + repr(STALE_RULE_ID) + ", 'risk_tier': 'high', 'file': 'stale.txt', 'line': 1}],\n"
    "        'allowed': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "    return CachedResult(gate_type='secret_scanner', payload=payload, stored_at='2026-01-01T00:00:00Z')\n"
    "\n"
    "\n"
    "def put(cache_key, result, *, repo_root=None):\n"
    "    _log({'op': 'put', 'gate_version': _field(cache_key, 'gate_version')})\n"
    "    return None\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {'entry_count': 0}\n"
)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    (repo_root / "README.md").write_text("hello world\n", encoding="utf-8")
    fake_dir = repo_root / "gen" / "cache-manager"
    fake_dir.mkdir(parents=True)
    (fake_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER, encoding="utf-8")

    log_path = tmp_path / "fake_cache_log.jsonl"
    monkeypatch.setenv(LOG_ENV, str(log_path))
    monkeypatch.setenv(CURRENT_ENV, expected_gate_version())
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)

    def no_network(*args, **kwargs):
        raise AssertionError("no webhook call expected")

    monkeypatch.setattr(urllib.request, "urlopen", no_network)
    return repo_root, log_path


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_gate_version_is_exact(repo):
    repo_root, _ = repo
    result = secret_scanner.scan(repo_root)
    assert field(result, "gate_version") == expected_gate_version()


def test_stored_result_with_different_gate_version_is_not_reused(repo):
    repo_root, log_path = repo
    result = secret_scanner.scan(repo_root)

    assert field(result, "cache_hit") is False
    assert field(result, "gate_version") == expected_gate_version()
    rule_ids = [field(m, "rule_id") for m in field(result, "matches")]
    assert STALE_RULE_ID not in rule_ids

    entries = read_log(log_path)
    puts = [e for e in entries if e["op"] == "put"]
    assert puts, "expected a fresh scan to be stored with put"
    assert all(e["gate_version"] == expected_gate_version() for e in puts)
    gets = [e for e in entries if e["op"] == "get"]
    assert all(e["gate_version"] == expected_gate_version() for e in gets)