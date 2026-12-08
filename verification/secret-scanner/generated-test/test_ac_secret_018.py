# hotdocs-criterion: sha256:2f431093724cf93a7990df7dfad744db23ad8ffa712b6de2102b7a9733248fe8
"""AC-SECRET-018: the allowlist is honored only when sealed by the
highest-numbered ratified decision carrying its exact SHA-256 (R-SECRET-012)."""

import hashlib
import json
from pathlib import Path

import pytest

import secret_scanner


# Built by concatenation so this test file itself holds no full key literal.
SECRET = "AKIA" + "ABCDEFGHIJKLMNOP"
TARGET_FILE = "verification/foo/t.py"
RULE = "AWS Access Key"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_CACHE_MANAGER = (
    "from dataclasses import dataclass\n"
    "from datetime import datetime, timezone\n"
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
    "    return datetime.now(timezone.utc).strftime(" + repr("%Y-%m-%dT%H:%M:%SZ") + ")\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {" + repr("entry_count") + ": 0}\n"
)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)


def write_fake_cache_manager(repo_root: Path):
    d = repo_root / "gen" / "cache-manager"
    d.mkdir(parents=True, exist_ok=True)
    (d / "cache_manager.py").write_text(FAKE_CACHE_MANAGER, encoding="utf-8")


def write_target(repo_root: Path):
    p = repo_root / TARGET_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("K = " + json.dumps(SECRET) + "\n", encoding="utf-8")


def allowlist_bytes(entries):
    doc = {"version": 1, "entries": entries}
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def valid_entry():
    return {
        "file": TARGET_FILE,
        "type": RULE,
        "hashed_secret": "sha1:" + hashlib.sha1(SECRET.encode("utf-8")).hexdigest(),
        "reason": "planted-fixture",
    }


def sha256_of(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def write_decision(repo_root: Path, number: int, status: str, seal: str):
    d = repo_root / "specs" / "decisions"
    d.mkdir(parents=True, exist_ok=True)
    did = "D" + str(number)
    lines = [
        "---",
        "id: " + did,
        "title: Seal the secret allowlist",
        "status: " + status,
        "owners: [security-team]",
    ]
    if status == "ratified":
        lines.append("last_ratified_commit: 0000000")
    lines.append("allowlist_sha256: " + seal)
    lines.append("---")
    lines.append("")
    lines.append("# " + did)
    lines.append("")
    lines.append("Records the hash of the reviewed allowlist.")
    lines.append("")
    (d / (did + ".md")).write_text("\n".join(lines), encoding="utf-8")


def base_repo(repo_root: Path):
    write_fake_cache_manager(repo_root)
    write_target(repo_root)


def invalid_matches(result):
    return [m for m in field(result, "matches") if field(m, "rule_id") == "allowlist-invalid"]


def target_matches(result):
    return [
        m
        for m in field(result, "matches")
        if field(m, "rule_id") == RULE and field(m, "file") == TARGET_FILE
    ]


def test_sealed_allowlist_allows_finding(tmp_path):
    base_repo(tmp_path)
    data = allowlist_bytes([valid_entry()])
    (tmp_path / ".secret-allowlist.json").write_bytes(data)
    write_decision(tmp_path, 1, "ratified", sha256_of(data))

    result = secret_scanner.scan(tmp_path)

    assert field(result, "flagged") is False
    assert field(result, "matches") == []
    allowed = field(result, "allowed")
    assert any(
        field(a, "rule_id") == RULE and field(a, "file") == TARGET_FILE for a in allowed
    )
    assert invalid_matches(result) == []


VARIANTS = [
    "file_changed_one_byte",
    "decision_hash_changed",
    "decision_not_ratified",
    "no_decision",
    "ratified_d2_other_hash",
]


@pytest.mark.parametrize("variant", VARIANTS)
def test_unsealed_allowlist_is_invalid(tmp_path, variant):
    base_repo(tmp_path)
    data = allowlist_bytes([valid_entry()])
    seal = sha256_of(data)
    written = data

    if variant == "file_changed_one_byte":
        # Replace the trailing newline with a space: still valid JSON, one byte differs.
        written = data[:-1] + b" "
        assert len(written) == len(data) and written != data
        write_decision(tmp_path, 1, "ratified", seal)
    elif variant == "decision_hash_changed":
        last = seal[-1]
        flipped = "0" if last != "0" else "1"
        write_decision(tmp_path, 1, "ratified", seal[:-1] + flipped)
    elif variant == "decision_not_ratified":
        write_decision(tmp_path, 1, "draft", seal)
    elif variant == "no_decision":
        pass
    elif variant == "ratified_d2_other_hash":
        write_decision(tmp_path, 1, "ratified", seal)
        other = sha256_of(data + b"\n")
        assert other != seal
        write_decision(tmp_path, 2, "ratified", other)
    else:  # pragma: no cover
        raise AssertionError(variant)

    (tmp_path / ".secret-allowlist.json").write_bytes(written)

    result = secret_scanner.scan(tmp_path)

    assert field(result, "flagged") is True
    assert len(target_matches(result)) >= 1, field(result, "matches")
    assert not any(
        field(a, "file") == TARGET_FILE for a in field(result, "allowed")
    )
    inv = invalid_matches(result)
    assert len(inv) == 1, field(result, "matches")
    m = inv[0]
    assert field(m, "risk_tier") == "high"
    assert field(m, "file") == ".secret-allowlist.json"
    assert field(m, "line") == 1


def test_empty_allowlist_needs_no_seal(tmp_path):
    base_repo(tmp_path)
    (tmp_path / ".secret-allowlist.json").write_bytes(allowlist_bytes([]))

    result = secret_scanner.scan(tmp_path)

    assert invalid_matches(result) == []