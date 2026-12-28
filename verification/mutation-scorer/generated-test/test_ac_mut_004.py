# hotdocs-criterion: sha256:d34b89b65a3cadf27d3198f5493eb65e941e6023583fb2bfe6c075ffe0dbd347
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

QUX_PY = "def qux():\n    return 2 * 2\n"

FIRST_TEST = (
    "import qux\n"
    "\n"
    "\n"
    "def test_qux_is_four():\n"
    "    assert qux.qux() == 4\n"
)

SECOND_TEST = (
    "from pathlib import Path\n"
    "\n"
    "import qux\n"
    "\n"
    "\n"
    "def test_qux_is_four_from_repo_root():\n"
    "    assert qux.qux() == 4\n"
    "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n"
)


def build_repo(tmp_path):
    repo_root = (tmp_path / "repo").resolve()
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(COMPONENT_MD)
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(QUX_PY)
    tests_dir = (tmp_path / "tests").resolve()
    tests_dir.mkdir()
    first = tests_dir / "test_qux_first.py"
    first.write_text(FIRST_TEST)
    second = tests_dir / "test_qux_second.py"
    second.write_text(SECOND_TEST)
    return repo_root, str(first), str(second)


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        return mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()


def test_faulty_test_is_dropped_and_rest_scores(tmp_path):
    repo_root, first, second = build_repo(tmp_path)

    result = run_score(repo_root, [first, second])

    assert list(field(result, "faulty_tests")) == [second]
    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_only_faulty_test_leaves_score_and_error_null(tmp_path):
    repo_root, first, second = build_repo(tmp_path)

    result = run_score(repo_root, [second])

    assert list(field(result, "faulty_tests")) == [second]
    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None