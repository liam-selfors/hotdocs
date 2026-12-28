# hotdocs-criterion: sha256:adb8b94f29be82bcc69e663965a8463ca9ff269d99eb66aa2b7e03e802c1b81f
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


def _run_environment_module():
    path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    return load_module(path, "run_environment")


def _write_component(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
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


def _prepare(repo_root):
    run_environment = _run_environment_module()
    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True, field(environment, "failure_message")
    return environment


def _describe(result):
    try:
        return repr(result.to_dict())
    except Exception:
        return repr(result)


QUX_WITH_BAZ = (
    "import importlib.util\n"
    + "from pathlib import Path\n"
    + "\n"
    + "\n"
    + "def _load_baz():\n"
    + "    path = Path(__file__).resolve().parents[1] / \"baz\" / \"baz.py\"\n"
    + "    spec = importlib.util.spec_from_file_location(\"baz\", path)\n"
    + "    module = importlib.util.module_from_spec(spec)\n"
    + "    spec.loader.exec_module(module)\n"
    + "    return module\n"
    + "\n"
    + "\n"
    + "baz = _load_baz().baz\n"
    + "\n"
    + "\n"
    + "def qux():\n"
    + "    return 2 * baz()\n"
)

BAZ = "def baz():\n    return 2\n"

TEST_QUX = (
    "import qux\n"
    + "\n"
    + "\n"
    + "def test_qux_is_four():\n"
    + "    assert qux.qux() == 4\n"
)


def test_dependency_loaded_by_path_scores_one_and_code_unchanged(tmp_path):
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
    test_file = tests_dir / "test_qux_baz.py"
    test_file.write_text(TEST_QUX)

    environment = _prepare(repo_root)
    try:
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()

    assert field(result, "mutation_error") is None, _describe(result)
    assert field(result, "mutation_score") == 1.0, _describe(result)
    assert qux_file.read_bytes() == original


def test_conftest_beside_test_is_not_loaded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root)
    (repo_root / "gen" / "qux").mkdir(parents=True)
    (repo_root / "gen" / "qux" / "qux.py").write_text(
        "def qux():\n    return 2 * 2\n"
    )

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "conftest.py").write_text(
        "import sys\n"
        + "sys.path.insert(0, "
        + repr(str(repo_root / "gen" / "qux"))
        + ")\n"
        + "import qux\n"
    )
    test_file = tests_dir / "test_qux_conftest.py"
    test_file.write_text(TEST_QUX)

    environment = _prepare(repo_root)
    try:
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()

    assert field(result, "mutation_score") == 1.0, _describe(result)


def test_no_tests_runs_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root)
    (repo_root / "gen" / "qux").mkdir(parents=True)
    (repo_root / "gen" / "qux" / "qux.py").write_text(
        "def qux():\n    return 2 * 2\n"
    )

    environment = _prepare(repo_root)
    try:
        result = mutation_scorer.score("comp-qux", repo_root, [], environment)
    finally:
        environment.close()

    assert field(result, "mutation_score") is None, _describe(result)
    assert field(result, "mutation_error") is None, _describe(result)
    assert field(result, "mutants") == 0, _describe(result)