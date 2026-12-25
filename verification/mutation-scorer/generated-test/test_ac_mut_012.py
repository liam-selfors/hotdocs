# hotdocs-criterion: sha256:b88eeab17074c54c89d1e904046ccb184fda159fc24c550d0c17e66eb8d7e585
import importlib.util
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
    "def a(x):\n"
    "    return x + 1\n"
    "\n"
    "\n"
    "def b(x):\n"
    "    return x * 3\n"
    "\n"
    "\n"
    "def c(x):\n"
    "    return x - 2\n"
)


def build_fixture(tmp_path, extra_frontmatter):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    frontmatter = (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        + extra_frontmatter
        + "---\n"
    )
    (comp_dir / "component.md").write_text(frontmatter + "\n# Qux\n")
    gen_dir = repo_root / "gen" / "qux"
    gen_dir.mkdir(parents=True)
    (gen_dir / "qux.py").write_text(QUX_SOURCE)

    log_path = tmp_path / "cwd-log.txt"
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_source = (
        "import os\n"
        "import qux\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def test_qux():\n"
        "    with open(LOG, 'a') as handle:\n"
        "        handle.write(os.getcwd() + '\\n')\n"
        "    assert qux.a(1) == 2\n"
        "    assert qux.b(2) == 6\n"
        "    assert qux.c(5) == 3\n"
    )
    test_file = tests_dir / "test_qux_cwd.py"
    test_file.write_text(test_source)
    return repo_root, test_file, log_path


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def run_score(repo_root, test_file):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        return mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file)], environment
        )
    finally:
        environment.close()


def logged_dirs(log_path):
    assert log_path.is_file()
    lines = [line for line in log_path.read_text().splitlines() if line.strip()]
    return set(lines)


def is_under(path, root):
    try:
        Path(path).resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def test_two_jobs_use_two_sandbox_copies_outside_repo(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")
    repo_root, test_file, log_path = build_fixture(tmp_path, "")

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_score") == 1.0
    assert field(result, "mutants") == 3
    assert list(field(result, "survivors")) == []

    dirs = logged_dirs(log_path)
    assert len(dirs) == 2, dirs
    for d in dirs:
        assert not is_under(d, repo_root), d


def test_mutation_jobs_one_in_frontmatter_uses_one_copy(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "2")
    repo_root, test_file, log_path = build_fixture(tmp_path, "mutation_jobs: 1\n")

    result = run_score(repo_root, test_file)

    assert field(result, "mutation_score") == 1.0
    assert field(result, "mutants") == 3

    dirs = logged_dirs(log_path)
    assert len(dirs) == 1, dirs