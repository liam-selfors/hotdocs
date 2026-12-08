# hotdocs-criterion: sha256:33bed2e1e3f207c5a4f71c43a4d9799b8c8756598829d7010ea771076d4a9e6d
"""AC-SECRET-017: propose(repo_root) returns a complete allowlist proposal."""

import hashlib
import json
from pathlib import Path

import pytest

import secret_scanner


# Secrets are assembled from pieces so this file embeds no detectable literal.
T_KEY = "AKIA" + "ABCDEFGH" + "IJKLMNOP"
C_KEY = "AKIA" + "ZZZZYYYY" + "XXXXWWWW"
EMPTY_TREE = "4b825dc642" + "cb6eb9a060" + "e54bf8d692" + "88fbee4904"

AWS = "AWS Access Key"
HEX = "Hex High Entropy String"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha1_of(secret):
    return "sha1:" + hashlib.sha1(secret.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root):
    write(repo_root / "verification" / "foo" / "t.py", "K = " + repr(T_KEY) + "\n")
    write(repo_root / "gen" / "foo" / "g.py", "EMPTY = " + repr(EMPTY_TREE) + "\n")
    write(repo_root / "gen" / "foo" / "c.py", "C = " + repr(C_KEY) + "\n")
    return repo_root


def entry_dict(entry):
    return {
        "file": field(entry, "file"),
        "type": field(entry, "type"),
        "hashed_secret": field(entry, "hashed_secret"),
        "reason": field(entry, "reason"),
    }


def ineligible_dict(item):
    return {
        "file": field(item, "file"),
        "line": field(item, "line"),
        "rule_id": field(item, "rule_id"),
    }


EXPECTED_ENTRIES = [
    {
        "file": "gen/foo/g.py",
        "type": HEX,
        "hashed_secret": sha1_of(EMPTY_TREE),
        "reason": "public-constant",
    },
    {
        "file": "verification/foo/t.py",
        "type": AWS,
        "hashed_secret": sha1_of(T_KEY),
        "reason": "planted-fixture",
    },
]

EXPECTED_INELIGIBLE = [{"file": "gen/foo/c.py", "line": 1, "rule_id": AWS}]


def test_propose_returns_new_entries_and_ineligible_without_writing(tmp_path):
    repo_root = build_repo(tmp_path)

    proposal = secret_scanner.propose(repo_root)

    allowlist = field(proposal, "allowlist")
    assert field(allowlist, "version") == 1
    entries = [entry_dict(e) for e in field(allowlist, "entries")]
    assert entries == EXPECTED_ENTRIES

    ineligible = [ineligible_dict(i) for i in field(proposal, "ineligible")]
    assert ineligible == EXPECTED_INELIGIBLE

    assert not (repo_root / ".secret-allowlist.json").exists()


def test_propose_keeps_existing_sealed_entry_once(tmp_path):
    repo_root = build_repo(tmp_path)

    existing = {
        "version": 1,
        "entries": [
            {
                "file": "verification/foo/t.py",
                "type": AWS,
                "hashed_secret": sha1_of(T_KEY),
                "reason": "planted-fixture",
            }
        ],
    }
    allowlist_path = repo_root / ".secret-allowlist.json"
    allowlist_bytes = (json.dumps(existing, indent=2) + "\n").encode("utf-8")
    allowlist_path.write_bytes(allowlist_bytes)
    seal = "sha256:" + hashlib.sha256(allowlist_bytes).hexdigest()

    write(
        repo_root / "specs" / "decisions" / "D1.md",
        "---\n"
        + "id: D1\n"
        + "title: Seal the secret allowlist\n"
        + "status: ratified\n"
        + "last_ratified_commit: 0000000\n"
        + "owners: [pipeline-team]\n"
        + "allowlist_sha256: " + seal + "\n"
        + "---\n"
        + "\n"
        + "# D1\n"
        + "\n"
        + "Seals the secret allowlist.\n",
    )

    proposal = secret_scanner.propose(repo_root)

    entries = [entry_dict(e) for e in field(field(proposal, "allowlist"), "entries")]
    matching = [
        e
        for e in entries
        if e["file"] == "verification/foo/t.py"
        and e["type"] == AWS
        and e["hashed_secret"] == sha1_of(T_KEY)
    ]
    assert len(matching) == 1

    # propose writes nothing: the existing allowlist is untouched.
    assert allowlist_path.read_bytes() == allowlist_bytes


def test_propose_raises_on_invalid_allowlist(tmp_path):
    repo_root = build_repo(tmp_path)
    invalid = {
        "version": 1,
        "entries": [
            {
                "file": "verification/foo/t.py",
                "type": AWS,
                "hashed_secret": "sha1:" + "0" * 40,
                "reason": "bogus",
            }
        ],
    }
    allowlist_path = repo_root / ".secret-allowlist.json"
    allowlist_bytes = (json.dumps(invalid) + "\n").encode("utf-8")
    allowlist_path.write_bytes(allowlist_bytes)

    with pytest.raises(secret_scanner.AllowlistInvalidError):
        secret_scanner.propose(repo_root)

    assert allowlist_path.read_bytes() == allowlist_bytes


def test_main_propose_exit_codes_and_json(tmp_path, capsys):
    repo_root = build_repo(tmp_path)

    code = secret_scanner.main(["propose", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    assert set(doc.keys()) == {"allowlist", "ineligible"}
    assert doc["allowlist"]["version"] == 1
    assert [entry_dict(e) for e in doc["allowlist"]["entries"]] == EXPECTED_ENTRIES
    assert [ineligible_dict(i) for i in doc["ineligible"]] == EXPECTED_INELIGIBLE
    assert not (repo_root / ".secret-allowlist.json").exists()

    (repo_root / "gen" / "foo" / "c.py").unlink()

    code = secret_scanner.main(["propose", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 0
    doc = json.loads(out)
    assert set(doc.keys()) == {"allowlist", "ineligible"}
    assert doc["ineligible"] == []
    assert [entry_dict(e) for e in doc["allowlist"]["entries"]] == EXPECTED_ENTRIES
    assert not (repo_root / ".secret-allowlist.json").exists()