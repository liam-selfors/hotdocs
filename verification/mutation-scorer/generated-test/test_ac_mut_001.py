# hotdocs-criterion: sha256:097e0d28a0a443882f5457d6d1796b8d1c074f69d4e00190da7b6350985c92a8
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
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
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


QUX_WITH_BAZ = (
    "import runpy\n"
    "from pathlib import Path\n"
    "\n"
    "_baz = runpy.run_path(str(Path(__file__).resolve().parents[1] / "
    + repr("baz")
    + " / "
    + repr("baz.py")
    + "))["
    + repr("baz")
    + "]\n"
    "\n"
    "\n"
    "def qux():\n"
    "    return 2 * _baz()\n"
)

BAZ = "def baz():\n    return 2\n"

QUX_TEST_4 = (
    "import qux\n"
    "\n"
    "\n"
    "def test_qux_is_four():\n"
    "    assert qux.qux() == 4\n"
)


def _prepare(repo_root):
    run_environment = _run_environment_module()
    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True
    return environment


def test_dependency_loaded_by_path_scores_full_and_leaves_code_unchanged(tmp_path):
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
    test_file.write_text(QUX_TEST_4)

    environment = _prepare(repo_root)
    try:
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0
    assert qux_file.read_bytes() == original


def test_conftest_beside_test_is_not_used(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root)
    qux_dir = repo_root / "gen" / "qux"
    qux_dir.mkdir(parents=True)
    (qux_dir / "qux.py").write_text(
        "def qux(a, b):\n"
        "    return a + b\n"
    )

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "conftest.py").write_text(
        "import sys\n"
        "\n"
        "sys.path.insert(0, " + repr(str(qux_dir.resolve())) + ")\n"
        "\n"
        "import qux\n"
    )
    test_file = tests_dir / "test_qux_sum.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_sum():\n"
        "    assert qux.qux(2, 3) == 5\n"
    )

    environment = _prepare(repo_root)
    try:
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
    finally:
        environment.close()

    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_no_tests_runs_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root)
    (repo_root / "gen" / "qux").mkdir(parents=True)
    (repo_root / "gen" / "qux" / "qux.py").write_text(
        "def qux(a, b):\n"
        "    return a + b\n"
    )

    environment = _prepare(repo_root)
    try:
        result = mutation_scorer.score("comp-qux", repo_root, [], environment)
    finally:
        environment.close()

    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 0