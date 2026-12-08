# hotdocs-criterion: sha256:8db06d6d85348b61488581e767aee7e65b969b8008eed20f14a87e893ea367b6
"""AC-SECRET-014 (R-SECRET-012): a sealed, exact allowlist entry suppresses a
finding; an unused entry is reported and never blocks; scan_files honors the
allowlist only when given repo_root."""

import hashlib
import json
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


AWS_SECRET = "AKIAABCDEFGHIJKLMNOP"
HEX_SECRET = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
AWS_FILE = "verification/foo/test_x.py"
HEX_FILE = "gen/foo/g.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha1_hash(secret):
    return "sha1:" + hashlib.sha1(secret.encode("utf-8")).hexdigest()


def write_allowlist_and_seal(repo_root, entries):
    data = {"version": 1, "entries": entries}
    raw = (json.dumps(data, indent=2) + "\n").encode("utf-8")
    (repo_root / ".secret-allowlist.json").write_bytes(raw)
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    decisions = repo_root / "specs" / "decisions"
    decisions.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        + "id: D1\n"
        + "title: Seal the secret allowlist\n"
        + "status: ratified\n"
        + "owners: [security-team]\n"
        + "last_ratified_commit: 0000000\n"
        + "allowlist_sha256: " + digest + "\n"
        + "---\n"
        + "\n"
        + "# D1\n"
        + "\n"
        + "Seals the allowlist.\n"
    )
    (decisions / "D1.md").write_text(text, encoding="utf-8")


def write_source(repo_root, rel, name, secret):
    path = repo_root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(name + " = " + repr(secret) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def recorder(monkeypatch):
    calls = []

    def fake_urlopen(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("urlopen must not be called")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    if hasattr(secret_scanner, "urlopen"):
        monkeypatch.setattr(secret_scanner, "urlopen", fake_urlopen)
    monkeypatch.setenv("VAR_COMPLIANCE_WEBHOOK_URL", "http://127.0.0.1:9/hook")
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    return calls


def build_first_scenario(repo_root):
    path = write_source(repo_root, AWS_FILE, "K", AWS_SECRET)
    write_allowlist_and_seal(
        repo_root,
        [
            {
                "file": AWS_FILE,
                "type": "AWS Access Key",
                "hashed_secret": sha1_hash(AWS_SECRET),
                "reason": "planted-fixture",
            }
        ],
    )
    return path


def test_exact_sealed_entry_suppresses_aws_key(tmp_path, recorder):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_first_scenario(repo_root)

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []
    allowed = list(field(result, "allowed"))
    assert len(allowed) == 1
    entry = allowed[0]
    assert field(entry, "rule_id") == "AWS Access Key"
    assert field(entry, "file") == AWS_FILE
    assert field(entry, "line") == 1
    assert field(result, "notified") is False
    assert recorder == []


def test_public_constant_entry_suppresses_hex_string(tmp_path, recorder):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_source(repo_root, HEX_FILE, "EMPTY", HEX_SECRET)
    write_allowlist_and_seal(
        repo_root,
        [
            {
                "file": HEX_FILE,
                "type": "Hex High Entropy String",
                "hashed_secret": sha1_hash(HEX_SECRET),
                "reason": "public-constant",
            }
        ],
    )

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []
    allowed = list(field(result, "allowed"))
    assert len(allowed) == 1
    entry = allowed[0]
    assert field(entry, "rule_id") == "Hex High Entropy String"
    assert field(entry, "file") == HEX_FILE
    assert field(entry, "line") == 1


def test_unused_entry_is_reported_and_never_blocks(tmp_path, recorder):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    (repo_root / "README.md").write_text("# Nothing secret here\n", encoding="utf-8")
    write_allowlist_and_seal(
        repo_root,
        [
            {
                "file": "verification/foo/old.py",
                "type": "AWS Access Key",
                "hashed_secret": sha1_hash(AWS_SECRET),
                "reason": "planted-fixture",
            }
        ],
    )

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []
    assert list(field(result, "allowed")) == []
    unused = list(field(result, "unused_allowlist_entries"))
    assert len(unused) == 1
    assert field(unused[0], "file") == "verification/foo/old.py"
    assert field(unused[0], "type") == "AWS Access Key"


def test_scan_files_honors_allowlist_only_with_repo_root(tmp_path, recorder):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    path = build_first_scenario(repo_root)

    with_root = secret_scanner.scan_files([path], repo_root=repo_root)
    without_root = secret_scanner.scan_files([path])

    assert field(with_root, "flagged") is False
    assert field(without_root, "flagged") is True