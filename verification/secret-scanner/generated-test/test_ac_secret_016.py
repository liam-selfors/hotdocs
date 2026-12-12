# hotdocs-criterion: sha256:78e16cbfc0af191dc153689c8e856907f61c9bbc986c3da667a2d932d700d147
"""AC-SECRET-016: a corrupt or unsealed allowlist fails closed (R-SECRET-012)."""

import hashlib
import json
import urllib.request

import pytest

import secret_scanner


# Built by concatenation so this test file itself carries no detectable key.
SECRET = "AKIA" + "ABCDEFGHIJKLMNOP"
SECRET2 = "AKIA" + "ZZZZYYYYXXXXWWWW"
SECRET_SHA1 = hashlib.sha1(SECRET.encode("utf-8")).hexdigest()

TEST_FILE = "verification/foo/test_x.py"
GEN_FILE = "gen/foo/c.py"
ALLOWLIST = ".secret-allowlist.json"
AWS = "AWS Access Key"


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
    "    payload: object\n"
    "    stored_at: str\n"
    "\n"
    "\n"
    "class Miss:\n"
    "    payload = None\n"
    "\n"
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
    raise AssertionError("no webhook is configured; urlopen must not be called")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.setattr(urllib.request, "urlopen", _no_network)

    root = tmp_path / "repo"
    root.mkdir()
    line = "K = " + repr(SECRET) + "\n"
    for rel in (TEST_FILE, GEN_FILE):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(line, encoding="utf-8")

    cm = root / "gen" / "cache-manager" / "cache_manager.py"
    cm.parent.mkdir(parents=True, exist_ok=True)
    cm.write_text(FAKE_CACHE_MANAGER, encoding="utf-8")
    return root


def base_entry():
    return {
        "file": TEST_FILE,
        "type": AWS,
        "hashed_secret": "sha1:" + SECRET_SHA1,
        "reason": "planted-fixture",
    }


def base_doc():
    return {"version": 1, "entries": [base_entry()]}


def to_bytes(doc):
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def write_sealed(root, data):
    (root / ALLOWLIST).write_bytes(data)
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    decisions = root / "specs" / "decisions"
    decisions.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: D1\n"
        "title: Seal the secret allowlist\n"
        "status: ratified\n"
        "owners: [test-team]\n"
        "last_ratified_commit: 0000000\n"
        "allowlist_sha256: " + digest + "\n"
        "---\n"
        "\n"
        "# D1\n"
        "\n"
        "Records the allowlist hash.\n"
    )
    (decisions / "D1.md").write_text(text, encoding="utf-8")


# ---- corruptions -----------------------------------------------------------

def c_not_json():
    good = json.dumps(base_doc(), indent=2)
    return good[:-1].encode("utf-8")


def c_top_extra_key():
    d = base_doc()
    d["extra"] = "x"
    return to_bytes(d)


def c_version_2():
    d = base_doc()
    d["version"] = 2
    return to_bytes(d)


def c_entry_extra_key():
    d = base_doc()
    d["entries"][0]["note"] = "x"
    return to_bytes(d)


def c_entry_missing_key():
    d = base_doc()
    del d["entries"][0]["reason"]
    return to_bytes(d)


def c_reason_other():
    d = base_doc()
    d["entries"][0]["reason"] = "other"
    return to_bytes(d)


def c_hash_no_prefix():
    d = base_doc()
    d["entries"][0]["hashed_secret"] = SECRET_SHA1
    return to_bytes(d)


def c_file(value):
    def build():
        d = base_doc()
        d["entries"][0]["file"] = value
        return to_bytes(d)
    return build


def c_planted_fixture_in_gen():
    d = base_doc()
    d["entries"][0]["file"] = GEN_FILE
    return to_bytes(d)


def c_public_constant_aws():
    d = base_doc()
    d["entries"][0]["reason"] = "public-constant"
    return to_bytes(d)


def c_second_valid_beside_corrupt():
    corrupt = base_entry()
    corrupt["file"] = "verification/foo/other.py"
    corrupt["reason"] = "other"
    d = {"version": 1, "entries": [corrupt, base_entry()]}
    return to_bytes(d)


def c_extra_key_with_secret():
    d = base_doc()
    d["extra"] = SECRET2
    return to_bytes(d)


CORRUPTIONS = [
    ("not-valid-json", c_not_json),
    ("top-level-extra-key", c_top_extra_key),
    ("version-2", c_version_2),
    ("entry-extra-key", c_entry_extra_key),
    ("entry-missing-key", c_entry_missing_key),
    ("reason-other", c_reason_other),
    ("hashed-secret-no-prefix", c_hash_no_prefix),
    ("file-dotdot", c_file("../x.py")),
    ("file-absolute", c_file("/etc/x")),
    ("file-glob", c_file("verification/*.py")),
    ("planted-fixture-under-gen", c_planted_fixture_in_gen),
    ("public-constant-aws", c_public_constant_aws),
    ("second-valid-beside-corrupt", c_second_valid_beside_corrupt),
    ("extra-key-holding-aws-key", c_extra_key_with_secret),
]


def _matches(result):
    return list(field(result, "matches"))


def _aws_files(matches):
    return {
        field(m, "file")
        for m in matches
        if field(m, "rule_id") == AWS
    }


def _assert_fail_closed(result):
    assert field(result, "flagged") is True

    matches = _matches(result)
    aws_files = _aws_files(matches)
    assert TEST_FILE in aws_files, matches
    assert GEN_FILE in aws_files, matches

    for rel in (TEST_FILE, GEN_FILE):
        hits = [
            m for m in matches
            if field(m, "rule_id") == AWS and field(m, "file") == rel
        ]
        assert any(field(m, "line") == 1 for m in hits), hits

    invalid = [m for m in matches if field(m, "rule_id") == "allowlist-invalid"]
    assert len(invalid) == 1, matches
    m = invalid[0]
    assert field(m, "risk_tier") == "high"
    assert field(m, "file") == ALLOWLIST
    assert field(m, "line") == 1

    # No entry is honored.
    assert list(field(result, "allowed")) == []


@pytest.mark.parametrize(
    "build", [c for _, c in CORRUPTIONS], ids=[n for n, _ in CORRUPTIONS]
)
def test_corrupt_allowlist_fails_closed(repo, build):
    write_sealed(repo, build())

    result = secret_scanner.scan(repo)

    _assert_fail_closed(result)


def test_allowlist_is_itself_scanned(repo):
    write_sealed(repo, c_extra_key_with_secret())

    result = secret_scanner.scan(repo)

    _assert_fail_closed(result)
    matches = _matches(result)
    assert ALLOWLIST in _aws_files(matches), matches


def test_control_uncorrupted_sealed_allowlist_is_valid(repo):
    # Guards the scenarios above: only the named corruption invalidates.
    write_sealed(repo, to_bytes(base_doc()))

    result = secret_scanner.scan(repo)

    matches = _matches(result)
    assert not any(field(m, "rule_id") == "allowlist-invalid" for m in matches), matches
    allowed_files = {field(a, "file") for a in field(result, "allowed")}
    assert TEST_FILE in allowed_files


def test_absent_allowlist_allows_nothing(repo):
    assert not (repo / ALLOWLIST).exists()

    result = secret_scanner.scan(repo)

    assert field(result, "flagged") is True
    matches = _matches(result)
    assert not any(field(m, "rule_id") == "allowlist-invalid" for m in matches), matches
    assert list(field(result, "allowed")) == []