# hotdocs-criterion: sha256:c19179b62c936782520e996b0f26e406b87748b65dac8a472712bac803052569
"""AC-SECRET-004b: a low-risk_tier match that blocks the merge still notifies.

Covers: R-SECRET-004
"""

import urllib.request
from pathlib import Path

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# Built in two halves so this test file itself holds no long hex literal.
_HEX_HEAD = "9f86d081884c7d659a2f"
_HEX_TAIL = "eaa0c55ad015a3bf4f1b"


_FAKE_CACHE_MANAGER = (
    "from dataclasses import dataclass\n"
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
    "    import datetime\n"
    "    return datetime.datetime.now(datetime.timezone.utc).strftime("
    + repr("%Y-%m-%dT%H:%M:%SZ")
    + ")\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {" + repr("entry_count") + ": 0}\n"
)


class _FakeResponse:
    status = 200

    def getcode(self):
        return 200

    def read(self, *args, **kwargs):
        return b""

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_ac_secret_004b_low_tier_blocking_match_notifies(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    (repo_root / "gen" / "foo").mkdir(parents=True)
    (repo_root / "gen" / "foo" / "h.py").write_text(
        "sha = " + '"' + _HEX_HEAD + _HEX_TAIL + '"' + "\n", encoding="utf-8"
    )

    cache_dir = repo_root / "gen" / "cache-manager"
    cache_dir.mkdir(parents=True)
    (cache_dir / "cache_manager.py").write_text(_FAKE_CACHE_MANAGER, encoding="utf-8")

    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.setenv("VAR_COMPLIANCE_WEBHOOK_URL", "https://example.invalid/compliance-hook")
    monkeypatch.chdir(repo_root)

    calls = []

    def recorder(*args, **kwargs):
        calls.append((args, kwargs))
        return _FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", recorder)

    result = secret_scanner.scan(Path(repo_root))

    assert field(result, "flagged") is True

    matches = field(result, "matches")
    h_matches = [m for m in matches if field(m, "file") == "gen/foo/h.py"]
    assert len(h_matches) == 1, matches
    assert field(h_matches[0], "risk_tier") == "low"
    assert field(h_matches[0], "line") == 1

    # The notification must be due to the block alone, not to a high-tier match.
    assert all(field(m, "risk_tier") != "high" for m in matches), matches

    assert len(calls) == 1, calls
    assert field(result, "notified") is True
    assert field(result, "notification_delivery_error") is None