# hotdocs-criterion: sha256:85a0c83e18dae996d1fb5cd4fbc6f03bfd6481dec7893fd323098a26d4d0ad84
import hashlib
import json
from pathlib import Path

import pytest

import secret_scanner


# Keys are assembled at run time so this test file itself carries no
# literal that a detector would flag.
ORIGINAL_KEY = "AKIA" + "AAAABBBBCCCCDDDD"
NEW_KEY = "AKIA" + "ZZZZYYYYXXXXWWWW"

TEST_X = "verification/foo/test_x.py"
OTHER = "verification/foo/other.py"
AWS = "AWS Access Key"
HEX = "Hex High Entropy String"


CACHE_FAKE = '''
from dataclasses import dataclass
from datetime import datetime, timezone


class SchemaValidationError(ValueError):
    pass


class Miss:
    def __eq__(self, other):
        return isinstance(other, Miss)

    def __hash__(self):
        return 0


@dataclass
class CacheKey:
    spec_bundle_hash: str
    gate_inputs_hash: str
    gate_version: str
    model_pin: str


@dataclass
class CachedResult:
    gate_type: str
    payload: dict
    stored_at: str


def get(cache_key, *, repo_root=None):
    return Miss()


def put(cache_key, result, *, repo_root=None):
    return None


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def stats(*, repo_root=None):
    return {"entry_count": 0}


def main(argv=None):
    return 0
'''


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _seal(repo_root):
    data = (repo_root / ".secret-allowlist.json").read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    text = (
        "---\n"
        + "id: D1\n"
        + "title: Seal the secret allowlist\n"
        + "status: ratified\n"
        + "owners: [test-team]\n"
        + "last_ratified_commit: 0000000\n"
        + "allowlist_sha256: sha256:" + digest + "\n"
        + "---\n"
        + "\n"
        + "# D1\n"
        + "\n"
        + "Seals the allowlist.\n"
    )
    _write(repo_root / "specs" / "decisions" / "D1.md", text)


def _write_allowlist(repo_root, entry_type):
    entry = {
        "file": TEST_X,
        "type": entry_type,
        "hashed_secret": "sha1:" + hashlib.sha1(ORIGINAL_KEY.encode("utf-8")).hexdigest(),
        "reason": "planted-fixture",
    }
    doc = {"version": 1, "entries": [entry]}
    _write(repo_root / ".secret-allowlist.json", json.dumps(doc, indent=2) + "\n")
    _seal(repo_root)


def build_repo(repo_root, test_x_lines, entry_type=AWS, other_text=None):
    _write(
        repo_root / "gen" / "cache-manager" / "cache_manager.py", CACHE_FAKE
    )
    _write(repo_root / TEST_X, "".join(line + "\n" for line in test_x_lines))
    if other_text is not None:
        _write(repo_root / OTHER, other_text)
    _write_allowlist(repo_root, entry_type)
    return repo_root


def _matches(result):
    return list(field(result, "matches"))


def _loc(item):
    return (field(item, "file"), field(item, "line"))


def test_changed_key_is_flagged_and_entry_unused(tmp_path):
    repo_root = build_repo(tmp_path, ["K = " + repr(NEW_KEY)])

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is True
    matches = _matches(result)
    assert matches, matches
    assert {_loc(m) for m in matches} == {(TEST_X, 1)}
    assert any(field(m, "rule_id") == AWS for m in matches), matches
    assert list(field(result, "allowed")) == []
    unused = list(field(result, "unused_allowlist_entries"))
    assert any(
        field(u, "file") == TEST_X and field(u, "type") == AWS for u in unused
    ), unused


def test_same_key_in_other_file_is_not_suppressed(tmp_path):
    repo_root = build_repo(
        tmp_path,
        ["K = " + repr(ORIGINAL_KEY)],
        other_text="K = " + repr(ORIGINAL_KEY) + "\n",
    )

    result = secret_scanner.scan(repo_root)

    matches = _matches(result)
    assert len(matches) == 1, matches
    assert field(matches[0], "file") == OTHER
    assert field(matches[0], "line") == 1
    allowed = list(field(result, "allowed"))
    assert any(
        field(a, "file") == TEST_X
        and field(a, "line") == 1
        and field(a, "rule_id") == AWS
        for a in allowed
    ), allowed


def test_second_line_in_same_file_is_flagged_alone(tmp_path):
    repo_root = build_repo(
        tmp_path,
        ["K = " + repr(ORIGINAL_KEY), "J = " + repr(NEW_KEY)],
    )

    result = secret_scanner.scan(repo_root)

    matches = _matches(result)
    assert len(matches) == 1, matches
    assert field(matches[0], "file") == TEST_X
    assert field(matches[0], "line") == 2
    assert field(matches[0], "rule_id") == AWS


def test_entry_with_other_type_does_not_suppress(tmp_path):
    repo_root = build_repo(
        tmp_path, ["K = " + repr(ORIGINAL_KEY)], entry_type=HEX
    )

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is True
    matches = _matches(result)
    assert any(
        field(m, "file") == TEST_X
        and field(m, "line") == 1
        and field(m, "rule_id") == AWS
        for m in matches
    ), matches