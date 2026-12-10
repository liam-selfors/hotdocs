# hotdocs-criterion: sha256:60e088352644af8d96b04b71ece7e41b65c69a9d5e7dccf6a8f4377153711535
import os
import subprocess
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

DRIVER_SOURCE = "\n".join([
    "from pathlib import Path",
    "",
    "NAME = " + repr("fake"),
    "FIXTURE = " + repr("fake_session"),
    "",
    "",
    "def guidance():",
    "    return " + repr({"test_author": "Fake driver text."}),
    "",
    "",
    "def provision(repo_root):",
    "    return " + repr({"ok": True, "reason": "", "versions": {"fakedrv": "2.0"},
                         "lockfile_sha256": None}),
    "",
    "",
    "class _Session:",
    "    def __init__(self, repo_root, work_dir):",
    "        self.value = " + repr("open"),
    "        self._repo_root = Path(repo_root)",
    "        self._work_dir = Path(work_dir)",
    "",
    "    def close(self):",
    "        with open(self._repo_root / " + repr("closed.log") + ", " + repr("a") + ") as f:",
    "            f.write(" + repr("closed\n") + ")",
    "        shots = self._work_dir / " + repr("screenshots"),
    "        shots.mkdir(parents=True, exist_ok=True)",
    "        (shots / " + repr("final-1.png") + ").write_bytes(" + repr(b"png1") + ")",
    "",
    "",
    "def open_session(repo_root, work_dir):",
    "    return _Session(repo_root, work_dir)",
    "",
])

TEST_SHOT_SOURCE = "\n".join([
    "def test_shot(fake_session):",
    "    assert fake_session.value == " + repr("open"),
    "",
])


def snapshot(root):
    result = {}
    if not root.exists():
        return result
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_file():
            result[rel] = ("file", p.read_bytes())
        elif p.is_dir():
            result[rel] = ("dir", None)
    return result


def build_corpus(repo_root):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(COMPONENT_MD)

    drv_dir = repo_root / "gen" / "driver-fake"
    drv_dir.mkdir(parents=True)
    (drv_dir / "driver_fake.py").write_text(DRIVER_SOURCE)

    (repo_root / "gen" / "foo").mkdir(parents=True)

    shots = repo_root / ".hotdocs" / "screenshots" / "foo"
    (shots / "old").mkdir(parents=True)
    (shots / "old" / "x.png").write_bytes(b"oldpng")
    (shots / "test_shot").mkdir(parents=True)
    (shots / "test_shot" / "stale.png").write_bytes(b"stalepng")

    tests_dir = repo_root / "t"
    tests_dir.mkdir()
    test_file = tests_dir / "test_shot.py"
    test_file.write_text(TEST_SHOT_SOURCE)
    return test_file


def run_pytest(env, variables, repo_root, test_file):
    child_env = dict(os.environ)
    for key in ("HOTDOCS_SCREENSHOTS", "HOTDOCS_ASSETS", "HOTDOCS_DRIVERS",
                "PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        child_env.pop(key, None)
    child_env["PYTHONPATH"] = str(field(env, "plugin_dir"))
    child_env.update(variables)
    cmd = [str(field(env, "interpreter")), "-m", "pytest"]
    cmd += list(env.pytest_args())
    cmd += ["-p", "no:cacheprovider", "-q", str(test_file)]
    return subprocess.run(
        cmd,
        cwd=str(repo_root),
        env=child_env,
        capture_output=True,
        text=True,
        timeout=180,
    )


def test_ac_runenv_007(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    test_file = build_corpus(repo_root)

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

        first = run_pytest(env, env_gen, repo_root, test_file)
        assert first.returncode == 0, first.stdout + first.stderr

        stem_dir = shots_root / "foo" / "test_shot"
        assert sorted(p.name for p in stem_dir.iterdir()) == ["final-1.png"]
        assert (stem_dir / "final-1.png").read_bytes() == b"png1"
        assert not (stem_dir / "stale.png").exists()
        assert (shots_root / "foo" / "old" / "x.png").is_file()
        assert (shots_root / "foo" / "old" / "x.png").read_bytes() == b"oldpng"

        after_first = snapshot(shots_root)

        second = run_pytest(env, env_other, repo_root, test_file)
        assert second.returncode == 0, second.stdout + second.stderr

        assert snapshot(shots_root) == after_first

        closed = (repo_root / "closed.log").read_text().splitlines()
        assert closed == ["closed", "closed"]
    finally:
        env.close()