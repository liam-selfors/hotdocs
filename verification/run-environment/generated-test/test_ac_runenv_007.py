# hotdocs-criterion: sha256:fce177776ef99ccac480df369fcb1a80865a0f752231db08ff12ab30047b708b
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
    "        with open(self._repo_root / " + repr("closed.log") + ", " + repr("a") + ") as fh:\n"
    "            fh.write(" + repr("closed\n") + ")\n"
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


def snapshot(root):
    result = {}
    if not root.exists():
        return result
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_file():
            result[rel] = p.read_bytes()
        else:
            result[rel + "/"] = None
    return result


def build_repo(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [test-team]\n"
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


def run_pytest(env, repo_root, test_file, variables):
    run_env = dict(os.environ)
    for key in ("HOTDOCS_SCREENSHOTS", "HOTDOCS_ASSETS", "HOTDOCS_DRIVERS",
                "PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        run_env.pop(key, None)
    run_env.update(variables)
    run_env["PYTHONPATH"] = str(field(env, "plugin_dir"))
    run_env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [
        str(field(env, "interpreter")),
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
    ] + list(env.pytest_args()) + [str(test_file)]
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
    build_repo(repo_root)
    other_dir = tmp_path / "other"
    other_dir.mkdir()

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_shot.py"
    test_file.write_text(TEST_SHOT_SOURCE)

    shots_root = repo_root / ".hotdocs" / "screenshots"
    before = snapshot(shots_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert snapshot(shots_root) == before

        env_gen = env.env_for(repo_root / "gen" / "foo")
        assert snapshot(shots_root) == before
        env_other = env.env_for(other_dir)
        assert snapshot(shots_root) == before

        expected = str(repo_root.resolve() / ".hotdocs" / "screenshots" / "foo")
        assert env_gen.get("HOTDOCS_SCREENSHOTS") == expected
        assert "HOTDOCS_SCREENSHOTS" not in env_other

        first = run_pytest(env, repo_root, test_file, env_gen)
        assert first.returncode == 0, first.stdout + first.stderr

        stem_dir = shots_root / "foo" / "test_shot"
        assert stem_dir.is_dir()
        assert sorted(p.name for p in stem_dir.iterdir()) == ["final-1.png"]
        assert (stem_dir / "final-1.png").read_bytes() == b"png1"
        assert not (stem_dir / "stale.png").exists()
        assert (shots_root / "foo" / "old" / "x.png").is_file()
        assert (shots_root / "foo" / "old" / "x.png").read_bytes() == b"oldx"

        after_first = snapshot(shots_root)

        second = run_pytest(env, repo_root, test_file, env_other)
        assert second.returncode == 0, second.stdout + second.stderr

        assert snapshot(shots_root) == after_first

        closed = (repo_root / "closed.log").read_text().splitlines()
        assert closed == ["closed", "closed"]
    finally:
        env.close()