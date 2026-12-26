# hotdocs-criterion: sha256:c12e441da7be1af5f3203995c668c6a7bfb6f342ec4aa217587607f1830c7355
import os
import subprocess
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


DRIVER_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "NAME = " + repr("fake") + "\n"
    "FIXTURE = " + repr("fake_session") + "\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return " + repr({"test_author": "Fake driver text."}) + "\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return " + repr({"ok": True, "reason": "", "versions": {"fakedrv": "2.0"}, "lockfile_sha256": None}) + "\n"
    "\n"
    "\n"
    "class _Session:\n"
    "    def __init__(self, repo_root, work_dir):\n"
    "        self.value = " + repr("open") + "\n"
    "        self._repo_root = Path(repo_root)\n"
    "        self._work_dir = Path(work_dir)\n"
    "\n"
    "    def close(self):\n"
    "        with open(self._repo_root / " + repr("closed.log") + ", " + repr("a") + ") as f:\n"
    "            f.write(" + repr("closed\n") + ")\n"
    "        shots = self._work_dir / " + repr("screenshots") + "\n"
    "        shots.mkdir(parents=True, exist_ok=True)\n"
    "        (shots / " + repr("final-1.png") + ").write_bytes(" + repr(b"png1") + ")\n"
    "\n"
    "\n"
    "def open_session(repo_root, work_dir):\n"
    "    return _Session(repo_root, work_dir)\n"
)


TEST_SHOT_SOURCE = (
    "def test_shot(fake_session):\n"
    "    assert fake_session.value == " + repr("open") + "\n"
)


def build_corpus(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(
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
    drv = repo_root / "gen" / "driver-fake"
    drv.mkdir(parents=True)
    (drv / "driver_fake.py").write_text(DRIVER_SOURCE)
    (repo_root / "gen" / "foo").mkdir(parents=True)

    shots = repo_root / ".hotdocs" / "screenshots" / "foo"
    (shots / "old").mkdir(parents=True)
    (shots / "old" / "x.png").write_bytes(b"oldx")
    (shots / "test_shot").mkdir(parents=True)
    (shots / "test_shot" / "stale.png").write_bytes(b"stale")


def snapshot(root):
    result = {}
    if not root.exists():
        return result
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            result[rel + "/"] = None
        else:
            result[rel] = p.read_bytes()
    return result


def run_pytest(env, test_file, repo_root, run_env_vars):
    child_env = dict(os.environ)
    child_env.pop("HOTDOCS_SCREENSHOTS", None)
    child_env.update(run_env_vars)
    child_env["PYTHONPATH"] = str(field(env, "plugin_dir"))
    cmd = [str(field(env, "interpreter")), "-m", "pytest"]
    cmd += list(env.pytest_args())
    cmd += ["-p", "no:cacheprovider", "-q", str(test_file)]
    return subprocess.run(
        cmd,
        cwd=str(repo_root),
        env=child_env,
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_ac_runenv_007(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_shot.py"
    test_file.write_text(TEST_SHOT_SOURCE)

    other = tmp_path / "other"
    other.mkdir()

    shots_root = repo_root / ".hotdocs" / "screenshots"
    before = snapshot(shots_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert snapshot(shots_root) == before

        env1 = env.env_for(repo_root / "gen" / "foo")
        assert snapshot(shots_root) == before
        env2 = env.env_for(other)
        assert snapshot(shots_root) == before

        expected = str(repo_root.resolve() / ".hotdocs" / "screenshots" / "foo")
        assert env1.get("HOTDOCS_SCREENSHOTS") == expected
        assert "HOTDOCS_SCREENSHOTS" not in env2

        r1 = run_pytest(env, test_file, repo_root, env1)
        assert r1.returncode == 0, r1.stdout + r1.stderr
        assert (repo_root / "closed.log").read_text().splitlines() == ["closed"]

        shot_dir = shots_root / "foo" / "test_shot"
        assert shot_dir.is_dir()
        assert sorted(p.name for p in shot_dir.iterdir()) == ["final-1.png"]
        assert (shot_dir / "final-1.png").read_bytes() == b"png1"
        assert not (shot_dir / "stale.png").exists()
        assert (shots_root / "foo" / "old" / "x.png").read_bytes() == b"oldx"

        after_first = snapshot(shots_root)

        r2 = run_pytest(env, test_file, repo_root, env2)
        assert r2.returncode == 0, r2.stdout + r2.stderr
        assert (repo_root / "closed.log").read_text().splitlines() == ["closed", "closed"]

        assert snapshot(shots_root) == after_first
    finally:
        env.close()