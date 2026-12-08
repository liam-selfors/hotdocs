# hotdocs-criterion: sha256:95b3e1fabd49c223d60bc0296754a7b3a502031b94909e370835c8c7ae9e6658
"""AC-SECRET-002: a full scan with at least one match reports flagged true,
and main exits 1."""

import json
import urllib.request
from pathlib import Path

import pytest

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _planted_aws_key():
    # Built at runtime so this test file itself carries no detectable literal.
    return "AK" + "IA" + "IOSFODNN" + "7EXAMPLE"


def _build_repo(root: Path) -> None:
    target = root / "gen" / "foo" / "config.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "aws_access_key_id = "
        + repr(_planted_aws_key())
        + "\n"
    )
    target.write_text(source, encoding="utf-8")


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    _build_repo(root)

    # No external services: no webhook, no remote cache store.
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    def _no_network(*args, **kwargs):
        raise AssertionError("urlopen must not be called in this test")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    monkeypatch.chdir(root)
    return root


def test_ac_secret_002_flagged_scan_and_main_exits_1(repo_root, capsys):
    result = secret_scanner.scan(repo_root)

    assert field(result, "scope") == "full"
    matches = field(result, "matches")
    assert len(matches) >= 1
    assert field(result, "flagged") is True

    capsys.readouterr()
    code = secret_scanner.main(["--repo-root", str(repo_root), "--format=json"])
    captured = capsys.readouterr()

    assert code == 1
    document = json.loads(captured.out)
    assert document["flagged"] is True
    assert len(document["matches"]) >= 1