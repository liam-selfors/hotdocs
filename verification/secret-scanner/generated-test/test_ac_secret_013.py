# hotdocs-criterion: sha256:048ac2710319031be0f2eab930104b3cc893493e8f5f1da3c4d9ffe126bd7a6f
"""AC-SECRET-013: main(argv) implements interface/cli.md (R-SECRET-011)."""

import json
import shutil
import subprocess

import pytest

import secret_scanner


AWS_KEY_LINE = 'K = "AKIAABCDEFGHIJKLMNOP"\n'


FAKE_CACHE_MANAGER = (
    "import dataclasses\n"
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
    "    import datetime\n"
    "    now = datetime.datetime.now(datetime.timezone.utc)\n"
    "    return now.strftime('%Y-%m-%dT%H:%M:%SZ')\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {'entry_count': 0}\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(autouse=True)
def _no_webhook(monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)


def make_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    cm = repo / "gen" / "cache-manager"
    cm.mkdir(parents=True)
    (cm / "cache_manager.py").write_text(FAKE_CACHE_MANAGER, encoding="utf-8")
    foo = repo / "gen" / "foo"
    foo.mkdir(parents=True, exist_ok=True)
    (foo / "a.py").write_text("X = 1\n", encoding="utf-8")
    return repo


def test_full_scan_clean_json_returns_0_and_flagged_false(tmp_path, monkeypatch, capsys):
    repo = make_repo(tmp_path)
    monkeypatch.chdir(repo)
    rc = secret_scanner.main(["--repo-root=" + str(repo), "--format=json"])
    out = capsys.readouterr().out
    assert rc == 0
    doc = json.loads(out)
    assert field(doc, "flagged") is False


def test_full_scan_secret_text_returns_1_and_prints_flagged(tmp_path, monkeypatch, capsys):
    repo = make_repo(tmp_path)
    (repo / "gen" / "foo" / "c.py").write_text(AWS_KEY_LINE, encoding="utf-8")
    monkeypatch.chdir(repo)
    rc = secret_scanner.main(["--repo-root", str(repo), "--format", "text"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "FLAGGED" in out


def test_precommit_repeatable_files(tmp_path, monkeypatch, capsys):
    repo = make_repo(tmp_path)
    clean = repo / "gen" / "foo" / "clean.py"
    clean.write_text("Y = 2\n", encoding="utf-8")
    secret = repo / "gen" / "foo" / "c.py"
    secret.write_text(AWS_KEY_LINE, encoding="utf-8")
    monkeypatch.chdir(repo)

    rc_first = secret_scanner.main(
        ["precommit", "--files", str(clean), "--files=" + str(secret)]
    )
    capsys.readouterr()
    rc_second = secret_scanner.main(["precommit", "--files=" + str(clean)])
    capsys.readouterr()

    assert rc_first == 1
    assert rc_second == 0


def _git(repo, *args):
    subprocess.run(
        [
            "git",
            "-c", "user.name=tester",
            "-c", "user.email=tester@example.invalid",
            "-c", "commit.gpgsign=false",
            *args,
        ],
        cwd=str(repo),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_precommit_defaults_to_git_changed_files(tmp_path, monkeypatch, capsys):
    repo = make_repo(tmp_path)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "clean")

    (repo / "gen" / "foo" / "c.py").write_text(AWS_KEY_LINE, encoding="utf-8")
    _git(repo, "add", "gen/foo/c.py")

    monkeypatch.chdir(tmp_path)
    rc = secret_scanner.main(["precommit", "--repo-root", str(repo)])
    capsys.readouterr()
    assert rc == 1


@pytest.mark.parametrize(
    "argv",
    [
        ["--format=bogus"],
        ["--hotdocs-smoke-unknown"],
        ["no-such-subcommand"],
        ["--format=json", "--repo-root"],
        ["propose", "--format=json"],
    ],
)
def test_usage_errors_return_2(tmp_path, monkeypatch, capsys, argv):
    repo = make_repo(tmp_path)
    monkeypatch.chdir(repo)
    rc = secret_scanner.main(list(argv))
    capsys.readouterr()
    assert rc == 2