# hotdocs-criterion: sha256:70eef29b680acbd648fe030b9e9e36feb111dba229b8fd61b8be1cfa40a48a1d
"""AC-SECRET-022: digest-shaped hex findings in verification/ go to digests (R-SECRET-015)."""

import urllib.request
from pathlib import Path

import pytest

import secret_scanner


RULE = "Hex High Entropy String"
DIGEST_LINE = 'H = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"'


FAKE_CACHE_MANAGER = (
    "from dataclasses import dataclass\n"
    "from typing import Any\n"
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
    "\n"
    "@dataclass\n"
    "class CachedResult:\n"
    "    gate_type: str\n"
    "    payload: Any\n"
    "    stored_at: str\n"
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
    "    import datetime\n"
    "    now = datetime.datetime.now(datetime.timezone.utc)\n"
    "    return now.strftime(" + repr("%Y-%m-%dT%H:%M:%SZ") + ")\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {" + repr("entry_count") + ": 0}\n"
    "\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _no_network(*args, **kwargs):
    raise AssertionError("no webhook call expected")


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.setattr(urllib.request, "urlopen", _no_network)


def _make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    cm = repo_root / "gen" / "cache-manager"
    cm.mkdir(parents=True)
    (cm / "cache_manager.py").write_text(FAKE_CACHE_MANAGER, encoding="utf-8")
    assert not (repo_root / ".secret-allowlist.json").exists()
    assert not (repo_root / ".git").exists()
    return repo_root


def _write(repo_root, rel, lines):
    path = repo_root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_digest_in_verification_goes_to_digests(tmp_path):
    repo_root = _make_repo(tmp_path)
    rel = "verification/foo/generated-test/test_x.py"
    _write(repo_root, rel, ["# fixture", "", DIGEST_LINE])

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []
    assert list(field(result, "digests")) == [
        {"rule_id": RULE, "file": rel, "line": 3}
    ]


def test_digest_outside_verification_is_a_match(tmp_path):
    repo_root = _make_repo(tmp_path)
    rel = "gen/foo/foo.py"
    _write(repo_root, rel, ["# fixture", "", DIGEST_LINE])

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is True
    assert list(field(result, "digests")) == []
    matches = list(field(result, "matches"))
    assert len(matches) == 1
    assert field(matches[0], "file") == rel
    assert field(matches[0], "rule_id") == RULE


def test_non_hex_finding_in_verification_is_a_match(tmp_path):
    repo_root = _make_repo(tmp_path)
    rel = "verification/foo/generated-test/test_y.py"
    key = "AKIA" + "ABCDEFGHIJKLMNOP"
    _write(repo_root, rel, ["K = " + '"' + key + '"'])

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is True
    assert list(field(result, "digests")) == []