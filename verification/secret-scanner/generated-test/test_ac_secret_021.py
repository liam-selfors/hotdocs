# hotdocs-criterion: sha256:9821c3ce7536d5959c1bf5df39d7fd568e362db0cdf85856b5e106dc7dc34231
"""AC-SECRET-021: a full scan covers git's listed files, or every file
when repo_root is not a git checkout, skipping virtual environments."""

import subprocess
from pathlib import Path

import secret_scanner


# Built by concatenation so this test file itself holds no literal key.
KEY = "AKIA" + "ABCDEFGHIJKLMNOP"
LINE = 'K = "' + KEY + '"\n'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CACHE_MANAGER_SOURCE = (
    "import dataclasses\n"
    "import datetime\n"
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
    "        return hash(" + repr("Miss") + ")\n"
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
    "    now = datetime.datetime.now(datetime.timezone.utc)\n"
    "    return now.strftime(" + repr("%Y-%m-%dT%H:%M:%SZ") + ")\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {" + repr("entry_count") + ": 0}\n"
    "\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_repo_root(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write(repo_root / "gen" / "cache-manager" / "cache_manager.py", CACHE_MANAGER_SOURCE)
    # Keep git from discovering any enclosing repository above tmp_path.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    assert not (repo_root / ".secret-allowlist.json").exists()
    return repo_root


def git(repo_root, *args):
    subprocess.run(
        [
            "git",
            "-c", "user.name=test",
            "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false",
            *args,
        ],
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def match_files(result):
    return sorted({field(m, "file") for m in field(result, "matches")})


def test_git_checkout_scans_tracked_and_unignored_untracked_files(tmp_path, monkeypatch):
    repo_root = make_repo_root(tmp_path, monkeypatch)
    write(repo_root / "gen" / "foo" / "config.py", LINE)
    write(repo_root / "e2e" / "x.py", LINE)
    write(repo_root / "notes" / "new.py", LINE)
    write(repo_root / ".gitignore", "e2e/\n")

    git(repo_root, "init", "-q")
    git(repo_root, "add", "gen/foo/config.py")
    git(repo_root, "commit", "-q", "-m", "init")

    result = secret_scanner.scan(repo_root)

    assert match_files(result) == ["gen/foo/config.py", "notes/new.py"]


def test_non_checkout_scans_every_file_except_virtual_environments(tmp_path, monkeypatch):
    repo_root = make_repo_root(tmp_path, monkeypatch)
    write(repo_root / "gen" / "foo" / "config.py", LINE)
    write(repo_root / "env" / "pyvenv.cfg", LINE)
    write(repo_root / "env" / "lib" / "site.py", LINE)
    assert not (repo_root / ".git").exists()

    result = secret_scanner.scan(repo_root)

    assert match_files(result) == ["gen/foo/config.py"]