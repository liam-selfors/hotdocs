# hotdocs-criterion: sha256:e56c0d7fe13149330bf97337b81f8033f4cc46c8f4cb9faa237a0fbf5a1d3ae1
import os
import subprocess
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


DRIVER_SRC = (
    "from pathlib import Path\n"
    "\n"
    "NAME = " + repr("fake") + "\n"
    "FIXTURE = " + repr("fake_session") + "\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {" + repr("test_author") + ": " + repr("Fake driver text.") + "}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("")
    + ", " + repr("versions") + ": {" + repr("fakedrv") + ": " + repr("2.0") + "}, "
    + repr("lockfile_sha256") + ": None}\n"
    "\n"
    "\n"
    "class _Session:\n"
    "    def __init__(self, repo_root, work_dir):\n"
    "        self.value = " + repr("open") + "\n"
    "        self._repo_root = Path(repo_root)\n"
    "        self._work_dir = Path(work_dir)\n"
    "\n"
    "    def close(self):\n"
    "        shots = self._work_dir / " + repr("screenshots") + "\n"
    "        shots.mkdir(parents=True, exist_ok=True)\n"
    "        (shots / " + repr("final-1.png") + ").write_bytes(" + repr(b"png1") + ")\n"
    "        with open(self._repo_root / " + repr("closed.log") + ", " + repr("a") + ") as fh:\n"
    "            fh.write(" + repr("closed\n") + ")\n"
    "\n"
    "\n"
    "def open_session(repo_root, work_dir):\n"
    "    return _Session(repo_root, work_dir)\n"
)

TEST_SRC = (
    "def test_shot(fake_session):\n"
    "    assert fake_session.value == " + repr("open") + "\n"
)


def _build_repo(repo_root):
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
    (drv / "driver_fake.py").write_text(DRIVER_SRC)
    (repo_root / "gen" / "foo").mkdir(parents=True)

    shots = repo_root / ".hotdocs" / "screenshots" / "foo"
    (shots / "old").mkdir(parents=True)
    (shots / "old" / "x.png").write_bytes(b"oldx")
    (shots / "test_shot").mkdir(parents=True)
    (shots / "test_shot" / "stale.png").write_bytes(b"stale")

    tests_dir = repo_root / "t"
    tests_dir.mkdir()
    test_file = tests_dir / "test_shot.py"
    test_file.write_text(TEST_SRC)
    return test_file


def _snapshot(root):
    snap = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            snap[rel] = None
        else:
            snap[rel] = p.read_bytes()
    return snap


def _run(env_obj, variables, repo_root, test_file):
    run_env = dict(os.environ)
    run_env.pop("HOTDOCS_SCREENSHOTS", None)
    run_env.pop("HOTDOCS_ASSETS", None)
    run_env.pop("HOTDOCS_DRIVERS", None)
    run_env.update(variables)
    run_env["PYTHONPATH"] = field(env_obj, "plugin_dir")
    run_env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [field(env_obj, "interpreter"), "-m", "pytest"]
    cmd += list(env_obj.pytest_args())
    cmd += ["-q", "-p", "no:cacheprovider", str(test_file)]
    return subprocess.run(
        cmd,
        cwd=str(repo_root),
        env=run_env,
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_ac_runenv_007(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    test_file = _build_repo(repo_root)
    other_dir = tmp_path / "other"
    other_dir.mkdir()

    shots_root = repo_root / ".hotdocs" / "screenshots"
    before = _snapshot(shots_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert _snapshot(shots_root) == before

        vars_code = env.env_for(repo_root / "gen" / "foo")
        assert _snapshot(shots_root) == before
        vars_other = env.env_for(other_dir)
        assert _snapshot(shots_root) == before

        expected = str(repo_root.resolve() / ".hotdocs" / "screenshots" / "foo")
        assert vars_code.get("HOTDOCS_SCREENSHOTS") == expected
        assert "HOTDOCS_SCREENSHOTS" not in vars_other

        first = _run(env, vars_code, repo_root, test_file)
        assert first.returncode == 0, first.stdout + first.stderr

        shot_dir = shots_root / "foo" / "test_shot"
        assert shot_dir.is_dir()
        assert sorted(p.name for p in shot_dir.iterdir()) == ["final-1.png"]
        assert (shot_dir / "final-1.png").read_bytes() == b"png1"
        assert not (shot_dir / "stale.png").exists()
        assert (shots_root / "foo" / "old" / "x.png").is_file()
        assert (shots_root / "foo" / "old" / "x.png").read_bytes() == b"oldx"

        after_first = _snapshot(shots_root)

        second = _run(env, vars_other, repo_root, test_file)
        assert second.returncode == 0, second.stdout + second.stderr

        assert _snapshot(shots_root) == after_first

        log = (repo_root / "closed.log").read_text().splitlines()
        assert log == ["closed", "closed"]
    finally:
        env.close()