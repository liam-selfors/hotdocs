# hotdocs-criterion: sha256:a4909275692981d0e7642c5d92dce63cb6f03539e47dd5dc8fc6452af8522ca0
"""AC-SECRET-008: precommit scan_files is scoped to the given files, applies
the allowlist when given a repo_root, and never touches cache-manager."""

import hashlib
import json
from pathlib import Path

import secret_scanner


LOG_ENV = "SECRET_SCANNER_AC008_CACHE_LOG"

# Built by concatenation so this test file itself carries no detectable key.
ALLOWED_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"
FLAGGED_KEY = "AKIA" + "ZZZZYYYYXXXXWWWW"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _cache_manager_stand_in_source():
    # A recording stand-in matching cache-manager's documented interface.
    # It reads its log path from an environment variable, embedding no path.
    lines = [
        "import os",
        "from dataclasses import dataclass",
        "",
        "",
        "def _record(name):",
        "    path = os.environ.get(" + repr(LOG_ENV) + ")",
        "    if path:",
        "        with open(path, 'a', encoding='utf-8') as fh:",
        "            fh.write(name + '\\n')",
        "",
        "",
        "class SchemaValidationError(ValueError):",
        "    pass",
        "",
        "",
        "class Miss:",
        "    def __eq__(self, other):",
        "        return isinstance(other, Miss)",
        "",
        "    def __hash__(self):",
        "        return 0",
        "",
        "",
        "@dataclass",
        "class CacheKey:",
        "    spec_bundle_hash: str",
        "    gate_inputs_hash: str",
        "    gate_version: str",
        "    model_pin: str",
        "",
        "    def __post_init__(self):",
        "        _record('CacheKey')",
        "",
        "",
        "@dataclass",
        "class CachedResult:",
        "    gate_type: str",
        "    payload: dict",
        "    stored_at: str",
        "",
        "    def __post_init__(self):",
        "        _record('CachedResult')",
        "",
        "",
        "def get(cache_key, *, repo_root=None):",
        "    _record('get')",
        "    return Miss()",
        "",
        "",
        "def put(cache_key, result, *, repo_root=None):",
        "    _record('put')",
        "    return None",
        "",
        "",
        "def now_iso():",
        "    _record('now_iso')",
        "    return '2026-01-01T00:00:00Z'",
        "",
        "",
        "def stats(*, repo_root=None):",
        "    _record('stats')",
        "    return {'entry_count': 0}",
        "",
    ]
    return "\n".join(lines)


def _build_repo(repo_root):
    # Fixture source files.
    allowed_file = repo_root / "verification" / "foo" / "t.py"
    allowed_file.parent.mkdir(parents=True, exist_ok=True)
    allowed_file.write_text("K = " + json.dumps(ALLOWED_KEY) + "\n", encoding="utf-8")

    flagged_file = repo_root / "src" / "c.py"
    flagged_file.parent.mkdir(parents=True, exist_ok=True)
    flagged_file.write_text("C = " + json.dumps(FLAGGED_KEY) + "\n", encoding="utf-8")

    # Allowlist covering the verification fixture's key.
    allowlist = {
        "version": 1,
        "entries": [
            {
                "file": "verification/foo/t.py",
                "type": "AWS Access Key",
                "hashed_secret": "sha1:" + hashlib.sha1(ALLOWED_KEY.encode("utf-8")).hexdigest(),
                "reason": "planted-fixture",
            }
        ],
    }
    allowlist_path = repo_root / ".secret-allowlist.json"
    allowlist_path.write_text(json.dumps(allowlist, indent=2) + "\n", encoding="utf-8")

    # Seal: a decision whose frontmatter carries the allowlist's sha256.
    digest = hashlib.sha256(allowlist_path.read_bytes()).hexdigest()
    decisions = repo_root / "specs" / "decisions"
    decisions.mkdir(parents=True, exist_ok=True)
    decision_text = (
        "---\n"
        + "id: D1\n"
        + "title: Seal the secret allowlist\n"
        + "status: ratified\n"
        + "last_ratified_commit: 0000000\n"
        + "owners: [pipeline-team]\n"
        + "allowlist_sha256: sha256:" + digest + "\n"
        + "---\n"
        + "\n"
        + "# D1\n"
        + "\n"
        + "Seals `.secret-allowlist.json`.\n"
    )
    (decisions / "D1.md").write_text(decision_text, encoding="utf-8")

    # Recording cache-manager stand-in, flat-module shape.
    cm_dir = repo_root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True, exist_ok=True)
    (cm_dir / "cache_manager.py").write_text(_cache_manager_stand_in_source(), encoding="utf-8")

    return allowed_file, flagged_file


def test_ac_secret_008_precommit_scoped_allowlisted_no_cache(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "cache_calls.log"
    monkeypatch.setenv(LOG_ENV, str(log_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)

    allowed_file, flagged_file = _build_repo(repo_root)

    result = secret_scanner.scan_files([allowed_file, flagged_file], repo_root=repo_root)

    assert field(result, "scope") == "precommit"

    matches = field(result, "matches")
    assert len(matches) >= 1, matches
    match_files = [field(m, "file") for m in matches]
    assert all(f == "src/c.py" for f in match_files), match_files

    allowed = field(result, "allowed")
    allowed_files = [field(a, "file") for a in allowed]
    assert "verification/foo/t.py" in allowed_files, allowed
    assert all(f == "verification/foo/t.py" for f in allowed_files), allowed

    recorded = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert recorded.strip() == "", "cache-manager stand-in was called: " + repr(recorded)