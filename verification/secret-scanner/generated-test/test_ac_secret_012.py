# hotdocs-criterion: sha256:3d5ad10c538dffc18628bbb07d351e496dd613111315753bb4454b0cef998cf8
"""AC-SECRET-012: gate_version matches scan's gate_version, and computing it
never scans, never calls cache-manager, and never writes anything."""

import os
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


LOG_ENV = "SECRET_SCAN_AC012_LOG"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _fake_cache_manager_source():
    # The stand-in reads its log path from an environment variable so that it
    # embeds no temporary-directory path or other random-looking literal.
    return (
        "import os\n"
        "from dataclasses import dataclass\n"
        "\n"
        "\n"
        "def _log(name):\n"
        "    path = os.environ.get(" + repr(LOG_ENV) + ")\n"
        "    if path:\n"
        "        with open(path, " + repr("a") + ") as fh:\n"
        "            fh.write(name + " + repr("\n") + ")\n"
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
        "        return 0\n"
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
        "        _log(" + repr("CacheKey") + ")\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class CachedResult:\n"
        "    gate_type: str\n"
        "    payload: object\n"
        "    stored_at: str\n"
        "\n"
        "    def __post_init__(self):\n"
        "        _log(" + repr("CachedResult") + ")\n"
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
        "    _log(" + repr("now_iso") + ")\n"
        "    return " + repr("2026-01-01T00:00:00Z") + "\n"
        "\n"
        "\n"
        "def stats(*, repo_root=None):\n"
        "    _log(" + repr("stats") + ")\n"
        "    return {" + repr("entry_count") + ": 0}\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        "    _log(" + repr("main") + ")\n"
        "    return 0\n"
    )


def _write_fake_cache_manager(repo_root):
    d = repo_root / "gen" / "cache-manager"
    d.mkdir(parents=True, exist_ok=True)
    (d / "cache_manager.py").write_text(_fake_cache_manager_source(), encoding="utf-8")


def _secret_value():
    # Built at runtime so this test file carries no literal key.
    return "AKIA" + "IOSFODNN7" + "EXAMPLE"


def _snapshot(root):
    snap = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames:
            p = Path(dirpath) / name
            snap[str(p.relative_to(root))] = ("dir",)
        for name in filenames:
            p = Path(dirpath) / name
            st = p.stat()
            snap[str(p.relative_to(root))] = ("file", p.read_bytes(), st.st_mtime_ns, st.st_size)
    return snap


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    log_path = tmp_path / "calls.log"
    monkeypatch.setenv(LOG_ENV, str(log_path))

    def _no_network(*args, **kwargs):
        raise AssertionError("no webhook should be posted in this test")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    return log_path


def _make_repo(tmp_path, name, with_secret):
    repo_root = tmp_path / name
    repo_root.mkdir()
    (repo_root / "README.md").write_text("# a plain repo\n\nNothing here.\n", encoding="utf-8")
    if with_secret:
        src = repo_root / "src"
        src.mkdir()
        (src / "config.py").write_text(
            "AWS_ACCESS_KEY_ID = " + repr(_secret_value()) + "\n", encoding="utf-8"
        )
    _write_fake_cache_manager(repo_root)
    return repo_root


@pytest.mark.parametrize("with_secret", [False, True])
def test_gate_version_equals_scan_gate_version(tmp_path, isolated_env, monkeypatch, with_secret):
    repo_root = _make_repo(tmp_path, "repo", with_secret)
    monkeypatch.chdir(tmp_path)

    gv = secret_scanner.gate_version(repo_root)
    result = secret_scanner.scan(repo_root)

    assert isinstance(gv, str)
    assert gv == field(result, "gate_version")


def test_gate_version_scans_nothing_calls_no_cache_and_writes_nothing(
    tmp_path, isolated_env, monkeypatch
):
    log_path = isolated_env
    repo_root = _make_repo(tmp_path, "repo", with_secret=True)
    monkeypatch.chdir(tmp_path)

    before = _snapshot(repo_root)

    gv = secret_scanner.gate_version(repo_root)

    after = _snapshot(repo_root)

    assert isinstance(gv, str)

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert calls == [], "cache-manager stand-in was called: " + repr(calls)

    assert sorted(after) == sorted(before), "files or directories created/removed under repo_root"
    for rel, state in before.items():
        assert after[rel] == state, "changed under repo_root: " + rel