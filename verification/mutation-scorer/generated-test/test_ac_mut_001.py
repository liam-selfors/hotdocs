# hotdocs-criterion: sha256:b1a40d3bfc3849a48b2038da39c1a1002c621fe09a86be2597b965c4344eabd3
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


QUX_SOURCE = (
    "import importlib.util\n"
    "from pathlib import Path\n"
    "\n"
    "_baz_path = Path(__file__).resolve().parents[1] / " + repr("baz") + " / " + repr("baz.py") + "\n"
    "_baz_spec = importlib.util.spec_from_file_location(" + repr("baz") + ", _baz_path)\n"
    "baz = importlib.util.module_from_spec(_baz_spec)\n"
    "_baz_spec.loader.exec_module(baz)\n"
    "\n"
    "\n"
    "def qux():\n"
    "    return 2 * baz.baz()\n"
)

BAZ_SOURCE = (
    "def baz():\n"
    "    return 2\n"
)

TEST_SOURCE = (
    "import qux\n"
    "\n"
    "\n"
    "def test_qux_returns_four():\n"
    "    assert qux.qux() == 4\n"
)


def build_repo(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [test]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    qux_dir = repo_root / "gen" / "qux"
    qux_dir.mkdir(parents=True)
    (qux_dir / "qux.py").write_text(QUX_SOURCE)
    baz_dir = repo_root / "gen" / "baz"
    baz_dir.mkdir(parents=True)
    (baz_dir / "baz.py").write_text(BAZ_SOURCE)
    return qux_dir / "qux.py"


def run_score(repo_root, tests):
    run_environment = load_run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()


def test_dependency_loaded_by_path_scores_in_sandbox(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    qux_file = build_repo(repo_root)
    original = qux_file.read_bytes()

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_value.py"
    test_file.write_text(TEST_SOURCE)

    result = run_score(repo_root, [str(test_file.resolve())])

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert qux_file.read_bytes() == original


def test_conftest_is_not_loaded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    qux_file = build_repo(repo_root)
    original = qux_file.read_bytes()

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "conftest.py").write_text(
        "import sys\n"
        "sys.path.insert(0, " + repr(str((repo_root / "gen" / "qux").resolve())) + ")\n"
        "import qux\n"
    )
    test_file = tests_dir / "test_qux_conftest.py"
    test_file.write_text(TEST_SOURCE)

    result = run_score(repo_root, [str(test_file.resolve())])

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert qux_file.read_bytes() == original


def test_no_tests_runs_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    qux_file = build_repo(repo_root)
    original = qux_file.read_bytes()

    result = run_score(repo_root, [])

    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 0
    assert qux_file.read_bytes() == original