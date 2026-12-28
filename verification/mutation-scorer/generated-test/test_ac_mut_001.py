# hotdocs-criterion: sha256:bb7642ddf03cb43045ff8da7d391f398ca89428a9dfc7a78b2b850b6de8e96da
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


def _run_environment():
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


def _write_component(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(COMPONENT_MD)


def _score(repo_root, tests):
    run_environment = _run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")
        return mutation_scorer.score("comp-qux", repo_root, tests, environment)
    finally:
        environment.close()


QUX_WITH_BAZ = (
    "import importlib.util\n"
    "from pathlib import Path\n"
    "\n"
    "_baz_path = Path(__file__).resolve().parents[1] / " + repr("baz") + " / " + repr("baz.py") + "\n"
    "_spec = importlib.util.spec_from_file_location(" + repr("baz") + ", _baz_path)\n"
    "_baz = importlib.util.module_from_spec(_spec)\n"
    "_spec.loader.exec_module(_baz)\n"
    "\n"
    "\n"
    "def qux():\n"
    "    return 2 * _baz.baz()\n"
)

BAZ = (
    "def baz():\n"
    "    return 2\n"
)

TEST_QUX_IS_FOUR = (
    "import qux\n"
    "\n"
    "\n"
    "def test_qux_is_four():\n"
    "    assert qux.qux() == 4\n"
)


def test_dependency_loaded_by_path_reaches_sandbox_and_kills_mutant(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root)
    (repo_root / "gen" / "qux").mkdir(parents=True)
    (repo_root / "gen" / "baz").mkdir(parents=True)
    qux_file = repo_root / "gen" / "qux" / "qux.py"
    qux_file.write_text(QUX_WITH_BAZ)
    (repo_root / "gen" / "baz" / "baz.py").write_text(BAZ)
    original = qux_file.read_bytes()

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_four.py"
    test_file.write_text(TEST_QUX_IS_FOUR)

    result = _score(repo_root, [str(test_file.resolve())])

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert qux_file.read_bytes() == original


def test_conftest_beside_test_is_not_loaded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root)
    (repo_root / "gen" / "qux").mkdir(parents=True)
    qux_file = repo_root / "gen" / "qux" / "qux.py"
    qux_file.write_text(
        "def qux():\n"
        "    return 2 * 2\n"
    )

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "conftest.py").write_text(
        "import sys\n"
        "sys.path.insert(0, " + repr(str(repo_root / "gen" / "qux")) + ")\n"
        "import qux\n"
    )
    test_file = tests_dir / "test_qux_four.py"
    test_file.write_text(TEST_QUX_IS_FOUR)

    result = _score(repo_root, [str(test_file.resolve())])

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_no_tests_runs_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root)
    (repo_root / "gen" / "qux").mkdir(parents=True)
    (repo_root / "gen" / "qux" / "qux.py").write_text(
        "def qux():\n"
        "    return 2 * 2\n"
    )

    result = _score(repo_root, [])

    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 0