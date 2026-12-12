# hotdocs-criterion: sha256:532e8857de357bb6991f1beed99d2be89abb3bcea4c4674f2c7a44f8d4f201d8
"""AC-SECRET-012: gate_version(repo_root) equals scan(repo_root)'s gate_version,
and gate_version never calls cache-manager, scans, or writes anything (R-SECRET-010)."""

import os
import sys
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


LOG_ENV = "SECRET012_CACHE_MANAGER_LOG"


FAKE_CACHE_MANAGER_SOURCE = (
    "import os\n"
    "from dataclasses import dataclass\n"
    "from typing import Any\n"
    "\n"
    "\n"
    "def _log(name):\n"
    "    path = os.environ.get(" + repr(LOG_ENV) + ")\n"
    "    if path:\n"
    "        with open(path, 'a', encoding='utf-8') as fh:\n"
    "            fh.write(name + '\\n')\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class CacheKey:\n"
    "    spec_bundle_hash: str\n"
    "    gate_inputs_hash: str\n"
    "    gate_version: str\n"
    "    model_pin: str\n"
    "\n"
    "    def __post_init__(self):\n"
    "        _log('CacheKey')\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class CachedResult:\n"
    "    gate_type: str\n"
    "    payload: Any\n"
    "    stored_at: str\n"
    "\n"
    "    def __post_init__(self):\n"
    "        _log('CachedResult')\n"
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
    "    _log('get')\n"
    "    return Miss()\n"
    "\n"
    "\n"
    "def put(cache_key, result, *, repo_root=None):\n"
    "    _log('put')\n"
    "    return None\n"
    "\n"
    "\n"
    "def now_iso():\n"
    "    _log('now_iso')\n"
    "    return '2026-01-01T00:00:00Z'\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    _log('stats')\n"
    "    return {'entry_count': 0}\n"
    "\n"
    "\n"
    "def main(argv=None):\n"
    "    _log('main')\n"
    "    return 0\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _planted_key():
    # Built at run time so this test file itself holds no detectable secret.
    return "AK" + "IA" + "IOSF" + "ODNN7" + "EXAM" + "PLE"


def _make_repo(base, with_secret):
    repo_root = base / "repo"
    fake_dir = repo_root / "gen" / "cache-manager"
    fake_dir.mkdir(parents=True)
    (fake_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER_SOURCE, encoding="utf-8")
    if with_secret:
        src = repo_root / "src"
        src.mkdir()
        (src / "config.py").write_text(
            "AWS_ACCESS_KEY_ID = " + repr(_planted_key()) + "\n", encoding="utf-8"
        )
    else:
        (repo_root / "README.md").write_text("Nothing to see here.\n", encoding="utf-8")
    return repo_root


def _snapshot(root):
    snap = {}
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        snap[("dir", str(d.relative_to(root)))] = None
        for name in filenames:
            p = d / name
            st = p.stat()
            snap[("file", str(p.relative_to(root)))] = (p.read_bytes(), st.st_mtime_ns, st.st_size)
    return snap


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    log_path = tmp_path / "cache-manager-calls.log"
    monkeypatch.setenv(LOG_ENV, str(log_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)

    def _no_network(*args, **kwargs):
        raise AssertionError("no webhook is configured; urlopen must not be called")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    return log_path


@pytest.mark.parametrize("with_secret", [False, True])
def test_gate_version_matches_scan_gate_version(tmp_path, isolated, with_secret):
    repo_root = _make_repo(tmp_path, with_secret)

    version = secret_scanner.gate_version(repo_root)
    result = secret_scanner.scan(repo_root)

    assert isinstance(version, str)
    assert version == field(result, "gate_version")


def test_gate_version_calls_no_cache_manager_and_writes_nothing(tmp_path, isolated):
    log_path = isolated
    repo_root = _make_repo(tmp_path, with_secret=True)

    before = _snapshot(repo_root)
    version = secret_scanner.gate_version(repo_root)
    after = _snapshot(repo_root)

    assert isinstance(version, str)

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert calls == []

    assert set(after) == set(before)
    for key in before:
        assert after[key] == before[key], key