# hotdocs-criterion: sha256:f2ab567ebb37e8f50037f3f061136b38ec8bb0604e6efd1c9aecd81fa86f5008
import importlib.util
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

SPARE_LINE = QUX_LINES.index("    return a + b") + 1
SPARE_SURVIVOR = "qux.py:" + str(SPARE_LINE) + ": a + b -> a - b"


def git_path():
    found = shutil.which("git")
    return found if found else "/usr/bin/git"


def write_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    code = repo_root / "gen" / "qux"
    code.mkdir(parents=True)
    (code / "qux.py").write_text("\n".join(QUX_LINES))
    data = repo_root / "data"
    data.mkdir(parents=True)
    (data / "keep.txt").write_text("x")


def in_git_work_tree(path):
    try:
        proc = subprocess.run(
            [git_path(), "rev-parse", "--is-inside-work-tree"],
            cwd=str(path),
            capture_output=True,
            text=True,
        )
    except OSError:
        return False
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()


def test_sandbox_copy_outside_git_restored_between_mutants(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    if in_git_work_tree(repo_root):
        pytest.skip("temporary directory lies inside a git work tree")
    write_fixture(repo_root)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_tidy.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_tidy():\n"
        "    assert qux.tidy() == " + repr("x") + "\n"
    )

    result = run_score(repo_root, [str(test_file.resolve())])

    assert (repo_root / "data" / "keep.txt").read_text() == "x"
    assert field(result, "mutation_error") is None
    assert field(result, "survivors") == [SPARE_SURVIVOR]
    mutants = field(result, "mutants")
    assert mutants >= 2
    assert field(result, "killed") == mutants - 1


def test_sandbox_copy_in_git_skips_ignored_and_leaves_repo(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root)
    (repo_root / ".gitignore").write_text("big/\n")
    big = repo_root / "big"
    big.mkdir()
    (big / "blob.txt").write_text("blob")

    git = git_path()
    subprocess.run([git, "init", "-q"], cwd=str(repo_root), check=True)
    subprocess.run([git, "add", "-A"], cwd=str(repo_root), check=True)
    subprocess.run(
        [
            git,
            "-c", "user.name=t",
            "-c", "user.email=t@example.com",
            "-c", "commit.gpgsign=false",
            "commit", "-q", "-m", "fixture",
        ],
        cwd=str(repo_root),
        check=True,
    )

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_git.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_tidy_without_big():\n"
        "    assert qux.tidy() == " + repr("x") + "\n"
        "    assert not (qux.ROOT / " + repr("big") + ").exists()\n"
    )

    result = run_score(repo_root, [str(test_file.resolve())])

    assert field(result, "mutation_error") is None
    assert field(result, "faulty_tests") == []
    assert (repo_root / "data" / "keep.txt").read_text() == "x"
    assert (repo_root / "big" / "blob.txt").read_text() == "blob"