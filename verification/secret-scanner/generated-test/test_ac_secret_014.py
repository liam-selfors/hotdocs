# hotdocs-criterion: sha256:70ae764a6f29aa02f0b7761f5bc657df9d726c18b339a8c00242287999603e6f
"""AC-SECRET-014: a finding is suppressed only by an exact, sealed allowlist entry."""

import hashlib
import json
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


# Built by concatenation so this test file itself holds no detectable literal.
AWS_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"
EMPTY_TREE = "4b825dc642cb6eb9" + "a060e54bf8d69288fbee4904"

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
    "    stamp_format = '%Y-%m-%dT%H:%M:%SZ'\n"
    "    return datetime.datetime.now(datetime.timezone.utc).strftime(stamp_format)\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return dict(entry_count=0)\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha1_hash(secret):
    return "sha1:" + hashlib.sha1(secret.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root, files, entries):
    repo_root.mkdir(parents=True, exist_ok=True)
    write(repo_root / "gen" / "cache-manager" / "cache_manager.py", FAKE_CACHE_MANAGER)
    for rel, text in files.items():
        write(repo_root / rel, text)
    allowlist = {"version": 1, "entries": entries}
    data = (json.dumps(allowlist, indent=2) + "\n").encode("utf-8")
    (repo_root / ".secret-allowlist.json").write_bytes(data)
    seal = "sha256:" + hashlib.sha256(data).hexdigest()
    decision = (
        "---\n"
        + "id: D1\n"
        + "title: Seal the secret allowlist\n"
        + "status: ratified\n"
        + "owners: [test-team]\n"
        + "last_ratified_commit: 0000000\n"
        + "allowlist_sha256: " + seal + "\n"
        + "---\n"
        + "\n"
        + "# D1\n"
        + "\n"
        + "Seals the allowlist.\n"
    )
    write(repo_root / "specs" / "decisions" / "D1.md", decision)
    return repo_root


class _Response:
    status = 200

    def read(self, *args):
        return b""

    def getcode(self):
        return 200

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def recorder(monkeypatch):
    calls = []

    def fake_urlopen(*args, **kwargs):
        calls.append((args, kwargs))
        return _Response()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    if hasattr(secret_scanner, "urlopen"):
        monkeypatch.setattr(secret_scanner, "urlopen", fake_urlopen)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    return calls


def first_scenario_repo(tmp_path):
    return build_repo(
        tmp_path / "repo",
        {"verification/foo/test_x.py": "K = " + repr(AWS_KEY).replace("'", '"') + "\n"},
        [
            {
                "file": "verification/foo/test_x.py",
                "type": "AWS Access Key",
                "hashed_secret": sha1_hash(AWS_KEY),
                "reason": "planted-fixture",
            }
        ],
    )


def test_planted_fixture_entry_suppresses_and_skips_webhook(tmp_path, monkeypatch, recorder):
    repo_root = first_scenario_repo(tmp_path)
    monkeypatch.setenv("VAR_COMPLIANCE_WEBHOOK_URL", "http://127.0.0.1:9/hook")

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []
    allowed = [dict(a) for a in field(result, "allowed")]
    assert allowed == [
        {"rule_id": "AWS Access Key", "file": "verification/foo/test_x.py", "line": 1}
    ]
    assert field(result, "notified") is False
    assert recorder == []


def test_public_constant_entry_suppresses_hex_finding(tmp_path, recorder):
    repo_root = build_repo(
        tmp_path / "repo",
        {"gen/foo/g.py": "EMPTY = " + repr(EMPTY_TREE).replace("'", '"') + "\n"},
        [
            {
                "file": "gen/foo/g.py",
                "type": "Hex High Entropy String",
                "hashed_secret": sha1_hash(EMPTY_TREE),
                "reason": "public-constant",
            }
        ],
    )

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []
    allowed = [dict(a) for a in field(result, "allowed")]
    assert allowed == [
        {"rule_id": "Hex High Entropy String", "file": "gen/foo/g.py", "line": 1}
    ]


def test_unmatched_entry_is_reported_unused_and_never_blocks(tmp_path, recorder):
    repo_root = build_repo(
        tmp_path / "repo",
        {"gen/foo/plain.py": "VALUE = 1\n"},
        [
            {
                "file": "verification/foo/old.py",
                "type": "AWS Access Key",
                "hashed_secret": "sha1:" + "0" * 40,
                "reason": "planted-fixture",
            }
        ],
    )

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []
    assert list(field(result, "allowed")) == []
    unused = [dict(u) for u in field(result, "unused_allowlist_entries")]
    assert unused == [{"file": "verification/foo/old.py", "type": "AWS Access Key"}]


def test_scan_files_honors_allowlist_only_with_repo_root(tmp_path, monkeypatch, recorder):
    repo_root = first_scenario_repo(tmp_path)
    target = repo_root / "verification" / "foo" / "test_x.py"
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    with_root = secret_scanner.scan_files([target], repo_root=repo_root)
    without_root = secret_scanner.scan_files([target])

    assert field(with_root, "flagged") is False
    assert field(without_root, "flagged") is True