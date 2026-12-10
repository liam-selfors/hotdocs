# hotdocs-criterion: sha256:afc185d5206a2ddcb74356e5fd5daf00a3027da7893aa92cb98368ee298b8dc6
"""AC-SECRET-001: a full scan checks every text file of the repository,
skipping only the excluded directories and non-UTF-8 files, and runs the
detect-secrets plugins with no filters."""

from pathlib import Path

import pytest

import secret_scanner


AWS_KEY = "AKIAABCDEFGHIJKLMNOP"
KEY_LINE = "K = " + '"' + AWS_KEY + '"' + "\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _cache_manager_stand_in_source():
    # A stand-in matching cache-manager's documented library interface:
    # every lookup is a miss, and put stores nothing.
    return (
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
        "    now = datetime.datetime.now(datetime.timezone.utc)\n"
        "    return now.strftime(" + repr("%Y-%m-%dT%H:%M:%SZ") + ")\n"
        "\n"
        "\n"
        "def stats(*, repo_root=None):\n"
        "    return dict(entry_count=0)\n"
    )


def _write_text(repo_root, rel, text):
    path = Path(repo_root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _write_bytes(repo_root, rel, data):
    path = Path(repo_root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    root = tmp_path / "repo"
    root.mkdir()
    _write_text(root, "gen/cache-manager/cache_manager.py", _cache_manager_stand_in_source())
    assert not (root / ".secret-allowlist.json").exists()
    return root


def test_key_in_generated_code_is_one_high_risk_match(repo_root):
    _write_text(repo_root, "gen/foo/config.py", KEY_LINE)

    result = secret_scanner.scan(repo_root)

    matches = field(result, "matches")
    assert len(matches) == 1, matches
    match = matches[0]
    assert field(match, "rule_id") == "AWS Access Key"
    assert field(match, "risk_tier") == "high"
    assert field(match, "file") == "gen/foo/config.py"
    assert field(match, "line") == 1
    assert field(result, "flagged") is True


def test_key_found_in_every_directory_without_exceptions(repo_root):
    files = [
        "README.md",
        "notes/n.md",
        "pipeline/p.py",
        "tools/t.py",
        "verification/secret-scanner/generated-test/test_x.py",
    ]
    for rel in files:
        _write_text(repo_root, rel, KEY_LINE)

    result = secret_scanner.scan(repo_root)

    matched_files = {field(m, "file") for m in field(result, "matches")}
    for rel in files:
        assert rel in matched_files, (rel, field(result, "matches"))


def test_excluded_directories_and_non_utf8_files_are_skipped(repo_root):
    for rel in [
        "gen/foo/__pycache__/x.txt",
        ".git/config",
        ".venv/lib/x.py",
        ".hotdocs/x.json",
        ".pytest_cache/x.txt",
        "node_modules/x.js",
    ]:
        _write_text(repo_root, rel, KEY_LINE)
    blob = b"\xff\xfe\x80\x81 " + KEY_LINE.encode("ascii") + b"\xc3\x28\n"
    try:
        blob.decode("utf-8")
        decodes = True
    except UnicodeDecodeError:
        decodes = False
    assert not decodes
    _write_bytes(repo_root, "gen/foo/blob.bin", blob)

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []


def test_keyword_style_lines_are_not_findings(repo_root):
    text = (
        "gate_version=GATE_VERSION\n"
        + '{"secret_scanner": "secret_scanner@0.0.0"}\n'
        + "see verification/spec-linter/BOOTSTRAP.md --retry-feedback=R-TRACK-009\n"
    )
    _write_text(repo_root, "gen/foo/ok.py", text)

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is False
    assert list(field(result, "matches")) == []