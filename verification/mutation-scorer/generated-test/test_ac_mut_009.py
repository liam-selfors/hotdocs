# hotdocs-criterion: sha256:bfe4fec30b0cc089761bb593187d4956e03a50737fb76496d666953b9afb7693
import importlib.util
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


QUX_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "ROOT = Path(__file__).resolve().parents[2]\n"
    "DRY = True\n"
    "\n"
    "\n"
    "def tidy():\n"
    "    p = ROOT / " + repr("data") + " / " + repr("keep.txt") + "\n"
    "    if not DRY:\n"
    "        p.unlink()\n"
    "    return p.read_text()\n"
    "\n"
    "\n"
    "def spare(a, b):\n"
    "    return a + b\n"
)

SPARE_SITE = "qux.py:15: a + b -> a - b"

COMPONENT_MD = (
    "---\n"
    "id: comp-qux\n"
    "title: Qux\n"
    "status: draft\n"
    "owners: [qux-team]\n"
    "sealed: true\n"
    "source_path: legacy/qux/\n"
    "---\n"
    "\n"
    "# Qux\n"
)


def _write_repo(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(COMPONENT_MD)
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(QUX_SOURCE)
    data_dir = repo_root / "data"
    data_dir.mkdir(parents=True)
    (data_dir / "keep.txt").write_text("x")


def _write_test(tests_dir, check_big):
    tests_dir.mkdir(parents=True, exist_ok=True)
    body = (
        "import qux\n"
        "\n"
        "\n"
        "def test_tidy():\n"
        "    assert qux.tidy() == " + repr("x") + "\n"
    )
    if check_big:
        body += "    assert not (qux.ROOT / " + repr("big") + ").exists()\n"
    path = tests_dir / "test_keep.py"
    path.write_text(body)
    return path.resolve()


def _run_score(repo_root, tests):
    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, [str(t) for t in tests], environment)
    finally:
        environment.close()


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def test_mutant_deleting_a_file_acts_on_its_copy_only_and_copy_is_restored(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    repo_root = (tmp_path / "repo").resolve()
    _write_repo(repo_root)
    test_file = _write_test(tmp_path / "tests", check_big=False)

    result = _run_score(repo_root, [test_file])

    assert (repo_root / "data" / "keep.txt").read_text() == "x"
    assert field(result, "mutation_error") is None
    assert field(result, "survivors") == [SPARE_SITE]
    mutants = field(result, "mutants")
    killed = field(result, "killed")
    assert mutants >= 2
    assert killed == mutants - 1


def test_git_sandbox_copies_only_listed_files_and_leaves_repo_unchanged(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")
    repo_root = (tmp_path / "repo").resolve()
    _write_repo(repo_root)
    (repo_root / ".gitignore").write_text("big/\n")
    (repo_root / "big").mkdir()
    blob = repo_root / "big" / "blob.txt"
    blob.write_text("blob contents")
    blob_bytes = blob.read_bytes()

    _git(repo_root, "init", "-q")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "fixture")

    test_file = _write_test(tmp_path / "tests", check_big=True)

    result = _run_score(repo_root, [test_file])

    assert field(result, "mutation_error") is None
    assert field(result, "faulty_tests") == []
    assert (repo_root / "data" / "keep.txt").read_text() == "x"
    assert blob.read_bytes() == blob_bytes