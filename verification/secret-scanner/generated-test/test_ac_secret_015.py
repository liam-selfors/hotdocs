# hotdocs-criterion: sha256:d78865fe569cc2a0957d15ed981b3404db1c03b35c0204c9a8080d2b0051b196
import hashlib
import json
from pathlib import Path

import pytest

import secret_scanner


PREFIX = "AK" + "IA"
ORIGINAL_KEY = PREFIX + "AAAABBBBCCCCDDDD"
NEW_KEY = PREFIX + "ZZZZYYYYXXXXWWWW"

TEST_X = "verification/foo/test_x.py"
OTHER = "verification/foo/other.py"
AWS = "AWS Access Key"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha1_of(secret):
    return "sha1:" + hashlib.sha1(secret.encode("utf-8")).hexdigest()


def key_line(name, secret):
    return name + " = " + json.dumps(secret) + "\n"


def write_allowlist_and_seal(repo_root, entries):
    data = {"version": 1, "entries": entries}
    raw = (json.dumps(data, indent=2) + "\n").encode("utf-8")
    (repo_root / ".secret-allowlist.json").write_bytes(raw)
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    decisions = repo_root / "specs" / "decisions"
    decisions.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: D1\n"
        "title: Seal the secret allowlist\n"
        "status: ratified\n"
        "owners: [security-team]\n"
        "last_ratified_commit: 0000000\n"
        "allowlist_sha256: " + digest + "\n"
        "---\n"
        "\n"
        "# D1\n"
        "\n"
        "Records the hash of the current secret allowlist.\n"
    )
    (decisions / "D1.md").write_text(text, encoding="utf-8")


def original_entry():
    return {
        "file": TEST_X,
        "type": AWS,
        "hashed_secret": sha1_of(ORIGINAL_KEY),
        "reason": "planted-fixture",
    }


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    target = repo_root / TEST_X
    target.parent.mkdir(parents=True)
    target.write_text(key_line("K", ORIGINAL_KEY), encoding="utf-8")
    write_allowlist_and_seal(repo_root, [original_entry()])

    # Precondition: AC-SECRET-014's first scenario holds (clean, finding allowed).
    base = secret_scanner.scan(repo_root)
    assert field(base, "flagged") is False, field(base, "matches")
    assert field(base, "matches") == []
    allowed = field(base, "allowed")
    assert len(allowed) == 1
    assert field(allowed[0], "file") == TEST_X
    assert field(allowed[0], "line") == 1
    assert field(allowed[0], "rule_id") == AWS
    return repo_root


def test_changed_key_is_flagged_and_entry_unused(repo):
    (repo / TEST_X).write_text(key_line("K", NEW_KEY), encoding="utf-8")
    write_allowlist_and_seal(repo, [original_entry()])

    result = secret_scanner.scan(repo)

    assert field(result, "flagged") is True
    matches = field(result, "matches")
    assert len(matches) == 1, matches
    assert field(matches[0], "file") == TEST_X
    assert field(matches[0], "line") == 1
    assert field(matches[0], "rule_id") == AWS
    assert field(result, "allowed") == []
    unused = field(result, "unused_allowlist_entries")
    assert len(unused) == 1, unused
    assert field(unused[0], "file") == TEST_X
    assert field(unused[0], "type") == AWS


def test_same_key_in_other_file_is_not_suppressed(repo):
    (repo / OTHER).write_text(key_line("K", ORIGINAL_KEY), encoding="utf-8")
    write_allowlist_and_seal(repo, [original_entry()])

    result = secret_scanner.scan(repo)

    matches = field(result, "matches")
    assert len(matches) == 1, matches
    assert field(matches[0], "file") == OTHER
    assert field(matches[0], "line") == 1
    assert field(matches[0], "rule_id") == AWS
    allowed = field(result, "allowed")
    assert len(allowed) == 1, allowed
    assert field(allowed[0], "file") == TEST_X
    assert field(allowed[0], "line") == 1
    assert field(allowed[0], "rule_id") == AWS


def test_second_secret_in_same_file_is_flagged_alone(repo):
    content = key_line("K", ORIGINAL_KEY) + key_line("J", NEW_KEY)
    (repo / TEST_X).write_text(content, encoding="utf-8")
    write_allowlist_and_seal(repo, [original_entry()])

    result = secret_scanner.scan(repo)

    matches = field(result, "matches")
    assert len(matches) == 1, matches
    assert field(matches[0], "file") == TEST_X
    assert field(matches[0], "line") == 2
    assert field(matches[0], "rule_id") == AWS
    assert field(result, "flagged") is True


def test_entry_with_other_type_does_not_suppress(repo):
    entry = original_entry()
    entry["type"] = "Hex High Entropy String"
    write_allowlist_and_seal(repo, [entry])

    result = secret_scanner.scan(repo)

    assert field(result, "flagged") is True
    matches = field(result, "matches")
    found = [
        m for m in matches
        if field(m, "file") == TEST_X
        and field(m, "line") == 1
        and field(m, "rule_id") == AWS
    ]
    assert len(found) == 1, matches