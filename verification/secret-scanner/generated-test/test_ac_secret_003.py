# hotdocs-criterion: sha256:62107425c9aa9f594398c02fb740fae2c70d8fbcfdc59c8ecb831d60ecac8d23
"""AC-SECRET-003: a full scan with zero matches returns a complete, clean
SecretScanResult: flagged false, matches [], and to_dict() holds both."""

import json
from pathlib import Path

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_fake_cache_manager(repo_root):
    """A fake cache-manager that always misses, matching the documented
    interface: CacheKey and CachedResult built by keyword, get -> Miss,
    put -> None."""
    lines = [
        "class CacheKey:",
        "    def __init__(self, spec_bundle_hash=None, gate_inputs_hash=None,",
        "                 gate_version=None, model_pin=None):",
        "        self.spec_bundle_hash = spec_bundle_hash",
        "        self.gate_inputs_hash = gate_inputs_hash",
        "        self.gate_version = gate_version",
        "        self.model_pin = model_pin",
        "",
        "",
        "class CachedResult:",
        "    def __init__(self, gate_type=None, payload=None, stored_at=None):",
        "        self.gate_type = gate_type",
        "        self.payload = payload",
        "        self.stored_at = stored_at",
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
        "class SchemaValidationError(ValueError):",
        "    pass",
        "",
        "",
        "def get(cache_key, *, repo_root=None):",
        "    return Miss()",
        "",
        "",
        "def put(cache_key, result, *, repo_root=None):",
        "    return None",
        "",
        "",
        "def now_iso():",
        "    return " + repr("2026-01-01T00:00:00Z"),
        "",
        "",
        "def stats(*, repo_root=None):",
        "    return {" + repr("entry_count") + ": 0}",
        "",
    ]
    target = repo_root / "gen" / "cache-manager" / "cache_manager.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines), encoding="utf-8")


def test_ac_secret_003_clean_full_scan_returns_complete_result(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # A repository with only plainly clean content.
    src = repo_root / "src"
    src.mkdir()
    (src / "util.py").write_text(
        "def add(a, b):\n    return a + b\n", encoding="utf-8"
    )
    (repo_root / "README.md").write_text(
        "# Example\n\nA small project with nothing secret in it.\n",
        encoding="utf-8",
    )
    _write_fake_cache_manager(repo_root)

    monkeypatch.chdir(repo_root)
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    def _no_network(*args, **kwargs):
        raise AssertionError("no webhook call expected for a clean scan")

    monkeypatch.setattr("urllib.request.urlopen", _no_network)

    result = secret_scanner.scan(repo_root)

    # A complete result object, never null, empty, or a dict.
    assert result is not None
    assert not isinstance(result, dict)

    flagged = field(result, "flagged")
    matches = field(result, "matches")
    assert flagged is False
    assert matches == []
    assert isinstance(matches, list)

    as_dict = result.to_dict()
    assert isinstance(as_dict, dict)
    assert as_dict, "to_dict() must not be empty"
    assert "flagged" in as_dict
    assert "matches" in as_dict
    assert as_dict["flagged"] is False
    assert as_dict["matches"] == []
    assert isinstance(as_dict["matches"], list)
    assert as_dict.get("scope") == "full"

    # The JSON shape round-trips with both fields intact.
    round_tripped = json.loads(json.dumps(as_dict))
    assert round_tripped["flagged"] is False
    assert round_tripped["matches"] == []