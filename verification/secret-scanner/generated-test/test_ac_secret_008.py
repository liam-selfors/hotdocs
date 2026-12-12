# hotdocs-criterion: sha256:849fa5fa62f70b1a5cc0fea7a1088412d85bfb7d7039fb323ba5af777f6cccb1
import hashlib
import json
import os
from pathlib import Path

import secret_scanner


LOG_ENV = "SECRET_SCANNER_TEST_CACHE_LOG"

# Built by concatenation so this test file itself holds no full key literal.
ALLOWED_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"
FLAGGED_KEY = "AKIA" + "ZZZZYYYYXXXXWWWW"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _cache_manager_source():
    return (
        "import os\n"
        "from dataclasses import dataclass\n"
        "\n"
        "LOG_ENV = " + repr(LOG_ENV) + "\n"
        "\n"
        "def _record(name):\n"
        "    path = os.environ.get(LOG_ENV)\n"
        "    if path:\n"
        "        with open(path, 'a', encoding='utf-8') as fh:\n"
        "            fh.write(name + '\\n')\n"
        "\n"
        "class SchemaValidationError(ValueError):\n"
        "    pass\n"
        "\n"
        "class Miss:\n"
        "    def __eq__(self, other):\n"
        "        return isinstance(other, Miss)\n"
        "    def __hash__(self):\n"
        "        return 0\n"
        "\n"
        "@dataclass\n"
        "class CacheKey:\n"
        "    spec_bundle_hash: str\n"
        "    gate_inputs_hash: str\n"
        "    gate_version: str\n"
        "    model_pin: str\n"
        "\n"
        "@dataclass\n"
        "class CachedResult:\n"
        "    gate_type: str\n"
        "    payload: dict\n"
        "    stored_at: str\n"
        "\n"
        "def get(cache_key, *, repo_root=None):\n"
        "    _record('get')\n"
        "    return Miss()\n"
        "\n"
        "def put(cache_key, result, *, repo_root=None):\n"
        "    _record('put')\n"
        "    return None\n"
        "\n"
        "def now_iso():\n"
        "    _record('now_iso')\n"
        "    return '2026-01-01T00:00:00Z'\n"
        "\n"
        "def stats(*, repo_root=None):\n"
        "    _record('stats')\n"
        "    return {'entry_count': 0}\n"
    )


def _build_repo(repo_root):
    # Allowlisted fixture file under verification/.
    t_py = repo_root / "verification" / "foo" / "t.py"
    _write(t_py, "K = " + repr(ALLOWED_KEY) + "\n")

    # Non-allowlisted file under src/.
    c_py = repo_root / "src" / "c.py"
    _write(c_py, "C = " + repr(FLAGGED_KEY) + "\n")

    # Allowlist entry for the verification file's key.
    hashed = "sha1:" + hashlib.sha1(ALLOWED_KEY.encode("utf-8")).hexdigest()
    allowlist = {
        "version": 1,
        "entries": [
            {
                "file": "verification/foo/t.py",
                "type": "AWS Access Key",
                "hashed_secret": hashed,
                "reason": "planted-fixture",
            }
        ],
    }
    allowlist_bytes = (json.dumps(allowlist, indent=2) + "\n").encode("utf-8")
    allowlist_path = repo_root / ".secret-allowlist.json"
    allowlist_path.write_bytes(allowlist_bytes)

    # Seal: a ratified decision carrying the allowlist's sha256.
    seal = "sha256:" + hashlib.sha256(allowlist_bytes).hexdigest()
    decision = (
        "---\n"
        "id: D900\n"
        "title: Seal the secret allowlist\n"
        "status: ratified\n"
        "owners: [security-team]\n"
        "last_ratified_commit: 0000000\n"
        "allowlist_sha256: " + seal + "\n"
        "---\n"
        "\n"
        "# D900\n"
        "\n"
        "Seals the secret allowlist.\n"
    )
    _write(repo_root / "specs" / "decisions" / "D900.md", decision)

    # Recording cache-manager stand-in, flat-module shape.
    _write(
        repo_root / "gen" / "cache-manager" / "cache_manager.py",
        _cache_manager_source(),
    )

    return t_py, c_py


def test_ac_secret_008_precommit_scan_scoped_with_allowlist_and_no_cache(tmp_path, monkeypatch):
    repo_root = tmp_path.resolve() / "repo"
    repo_root.mkdir()
    t_py, c_py = _build_repo(repo_root)

    log_path = tmp_path.resolve() / "cache_calls.log"
    monkeypatch.setenv(LOG_ENV, str(log_path))

    result = secret_scanner.scan_files([t_py, c_py], repo_root=repo_root)

    assert field(result, "scope") == "precommit"

    matches = field(result, "matches")
    assert len(matches) >= 1
    match_files = {field(m, "file") for m in matches}
    assert match_files == {"src/c.py"}

    allowed = field(result, "allowed")
    allowed_files = {field(a, "file") for a in allowed}
    assert "verification/foo/t.py" in allowed_files

    recorded = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert recorded.strip() == ""