# hotdocs-criterion: sha256:add13d21412e4f507ab01fa2e923cff1abad1ad43e89748f838baa9c742b996f
"""AC-SECRET-010: high-entropy quoted strings are reported as low-tier
Base64/Hex findings; the same token unquoted is not detected (known gap)."""

import urllib.request
from pathlib import Path

import pytest

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_CACHE_MANAGER_LINES = [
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
    "    now = datetime.datetime.now(datetime.timezone.utc)",
    "    return now.strftime(" + repr("%Y-%m-%dT%H:%M:%SZ") + ")",
    "",
    "",
    "def stats(*, repo_root=None):",
    "    return {" + repr("entry_count") + ": 0}",
    "",
]


def _make_repo(root: Path, e_py_text: str) -> Path:
    cm_dir = root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(
        "\n".join(FAKE_CACHE_MANAGER_LINES), encoding="utf-8"
    )
    foo = root / "gen" / "foo"
    foo.mkdir(parents=True)
    (foo / "e.py").write_text(e_py_text, encoding="utf-8")
    return root


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    def _no_network(*args, **kwargs):
        raise AssertionError("no webhook call expected")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)


def _matches(result):
    out = []
    for m in field(result, "matches"):
        out.append(
            {
                "file": field(m, "file"),
                "line": field(m, "line"),
                "rule_id": field(m, "rule_id"),
                "risk_tier": field(m, "risk_tier"),
            }
        )
    return out


def test_quoted_high_entropy_strings_are_low_tier_matches(tmp_path):
    text = (
        'token = "aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bD1fH3jL5nP7r"\n'
        'sha = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b"\n'
    )
    repo = _make_repo(tmp_path / "repo", text)

    result = secret_scanner.scan(repo)

    assert _matches(result) == [
        {
            "file": "gen/foo/e.py",
            "line": 1,
            "rule_id": "Base64 High Entropy String",
            "risk_tier": "low",
        },
        {
            "file": "gen/foo/e.py",
            "line": 2,
            "rule_id": "Hex High Entropy String",
            "risk_tier": "low",
        },
    ]


def test_unquoted_token_is_not_detected(tmp_path):
    text = "token = aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bD1fH3jL5nP7r\n"
    repo = _make_repo(tmp_path / "repo", text)

    result = secret_scanner.scan(repo)

    assert _matches(result) == []