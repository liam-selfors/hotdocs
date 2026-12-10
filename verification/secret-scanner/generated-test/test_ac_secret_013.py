# hotdocs-criterion: sha256:86779e4127d0c9eaea22dd9d7c21e2b88c6bf469a30066779c9889f42720d25e
"""AC-SECRET-013: main(argv) implements interface/cli.md (R-SECRET-011)."""

import json
import os
import shutil
import subprocess
import urllib.request

import pytest

import secret_scanner


# Built by concatenation so this test file itself holds no whole key.
KEY = "AKIA" + "ABCDEFGHIJKLMNOP"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _secret_source():
    return "K = " + repr(KEY) + "\n"


def _clean_source():
    return "X = " + repr(1) + "\n"


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    def _no_network(*args, **kwargs):
        raise OSError("network disabled in test")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)


def test_full_scan_clean_json_returns_0_and_flagged_false(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    _write(repo_root / "gen" / "foo" / "a.py", _clean_source())
    capsys.readouterr()

    code = secret_scanner.main(["--repo-root=" + str(repo_root), "--format=json"])
    out = capsys.readouterr().out

    assert code == 0
    doc = json.loads(out)
    assert field(doc, "flagged") is False


def test_full_scan_secret_text_returns_1_and_prints_flagged(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    _write(repo_root / "gen" / "foo" / "c.py", _secret_source())
    capsys.readouterr()

    code = secret_scanner.main(["--repo-root", str(repo_root), "--format", "text"])
    out = capsys.readouterr().out

    assert code == 1
    assert "FLAGGED" in out


def test_precommit_files_repeatable_and_both_forms(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    clean = _write(repo_root / "gen" / "foo" / "a.py", _clean_source())
    secret = _write(repo_root / "gen" / "foo" / "c.py", _secret_source())

    first = secret_scanner.main(
        ["precommit", "--files", str(clean), "--files=" + str(secret)]
    )
    capsys.readouterr()
    second = secret_scanner.main(["precommit", "--files=" + str(clean)])
    capsys.readouterr()

    assert first == 1
    assert second == 0


def _git(repo_root, *args):
    env = dict(os.environ)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    subprocess.run(
        [
            "git",
            "-c", "user.name=Test",
            "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false",
            "-c", "core.hooksPath=" + os.devnull,
        ]
        + list(args),
        cwd=str(repo_root),
        env=env,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def test_precommit_without_files_uses_git_staged_changes(tmp_path, capsys):
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _git(repo_root, "init", "-q")
    _write(repo_root / "gen" / "foo" / "a.py", _clean_source())
    _git(repo_root, "add", "gen/foo/a.py")
    _git(repo_root, "commit", "-q", "-m", "clean")
    _write(repo_root / "gen" / "foo" / "c.py", _secret_source())
    _git(repo_root, "add", "gen/foo/c.py")
    capsys.readouterr()

    code = secret_scanner.main(["precommit", "--repo-root", str(repo_root)])
    capsys.readouterr()

    assert code == 1


@pytest.mark.parametrize(
    "argv",
    [
        ["--format=bogus"],
        ["--hotdocs-smoke-unknown"],
        ["frobnicate"],
        ["--repo-root"],
        ["propose", "--format=json"],
    ],
    ids=[
        "invalid-format",
        "unknown-argument",
        "unknown-subcommand",
        "repo-root-without-value",
        "propose-with-format",
    ],
)
def test_usage_errors_return_2(argv, capsys):
    code = secret_scanner.main(list(argv))
    capsys.readouterr()
    assert code == 2