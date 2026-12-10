# hotdocs-criterion: sha256:7a1713ca67ad8a34b4d99b73b147ded58e0babd69dd450fbca091628af333eab
"""AC-SECRET-018: a sealed allowlist suppresses an exact finding; anything
that breaks the seal invalidates the whole allowlist; an empty allowlist
needs no seal (R-SECRET-012)."""

import hashlib
import json

import pytest

import secret_scanner


# Built by concatenation so this test file itself holds no detectable key.
SECRET = "AKIA" + "ABCDEFGHIJKLMNOP"
SECRET_FILE = "verification/foo/t.py"
RULE = "AWS Access Key"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_CACHE_MANAGER = (
    "import dataclasses\n"
    "import datetime\n"
    "\n"
    "\n"
    "@dataclasses.dataclass\n"
    "class CacheKey:\n"
    "    spec_bundle_hash: str\n"
    "    gate_inputs_hash: str\n"
    "    gate_version: str\n"
    "    model_pin: str\n"
    "\n"
    "\n"
    "@dataclasses.dataclass\n"
    "class CachedResult:\n"
    "    gate_type: str\n"
    "    payload: dict\n"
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
    "    return datetime.datetime.now(datetime.timezone.utc).strftime("
    + repr("%Y-%m-%dT%H:%M:%SZ")
    + ")\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {" + repr("entry_count") + ": 0}\n"
)


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    def _no_network(*args, **kwargs):
        raise AssertionError("no webhook is configured; urlopen must not be called")

    monkeypatch.setattr("urllib.request.urlopen", _no_network)


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
    else:
        path.write_text(data, encoding="utf-8")


def _decision(repo, number, status, seal):
    text = (
        "---\n"
        "id: D" + str(number) + "\n"
        "title: Seal the secret allowlist\n"
        "status: " + status + "\n"
        "owners: [pipeline-team]\n"
    )
    if status == "ratified":
        text += "last_ratified_commit: 0000000\n"
    text += "allowlist_sha256: " + seal + "\n"
    text += "---\n\n# D" + str(number) + "\n\nRecords the allowlist hash.\n"
    _write(repo / "specs" / "decisions" / ("D" + str(number) + ".md"), text)


def _allowlist_bytes(entries):
    return (json.dumps({"version": 1, "entries": entries}, indent=2) + "\n").encode("utf-8")


def _seal(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _base_repo(repo):
    _write(repo / "gen" / "cache-manager" / "cache_manager.py", FAKE_CACHE_MANAGER)
    _write(repo / SECRET_FILE, "K = " + repr(SECRET) + "\n")


def _valid_entry():
    return {
        "file": SECRET_FILE,
        "type": RULE,
        "hashed_secret": "sha1:" + hashlib.sha1(SECRET.encode("utf-8")).hexdigest(),
        "reason": "planted-fixture",
    }


def _build(repo, variant):
    _base_repo(repo)
    data = _allowlist_bytes([_valid_entry()])
    seal = _seal(data)

    if variant == "file-changed-one-byte":
        # Sealed on the original bytes, then one byte changed; still valid JSON.
        assert data.endswith(b"\n")
        changed = data[:-1] + b" "
        assert len(changed) == len(data)
        _write(repo / ".secret-allowlist.json", changed)
        _decision(repo, 1, "ratified", seal)
    elif variant == "decision-hash-changed":
        _write(repo / ".secret-allowlist.json", data)
        last = seal[-1]
        other = seal[:-1] + ("0" if last != "0" else "1")
        assert other != seal
        _decision(repo, 1, "ratified", other)
    elif variant == "decision-not-ratified":
        _write(repo / ".secret-allowlist.json", data)
        _decision(repo, 1, "draft", seal)
    elif variant == "no-decision":
        _write(repo / ".secret-allowlist.json", data)
    elif variant == "later-decision-other-hash":
        _write(repo / ".secret-allowlist.json", data)
        _decision(repo, 1, "ratified", seal)
        other = _seal(data + b" ")
        assert other != seal
        _decision(repo, 2, "ratified", other)
    elif variant == "sealed":
        _write(repo / ".secret-allowlist.json", data)
        _decision(repo, 1, "ratified", seal)
    else:  # pragma: no cover
        raise AssertionError(variant)


def _is_secret_finding(item):
    return (
        item.get("rule_id") == RULE
        and item.get("file") == SECRET_FILE
        and item.get("line") == 1
    )


def test_sealed_allowlist_suppresses_the_finding(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _build(repo, "sealed")

    result = secret_scanner.scan(repo)

    matches = field(result, "matches")
    allowed = field(result, "allowed")
    assert field(result, "flagged") is False, matches
    assert matches == []
    assert any(_is_secret_finding(a) for a in allowed), allowed
    assert not any(m.get("rule_id") == "allowlist-invalid" for m in matches)


@pytest.mark.parametrize(
    "variant",
    [
        "file-changed-one-byte",
        "decision-hash-changed",
        "decision-not-ratified",
        "no-decision",
        "later-decision-other-hash",
    ],
)
def test_unsealed_allowlist_is_invalid_and_reports_everything(tmp_path, variant):
    repo = tmp_path / "repo"
    repo.mkdir()
    _build(repo, variant)

    result = secret_scanner.scan(repo)

    matches = field(result, "matches")
    allowed = field(result, "allowed")

    assert field(result, "flagged") is True
    assert any(_is_secret_finding(m) for m in matches), matches
    assert not any(_is_secret_finding(a) for a in allowed), allowed

    invalid = [m for m in matches if m.get("rule_id") == "allowlist-invalid"]
    assert len(invalid) == 1, matches
    assert invalid[0].get("risk_tier") == "high"
    assert invalid[0].get("file") == ".secret-allowlist.json"
    assert invalid[0].get("line") == 1


def test_empty_allowlist_without_decision_is_not_invalid(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _base_repo(repo)
    _write(repo / ".secret-allowlist.json", _allowlist_bytes([]))

    result = secret_scanner.scan(repo)

    matches = field(result, "matches")
    assert not any(m.get("rule_id") == "allowlist-invalid" for m in matches), matches
    assert any(_is_secret_finding(m) for m in matches), matches