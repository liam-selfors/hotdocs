# hotdocs-criterion: sha256:9372b178defcbd2cb38b39959913cc653ddd20831722433a23f4cd5bbdd32082
"""AC-SECRET-004b: a low-risk_tier match that blocks the merge still fires
the compliance webhook exactly once (R-SECRET-004)."""

import hashlib
import urllib.request

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _fake_cache_manager_source():
    # A flat-module stand-in for comp-cache-manager that always misses,
    # matching the documented signatures and return shapes.
    lines = [
        "import dataclasses",
        "import datetime",
        "",
        "",
        "@dataclasses.dataclass",
        "class CacheKey:",
        "    spec_bundle_hash: str",
        "    gate_inputs_hash: str",
        "    gate_version: str",
        "    model_pin: str",
        "",
        "",
        "@dataclasses.dataclass",
        "class CachedResult:",
        "    gate_type: str",
        "    payload: dict",
        "    stored_at: str",
        "",
        "",
        "class Miss:",
        "    def __eq__(self, other):",
        "        return isinstance(other, Miss)",
        "",
        "    def __hash__(self):",
        "        return hash(" + repr("Miss") + ")",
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
        "    return datetime.datetime.now(datetime.timezone.utc).strftime("
        + repr("%Y-%m-%dT%H:%M:%SZ")
        + ")",
        "",
        "",
        "def stats(*, repo_root=None):",
        "    return dict(entry_count=0)",
        "",
        "",
        "def main(argv=None):",
        "    return 0",
        "",
    ]
    return "\n".join(lines)


class _FakeResponse:
    status = 200

    def read(self, *args, **kwargs):
        return b""

    def getcode(self):
        return 200

    def close(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_ac_secret_004b_low_tier_blocking_match_notifies_once(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # Fake cache-manager under the repo root: always a miss, so scan runs fresh.
    cm_dir = repo_root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(_fake_cache_manager_source(), encoding="utf-8")

    # gen/foo/h.py holding the criterion's line. The value is derived at run
    # time (first 40 hex digits of sha256(b"test")) rather than embedded.
    value = hashlib.sha256(b"test").hexdigest()[:40]
    foo_dir = repo_root / "gen" / "foo"
    foo_dir.mkdir(parents=True)
    (foo_dir / "h.py").write_text("sha = " + '"' + value + '"' + "\n", encoding="utf-8")

    # VAR-COMPLIANCE-WEBHOOK-URL configured (read as VAR_COMPLIANCE_WEBHOOK_URL).
    monkeypatch.setenv("VAR_COMPLIANCE_WEBHOOK_URL", "http://127.0.0.1:9/compliance-hook")
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    # urllib.request.urlopen replaced by a recorder.
    calls = []

    def recorder(*args, **kwargs):
        calls.append((args, kwargs))
        return _FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", recorder)

    result = secret_scanner.scan(repo_root)

    assert field(result, "flagged") is True

    matches = field(result, "matches")
    h_matches = [m for m in matches if field(m, "file") == "gen/foo/h.py"]
    assert len(h_matches) >= 1, matches
    assert all(field(m, "risk_tier") == "low" for m in h_matches), h_matches

    # The notification is due because a match blocked the merge, not
    # because of any high risk_tier match.
    assert not any(field(m, "risk_tier") == "high" for m in matches), matches

    assert len(calls) == 1, calls