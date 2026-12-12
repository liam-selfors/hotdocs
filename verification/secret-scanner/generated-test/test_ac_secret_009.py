# hotdocs-criterion: sha256:d9f931dc4d08799a7f6b52a22184058f4589a30ff8e5ad74bcfc5ff44172e994
import importlib.util
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import secret_scanner


LOG_ENV = "HOTDOCS_TEST_CM_PUT_LOG"


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _fake_cache_manager_source():
    key_fields = ("spec_bundle_hash", "gate_inputs_hash", "gate_version", "model_pin")
    required = {
        "generator": ["component_id", "model", "prompt_version", "files"],
        "compiler": ["outputs", "gate_version", "summary"],
        "generated_test": ["component_id", "criterion_id", "model", "file"],
        "llm_judge": ["result", "rationale"],
        "license_scanner": ["component_id", "gate_version", "similarity_score", "blocked", "matches"],
        "secret_scanner": ["scope", "gate_version", "flagged", "matches"],
    }
    lines = [
        "import dataclasses",
        "import datetime",
        "import json",
        "import os",
        "from pathlib import Path",
        "",
        "_LOG_ENV = " + repr(LOG_ENV),
        "_KEY_FIELDS = " + repr(key_fields),
        "_REQUIRED = " + repr(required),
        "_NL = chr(10)",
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
        "    payload: object",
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
        "def _field(value, name):",
        "    return value[name] if isinstance(value, dict) else getattr(value, name)",
        "",
        "",
        "def _key_dict(cache_key):",
        "    return dict((n, _field(cache_key, n)) for n in _KEY_FIELDS)",
        "",
        "",
        "def _ident(cache_key):",
        "    return json.dumps(_key_dict(cache_key), sort_keys=True)",
        "",
        "",
        "def _log_path():",
        "    return Path(os.environ[_LOG_ENV])",
        "",
        "",
        "def _entries():",
        "    p = _log_path()",
        "    if not p.is_file():",
        "        return []",
        "    text = p.read_text(encoding='utf-8')",
        "    return [json.loads(line) for line in text.split(_NL) if line.strip()]",
        "",
        "",
        "def get(cache_key, *, repo_root=None):",
        "    ident = _ident(cache_key)",
        "    found = None",
        "    for entry in _entries():",
        "        if entry['ident'] == ident:",
        "            found = entry",
        "    if found is None:",
        "        return Miss()",
        "    return CachedResult(gate_type=found['gate_type'], payload=found['payload'], stored_at=found['stored_at'])",
        "",
        "",
        "def put(cache_key, result, *, repo_root=None):",
        "    gate_type = _field(result, 'gate_type')",
        "    payload = _field(result, 'payload')",
        "    stored_at = _field(result, 'stored_at')",
        "    if str(_field(cache_key, 'gate_version')).split('@')[0] != gate_type:",
        "        raise SchemaValidationError('gate_type does not match gate_version')",
        "    needed = _REQUIRED.get(gate_type)",
        "    if needed is None:",
        "        raise SchemaValidationError('unknown gate_type')",
        "    if not isinstance(payload, dict):",
        "        raise SchemaValidationError('payload is not a dict')",
        "    for name in needed:",
        "        if name not in payload:",
        "            raise SchemaValidationError('payload missing ' + name)",
        "    record = dict(",
        "        ident=_ident(cache_key),",
        "        key=_key_dict(cache_key),",
        "        gate_type=gate_type,",
        "        payload=payload,",
        "        stored_at=stored_at,",
        "    )",
        "    with open(_log_path(), 'a', encoding='utf-8') as fh:",
        "        fh.write(json.dumps(record, default=str) + _NL)",
        "",
        "",
        "def now_iso():",
        "    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')",
        "",
        "",
        "def stats(*, repo_root=None):",
        "    return dict(entry_count=len(set(e['ident'] for e in _entries())))",
        "",
    ]
    return "\n".join(lines)


def _read_puts(log_path):
    if not log_path.is_file():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_ac_secret_009_flagged_result_survives_clean_rescan(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    def _no_network(*args, **kwargs):
        raise urllib.error.URLError("network disabled in test")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)

    outside = tmp_path / "outside"
    outside.mkdir()
    log_path = outside / "puts.jsonl"
    monkeypatch.setenv(LOG_ENV, str(log_path))

    repo_root = tmp_path / "repo"
    cm_dir = repo_root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(_fake_cache_manager_source(), encoding="utf-8")

    foo_dir = repo_root / "gen" / "foo"
    foo_dir.mkdir(parents=True)
    target = foo_dir / "c.py"
    planted = "AKIA" + "ABCDEFGHIJKLMNOP"
    target.write_text("K = " + repr(planted) + "\n", encoding="utf-8")

    first = secret_scanner.scan(repo_root)

    target.write_text("K = None\n", encoding="utf-8")

    second = secret_scanner.scan(repo_root)

    assert field(first, "flagged") is True
    assert field(second, "flagged") is False

    puts = _read_puts(log_path)
    assert len(puts) == 2, puts
    assert puts[0]["ident"] != puts[1]["ident"]
    assert puts[0]["payload"]["flagged"] is True
    assert puts[1]["payload"]["flagged"] is False

    monkeypatch.delitem(sys.modules, "cache_manager", raising=False)
    cm = load_module(cm_dir / "cache_manager.py", "cache_manager")

    stored_flagged = cm.get(cm.CacheKey(**puts[0]["key"]), repo_root=repo_root)
    assert not isinstance(stored_flagged, cm.Miss)
    flagged_payload = field(stored_flagged, "payload")
    assert flagged_payload is not None
    assert field(flagged_payload, "flagged") is True

    stored_clean = cm.get(cm.CacheKey(**puts[1]["key"]), repo_root=repo_root)
    assert not isinstance(stored_clean, cm.Miss)
    assert field(field(stored_clean, "payload"), "flagged") is False