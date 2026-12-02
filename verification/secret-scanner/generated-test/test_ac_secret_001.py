# hotdocs-criterion: sha256:6bf2a85e771cf84b2f6ebe4acf64022afc80fb8df3e7dbec0ae2e30ce3019af7
"""AC-SECRET-001: a full scan checks every text file under repo_root,
skipping only the named directories and non-UTF-8 files, and reports
each detect-secrets finding as one match."""

import urllib.request
from pathlib import Path

import pytest

import secret_scanner


KEY = "AKIAABCDEFGHIJKLMNOP"


CACHE_MANAGER_STAND_IN = (
    "import datetime\n"
    "from dataclasses import dataclass\n"
    "from typing import Any\n"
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
    "    payload: Any\n"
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
    "def get(cache_key, *, repo_root=None):\n"
    "    return Miss()\n"
    "\n"
    "\n"
    "def put(cache_key, result, *, repo_root=None):\n"
    "    return None\n"
    "\n"
    "\n"
    "def now_iso():\n"
    "    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)\n"
    "    return now.isoformat().replace('+00:00', 'Z')\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {'entry_count': 0}\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _no_network(*args, **kwargs):
    raise AssertionError("no webhook call expected in this test")


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    root = tmp_path / "repo"
    cm = root / "gen" / "cache-manager"
    cm.mkdir(parents=True)
    (cm / "cache_manager.py").write_text(CACHE_MANAGER_STAND_IN, encoding="utf-8")
    assert not (root / ".secret-allowlist.json").exists()
    return root


def write_text(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def key_line():
    return "K = " + '"' + KEY + '"' + "\n"


def test_key_in_gen_file_is_one_high_match(repo_root):
    write_text(repo_root, "gen/foo/config.py", key_line())

    result = secret_scanner.scan(repo_root)

    matches = list(field(result, "matches"))
    assert len(matches) == 1, matches
    match = matches[0]
    assert field(match, "rule_id") == "AWS Access Key"
    assert field(match, "risk_tier") == "high"
    assert field(match, "file") == "gen/foo/config.py"
    assert field(match, "line") == 1
    assert field(result, "flagged") is True


def test_key_found_in_every_kind_of_location(repo_root):
    files = [
        "README.md",
        "notes/n.md",
        "pipeline/p.py",
        "tools/t.py",
        "verification/secret-scanner/generated-test/test_x.py",
    ]
    for rel in files:
        write_text(repo_root, rel, key_line())

    result = secret_scanner.scan(repo_root)

    matched_files = {field(m, "file") for m in field(result, "matches")}
    for rel in files:
        assert rel in matched_files, (rel, matched_files)
    assert field(result, "flagged") is True


def test_skipped_directories_and_non_utf8_files(repo_root):
    skipped = [
        "gen/foo/__pycache__/x.txt",
        ".git/config",
        ".venv/lib/x.py",
        ".hotdocs/x.json",
        ".pytest_cache/x.txt",
        "node_modules/x.js",
    ]
    for rel in skipped:
        write_text(repo_root, rel, key_line())

    blob = repo_root / "gen" / "foo" / "blob.bin"
    blob.parent.mkdir(parents=True, exist_ok=True)
    data = b"\xff\xfe\x80\n" + key_line().encode("ascii") + b"\xc3\x28\xff\n"
    try:
        data.decode("utf-8")
        decodes = True
    except UnicodeDecodeError:
        decodes = False
    assert not decodes
    blob.write_bytes(data)

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []


def test_ordinary_text_is_not_flagged(repo_root):
    text = (
        "gate_version=GATE_VERSION\n"
        + '{"secret_scanner": "secret_scanner@0.0.0"}\n'
        + "see verification/spec-linter/BOOTSTRAP.md --retry-feedback=R-TRACK-009\n"
    )
    write_text(repo_root, "gen/foo/ok.py", text)

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []