# hotdocs-criterion: sha256:2a38ea67d3701875905add30a28cf7e6a6cef287aaed648ab863c0c7ceef2380
"""AC-SECRET-010: high-entropy findings are low-tier; an unquoted token is a known gap.

Covers: R-SECRET-001
"""

import urllib.request

import pytest

import secret_scanner


# The planted values are assembled from short pieces so that this test file,
# which the repository's own full scan also covers, holds no long
# random-looking literal of its own.
TOKEN = "".join(
    ["aB3dE", "5gH7j", "K9mN1", "pQ3sT", "5vW7y", "Z9bD1", "fH3jL", "5nP7r"]
)
SHA = "".join(
    ["9f86d", "08188", "4c7d6", "59a2f", "eaa0c", "55ad0", "15a3b", "f4f1b"]
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _no_network(*args, **kwargs):
    raise AssertionError("no network call is expected in this test")


@pytest.fixture
def isolated_env(monkeypatch):
    # No compliance webhook, no remote cache store: the scan stays local.
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.setattr(urllib.request, "urlopen", _no_network)


def _write(repo_root, rel, text):
    path = repo_root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def test_quoted_high_entropy_strings_are_low_tier_matches(tmp_path, isolated_env):
    assert len(TOKEN) == 40 and len(SHA) == 40
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    content = 'token = "' + TOKEN + '"\n' + 'sha = "' + SHA + '"\n'
    _write(repo_root, "gen/foo/e.py", content)

    result = secret_scanner.scan(repo_root)

    matches = list(field(result, "matches"))
    assert len(matches) == 2, matches

    simplified = [
        (
            field(m, "file"),
            field(m, "line"),
            field(m, "rule_id"),
            field(m, "risk_tier"),
        )
        for m in matches
    ]
    assert simplified == [
        ("gen/foo/e.py", 1, "Base64 High Entropy String", "low"),
        ("gen/foo/e.py", 2, "Hex High Entropy String", "low"),
    ]

    # A match never carries the secret itself.
    for m in matches:
        values = m.values() if isinstance(m, dict) else vars(m).values()
        for v in values:
            assert TOKEN not in str(v)
            assert SHA not in str(v)

    assert field(result, "flagged") is True


def test_unquoted_token_is_not_matched(tmp_path, isolated_env):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write(repo_root, "gen/foo/e.py", "token = " + TOKEN + "\n")

    result = secret_scanner.scan(repo_root)

    assert list(field(result, "matches")) == []
    assert field(result, "flagged") is False