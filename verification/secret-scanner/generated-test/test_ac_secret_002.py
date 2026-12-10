# hotdocs-criterion: sha256:8da282a7edf0d858a9efc946508a9e520160ce1329ce0b197b32f5d228cb4cc2
"""AC-SECRET-002: a full scan with at least one match is flagged, and main exits 1."""

import importlib.util
import json
import sys
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# A fake cache-manager that always misses and never stores, matching the
# documented library interface, so every scan in this test is a fresh one.
FAKE_CACHE_MANAGER_SOURCE = (
    "from dataclasses import dataclass\n"
    "from datetime import datetime, timezone\n"
    "\n"
    "\n"
    "class SchemaValidationError(ValueError):\n"
    "    pass\n"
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
    "class Miss:\n"
    "    def __eq__(self, other):\n"
    "        return isinstance(other, Miss)\n"
    "\n"
    "    def __hash__(self):\n"
    "        return 0\n"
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
)


def _planted_aws_key():
    # Built at run time so this test file itself carries no matching literal.
    return "".join(["AK", "IA", "Z" * 16])


def _planted_private_key_header():
    return "".join(["-" * 5, "BEGIN RSA ", "PRIVATE KEY", "-" * 5])


@pytest.fixture
def flagged_repo(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    cache_dir = repo_root / "gen" / "cache-manager"
    cache_dir.mkdir(parents=True)
    (cache_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER_SOURCE, encoding="utf-8")

    target_dir = repo_root / "gen" / "foo"
    target_dir.mkdir(parents=True)
    source = (
        "aws_access_key_id = " + repr(_planted_aws_key()) + "\n"
        "private_key = " + repr(_planted_private_key_header()) + "\n"
    )
    (target_dir / "config.py").write_text(source, encoding="utf-8")

    # No compliance webhook: no notification is due, and no network is touched.
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    def _no_network(*args, **kwargs):
        raise AssertionError("urlopen must not be called without a webhook URL")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    monkeypatch.chdir(tmp_path)
    return repo_root


def test_full_scan_with_match_is_flagged_and_main_exits_1(flagged_repo, capsys):
    result = secret_scanner.scan(flagged_repo)

    matches = field(result, "matches")
    assert len(matches) >= 1, "precondition: the planted secret must produce a match"
    assert field(result, "flagged") is True
    assert field(result, "scope") == "full"

    capsys.readouterr()
    code = secret_scanner.main(["--repo-root", str(flagged_repo), "--format=json"])
    captured = capsys.readouterr()

    assert code == 1
    document = json.loads(captured.out)
    assert document["flagged"] is True
    assert len(document["matches"]) >= 1