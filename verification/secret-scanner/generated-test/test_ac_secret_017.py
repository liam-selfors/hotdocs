# hotdocs-criterion: sha256:576990414f89e9a030c216dc7c3fb2b2bee635eec126e1e177c9fb2e53338c09
import hashlib
import json
from pathlib import Path

import pytest

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# Stand-in secrets are assembled at run time so this test file itself holds
# no literal a detector would flag.
KEY_T = "AKIA" + "ABCDEFGHIJKLMNOP"
KEY_C = "AKIA" + "ZZZZ" + "YYYY" + "XXXX" + "WWWW"
# git's empty-tree object id: the SHA-1 of b"tree 0\x00".
EMPTY_TREE = hashlib.sha1(b"tree 0\x00").hexdigest()

ENTRY_KEYS = ("file", "type", "hashed_secret", "reason")
ALLOWLIST_NAME = ".secret-allowlist.json"


def sha1_ref(secret):
    return "sha1:" + hashlib.sha1(secret.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_repo(root):
    write(root / "verification" / "foo" / "t.py", "K = " + repr(KEY_T) + "\n")
    write(root / "gen" / "foo" / "g.py", "EMPTY = " + repr(EMPTY_TREE) + "\n")
    write(root / "gen" / "foo" / "c.py", "C = " + repr(KEY_C) + "\n")


def entry_t():
    return {
        "file": "verification/foo/t.py",
        "type": "AWS Access Key",
        "hashed_secret": sha1_ref(KEY_T),
        "reason": "planted-fixture",
    }


def entry_g():
    return {
        "file": "gen/foo/g.py",
        "type": "Hex High Entropy String",
        "hashed_secret": sha1_ref(EMPTY_TREE),
        "reason": "public-constant",
    }


def expected_ineligible():
    return [{"file": "gen/foo/c.py", "line": 1, "rule_id": "AWS Access Key"}]


def entries_of(proposal):
    allowlist = field(proposal, "allowlist")
    return [{k: field(e, k) for k in ENTRY_KEYS} for e in field(allowlist, "entries")]


def ineligible_of(proposal):
    return [
        {k: field(i, k) for k in ("file", "line", "rule_id")}
        for i in field(proposal, "ineligible")
    ]


def snapshot(root):
    return sorted(
        (str(p.relative_to(root)), p.read_bytes())
        for p in root.rglob("*")
        if p.is_file()
    )


def test_propose_returns_new_entries_and_ineligible_without_writing(tmp_path):
    root = tmp_path
    make_repo(root)
    before = snapshot(root)

    proposal = secret_scanner.propose(root)

    assert entries_of(proposal) == [entry_g(), entry_t()]
    assert ineligible_of(proposal) == expected_ineligible()
    assert not (root / ALLOWLIST_NAME).exists()
    assert snapshot(root) == before


def test_propose_keeps_existing_sealed_entry_once(tmp_path):
    root = tmp_path
    make_repo(root)
    allowlist_bytes = (
        json.dumps({"version": 1, "entries": [entry_t()]}, indent=2) + "\n"
    ).encode("utf-8")
    (root / ALLOWLIST_NAME).write_bytes(allowlist_bytes)
    seal = "sha256:" + hashlib.sha256(allowlist_bytes).hexdigest()
    write(
        root / "specs" / "decisions" / "D900.md",
        "---\n"
        + "id: D900\n"
        + "title: Seal the secret allowlist\n"
        + "status: ratified\n"
        + "owners: [secops]\n"
        + "last_ratified_commit: 0000000\n"
        + "allowlist_sha256: " + seal + "\n"
        + "---\n"
        + "\n"
        + "# D900\n"
        + "\n"
        + "Seals the secret allowlist.\n",
    )

    proposal = secret_scanner.propose(root)

    entries = entries_of(proposal)
    t_entries = [e for e in entries if e["file"] == "verification/foo/t.py"]
    assert t_entries == [entry_t()]
    assert (root / ALLOWLIST_NAME).read_bytes() == allowlist_bytes


def test_propose_raises_on_invalid_allowlist(tmp_path):
    root = tmp_path
    make_repo(root)
    invalid = (json.dumps({"version": 2, "entries": []}) + "\n").encode("utf-8")
    (root / ALLOWLIST_NAME).write_bytes(invalid)

    with pytest.raises(secret_scanner.AllowlistInvalidError):
        secret_scanner.propose(root)

    assert (root / ALLOWLIST_NAME).read_bytes() == invalid


def test_main_propose_exit_codes_and_json(tmp_path, capsys):
    root = tmp_path
    make_repo(root)

    code = secret_scanner.main(["propose", "--repo-root=" + str(root)])
    out = capsys.readouterr().out

    assert code == 1
    doc = json.loads(out)
    assert set(doc.keys()) == {"allowlist", "ineligible"}
    assert entries_of(doc) == [entry_g(), entry_t()]
    assert ineligible_of(doc) == expected_ineligible()
    assert not (root / ALLOWLIST_NAME).exists()

    (root / "gen" / "foo" / "c.py").unlink()

    code = secret_scanner.main(["propose", "--repo-root=" + str(root)])
    out = capsys.readouterr().out

    assert code == 0
    doc = json.loads(out)
    assert set(doc.keys()) == {"allowlist", "ineligible"}
    assert ineligible_of(doc) == []