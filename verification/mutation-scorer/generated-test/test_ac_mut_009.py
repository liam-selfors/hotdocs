# hotdocs-criterion: sha256:1e89538a2fbb8ba6e1495a3cd8d28bc4b3b093cccc9682fc1fa17c03de82c054
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import mutation_scorer


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


QUX_LINES = [
    "from pathlib import Path",
    "",
    "ROOT = Path(__file__).resolve().parents[2]",
    "DRY = True",
    "",
    "",
    "def tidy():",
    "    p = ROOT / " + repr("data") + " / " + repr("keep.txt"),
    "    if not DRY:",
    "        p.unlink()",
    "    return p.read_text()",
    "",
    "",
    "def spare(a, b):",
    "    return a + b",
    "",
]
QUX_SOURCE = "\n".join(QUX_LINES)
SPARE_LINE = QUX_LINES.index("    return a + b") + 1
SPARE_SURVIVOR = "qux.py:" + str(SPARE_LINE) + ": a + b -> a - b"


def _component_md():
    return (
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [qux-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
    )


def _write_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(_component_md())
    gen = repo_root / "gen" / "qux"
    gen.mkdir(parents=True)
    (gen / "qux.py").write_text(QUX_SOURCE)
    data = repo_root / "data"
    data.mkdir(parents=True)
    (data / "keep.txt").write_text("x")


def _write_test(tests_dir, extra_assert):
    tests_dir.mkdir(parents=True, exist_ok=True)
    src = (
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_tidy():\n"
        + "    assert qux.tidy() == " + repr("x") + "\n"
    )
    if extra_assert:
        src += "    assert not (qux.ROOT / " + repr("big") + ").exists()\n"
    path = tests_dir / "test_qux_tidy.py"
    path.write_text(src)
    return path.resolve()


def _load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def _score(repo_root, tests):
    run_environment = _load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()


def _git():
    return shutil.which("git") or "/usr/bin/git"


def test_mutant_deleting_a_file_acts_on_copy_and_copy_is_restored(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.resolve()))
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    _write_fixture(repo_root)
    test_file = _write_test(tmp_path / "tests", extra_assert=False)

    result = _score(repo_root, [str(test_file)])

    assert (repo_root / "data" / "keep.txt").is_file()
    assert (repo_root / "data" / "keep.txt").read_text() == "x"
    assert field(result, "mutation_error") is None
    assert list(field(result, "survivors")) == [SPARE_SURVIVOR]
    mutants = field(result, "mutants")
    killed = field(result, "killed")
    assert mutants >= 2
    assert killed == mutants - 1


def test_git_work_tree_copy_leaves_ignored_and_tracked_files_unchanged(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    _write_fixture(repo_root)
    (repo_root / ".gitignore").write_text("big/\n")
    big = repo_root / "big"
    big.mkdir()
    blob_bytes = b"blob contents that must stay\n"
    (big / "blob.txt").write_bytes(blob_bytes)

    git = _git()
    env = dict(os.environ)
    env["GIT_CEILING_DIRECTORIES"] = str(tmp_path.resolve())
    subprocess.run([git, "init", "-q"], cwd=str(repo_root), check=True, env=env)
    subprocess.run([git, "add", "-A"], cwd=str(repo_root), check=True, env=env)
    subprocess.run(
        [
            git,
            "-c", "user.name=hotdocs-test",
            "-c", "user.email=hotdocs-test@example.invalid",
            "-c", "commit.gpgsign=false",
            "commit", "-q", "-m", "fixture",
        ],
        cwd=str(repo_root),
        check=True,
        env=env,
    )
    ignored = subprocess.run(
        [git, "check-ignore", "-q", "big/blob.txt"], cwd=str(repo_root), env=env
    )
    assert ignored.returncode == 0

    test_file = _write_test(tmp_path / "tests", extra_assert=True)

    result = _score(repo_root, [str(test_file)])

    assert field(result, "mutation_error") is None
    assert list(field(result, "faulty_tests")) == []
    assert (repo_root / "data" / "keep.txt").is_file()
    assert (repo_root / "data" / "keep.txt").read_text() == "x"
    assert (repo_root / "big" / "blob.txt").is_file()
    assert (repo_root / "big" / "blob.txt").read_bytes() == blob_bytes