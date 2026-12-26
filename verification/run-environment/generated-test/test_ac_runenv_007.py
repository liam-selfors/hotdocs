# hotdocs-criterion: sha256:b162a949b3235e04177e87de5be2e3722465b2fac30d9e1fa9fdb2c10f68809a
import os
import subprocess
import sys
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "sealed: true\n"
    "source_path: legacy/foo/\n"
    "drivers: [fake]\n"
    "---\n"
    "\n"
    "# Foo\n"
)

DRIVER_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "NAME = 'fake'\n"
    "FIXTURE = 'fake_session'\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {'test_author': 'Fake driver text.'}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fakedrv': '2.0'}, 'lockfile_sha256': None}\n"
    "\n"
    "\n"
    "class _Session:\n"
    "    def __init__(self, repo_root, work_dir):\n"
    "        self.value = 'open'\n"
    "        self._repo_root = Path(repo_root)\n"
    "        self._work_dir = Path(work_dir)\n"
    "\n"
    "    def close(self):\n"
    "        with open(self._repo_root / 'closed.log', 'a') as handle:\n"
    "            handle.write('closed\\n')\n"
    "        shots = self._work_dir / 'screenshots'\n"
    "        shots.mkdir(parents=True, exist_ok=True)\n"
    "        (shots / 'final-1.png').write_bytes(b'png1')\n"
    "\n"
    "\n"
    "def open_session(repo_root, work_dir):\n"
    "    return _Session(repo_root, work_dir)\n"
)

TEST_SHOT_SOURCE = (
    "def test_shot(fake_session):\n"
    "    assert fake_session.value == 'open'\n"
)


def snapshot(root):
    files = {}
    dirs = set()
    for current, dirnames, filenames in os.walk(root):
        current_path = Path(current)
        dirs.add(str(current_path.relative_to(root)))
        for name in filenames:
            path = current_path / name
            files[str(path.relative_to(root))] = path.read_bytes()
    return files, dirs


def build_fixture(repo_root):
    component_dir = repo_root / "specs" / "components" / "foo"
    component_dir.mkdir(parents=True)
    (component_dir / "component.md").write_text(COMPONENT_MD)

    driver_dir = repo_root / "gen" / "driver-fake"
    driver_dir.mkdir(parents=True)
    (driver_dir / "driver_fake.py").write_text(DRIVER_SOURCE)

    (repo_root / "gen" / "foo").mkdir(parents=True)

    shots = repo_root / ".hotdocs" / "screenshots"
    (shots / "foo" / "old").mkdir(parents=True)
    (shots / "foo" / "old" / "x.png").write_bytes(b"old-x")
    (shots / "foo" / "test_shot").mkdir(parents=True)
    (shots / "foo" / "test_shot" / "stale.png").write_bytes(b"stale")

    test_file = repo_root / "test_shot.py"
    test_file.write_text(TEST_SHOT_SOURCE)
    return test_file


def run_pytest(env, repo_root, test_file, variables):
    run_env = dict(os.environ)
    for key in ("HOTDOCS_SCREENSHOTS", "HOTDOCS_ASSETS", "HOTDOCS_DRIVERS", "PYTHONPATH"):
        run_env.pop(key, None)
    run_env.update(variables)
    run_env["PYTHONPATH"] = field(env, "plugin_dir")
    run_env["PYTHONDONTWRITEBYTECODE"] = "1"
    command = [field(env, "interpreter"), "-m", "pytest"]
    command += list(env.pytest_args())
    command += ["-p", "no:cacheprovider", "-q", str(test_file)]
    return subprocess.run(
        command,
        cwd=str(repo_root),
        env=run_env,
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_ac_runenv_007(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    test_file = build_fixture(repo_root)

    shots_root = repo_root / ".hotdocs" / "screenshots"
    before = snapshot(shots_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert snapshot(shots_root) == before, "prepare changed .hotdocs/screenshots/"

        code_env = env.env_for(repo_root / "gen" / "foo")
        assert snapshot(shots_root) == before, "env_for(gen/foo) changed .hotdocs/screenshots/"

        other_env = env.env_for(other_dir)
        assert snapshot(shots_root) == before, "env_for(other) changed .hotdocs/screenshots/"

        expected = str(repo_root.resolve() / ".hotdocs" / "screenshots" / "foo")
        assert code_env.get("HOTDOCS_SCREENSHOTS") == expected
        assert "HOTDOCS_SCREENSHOTS" not in other_env

        first = run_pytest(env, repo_root, test_file, code_env)
        assert first.returncode == 0, first.stdout + first.stderr

        closed_log = repo_root / "closed.log"
        assert closed_log.read_text().splitlines() == ["closed"]

        stem_dir = shots_root / "foo" / "test_shot"
        assert stem_dir.is_dir()
        assert sorted(p.name for p in stem_dir.iterdir()) == ["final-1.png"]
        assert (stem_dir / "final-1.png").read_bytes() == b"png1"
        assert not (stem_dir / "stale.png").exists()
        assert (shots_root / "foo" / "old" / "x.png").read_bytes() == b"old-x"

        after_first = snapshot(shots_root)

        second = run_pytest(env, repo_root, test_file, other_env)
        assert second.returncode == 0, second.stdout + second.stderr
        assert closed_log.read_text().splitlines() == ["closed", "closed"]

        assert snapshot(shots_root) == after_first, "second run changed .hotdocs/screenshots/"
    finally:
        env.close()