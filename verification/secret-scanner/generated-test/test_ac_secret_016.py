# hotdocs-criterion: sha256:6e1811119ce04c4e7fbd7bf260419707bd0386933f03d25adb7f9b301a7246df
"""AC-SECRET-016 (R-SECRET-012): a corrupt allowlist fails closed.

Each scenario builds a fresh repo holding two files with the same AWS key,
an allowlist for one of them sealed by a ratified decision, and then one
corruption. The corrupt allowlist is re-sealed, so the corruption is the only
thing that makes it invalid.
"""

import hashlib
import json

import pytest

import secret_scanner


# Built by concatenation so this test file itself holds no whole key literal.
AWS_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"
AWS_KEY_EXTRA = "AKIA" + "ZZZZYYYYXXXXWWWW"

TEST_FILE = "verification/foo/test_x.py"
GEN_FILE = "gen/foo/c.py"
ALLOWLIST = ".secret-allowlist.json"
AWS_RULE = "AWS Access Key"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha1_hex(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def valid_entry():
    return {
        "file": TEST_FILE,
        "type": AWS_RULE,
        "hashed_secret": "sha1:" + sha1_hex(AWS_KEY),
        "reason": "planted-fixture",
    }


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)


def write_sources(repo_root):
    for rel in (TEST_FILE, GEN_FILE):
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("K = " + repr(AWS_KEY) + "\n", encoding="utf-8")


def write_seal(repo_root, allowlist_bytes):
    digest = hashlib.sha256(allowlist_bytes).hexdigest()
    decisions = repo_root / "specs" / "decisions"
    decisions.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        + "id: D1\n"
        + "title: Seal the secret allowlist\n"
        + "status: ratified\n"
        + "owners: [security-team]\n"
        + "last_ratified_commit: 0000000\n"
        + "allowlist_sha256: sha256:" + digest + "\n"
        + "---\n"
        + "\n"
        + "# D1\n"
        + "\n"
        + "Records the hash of the current allowlist.\n"
    )
    (decisions / "D1.md").write_text(text, encoding="utf-8")


def build_repo(repo_root, allowlist_text):
    write_sources(repo_root)
    if allowlist_text is not None:
        data = allowlist_text.encode("utf-8")
        (repo_root / ALLOWLIST).write_bytes(data)
        write_seal(repo_root, data)


def dump(obj):
    return json.dumps(obj, indent=2) + "\n"


def doc(entries, **extra_top):
    obj = {"version": 1, "entries": entries}
    obj.update(extra_top)
    return dump(obj)


def entry_with(**changes):
    e = valid_entry()
    e.update(changes)
    return e


def entry_without(key):
    e = valid_entry()
    del e[key]
    return e


def _not_json():
    return '{"version": 1, "entries": [' + json.dumps(valid_entry())


SCENARIOS = {
    "not-valid-json": _not_json,
    "extra-top-level-key": lambda: doc([valid_entry()], extra="x"),
    "version-2": lambda: dump({"version": 2, "entries": [valid_entry()]}),
    "entry-extra-key": lambda: doc([entry_with(note="x")]),
    "entry-missing-key": lambda: doc([entry_without("reason")]),
    "reason-other": lambda: doc([entry_with(reason="other")]),
    "hash-without-sha1-prefix": lambda: doc(
        [entry_with(hashed_secret=sha1_hex(AWS_KEY))]
    ),
    "file-dotdot": lambda: doc([entry_with(file="../x.py")]),
    "file-absolute": lambda: doc([entry_with(file="/etc/x")]),
    "file-pattern": lambda: doc([entry_with(file="verification/*.py")]),
    "planted-fixture-under-gen": lambda: doc([entry_with(file=GEN_FILE)]),
    "public-constant-for-aws": lambda: doc([entry_with(reason="public-constant")]),
    "valid-entry-beside-corrupt": lambda: doc(
        [valid_entry(), entry_with(file=GEN_FILE, reason="other")]
    ),
}


def matches_of(result):
    return list(field(result, "matches"))


def has_match(matches, rule_id, file, line=None):
    for m in matches:
        if field(m, "rule_id") == rule_id and field(m, "file") == file:
            if line is None or field(m, "line") == line:
                return True
    return False


def assert_fail_closed(result):
    matches = matches_of(result)
    assert field(result, "flagged") is True

    # Both AWS findings reported: nothing was suppressed.
    assert has_match(matches, AWS_RULE, TEST_FILE, 1), matches
    assert has_match(matches, AWS_RULE, GEN_FILE, 1), matches
    assert list(field(result, "allowed")) == []

    invalid = [m for m in matches if field(m, "rule_id") == "allowlist-invalid"]
    assert len(invalid) == 1, matches
    only = invalid[0]
    assert field(only, "risk_tier") == "high"
    assert field(only, "file") == ALLOWLIST
    assert field(only, "line") == 1


def test_control_valid_sealed_allowlist_is_honored(tmp_path):
    # The setup alone (before any corruption) is a valid, sealed allowlist.
    build_repo(tmp_path, doc([valid_entry()]))
    result = secret_scanner.scan(tmp_path)
    matches = matches_of(result)

    assert not any(field(m, "rule_id") == "allowlist-invalid" for m in matches)
    assert not has_match(matches, AWS_RULE, TEST_FILE)
    assert has_match(matches, AWS_RULE, GEN_FILE, 1)
    allowed = list(field(result, "allowed"))
    assert any(
        field(a, "file") == TEST_FILE and field(a, "rule_id") == AWS_RULE
        for a in allowed
    ), allowed


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_corrupt_allowlist_fails_closed(tmp_path, name):
    build_repo(tmp_path, SCENARIOS[name]())
    result = secret_scanner.scan(tmp_path)
    assert_fail_closed(result)


def test_extra_key_holding_a_secret_is_scanned(tmp_path):
    build_repo(tmp_path, doc([valid_entry()], extra=AWS_KEY_EXTRA))
    result = secret_scanner.scan(tmp_path)
    assert_fail_closed(result)
    assert has_match(matches_of(result), AWS_RULE, ALLOWLIST), matches_of(result)


def test_absent_allowlist_allows_nothing(tmp_path):
    build_repo(tmp_path, None)
    result = secret_scanner.scan(tmp_path)
    matches = matches_of(result)

    assert field(result, "flagged") is True
    assert not any(field(m, "rule_id") == "allowlist-invalid" for m in matches)
    assert list(field(result, "allowed")) == []
    assert has_match(matches, AWS_RULE, TEST_FILE, 1)
    assert has_match(matches, AWS_RULE, GEN_FILE, 1)