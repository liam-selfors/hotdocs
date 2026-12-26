# hotdocs-criterion: sha256:dfa9c28e96486c78ebcf054e7982b3d84891a56052eb695a02c2aa5fc3667826
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import mutation_scorer


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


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


def write_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    code = repo_root / "gen" / "qux"
    code.mkdir(parents=True)
    (code / "qux.py").write_text(QUX_SOURCE)
    data = repo_root / "data"
    data.mkdir(parents=True)
    (data / "keep.txt").write_text("x")


def write_test(tests_dir, name, body_lines):
    tests_dir.mkdir(parents=True, exist_ok=True)
    path = tests_dir / name
    path.write_text("\n".join(["import qux", "", ""] + body_lines + [""]))
    return str(path.resolve())


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()


def find_git():
    found = shutil.which("git")
    if found:
        return found
    if os.path.exists("/usr/bin/git"):
        return "/usr/bin/git"
    return None


def git(git_exe, repo_root, *args):
    cmd = [
        git_exe,
        "-c", "user.name=test",
        "-c", "user.email=test@example.com",
        "-c", "commit.gpgsign=false",
        "-c", "init.defaultBranch=main",
    ] + list(args)
    subprocess.run(cmd, cwd=str(repo_root), check=True, capture_output=True)


def test_ac_mut_009_copy_outside_git_restored_between_mutants(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root)
    test_path = write_test(
        tmp_path / "tests",
        "test_qux_tidy.py",
        [
            "def test_tidy():",
            "    assert qux.tidy() == " + repr("x"),
        ],
    )

    result = run_score(repo_root, [test_path])

    keep = repo_root / "data" / "keep.txt"
    assert keep.is_file()
    assert keep.read_text() == "x"
    assert field(result, "mutation_error") is None
    assert list(field(result, "survivors")) == [SPARE_SURVIVOR]
    mutants = field(result, "mutants")
    killed = field(result, "killed")
    assert mutants >= 2
    assert mutants - killed == 1


def test_ac_mut_009_git_copy_leaves_ignored_and_repo_files(tmp_path, monkeypatch):
    git_exe = find_git()
    if git_exe is None:
        pytest.skip("git is not available")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root)
    (repo_root / ".gitignore").write_text("big/\n")
    big = repo_root / "big"
    big.mkdir()
    blob = big / "blob.txt"
    blob.write_bytes(b"blob contents\n")

    git(git_exe, repo_root, "init", "-q")
    git(git_exe, repo_root, "add", "-A")
    git(git_exe, repo_root, "commit", "-q", "-m", "fixture")

    keep = repo_root / "data" / "keep.txt"
    keep_bytes = keep.read_bytes()
    blob_bytes = blob.read_bytes()
    blob_mtime = blob.stat().st_mtime_ns

    test_path = write_test(
        tmp_path / "tests",
        "test_qux_tidy_git.py",
        [
            "def test_tidy():",
            "    assert qux.tidy() == " + repr("x"),
            "    assert not (qux.ROOT / " + repr("big") + ").exists()",
        ],
    )

    result = run_score(repo_root, [test_path])

    assert field(result, "mutation_error") is None
    assert list(field(result, "faulty_tests")) == []
    assert keep.is_file()
    assert keep.read_bytes() == keep_bytes
    assert keep.read_text() == "x"
    assert blob.is_file()
    assert blob.read_bytes() == blob_bytes
    assert blob.stat().st_mtime_ns == blob_mtime