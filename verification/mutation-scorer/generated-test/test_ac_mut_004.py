# hotdocs-criterion: sha256:14e5d3b04ae070e8c46e02b49a07ebebc7e57381decab0e7473a3232e97d3180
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


def load_run_environment():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def build_repo(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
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
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("def qux():\n    return 2 * 2\n")


FIRST_TEST = (
    "import qux\n"
    "\n"
    "\n"
    "def test_first():\n"
    "    assert qux.qux() == 4\n"
)

SECOND_TEST = (
    "from pathlib import Path\n"
    "\n"
    "import qux\n"
    "\n"
    "\n"
    "def test_second():\n"
    "    assert qux.qux() == 4\n"
    "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n"
)


def write_tests(tests_dir, include_first):
    tests_dir.mkdir(parents=True)
    paths = []
    if include_first:
        first = tests_dir / "test_qux_first.py"
        first.write_text(FIRST_TEST)
        paths.append(str(first))
    second = tests_dir / "test_qux_second.py"
    second.write_text(SECOND_TEST)
    paths.append(str(second))
    return paths, str(second)


def run_score(tmp_path, include_first):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    tests, second = write_tests(tmp_path / "tests", include_first)
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        result = mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()
    return result, second


def test_faulty_second_test_is_dropped_and_the_rest_scores(tmp_path):
    result, second = run_score(tmp_path, include_first=True)
    faulty = [str(p) for p in field(result, "faulty_tests")]
    assert faulty == [second]
    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_only_faulty_test_leaves_score_and_error_null(tmp_path):
    result, second = run_score(tmp_path, include_first=False)
    faulty = [str(p) for p in field(result, "faulty_tests")]
    assert faulty == [second]
    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None