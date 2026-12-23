# hotdocs-criterion: sha256:811d5b716bb4fc84e77c1401ce0de373ff316c37fe43504b9a4ef622e41fdfe5
"""AC-MUT-001: score runs baseline and mutants in the sandbox, with
--noconftest, leaves the committed code untouched, and runs nothing
when there are no tests."""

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
    text = (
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
    (comp_dir / "component.md").write_text(text)


def _write_qux_with_baz(repo_root):
    baz_dir = repo_root / "gen" / "baz"
    baz_dir.mkdir(parents=True, exist_ok=True)
    (baz_dir / "baz.py").write_text(
        "def baz():\n"
        "    return 2\n"
    )
    qux_dir = repo_root / "gen" / "qux"
    qux_dir.mkdir(parents=True, exist_ok=True)
    qux_source = (
        "import importlib.util\n"
        "from pathlib import Path\n"
        "\n"
        "_baz_path = Path(__file__).resolve().parents[1] / \"baz\" / \"baz.py\"\n"
        "_spec = importlib.util.spec_from_file_location(\"baz\", _baz_path)\n"
        "_baz = importlib.util.module_from_spec(_spec)\n"
        "_spec.loader.exec_module(_baz)\n"
        "baz = _baz.baz\n"
        "\n"
        "\n"
        "def qux():\n"
        "    return 2 * baz()\n"
    )
    qux_file = qux_dir / "qux.py"
    qux_file.write_text(qux_source)
    return qux_file


def _prepare(repo_root):
    run_environment = _run_environment_module()
    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True, field(environment, "failure_message")
    return environment


def test_baz_loaded_by_path_scores_one_and_copy_is_untouched(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root)
    qux_file = _write_qux_with_baz(repo_root)
    original_bytes = qux_file.read_bytes()

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_qux():\n"
        "    assert qux.qux() == 4\n"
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
    assert qux_file.read_bytes() == original_bytes


def test_conftest_beside_test_is_not_loaded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root)
    qux_dir = repo_root / "gen" / "qux"
    qux_dir.mkdir(parents=True)
    (qux_dir / "qux.py").write_text(
        "def qux(a, b):\n"
        "    return a - b\n"
    )

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    conftest_source = (
        "import sys\n"
        "sys.path.insert(0, " + repr(str((repo_root / "gen" / "qux").resolve())) + ")\n"
        "import qux\n"
    )
    (tests_dir / "conftest.py").write_text(conftest_source)
    test_file = tests_dir / "test_qux.py"
    test_file.write_text(
        "import qux\n"
        "\n"
        "\n"
        "def test_qux():\n"
        "    assert qux.qux(7, 3) == 4\n"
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
    _write_qux_with_baz(repo_root)

    environment = _prepare(repo_root)
    try:
        result = mutation_scorer.score("comp-qux", repo_root, [], environment)
    finally:
        environment.close()

    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None
    assert field(result, "mutants") == 0