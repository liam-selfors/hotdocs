# hotdocs-criterion: sha256:730091f7a17853fc101dbf6e14548211a37b0969b551068380b291e0add3d422
import json
import urllib.request
from pathlib import Path

import secret_scanner


LOG_ENV = "AC_SECRET_009_CACHE_LOG"
STORE_ENV = "AC_SECRET_009_CACHE_STORE"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _fake_cache_manager_source():
    lines = [
        "import dataclasses",
        "import json",
        "import os",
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
        "def _f(value, name):",
        "    return value[name] if isinstance(value, dict) else getattr(value, name)",
        "",
        "",
        "def _key_text(cache_key):",
        "    return json.dumps([",
        "        _f(cache_key, 'spec_bundle_hash'),",
        "        _f(cache_key, 'gate_inputs_hash'),",
        "        _f(cache_key, 'gate_version'),",
        "        _f(cache_key, 'model_pin'),",
        "    ], default=str)",
        "",
        "",
        "def _store_path():",
        "    return os.environ[" + repr(STORE_ENV) + "]",
        "",
        "",
        "def _log_path():",
        "    return os.environ[" + repr(LOG_ENV) + "]",
        "",
        "",
        "def _read_store():",
        "    path = _store_path()",
        "    if not os.path.exists(path):",
        "        return dict()",
        "    with open(path, encoding='utf-8') as fh:",
        "        return json.load(fh)",
        "",
        "",
        "def get(cache_key, *, repo_root=None):",
        "    store = _read_store()",
        "    entry = store.get(_key_text(cache_key))",
        "    if entry is None:",
        "        return Miss()",
        "    return CachedResult(",
        "        gate_type=entry['gate_type'],",
        "        payload=entry['payload'],",
        "        stored_at=entry['stored_at'],",
        "    )",
        "",
        "",
        "def put(cache_key, result, *, repo_root=None):",
        "    key = _key_text(cache_key)",
        "    payload = _f(result, 'payload')",
        "    if not isinstance(payload, dict) and hasattr(payload, 'to_dict'):",
        "        payload = payload.to_dict()",
        "    entry = dict(",
        "        gate_type=_f(result, 'gate_type'),",
        "        payload=json.loads(json.dumps(payload, default=str)),",
        "        stored_at=_f(result, 'stored_at'),",
        "    )",
        "    store = _read_store()",
        "    store[key] = entry",
        "    with open(_store_path(), 'w', encoding='utf-8') as fh:",
        "        json.dump(store, fh)",
        "    with open(_log_path(), 'a', encoding='utf-8') as fh:",
        "        fh.write(json.dumps(dict(key=key, entry=entry)) + chr(10))",
        "",
        "",
        "def now_iso():",
        "    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')",
        "",
        "",
        "def stats(*, repo_root=None):",
        "    return dict(entry_count=len(_read_store()))",
        "",
    ]
    return "\n".join(lines)


def test_ac_secret_009_flagged_result_survives_clean_rescan(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    log_path = outside / "put.log"
    store_path = outside / "store.json"

    monkeypatch.setenv(LOG_ENV, str(log_path))
    monkeypatch.setenv(STORE_ENV, str(store_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    def _no_network(*args, **kwargs):
        raise AssertionError("webhook must not be called in this test")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)

    cm_dir = repo_root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(_fake_cache_manager_source(), encoding="utf-8")

    foo_dir = repo_root / "gen" / "foo"
    foo_dir.mkdir(parents=True)
    target = foo_dir / "c.py"
    key_value = "AKIA" + "ABCDEFGHIJKLMNOP"
    target.write_text("K = " + repr(key_value).replace("'", '"') + "\n", encoding="utf-8")

    first = secret_scanner.scan(repo_root)

    target.write_text("K = None\n", encoding="utf-8")

    second = secret_scanner.scan(repo_root)

    assert field(first, "flagged") is True
    assert field(second, "flagged") is False

    assert log_path.is_file(), "put was never called"
    log_lines = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(log_lines) == 2
    first_key = log_lines[0]["key"]
    second_key = log_lines[1]["key"]
    assert first_key != second_key

    assert log_lines[0]["entry"]["gate_type"] == "secret_scanner"
    assert log_lines[0]["entry"]["payload"]["flagged"] is True
    assert log_lines[1]["entry"]["payload"]["flagged"] is False

    store = json.loads(store_path.read_text(encoding="utf-8"))
    assert first_key in store
    assert second_key in store
    assert store[first_key]["gate_type"] == "secret_scanner"
    assert store[first_key]["payload"]["flagged"] is True
    assert store[second_key]["payload"]["flagged"] is False