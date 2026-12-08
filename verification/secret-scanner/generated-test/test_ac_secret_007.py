# hotdocs-criterion: sha256:87fa64852c8d284315cf460265ff9827c1ec725dd432d25f2f3d3c3f33480152
"""AC-SECRET-007: any full scan, when it completes, produces exactly one
SecretScanResult (R-SECRET-007)."""

import json
import urllib.request

import pytest

import secret_scanner


LOG_ENV = "SECRET_SCANNER_AC007_CACHE_LOG"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _fake_cache_manager_source():
    lines = [
        "import json",
        "import os",
        "from dataclasses import dataclass",
        "",
        "",
        "@dataclass",
        "class CacheKey:",
        "    spec_bundle_hash: str",
        "    gate_inputs_hash: str",
        "    gate_version: str",
        "    model_pin: str",
        "",
        "",
        "@dataclass",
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
        "def _log(entry):",
        "    path = os.environ.get(" + repr(LOG_ENV) + ")",
        "    if path:",
        "        with open(path, 'a', encoding='utf-8') as fh:",
        "            fh.write(json.dumps(entry, default=str) + '\\n')",
        "",
        "",
        "def _f(value, name):",
        "    return value[name] if isinstance(value, dict) else getattr(value, name)",
        "",
        "",
        "def get(cache_key, *, repo_root=None):",
        "    _log({'call': 'get'})",
        "    return Miss()",
        "",
        "",
        "def put(cache_key, result, *, repo_root=None):",
        "    payload = _f(result, 'payload')",
        "    scope = _f(payload, 'scope') if payload is not None else None",
        "    _log({'call': 'put', 'gate_type': _f(result, 'gate_type'), 'scope': scope})",
        "    return None",
        "",
        "",
        "def now_iso():",
        "    import datetime",
        "    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')",
        "",
        "",
        "def stats(*, repo_root=None):",
        "    return {'entry_count': 0}",
        "",
    ]
    return "\n".join(lines)


def _build_repo(root, flagged):
    fake_dir = root / "gen" / "cache-manager"
    fake_dir.mkdir(parents=True)
    (fake_dir / "cache_manager.py").write_text(_fake_cache_manager_source(), encoding="utf-8")
    src = root / "src"
    src.mkdir()
    (src / "plain.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    if flagged:
        key = "AKIA" + "IOSFODNN" + "7EXAMPLE"
        (src / "config.py").write_text("aws_access_key_id = " + repr(key) + "\n", encoding="utf-8")


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    def _no_network(*args, **kwargs):
        raise AssertionError("no webhook is configured; urlopen must not be called")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    log = tmp_path / "cache_log.jsonl"
    monkeypatch.setenv(LOG_ENV, str(log))
    root = tmp_path / "repo"
    root.mkdir()
    monkeypatch.chdir(root)
    return root, log


@pytest.mark.parametrize("flagged", [False, True], ids=["clean", "flagged"])
def test_full_scan_produces_exactly_one_result(env, flagged):
    root, log = env
    _build_repo(root, flagged)

    result = secret_scanner.scan(root)

    # Exactly one result object: not a collection of results, not a dict.
    assert result is not None
    assert not isinstance(result, (list, tuple, set, dict))
    assert type(result).__name__ == "SecretScanResult"
    declared = getattr(secret_scanner, "SecretScanResult", None)
    if declared is not None:
        assert isinstance(result, declared)

    assert field(result, "scope") == "full"
    assert field(result, "flagged") is flagged
    assert isinstance(field(result, "matches"), list)

    as_dict = result.to_dict()
    assert isinstance(as_dict, dict)
    assert as_dict["scope"] == "full"
    assert as_dict["flagged"] is flagged

    # The fresh scan stored exactly one result for this scan.
    puts = [e for e in _read_log(log) if e["call"] == "put"]
    assert len(puts) == 1
    assert puts[0]["gate_type"] == "secret_scanner"
    assert puts[0]["scope"] == "full"


@pytest.mark.parametrize("flagged", [False, True], ids=["clean", "flagged"])
def test_full_scan_cli_json_prints_exactly_one_result(env, capsys, flagged):
    root, log = env
    _build_repo(root, flagged)

    code = secret_scanner.main(["--repo-root", str(root), "--format=json"])
    out = capsys.readouterr().out

    assert code == (1 if flagged else 0)
    # json.loads over the whole stdout fails on zero or on several documents.
    doc = json.loads(out)
    assert isinstance(doc, dict)
    assert doc["scope"] == "full"
    assert doc["flagged"] is flagged

    puts = [e for e in _read_log(log) if e["call"] == "put"]
    assert len(puts) == 1
    assert puts[0]["scope"] == "full"