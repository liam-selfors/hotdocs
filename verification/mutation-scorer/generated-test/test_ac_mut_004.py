# hotdocs-criterion: sha256:3a5ded59a5c431af014c249f1d28034d2e4b6254936d27e613c7d3da1e27bab9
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


def _build_repo(base):
    repo_root = base / "repo"
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    component_md = (
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
    )
    (comp_dir / "component.md").write_text(component_md)
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("def qux():\n    return 2 * 2\n")
    return repo_root


def _write_tests(base):
    tests_dir = base / "tests"
    tests_dir.mkdir(parents=True)
    first = tests_dir / "test_first.py"
    first.write_text(
        "import qux\n"
        + "\n"
        + "\n"
        + "def test_qux_is_four():\n"
        + "    assert qux.qux() == 4\n"
    )
    second = tests_dir / "test_second.py"
    second.write_text(
        "from pathlib import Path\n"
        + "\n"
        + "import qux\n"
        + "\n"
        + "\n"
        + "def test_qux_is_four_and_specs_here():\n"
        + "    assert qux.qux() == 4\n"
        + "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n"
    )
    return first, second


def test_faulty_test_is_dropped_and_rest_scored(tmp_path):
    repo_root = _build_repo(tmp_path)
    first, second = _write_tests(tmp_path)
    run_environment = _run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(first), str(second)], environment
        )
    finally:
        environment.close()

    assert [str(p) for p in field(result, "faulty_tests")] == [str(second)]
    assert field(result, "mutation_error") is None
    assert field(result, "mutation_score") == 1.0


def test_only_faulty_test_leaves_no_score_and_no_error(tmp_path):
    repo_root = _build_repo(tmp_path)
    _first, second = _write_tests(tmp_path)
    run_environment = _run_environment()
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(second)], environment
        )
    finally:
        environment.close()

    assert [str(p) for p in field(result, "faulty_tests")] == [str(second)]
    assert field(result, "mutation_score") is None
    assert field(result, "mutation_error") is None